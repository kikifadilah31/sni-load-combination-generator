"""Akses ke data normatif SNI (``data/sni1725_2016.yaml``).

Seluruh angka faktor beban berasal dari berkas YAML tersebut. Modul ini
satu-satunya jalur baca; tidak ada faktor yang di-hard-code di kode Python
(PRD F-5.1).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

#: Saat dipasang sebagai wheel, data/ ikut sebagai core/data; pada checkout
#: pengembangan ia berada di akar repo. Dicari berurutan supaya kedua mode
#: jalan tanpa menyalin berkas.
_KANDIDAT = (
    Path(__file__).resolve().parent / "data",
    Path(__file__).resolve().parent.parent / "data",
)
DATA_DIR = next((d for d in _KANDIDAT if (d / "sni1725_2016.yaml").is_file()), _KANDIDAT[-1])
DATA_FILE = DATA_DIR / "sni1725_2016.yaml"


@lru_cache(maxsize=1)
def sni() -> dict[str, Any]:
    """Kembalikan seluruh isi data SNI sebagai dict (dibaca sekali, di-cache)."""
    with DATA_FILE.open(encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)
    return data


@lru_cache(maxsize=1)
def sni2833() -> dict[str, Any]:
    """Data SNI 2833:2016 (respons spektra), dibaca sekali dan di-cache."""
    with (DATA_DIR / "sni2833_2016.yaml").open(encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)
    return data


def tipe_beban() -> dict[str, dict[str, Any]]:
    """Definisi seluruh tipe beban, dikunci kode beban (MS, MA, TD, ...)."""
    return dict(sni()["tipe_beban"])


def info_beban(kode: str) -> dict[str, Any]:
    """Definisi satu tipe beban. ``KeyError`` bila kode tidak dikenal."""
    return dict(sni()["tipe_beban"][kode])


def _resolusi_turunan(
    kode: str, mentah: dict[str, Any], jejak: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Selesaikan satu kombinasi turunan menjadi definisi utuh.

    Kombinasi dengan ``turunan_dari`` mewarisi seluruh baris faktor dan
    keadaan batas induknya, lalu boleh menimpa sel tertentu lewat
    ``faktor_pengganti``. ``pengali_beban`` tidak diterapkan di sini —
    nilainya diteruskan apa adanya agar :mod:`core.factors` dapat
    mengalikannya sambil mencatat jejaknya di kolom sumber.
    """
    if kode in jejak:
        raise ValueError(f"Kombinasi turunan berputar: {' -> '.join([*jejak, kode])}")
    info = dict(mentah[kode])
    induk_kode = info.pop("turunan_dari", None)
    if induk_kode is None:
        return info
    if induk_kode not in mentah:
        raise ValueError(f"Kombinasi {kode!r} menurunkan dari {induk_kode!r} yang tidak ada")

    induk = _resolusi_turunan(induk_kode, mentah, (*jejak, kode))
    hasil = dict(induk)
    faktor = dict(induk.get("faktor") or {})
    pengganti = {**(info.pop("faktor_pengganti", None) or {}), **(info.pop("faktor", None) or {})}
    faktor.update(pengganti)
    hasil.update(info)
    hasil["faktor"] = faktor
    hasil["induk"] = induk_kode
    hasil["sumber_induk"] = str(induk.get("sumber", ""))
    # Sel yang nilainya diganti anak tidak lagi berasal dari tabel induk;
    # jejaknya harus menunjuk rujukan anak (mis. pedoman jembatan khusus).
    hasil["kolom_pengganti"] = {
        **(induk.get("kolom_pengganti") or {}),
        **dict.fromkeys(pengganti, str(info.get("sumber", hasil.get("sumber", "")))),
    }
    return hasil


@lru_cache(maxsize=1)
def kombinasi_dasar() -> dict[str, dict[str, Any]]:
    """Tabel 1 lengkap, kombinasi turunan sudah diselesaikan.

    Mencakup K1..K5, E1, E2, S1..S4, FT (SNI 1725:2016) serta FT_INF,
    ASD_NG, dan ASD_EQ (Pedoman No. 13/P/BM/2025) yang diturunkan dari
    kombinasi SNI di atas.
    """
    mentah = sni()["kombinasi_dasar"]
    return {kode: _resolusi_turunan(kode, mentah) for kode in mentah}


def grup_beban_hidup() -> list[str]:
    """Kode beban yang diperlakukan sebagai beban hidup (kena pola papan catur)."""
    return list(sni()["grup_beban_hidup"])


def grup_gamma_p() -> list[str]:
    """Kode beban permanen yang faktornya diselesaikan sebagai gamma_p."""
    return list(sni()["grup_gamma_p"])


def grup_sumber_cs() -> list[str]:
    """Beban permanen yang boleh bersumber construction stage.

    Keenamnya selalu dibungkus combo perantara ``C_<nama>`` sehingga keputusan
    CS-vs-statik terpusat di satu tempat, bukan tersebar di ratusan kombinasi.
    """
    return list(sni()["grup_sumber_cs"])


def nama_cs_default(kode: str) -> list[str]:
    """Nama hasil construction stage bawaan untuk satu tipe beban.

    Nama ini dibuat MIDAS dan berbeda antar model maupun versi, jadi wajib
    diverifikasi pengguna; nilainya dapat diubah dari UI.
    """
    return list(info_beban(kode).get("nama_cs_default") or [])


def batas_mct() -> dict[str, int]:
    """Batasan penulisan MCT: panjang nama, desimal, pasangan per baris."""
    return dict(sni()["batas_mct"])


def panjang_deskripsi_maks() -> int:
    """Batas panjang field DESC MCT (default 80)."""
    return int(batas_mct().get("panjang_deskripsi_maks", 80))


def panjang_nama_maks() -> int:
    """Batas panjang nama load case & kombinasi (OQ-1, default 32)."""
    return int(batas_mct()["panjang_nama_maks"])


def anal_combo_per_kind() -> dict[str, str]:
    """Kode ANAL untuk merujuk load combination, per tab desain MIDAS.

    ``GEN`` -> ``CB``, ``CONC`` -> ``CBC``, ``STEEL`` -> ``CBS``. Tiap tab
    punya daftar kombinasi sendiri; kode ini menentukan daftar mana yang
    dibaca MIDAS.
    """
    return dict(sni()["anal_combo_per_kind"])
