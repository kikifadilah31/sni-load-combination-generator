"""State sesi: satu proyek, berkasnya, dan hasil generate terakhir.

Aplikasi ini satu pengguna, jadi state hidup sebagai satu objek global. Mode
peramban (``--browser``) berbagi state yang sama: jangan membuka satu server
untuk banyak orang sekaligus.

Perubahan disiarkan ke pendengar (komponen ``@ui.refreshable`` seperti header
dan navigasi) lewat :meth:`Sesi.umumkan`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from core.mode import mode_hitung, proyek_efektif
from core.models import Proyek
from core.pipeline import Paket, jalankan
from core.status import KodeStatus, paket_sesuai, status_langkah

log = logging.getLogger(__name__)


def _hidup(elemen: Any) -> bool:
    try:
        _ = elemen.client
    except RuntimeError:
        return False
    return not elemen.is_deleted


def _pangkas_target(fungsi: Callable[[], Any]) -> bool:
    """Buang target ``@ui.refreshable`` yang kliennya sudah terhapus.

    Pemangkasan bawaan NiceGUI hanya memeriksa ``is_deleted``; klien yang dihapus
    mendadak (tab ditutup, muat ulang) tidak selalu menandai elemennya sehingga
    ``refresh`` gagal saat membersihkan wadahnya. Mengembalikan ``False`` bila
    refreshable tidak lagi punya target hidup (pendengar boleh dilepas).
    """
    elemen = getattr(fungsi, "__elemen__", None)
    if elemen is not None:
        return _hidup(elemen)
    pemilik = getattr(fungsi, "__self__", None)
    target = getattr(pemilik, "targets", None)
    if not isinstance(target, list):
        return True
    hidup = [t for t in target if _hidup(t.container)]
    pemilik.targets = hidup  # type: ignore[union-attr]
    return bool(hidup)


class GagalUbah(ValueError):
    """Nilai masukan ditolak validasi model; pesannya siap ditampilkan."""


#: Jenis penolakan batas Pydantic -> pesan Indonesia dan kunci nilainya.
_PESAN_BATAS = {
    "greater_than": ("harus lebih besar dari", "gt"),
    "greater_than_equal": ("minimal", "ge"),
    "less_than": ("harus lebih kecil dari", "lt"),
    "less_than_equal": ("maksimal", "le"),
}


def _pesan_validasi(exc: ValidationError) -> str:
    e = exc.errors()[0]
    lokasi = ".".join(str(x) for x in e.get("loc", ()))
    pesan = str(e.get("msg", "nilai tidak valid"))
    if e["type"] in _PESAN_BATAS:
        teks, kunci = _PESAN_BATAS[e["type"]]
        pesan = f"Nilai {teks} {e['ctx'][kunci]:g}."
    return f"{lokasi}: {pesan}" if lokasi else pesan


class Sesi:
    """Pemegang state tunggal aplikasi."""

    def __init__(self, proyek: Proyek | None = None) -> None:
        self.proyek = proyek or Proyek()
        self.berkas: Path | None = None
        self.paket: Paket | None = None
        self._tersimpan = self.proyek.to_json()
        self._pendengar: list[Callable[[], Any]] = []
        self.sedang_generate = False

    # -- siaran -------------------------------------------------------------
    def dengar(self, fungsi: Callable[[], Any]) -> None:
        """Daftarkan fungsi yang dipanggil setiap proyek atau hasil berubah."""
        if fungsi not in self._pendengar:
            self._pendengar.append(fungsi)

    def dengar_untuk(self, elemen: Any, fungsi: Callable[[], Any]) -> None:
        """Seperti :meth:`dengar`, untuk fungsi yang memperbarui ``elemen`` di tempat.

        Pendengar dilepas otomatis begitu elemennya (atau kliennya) terhapus.
        """
        fungsi.__elemen__ = elemen  # type: ignore[attr-defined]
        self.dengar(fungsi)

    def umumkan(self) -> None:
        for fungsi in list(self._pendengar):
            if not _pangkas_target(fungsi):
                self._pendengar.remove(fungsi)  # halamannya sudah tidak tampil
                continue
            try:
                fungsi()
            except RuntimeError as exc:  # klien terhapus di tengah siaran
                log.debug("pendengar dilewati: %s", exc)

    # -- proyek -------------------------------------------------------------
    @property
    def ada_perubahan(self) -> bool:
        return self.proyek.to_json() != self._tersimpan

    @property
    def paket_sesuai(self) -> bool:
        return paket_sesuai(self.proyek, self.paket)

    @property
    def hanya_hitung(self) -> bool:
        """True pada mode "Hitung beban saja"; isian khusus MIDAS disembunyikan."""
        return mode_hitung(self.proyek)

    @property
    def efektif(self) -> Proyek:
        """Proyek untuk dihitung dan ditampilkan sesuai mode; jangan diubah."""
        return proyek_efektif(self.proyek)

    def status(self) -> dict[str, tuple[KodeStatus, str]]:
        return status_langkah(self.proyek, self.paket)

    def perbarui(self, bagian: str, **nilai: Any) -> None:
        """Ganti field sub-model ``proyek.<bagian>`` dengan validasi penuh.

        ``model_copy`` tidak memvalidasi, jadi sub-model dibangun ulang dari
        dump-nya. Nilai yang ditolak memunculkan :class:`GagalUbah`.
        """
        lama = getattr(self.proyek, bagian)
        assert isinstance(lama, BaseModel)
        try:
            baru = type(lama).model_validate({**lama.model_dump(), **nilai})
        except ValidationError as exc:
            raise GagalUbah(_pesan_validasi(exc)) from exc
        setattr(self.proyek, bagian, baru)
        self.umumkan()

    def ubah(self, fungsi: Callable[[Proyek], None]) -> None:
        """Ubah proyek lewat fungsi bebas (mis. menyalakan load case), lalu siarkan."""
        try:
            fungsi(self.proyek)
        except ValidationError as exc:
            raise GagalUbah(_pesan_validasi(exc)) from exc
        self.umumkan()

    def ganti(self, proyek: Proyek, berkas: Path | None = None) -> None:
        self.proyek = proyek
        self.berkas = berkas
        self.paket = None
        self._tersimpan = proyek.to_json()
        self.umumkan()

    def baru(self) -> None:
        self.ganti(Proyek())

    def muat(self, berkas: Path) -> None:
        self.ganti(Proyek.from_json(berkas.read_text(encoding="utf-8")), berkas)

    def muat_teks(self, teks: str, nama: str) -> None:
        self.ganti(Proyek.from_json(teks), Path(nama))

    def simpan(self, berkas: Path) -> None:
        berkas.write_text(self.proyek.to_json(), encoding="utf-8")
        self.berkas = berkas
        self._tersimpan = self.proyek.to_json()
        self.umumkan()

    def tandai_tersimpan(self) -> None:
        """Dipakai mode peramban setelah proyek diunduh pengguna."""
        self._tersimpan = self.proyek.to_json()
        self.umumkan()

    # -- generate -----------------------------------------------------------
    def generate(self, sertakan_pdf: bool = True) -> Paket:
        """Jalankan pipeline pada salinan proyek (aman dipanggil dari thread)."""
        salinan = Proyek.model_validate(self.proyek.model_dump())
        return jalankan(salinan, sertakan_pdf=sertakan_pdf)

    def simpan_paket(self, paket: Paket) -> None:
        self.paket = paket
        self.umumkan()


#: State global aplikasi (satu pengguna).
SESI = Sesi()
