"""Mesin ekspansi kombinasi pembebanan (PRD §6.6).

Prinsip inti: **sebuah dimensi hanya diekspansi bila benar-benar hidup pada
kombinasi tersebut** — yaitu ada minimal satu tipe beban aktif dengan faktor
≠ 0. Inilah yang menghilangkan pemborosan Excel V0.5 yang tetap menuliskan
token ``_WP_1`` pada kombinasi tanpa angin dan tanpa penurunan.

Baris dengan faktor 0 atau beban yang tidak ditinjau **tidak ditulis sama
sekali** — tidak ada penanda ``#N/A`` seperti pada Excel V0.5.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import cast

from core import sni_data
from core.factors import Faktor, Konteks, resolve
from core.loadcases import Registry, bangun
from core.loads.angin import varian_angin
from core.models import GempaTarget, KeadaanBatas, Proyek
from core.naming import potong_nama, sanitasi_nama
from core.patterns import pilih_pola
from core.seismic import VarianGempa, varian_gempa

#: Token nama untuk varian γ_p maksimum / minimum (PRD §5.3 tidak
#: mendefinisikannya; dijelaskan di halaman Referensi dan laporan PDF).
TOKEN_GAMMA_P = {"biasa": "MX", "terkurangi": "MN"}
#: Token nama untuk varian γ_EUn gaya / deformasi.
TOKEN_EUN = {"gaya": "UG", "deformasi": "UD"}
TOKEN_TEMPERATUR = {"P": "TP", "N": "TN"}
TOKEN_ANGIN = {"P": "WP", "N": "WN"}


def token_angin(kunci: str) -> str:
    """``P`` -> ``WP``; varian sudut serang ``P15N`` -> ``WP15N``."""
    return TOKEN_ANGIN.get(kunci, f"W{kunci}")


#: Token arah gempa vertikal ekivalen (Pedoman 13/P/BM/2025 Ps.5.1.7.1).
TOKEN_GEMPA_V = {"P": "VP", "N": "VN"}


@dataclass(frozen=True)
class Baris:
    """Satu baris ``ANAL, LCNAME, FACT`` di dalam kombinasi."""

    anal: str
    load_case: str
    faktor: float
    kode_beban: str
    sumber: str
    deviasi: bool = False
    alasan: str = ""


@dataclass(frozen=True)
class Kombinasi:
    """Satu kombinasi akhir siap ditulis ke ``*LOADCOMB``."""

    nama: str
    nama_asli: str
    dipotong: bool
    dasar: str
    nama_dasar: str
    keadaan_batas: KeadaanBatas
    deskripsi: str
    tab_desain: list[str]
    itype: int
    aktif: bool
    baris: list[Baris]
    dimensi: dict[str, str]

    @property
    def ada_deviasi(self) -> bool:
        return any(b.deviasi for b in self.baris)

    def isi(self, hanya_hitung: bool = False) -> str:
        """Isi kombinasi satu baris: ``ANAL,LC,faktor`` MIDAS, atau penjumlahan biasa."""
        if not hanya_hitung:
            return "  ".join(f"{b.anal},{b.load_case},{b.faktor:g}" for b in self.baris)
        teks = " ".join(
            f"{'-' if b.faktor < 0 else '+'} {abs(b.faktor):g} {b.load_case}" for b in self.baris
        )
        return teks.removeprefix("+ ")


@dataclass
class Titik:
    """Satu titik pada ruang ekspansi — menentukan isi satu kombinasi."""

    pola_idx: int | None = None
    varian_p: str = "biasa"
    varian_temp: str | None = None
    varian_eun: str = "gaya"
    varian_angin: str | None = None
    varian_eqv: str | None = None
    skenario: int | None = None
    gempa: VarianGempa | None = None
    target: GempaTarget | None = None


@dataclass
class Hasil:
    """Keluaran :func:`generate`."""

    proyek: Proyek
    daftar_pola: list[str]
    registry: Registry
    kombinasi: list[Kombinasi] = field(default_factory=list)
    dilewati: list[str] = field(default_factory=list)

    @property
    def jumlah(self) -> int:
        return len(self.kombinasi)

    @property
    def jumlah_per_keadaan(self) -> dict[str, int]:
        rekap: dict[str, int] = {}
        for k in self.kombinasi:
            rekap[k.keadaan_batas] = rekap.get(k.keadaan_batas, 0) + 1
        return rekap

    @property
    def jumlah_per_dasar(self) -> dict[str, int]:
        rekap: dict[str, int] = {}
        for k in self.kombinasi:
            rekap[k.dasar] = rekap.get(k.dasar, 0) + 1
        return rekap


# ---------------------------------------------------------------------------
# Pemilihan kombinasi dasar
# ---------------------------------------------------------------------------
def kombinasi_dipakai(proyek: Proyek) -> list[str]:
    """Kombinasi dasar yang akan digenerate, setelah gating Layan II."""
    hasil: list[str] = []
    opsi = proyek.opsi_kombinasi
    for kode, info in sni_data.kombinasi_dasar().items():
        if not opsi.menyala(kode):
            continue
        if info.get("kelompok") == "konstruksi_aashto" and not opsi.tinjau_konstruksi:
            continue
        edisi = info.get("edisi")
        if edisi and opsi.edisi_aashto not in edisi:
            continue  # mis. Kuat I/III/V konstruksi hanya ada di AASHTO 2020
        wajib = info.get("wajib_beban")
        if wajib and not any(proyek.aktif(k) for k in wajib):
            continue  # mis. E1_K tanpa gempa saat konstruksi
        if kode == "S2":
            mode = proyek.opsi_kombinasi.layan_ii
            if mode == "nonaktif":
                continue
            # F-5.10: Layan II khusus struktur baja; "auto" mematikannya sendiri.
            if mode == "auto" and not proyek.material.is_baja:
                continue
        hasil.append(kode)
    return hasil


def sub_varian_dipakai(dasar: str) -> list[str | None]:
    """Sub-varian eksklusif kombinasi dasar (E2: TC / TV / EU)."""
    sub = sni_data.kombinasi_dasar()[dasar].get("sub_varian")
    return list(sub.keys()) if sub else [None]


# ---------------------------------------------------------------------------
# Deteksi dimensi aktif
# ---------------------------------------------------------------------------
def _beban_aktif(proyek: Proyek) -> list[str]:
    """Kode beban aktif dalam urutan kanonik YAML (permanen lalu transien)."""
    return [k for k in sni_data.tipe_beban() if proyek.aktif(k)]


def _faktor_probe(kode: str, dasar: str, proyek: Proyek, sub: str | None) -> Faktor | None:
    """Faktor 'contoh' untuk mendeteksi apakah beban hidup pada kombinasi."""
    info = sni_data.kombinasi_dasar()[dasar]
    lc = proyek.load_cases[kode]
    varian = lc.varian[0] if lc.varian else None
    ctx = Konteks(
        kombinasi=dasar,
        keadaan_batas=info["keadaan_batas"],
        ada_beban_hidup=True,
        sub_varian=sub,
    )
    return resolve(kode, ctx, proyek, varian_beban=varian)


def _terpakai(dasar: str, proyek: Proyek, sub: str | None) -> set[str]:
    """Kode beban aktif yang faktornya ≠ 0 pada kombinasi dasar ini."""
    hasil: set[str] = set()
    for kode in _beban_aktif(proyek):
        f = _faktor_probe(kode, dasar, proyek, sub)
        if f is not None and f.nilai != 0:
            hasil.add(kode)
    return hasil


def dimensi_aktif(dasar: str, proyek: Proyek, sub: str | None) -> dict[str, list[object]]:
    """Dimensi yang benar-benar hidup pada kombinasi dasar ini (PRD §6.6.1)."""
    terpakai = _terpakai(dasar, proyek, sub)
    info = sni_data.kombinasi_dasar()[dasar]
    keadaan = info["keadaan_batas"]
    opsi = proyek.opsi_kombinasi
    daftar_pola = daftar_pola_proyek(proyek)
    dims: dict[str, list[object]] = {}

    if terpakai & set(sni_data.grup_beban_hidup()):
        dims["pola"] = list(range(1, len(daftar_pola) + 1))

    kode_gempa = kode_gempa_dipakai(terpakai)
    if kode_gempa is not None:
        target = proyek.gempa.target_aktif or [GempaTarget(nama="STR", R=1.0)]
        if info.get("target_gempa") == "untuk_asd":
            # ASD dengan gempa hanya untuk daya dukung fondasi. Daftar kosong
            # berarti tidak ada kombinasi sama sekali (dilaporkan V-20).
            target = [t for t in proyek.gempa.target_aktif if t.untuk_asd]
        if kode_gempa == "EQK":
            target = [target_konstruksi(t) for t in target]
        dims["target"] = list(target)

    # Temperatur seragam dan gradien berbagi satu dimensi: gradien positif
    # terjadi bersamaan dengan seragam naik, jadi EUN_P dan TG_P selalu masuk
    # kombinasi yang sama (token _TP), begitu pula pasangan negatifnya.
    if terpakai & {"EUN", "TG"}:
        kode_temp = "EUN" if "EUN" in terpakai else "TG"
        varian = proyek.load_cases[kode_temp].varian
        if varian:
            dims["temperatur"] = list(varian)
        if "EUN" in terpakai and opsi.gamma_eun_gaya_deformasi:
            dims["eun"] = ["gaya", "deformasi"]

    # Angin pada struktur dan pada kendaraan searah: EWS_P selalu bersama EWL_P.
    if terpakai & {"EWS", "EWL", "EWK"}:
        kode_angin = next(k for k in ("EWS", "EWL", "EWK") if k in terpakai)
        kunci_angin: list[object] = [v.kunci for v in varian_angin(proyek, kode_angin)]
        if kunci_angin:
            dims["angin"] = kunci_angin

    for kode_v in ("EQV", "EQKZ"):
        if kode_v in terpakai:
            varian = proyek.load_cases[kode_v].varian
            if varian:
                dims["gempa_vertikal"] = list(varian)
            break

    if "ES" in terpakai:
        dims["penurunan"] = list(range(1, proyek.load_cases["ES"].jumlah_skenario + 1))

    if (
        opsi.gamma_p_min_max
        and keadaan in ("ultimit", "ekstrem")
        and not info.get("tanpa_varian_gamma_p")
        and terpakai & set(sni_data.grup_gamma_p())
    ):
        dims["gamma_p"] = ["biasa", "terkurangi"]

    return dims


def kode_gempa_dipakai(terpakai: set[str]) -> str | None:
    """Tipe beban gempa horizontal yang hidup: EQ (rencana) atau EQK (konstruksi)."""
    return next((k for k in ("EQ", "EQK") if k in terpakai), None)


def target_konstruksi(t: GempaTarget) -> GempaTarget:
    """Target desain saat konstruksi: R x pengali (PBM 13/P/BM/2025 Ps.5.1.7.2 b.2)."""
    if t.pengali_r_konstruksi == 1.0:
        return t
    return t.model_copy(update={"R": t.R * t.pengali_r_konstruksi})


def daftar_pola_proyek(proyek: Proyek) -> list[str]:
    """Daftar pola papan catur final untuk proyek ini."""
    return pilih_pola(proyek.geometri.n_bentang, proyek.pola.mode, proyek.pola.daftar)


def estimasi_jumlah(proyek: Proyek) -> dict[str, int]:
    """Perkiraan jumlah kombinasi per kombinasi dasar, sebelum generate.

    Dipakai UI untuk memperingatkan pengguna (F-4.5, F-6.7) tanpa harus
    membangun seluruh kombinasi lebih dulu.
    """
    rekap: dict[str, int] = {}
    for dasar in kombinasi_dipakai(proyek):
        info = sni_data.kombinasi_dasar()[dasar]
        total = 0
        for sub in sub_varian_dipakai(dasar):
            terpakai = _terpakai(dasar, proyek, sub)
            if sub is not None and not (terpakai & set(info["sub_varian"][sub]["beban"])):
                continue  # sub-varian tanpa bebannya tidak menghasilkan kombinasi
            dims = dimensi_aktif(dasar, proyek, sub)
            if dims.get("target") == []:
                continue
            n = 1
            for nilai in dims.values():
                n *= max(1, len(nilai))
            kode_g = kode_gempa_dipakai(_terpakai(dasar, proyek, sub))
            if "target" in dims and kode_g is not None:
                contoh = cast(GempaTarget, dims["target"][0])
                n *= len(varian_gempa(proyek.gempa, contoh, proyek.load_cases[kode_g]))
            total += n
        rekap[dasar] = total
    rekap["TOTAL"] = sum(rekap.values())
    return rekap


# ---------------------------------------------------------------------------
# Pembangunan baris
# ---------------------------------------------------------------------------
def _union_permanen_target(proyek: Proyek) -> set[str]:
    """Beban permanen yang diatur per target desain (F-6.4.3)."""
    hasil: set[str] = set()
    for t in proyek.gempa.target:
        hasil |= proyek.permanen_target(t)
    return hasil


def _baris_untuk(
    dasar: str,
    sub: str | None,
    titik: Titik,
    proyek: Proyek,
    reg: Registry,
    ada_ll: bool,
) -> list[Baris]:
    info = sni_data.kombinasi_dasar()[dasar]
    keadaan: KeadaanBatas = info["keadaan_batas"]
    ctx = Konteks(
        kombinasi=dasar,
        keadaan_batas=keadaan,
        varian_gamma_p=titik.varian_p,  # type: ignore[arg-type]
        varian_eun=titik.varian_eun,  # type: ignore[arg-type]
        ada_beban_hidup=ada_ll,
        target_gempa=titik.target,
        sub_varian=sub,
    )
    permanen_diatur = _union_permanen_target(proyek)
    baris: list[Baris] = []

    def tambah(kode: str, kunci: str, f: Faktor, skala: float = 1.0) -> None:
        nilai = f.nilai * skala
        if nilai == 0 or not reg.punya(kode, kunci):
            return
        ref = reg.ref(kode, kunci)
        baris.append(
            Baris(
                anal=ref.anal,
                load_case=ref.nama,
                faktor=nilai,
                kode_beban=kode,
                sumber=f.sumber,
                deviasi=f.deviasi,
                alasan=f.alasan or f.catatan,
            )
        )

    for kode in _beban_aktif(proyek):
        meta = sni_data.tipe_beban()[kode]
        dim = meta.get("dimensi")

        # F-6.4.3: target desain gempa memilih beban permanennya sendiri.
        if (
            titik.target is not None
            and kode in permanen_diatur
            and kode not in proyek.permanen_target(titik.target)
        ):
            continue

        if dim == "pola":
            if titik.pola_idx is None:
                continue
            f = resolve(kode, ctx, proyek)
            if f:
                tambah(kode, str(titik.pola_idx), f)

        elif dim == "gempa":
            if titik.gempa is None:
                continue
            f = resolve(kode, ctx, proyek)
            if not f:
                continue
            for komp in titik.gempa.komponen:
                tambah(kode, komp.load_case, f, skala=komp.faktor)

        elif dim == "temperatur":
            if titik.varian_temp is None:
                continue
            f = resolve(kode, ctx, proyek, varian_beban=titik.varian_temp)
            if f:
                tambah(kode, titik.varian_temp, f)

        elif dim == "angin":
            if titik.varian_angin is None:
                continue
            f = resolve(kode, ctx, proyek, varian_beban=titik.varian_angin)
            if f:
                tambah(kode, titik.varian_angin, f)

        elif dim == "gempa_vertikal":
            if titik.varian_eqv is None:
                continue
            # Faktor gempa vertikal tidak dibagi R (Pedoman Ps.5.1.7.2 butir 4),
            # jadi tidak melewati mekanisme 1/R milik gempa horizontal.
            f = resolve(kode, ctx, proyek, varian_beban=titik.varian_eqv)
            if f:
                tambah(kode, titik.varian_eqv, f)

        elif dim == "penurunan":
            if titik.skenario is None:
                continue
            f = resolve(kode, ctx, proyek)
            if f:
                tambah(kode, str(titik.skenario), f)

        else:
            varian_tersedia = meta.get("varian") or {}
            if varian_tersedia:
                # Varian simultan (tekanan tanah): semuanya masuk sekaligus.
                for v in proyek.load_cases[kode].varian:
                    f = resolve(kode, ctx, proyek, varian_beban=v)
                    if f:
                        tambah(kode, v, f)
            else:
                f = resolve(kode, ctx, proyek)
                if f:
                    tambah(kode, "", f)

    return baris


def _nama_dan_token(dasar: str, sub: str | None, titik: Titik, dims: dict) -> tuple[str, dict]:
    # Kombinasi boleh memakai awalan nama yang lebih pendek dari kodenya agar
    # muat dalam batas nama MIDAS (mis. E1_K -> EK).
    token: list[str] = [str(sni_data.kombinasi_dasar()[dasar].get("token_nama") or dasar)]
    jejak: dict[str, str] = {}
    if sub:
        token.append(sub)
        jejak["sub_varian"] = sub
    if titik.target is not None and "target" in dims:
        token.append(sanitasi_nama(titik.target.nama))
        jejak["target"] = titik.target.nama
    if titik.pola_idx is not None:
        token.append(f"L{titik.pola_idx}")
        jejak["pola"] = str(titik.pola_idx)
    if "gamma_p" in dims:
        token.append(TOKEN_GAMMA_P[titik.varian_p])
        jejak["gamma_p"] = titik.varian_p
    if titik.varian_temp is not None:
        token.append(TOKEN_TEMPERATUR.get(titik.varian_temp, titik.varian_temp))
        jejak["temperatur"] = titik.varian_temp
    if "eun" in dims:
        token.append(TOKEN_EUN[titik.varian_eun])
        jejak["eun"] = titik.varian_eun
    if titik.varian_angin is not None:
        token.append(token_angin(titik.varian_angin))
        jejak["angin"] = titik.varian_angin
    if titik.skenario is not None:
        token.append(f"S{titik.skenario}")
        jejak["penurunan"] = str(titik.skenario)
    if titik.gempa is not None:
        token.append(titik.gempa.token)
        jejak["gempa"] = titik.gempa.token
    if titik.varian_eqv is not None:
        token.append(TOKEN_GEMPA_V.get(titik.varian_eqv, titik.varian_eqv))
        jejak["gempa_vertikal"] = titik.varian_eqv
    return "_".join(token), jejak


# ---------------------------------------------------------------------------
# Titik masuk
# ---------------------------------------------------------------------------
def generate(proyek: Proyek) -> Hasil:
    """Bangun seluruh kombinasi pembebanan untuk proyek ini."""
    daftar_pola = daftar_pola_proyek(proyek)
    reg = bangun(proyek, daftar_pola)
    hasil = Hasil(proyek=proyek, daftar_pola=daftar_pola, registry=reg)
    maks = sni_data.panjang_nama_maks()
    opsi = proyek.opsi_kombinasi
    dipakai: set[str] = {c.nama for c in reg.perantara}

    for dasar in kombinasi_dipakai(proyek):
        info = sni_data.kombinasi_dasar()[dasar]
        keadaan: KeadaanBatas = info["keadaan_batas"]
        tab = list(opsi.tab_desain.get(dasar, ["GEN"]))
        # Kombinasi non-SNI sudah menyebut pedomannya sendiri pada "sumber".
        sumber = info["sumber"]
        if isinstance(info.get("sumber_tabel"), dict):
            sumber = info["sumber_tabel"].get(opsi.edisi_aashto, sumber)  # edisi AASHTO
        sumber_mct = sumber if info.get("non_sni") else f"{sumber} SNI 1725:2016"

        for sub in sub_varian_dipakai(dasar):
            dims = dimensi_aktif(dasar, proyek, sub)
            terpakai = _terpakai(dasar, proyek, sub)
            ada_ll = bool(terpakai & set(sni_data.grup_beban_hidup()))
            if sub is not None and not (terpakai & set(info["sub_varian"][sub]["beban"])):
                hasil.dilewati.append(f"{dasar}_{sub}: beban {sub} tidak aktif")
                continue
            if dims.get("target") == []:
                hasil.dilewati.append(f"{dasar}: tidak ada target gempa bertanda untuk ASD")
                continue

            sumbu = [
                dims.get("pola", [None]),
                dims.get("target", [None]),
                dims.get("temperatur", [None]),
                dims.get("eun", ["gaya"]),
                dims.get("angin", [None]),
                dims.get("gempa_vertikal", [None]),
                dims.get("penurunan", [None]),
                dims.get("gamma_p", ["biasa"]),
            ]
            for pola_i, target, temp, eun, angin, eqv, skenario, gp in itertools.product(*sumbu):
                titik_dasar = Titik(
                    pola_idx=pola_i,  # type: ignore[arg-type]
                    varian_p=gp,  # type: ignore[arg-type]
                    varian_temp=temp,  # type: ignore[arg-type]
                    varian_eun=eun,  # type: ignore[arg-type]
                    varian_angin=angin,  # type: ignore[arg-type]
                    varian_eqv=eqv,  # type: ignore[arg-type]
                    skenario=skenario,  # type: ignore[arg-type]
                    target=target,  # type: ignore[arg-type]
                )
                varian_eq: list[VarianGempa | None]
                kode_g = kode_gempa_dipakai(terpakai)
                if target is not None and kode_g is not None:
                    varian_eq = list(
                        varian_gempa(
                            proyek.gempa, cast(GempaTarget, target), proyek.load_cases[kode_g]
                        )
                    )
                else:
                    varian_eq = [None]

                for veq in varian_eq:
                    titik = Titik(**{**titik_dasar.__dict__, "gempa": veq})
                    baris = _baris_untuk(dasar, sub, titik, proyek, reg, ada_ll)
                    if not baris:
                        continue  # V-05: kombinasi tanpa faktor ≠ 0 tidak ditulis
                    nama_asli, jejak = _nama_dan_token(dasar, sub, titik, dims)
                    nama, dipotong = potong_nama(nama_asli, maks, dipakai)
                    dipakai.add(nama)
                    ket = info.get("nama_mct") or info["nama"]
                    if sub:
                        ket += f" - {info['sub_varian'][sub]['nama']}"
                    if titik.target is not None and "target" in dims:
                        ket += f" - {titik.target.nama} (R={titik.target.R:g})"
                    hasil.kombinasi.append(
                        Kombinasi(
                            nama=nama,
                            nama_asli=nama_asli,
                            dipotong=dipotong,
                            dasar=dasar,
                            nama_dasar=info["nama"],
                            keadaan_batas=keadaan,
                            deskripsi=f"{ket} - {sumber_mct}",
                            tab_desain=tab,
                            itype=opsi.tipe_kombinasi_midas,
                            aktif=True,
                            baris=baris,
                            dimensi=jejak,
                        )
                    )
    return hasil
