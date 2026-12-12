"""Pembangkit daftar load case dan combo perantara (PRD §5.2, §6.6.5).

Modul ini menjawab dua pertanyaan yang dipakai di banyak tempat:

1. Load case statik apa saja yang harus ditulis ke ``01_loadcase.mct``?
2. Ketika kombinasi memakai tipe beban X pada keadaan tertentu (pola ke-n,
   varian temperatur naik, skenario penurunan ke-2, ...), baris MCT harus
   merujuk nama apa dengan tipe analisis apa?

Struktur referensi bergantung ``opsi_kombinasi.mode_referensi``:

``dua_tingkat`` (default)
    Beban lajur "D" dipecah menjadi load case statik ``BTR_n`` + ``BGT_n``,
    lalu dibungkus combo perantara ``TD_n``. Tipe beban lain dirujuk
    langsung sebagai ``ST``.
``dua_tingkat_penuh``
    Seperti di atas, tetapi **setiap** load case dibungkus combo perantara
    sehingga seluruh baris kombinasi akhir berupa ``CB`` — persis contoh
    PRD §8.3 dan praktik Excel V0.5.
``flat``
    Tanpa combo perantara sama sekali; ``TD_n`` menjadi satu load case
    statik dan seluruh baris berupa ``ST``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core import sni_data
from core.loads.angin import KODE_ANGIN, deskripsi_varian, varian_angin
from core.models import Proyek
from core.patterns import bentang_terbeban


@dataclass(frozen=True)
class LoadCase:
    """Satu Static Load Case MIDAS (baris ``*STLDCASE``)."""

    nama: str
    kode: str
    lctype: str
    anal: str
    deskripsi: str
    pola: str | None = None
    indeks: int | None = None
    varian: str | None = None
    komponen: str | None = None  # "BTR" / "BGT" bila TD dipecah

    @property
    def bentang_terbeban(self) -> list[int]:
        return bentang_terbeban(self.pola) if self.pola else []


@dataclass(frozen=True)
class ComboPerantara:
    """Load-case-combination perantara, mis. ``TD_1 = BTR_1 + BGT_1``."""

    nama: str
    kode: str
    deskripsi: str
    anggota: list[tuple[str, str, float]]  # (anal, nama, faktor)
    indeks: int | None = None


@dataclass(frozen=True)
class Referensi:
    """Apa yang dirujuk satu baris kombinasi akhir."""

    anal: str
    nama: str


@dataclass
class Registry:
    """Hasil :func:`bangun` — seluruh load case & combo perantara proyek."""

    load_cases: list[LoadCase] = field(default_factory=list)
    perantara: list[ComboPerantara] = field(default_factory=list)
    _ref: dict[tuple[str, str], Referensi] = field(default_factory=dict)

    def daftar_nama(self) -> list[str]:
        return [lc.nama for lc in self.load_cases]

    def ref(self, kode: str, kunci: str = "") -> Referensi:
        """Referensi untuk tipe beban ``kode`` pada keadaan ``kunci``.

        ``kunci`` adalah indeks pola (``"3"``), varian (``"P"``), nomor
        skenario penurunan (``"2"``), atau nama load case gempa.
        """
        try:
            return self._ref[(kode, kunci)]
        except KeyError as exc:  # pragma: no cover - dijaga validator V-02
            raise KeyError(f"Tidak ada load case untuk {kode} kunci={kunci!r}") from exc

    def punya(self, kode: str, kunci: str = "") -> bool:
        return (kode, kunci) in self._ref


def _sudut_token(sudut: float) -> str:
    """Sudut serang gempa sebagai 3 digit derajat, mis. 15 -> ``'015'``."""
    return f"{round(sudut):03d}"


def nama_lc_gempa(prefix: str, sumbu: str, sudut: float) -> str:
    """Nama load case gempa: ``EQ_X_000``, ``EQ_Y_015``, ... (PRD §5.2)."""
    return f"{prefix}_{sumbu}_{_sudut_token(sudut)}"


def _deskripsi(proyek: Proyek, kode: str) -> str:
    """Deskripsi load case; PR pada mode total menyebut primer + sekunder."""
    if kode == "PR" and proyek.mode_prategang == "total":
        return "Prategang total (primer + sekunder)"
    return proyek.load_cases[kode].deskripsi


def nama_rs_vertikal(proyek: Proyek) -> str:
    """Nama bawaan load case RS vertikal saat konstruksi, mis. ``EQK_Z``."""
    return f"{proyek.load_cases['EQK'].nama}_Z"


def bangun(proyek: Proyek, daftar_pola: list[str]) -> Registry:
    """Bangun seluruh load case & combo perantara untuk konfigurasi proyek."""
    mode = proyek.opsi_kombinasi.mode_referensi
    pecah_td = mode in ("dua_tingkat", "dua_tingkat_penuh")
    bungkus_semua = mode == "dua_tingkat_penuh"
    #: Beban permanen yang sumbernya bergantung ada/tidaknya construction stage.
    sumber_cs = set(sni_data.grup_sumber_cs())
    reg = Registry()
    info_semua = sni_data.tipe_beban()

    def tambah(lc: LoadCase, kunci: str) -> None:
        reg.load_cases.append(lc)
        reg._ref[(lc.kode, kunci)] = Referensi(anal=lc.anal, nama=lc.nama)

    def bungkus(kode: str, kunci: str, nama: str, deskripsi: str, indeks: int | None) -> None:
        """Ganti referensi ``kode``/``kunci`` dengan combo perantara ``nama``."""
        anggota = [(reg._ref[(kode, kunci)].anal, reg._ref[(kode, kunci)].nama, 1.0)]
        reg.perantara.append(
            ComboPerantara(
                nama=nama, kode=kode, deskripsi=deskripsi, anggota=anggota, indeks=indeks
            )
        )
        reg._ref[(kode, kunci)] = Referensi(anal="CB", nama=nama)

    for kode, lc in proyek.load_cases.items():
        if not proyek.aktif(kode):
            continue  # F-3.4: beban nonaktif tidak muncul di mana pun
        info = info_semua[kode]
        dimensi = info.get("dimensi")

        # -- beban hidup: satu load case per pola papan catur ---------------
        if dimensi == "pola" and lc.ikut_pola:
            for i, pola in enumerate(daftar_pola, start=1):
                span = ", ".join(str(b) for b in bentang_terbeban(pola))
                ket = f"{lc.deskripsi} - pola {pola} (bentang {span})"
                if kode == "TD" and pecah_td:
                    tambah(
                        LoadCase(
                            f"BTR_{i}", kode, lc.lctype, "ST", f"BTR {ket}", pola, i, None, "BTR"
                        ),
                        f"BTR{i}",
                    )
                    tambah(
                        LoadCase(
                            f"BGT_{i}", kode, lc.lctype, "ST", f"BGT {ket}", pola, i, None, "BGT"
                        ),
                        f"BGT{i}",
                    )
                    nama_combo = f"{lc.nama}_{i}"
                    reg.perantara.append(
                        ComboPerantara(
                            nama=nama_combo,
                            kode=kode,
                            deskripsi=f"Combo perantara pola {pola} (bentang {span})",
                            anggota=[("ST", f"BTR_{i}", 1.0), ("ST", f"BGT_{i}", 1.0)],
                            indeks=i,
                        )
                    )
                    reg._ref[(kode, str(i))] = Referensi(anal="CB", nama=nama_combo)
                else:
                    nama = f"{lc.nama}_{i}"
                    tambah(LoadCase(nama, kode, lc.lctype, lc.anal, ket, pola, i), str(i))
                    if bungkus_semua:
                        bungkus(kode, str(i), f"C_{nama}", f"Combo perantara {nama}", i)
            continue

        # -- penurunan: satu load case per skenario -------------------------
        if dimensi == "penurunan":
            for i in range(1, lc.jumlah_skenario + 1):
                nama = f"{lc.nama}_{i}"
                ket = f"{lc.deskripsi} - skenario {i}"
                tambah(LoadCase(nama, kode, lc.lctype, lc.anal, ket, None, i), str(i))
                if bungkus_semua:
                    bungkus(kode, str(i), f"C_{nama}", f"Combo perantara {nama}", i)
            continue

        # -- gempa: satu load case per sumbu x sudut ------------------------
        if dimensi == "gempa":
            dari_rs = proyek.gempa.mode_analisis == "response_spectrum"
            for sudut in proyek.gempa.sudut_deg:
                for sumbu in ("X", "Y"):
                    nama = nama_lc_gempa(lc.nama, sumbu, sudut)
                    ket = f"{lc.deskripsi} - sumbu {sumbu}, sudut {_sudut_token(sudut)} derajat"
                    if dari_rs:
                        # Hasil response spectrum bukan static load case: ia
                        # didefinisikan lewat Response Spectrum Analysis Data di
                        # model. Menulisnya ke *STLDCASE membuat rujukan RS
                        # menunjuk tabel hasil yang kosong.
                        # EQK memakai kunci pemetaan sendiri (``KX_000``) agar
                        # nama RS gempa rencana tidak ikut terpakai.
                        kunci_sumbu = sumbu if kode == "EQ" else f"K{sumbu}"
                        nama_model = proyek.gempa.nama_rs_untuk(kunci_sumbu, sudut, nama)
                        reg._ref[(kode, nama)] = Referensi(anal="RS", nama=nama_model)
                        if mode != "flat":
                            reg.perantara.append(
                                ComboPerantara(
                                    nama=f"C_{nama}",
                                    kode=kode,
                                    deskripsi=f"{ket} - RS",
                                    anggota=[("RS", nama_model, 1.0)],
                                )
                            )
                            reg._ref[(kode, nama)] = Referensi(anal="CB", nama=f"C_{nama}")
                        continue

                    tambah(LoadCase(nama, kode, lc.lctype, "ST", ket, None, None, sumbu), nama)
                    if mode != "flat":
                        bungkus(kode, nama, f"C_{nama}", f"Combo perantara {nama}", None)
            continue

        # -- angin: varian per sisi, dan per sudut serang bila memanjang ditinjau
        if kode in KODE_ANGIN:
            for va in varian_angin(proyek, kode):
                nama = f"{lc.nama}_{va.kunci}"
                ket = deskripsi_varian(kode, va)
                tambah(
                    LoadCase(nama, kode, lc.lctype, lc.anal, ket, None, None, va.kunci), va.kunci
                )
                if bungkus_semua:
                    bungkus(kode, va.kunci, f"C_{nama}", f"Combo perantara {nama}", None)
            continue

        # -- gempa vertikal saat konstruksi: satu RS arah Z, tanda lewat combo
        if kode == "EQKZ" and proyek.gempa.mode_analisis == "response_spectrum":
            nama_model = proyek.gempa.nama_rs_untuk("KZ", 0.0, nama_rs_vertikal(proyek))
            for v in lc.varian:
                tanda = -1.0 if v == "N" else 1.0
                reg.perantara.append(
                    ComboPerantara(
                        nama=f"C_{nama_model}{v}",
                        kode=kode,
                        deskripsi=f"{info['varian'].get(v, lc.deskripsi)} - RS",
                        anggota=[("RS", nama_model, tanda)],
                    )
                )
                reg._ref[(kode, v)] = Referensi(anal="CB", nama=f"C_{nama_model}{v}")
            continue

        # -- tipe beban dengan varian (TA, EUN) -----------------------------
        varian_tersedia = info.get("varian") or {}
        if varian_tersedia:
            for v in lc.varian:
                nama = f"{lc.nama}_{v}"
                ket = str(varian_tersedia.get(v, lc.deskripsi))
                tambah(LoadCase(nama, kode, lc.lctype, lc.anal, ket, None, None, v), v)
                if bungkus_semua:
                    bungkus(kode, v, f"C_{nama}", f"Combo perantara {nama}", None)
            continue

        # -- beban permanen yang boleh bersumber construction stage ----------
        # Keputusan CS-vs-statik hidup di satu combo perantara per beban,
        # bukan tersebar di ratusan kombinasi yang merujuknya.
        if kode in sumber_cs:
            if lc.dari_cs:
                # Hasil CS bukan static load case: tidak ditulis ke *STLDCASE,
                # sebab load case-nya akan yatim dan tidak dapat dirujuk.
                reg.perantara.append(
                    ComboPerantara(
                        nama=proyek.nama_perantara(kode),
                        kode=kode,
                        deskripsi=f"{_deskripsi(proyek, kode)} - dari construction stage",
                        anggota=[("CS", n, 1.0) for n in lc.nama_cs],
                    )
                )
                reg._ref[(kode, "")] = Referensi(anal="CB", nama=proyek.nama_perantara(kode))
            else:
                tambah(LoadCase(lc.nama, kode, lc.lctype, lc.anal, _deskripsi(proyek, kode)), "")
                # Mode flat sengaja tidak membungkus sumber statik: pengguna
                # yang memilihnya memang tidak menginginkan combo perantara.
                if mode != "flat":
                    nama_c = proyek.nama_perantara(kode)
                    bungkus(kode, "", nama_c, f"Combo perantara {nama_c[2:]}", None)
            continue

        # -- tipe beban tunggal ---------------------------------------------
        tambah(LoadCase(lc.nama, kode, lc.lctype, lc.anal, lc.deskripsi), "")
        if bungkus_semua:
            bungkus(kode, "", f"C_{lc.nama}", f"Combo perantara {lc.nama}", None)

    return reg
