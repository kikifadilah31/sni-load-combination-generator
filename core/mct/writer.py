"""Penulis berkas MCT untuk MIDAS Civil NX (PRD §8).

Keempat berkas keluaran pernah diimpor penuh ke MIDAS Civil NX pada model
produksi tanpa error, sehingga urutan field ``*STLDCASE``, ``*LOADCOMB``, dan
``*BEAMLOAD`` di modul ini **sudah terbukti diterima parser**. Yang masih
asumsi: makna nilai tetap ``LOADCOMB_*``, batas pasti panjang nama dan
deskripsi, serta format ``*PRESSURE`` dan ``*CONLOAD`` yang belum pernah
dipakai. Format MCT juga berbeda antar versi MIDAS; bila versi Anda menolak,
bandingkan dengan export dari model sendiri (``core/mct/templates/README.md``).

Seluruh definisi urutan field dikumpulkan sebagai konstanta di bagian atas
modul agar penyesuaian ke versi MIDAS tertentu terpusat di satu tempat.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from core import sni_data
from core.combos import Hasil
from core.loadcases import Registry, nama_lc_gempa, nama_rs_vertikal
from core.loads.angin import (
    KODE_ANGIN,
    KODE_STRUKTUR,
    beban_ews_elemen,
    cari_varian,
    data_angin,
    ews_dapat_ditulis,
    faktor_konstruksi,
    hitung_angin,
    info_komponen,
    kecepatan_rencana,
    komponen,
    minimum_kn_m,
    pb_sudut,
)
from core.loads.lane_d import HasilPola, elemen_proyek
from core.loads.spektrum import (
    KelasSitusSpesifik,
    kurva,
    parameter_spektrum,
    pembagi_konstruksi,
    rasio_vertikal_konstruksi,
    skala_vertikal_konstruksi,
)
from core.mct.formatting import (
    CRLF,
    INDENT,
    angka,
    baris_pasangan,
    gabung,
    teks_deskripsi,
    teks_komentar,
)
from core.models import ElemenModel, Proyek
from core.rumus import baris_komentar_mct

# --- Urutan field per section (sesuaikan bila export MIDAS Anda berbeda) ----
FIELD_STLDCASE = "; LCNAME, LCTYPE, DESC"
FIELD_LOADCOMB = (
    "; NAME=NAME, KIND, ACTIVE, bES, iTYPE, DESC, iSERV-TYPE, nLCOMTYPE, nSEISTYPE, LcomFactor"
)
FIELD_LOADCOMB_ANGGOTA = ";   ANAL, LCNAME, FACT, ..."
#: Blok komentar *BEAMLOAD, disalin dari export MIDAS Civil NX asli.
FIELD_BEAMLOAD = (
    "; ELEM_LIST, CMD, TYPE, DIR, bPROJ, [ECCEN], [VALUE], GROUP\n"
    "; [VALUE]       : D1, P1, D2, P2, D3, P3, D4, P4\n"
    "; [ECCEN]       : bECCEN, ECCDIR, I-END, J-END, bJ-END\n"
    "; [ADDITIONAL]  : bADDITIONAL, ADDITIONAL_I-END, ADDITIONAL_J-END, bADDITIONAL_J-END"
)
FIELD_PRESSURE = "; ELEM_LIST, CMD, ETYP, LTYP, iDIR, bPROJ, GROUP, VX, VY, VZ, P1"
FIELD_CONLOAD = "; NODE_LIST, FX, FY, FZ, MX, MY, MZ, GROUP"

#: Blok eksentrisitas dan tambahan pada baris *BEAMLOAD. Nilainya tetap
#: karena tools tidak memakai eksentrisitas; ditulis apa adanya mengikuti
#: export asli supaya jumlah field tidak kurang.
BEAMLOAD_ECCEN = "NO, LY, , , "
#: Field kedua blok eksentrisitas aktif, disalin dari export MIDAS NX asli
#: (``YES, 1, LZ, 1.8, 1.8, NO``). Terbukti: diimpor tanpa error dan rujukan
#: lengan di dialog Element Beam Loads sesuai maksud (OQ-10 terjawab). Jangan
#: diubah tanpa membandingkan ulang dengan export.
BEAMLOAD_ECCEN_TIPE = "1"
#: Field kedua blok eksentrisitas untuk rujukan **Centroid**: gaya bekerja di
#: titik berat elemen dan lengannya ditentukan MIDAS, jadi I-END / J-END = 0.
#: Disalin dari contoh susunan MCT pengguna (``YES, 0, LZ, 0, 0, NO``). Terbukti:
#: diimpor tanpa error dan terbaca sebagai Centroid di dialog Element Beam Loads
#: (OQ-18 terjawab).
BEAMLOAD_ECCEN_TIPE_CENTROID = "0"
BEAMLOAD_ADDITIONAL = ", NO, 0, 0, NO, "
#: Penanda yang harus diganti pengguna bila tabel elemen belum diimpor.
PENANDA_ELEMEN = "<ISI_DAFTAR_ELEMEN>"

#: Nilai tetap yang diterima parser MIDAS NX, tetapi maknanya belum
#: dicocokkan dengan dialog Load Combination (OQ-1/2, lihat catatan modul).
LOADCOMB_bES = 0
LOADCOMB_iSERV = 0
LOADCOMB_nLCOMTYPE = 0
LOADCOMB_nSEISTYPE = 0
LOADCOMB_FACTOR = 1

TOOL_NAMA = "SNI-MCT Generator"


@dataclass(frozen=True)
class Berkas:
    """Satu berkas MCT hasil generate."""

    nama: str
    isi: str
    judul: str

    @property
    def baris(self) -> int:
        return self.isi.count(CRLF)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
def header(proyek: Proyek, judul: str, waktu: datetime | None = None) -> list[str]:
    """Blok komentar pembuka setiap berkas (PRD §8.1)."""
    garis = "; " + "=" * 60
    if proyek.opsi_kombinasi.sertakan_timestamp:
        stempel = (waktu or datetime.now()).strftime("%Y-%m-%d %H:%M")
    else:
        stempel = "(stempel waktu dimatikan agar keluaran deterministik)"
    return [
        garis,
        f"; Dibuat oleh {TOOL_NAMA} v{proyek.tool_version}",
        f"; Isi      : {teks_komentar(judul)}",
        f"; Proyek   : {teks_komentar(proyek.meta.nama_proyek)}",
        f"; Dokumen  : {teks_komentar(proyek.meta.no_dokumen)} "
        f"Rev {teks_komentar(proyek.meta.revisi)}",
        f"; Konfig   : {proyek.hash8}",
        f"; Tanggal  : {stempel}",
        "; Acuan    : SNI 1725:2016",
        "; PERINGATAN: file ini dihasilkan otomatis. Verifikasi seluruh",
        "; load case, faktor beban, dan hasil analisis sebelum dipakai.",
        garis,
        "",
    ]


def _version_unit(proyek: Proyek) -> list[str]:
    """``*VERSION`` dan ``*UNIT`` hanya bila diminta (F-8.3, default mati)."""
    if not proyek.opsi_kombinasi.tulis_version_unit:
        return []
    return ["*VERSION", f"{INDENT}8.8.5", "", "*UNIT", f"{INDENT}KN, M, KJ, C", ""]


# ---------------------------------------------------------------------------
# 01_loadcase.mct
# ---------------------------------------------------------------------------
def tulis_loadcase(proyek: Proyek, reg: Registry, waktu: datetime | None = None) -> Berkas:
    """``*STLDCASE`` — definisi seluruh Static Load Case (PRD §8.2)."""
    baris = header(proyek, "Definisi load case", waktu)
    baris += _version_unit(proyek)
    baris += ["*STLDCASE    ; Static Load Cases", FIELD_STLDCASE]
    for lc in reg.load_cases:
        baris.append(f"{INDENT}{lc.nama:<12s}, {lc.lctype:<4s}, {teks_deskripsi(lc.deskripsi)}")
    baris.append("")
    return Berkas("01_loadcase.mct", gabung(baris), "Definisi load case")


# ---------------------------------------------------------------------------
# 03_loadcomb.mct
# ---------------------------------------------------------------------------
def _baris_loadcomb(nama: str, kind: str, aktif: bool, itype: int, deskripsi: str) -> str:
    status = "ACTIVE" if aktif else "INACTIVE"
    return (
        f"{INDENT}NAME={nama}, {kind}, {status}, {LOADCOMB_bES}, {itype}, "
        f"{teks_deskripsi(deskripsi)}, {LOADCOMB_iSERV}, {LOADCOMB_nLCOMTYPE}, "
        f"{LOADCOMB_nSEISTYPE}, {LOADCOMB_FACTOR}"
    )


#: Kode ANAL generik untuk merujuk load combination; diterjemahkan per tab
#: desain saat penulisan (GEN -> CB, CONC -> CBC, STEEL -> CBS).
ANAL_COMBO = "CB"


def _anal_untuk_tab(anal: str, kind: str) -> str:
    """Terjemahkan rujukan combo ke kode tab desain yang bersangkutan.

    Baris ``ST`` / ``RS`` / ``SM`` menunjuk load case statik dan tidak
    terpengaruh tab desain, jadi dibiarkan apa adanya.
    """
    if anal != ANAL_COMBO:
        return anal
    return sni_data.anal_combo_per_kind().get(kind, ANAL_COMBO)


def _pasangan_untuk_tab(
    pasangan: list[tuple[str, str, float]], kind: str
) -> list[tuple[str, str, float]]:
    return [(_anal_untuk_tab(anal, kind), nama, f) for anal, nama, f in pasangan]


def tulis_loadcomb(proyek: Proyek, hasil: Hasil, waktu: datetime | None = None) -> Berkas:
    """``*LOADCOMB`` — combo perantara lalu seluruh kombinasi akhir (PRD §8.3).

    Setiap tab desain MIDAS punya daftar kombinasinya sendiri. Karena itu combo
    perantara ditulis ulang di **setiap tab yang merujuknya**, dan baris yang
    menunjuknya memakai kode tab tersebut (``CB`` / ``CBC`` / ``CBS``). Tanpa
    ini, kombinasi di tab Concrete akan menunjuk daftar tab General dan impor
    ditolak MIDAS.
    """
    baris = header(proyek, "Kombinasi pembebanan SNI 1725:2016", waktu)
    baris += _version_unit(proyek)
    baris += ["*LOADCOMB    ; Combinations", FIELD_LOADCOMB, FIELD_LOADCOMB_ANGGOTA]

    baris += _daftar_periksa_non_statik(hasil)

    perantara_aktif = proyek.opsi_kombinasi.combo_perantara_aktif
    per_tab = _perantara_per_tab(hasil)
    for kind, dipakai in per_tab.items():
        kode = sni_data.anal_combo_per_kind().get(kind, ANAL_COMBO)
        baris.append(f"; --- combo perantara untuk tab {kind} (dirujuk sebagai {kode}) ---")
        for c in hasil.registry.perantara:
            if c.nama not in dipakai:
                continue  # tidak dirujuk di tab ini, tidak perlu ditulis
            baris.append(_baris_loadcomb(c.nama, kind, perantara_aktif, 0, c.deskripsi))
            baris += baris_pasangan(_pasangan_untuk_tab(c.anggota, kind))

    baris.append("; --- kombinasi SNI 1725:2016 ---")
    for k in hasil.kombinasi:
        pasangan = [(b.anal, b.load_case, b.faktor) for b in k.baris]
        for kind in k.tab_desain:
            baris.append(_baris_loadcomb(k.nama, kind, k.aktif, k.itype, k.deskripsi))
            baris += baris_pasangan(_pasangan_untuk_tab(pasangan, kind))
    baris.append("")
    return Berkas("03_loadcomb.mct", gabung(baris), "Kombinasi pembebanan")


def _perantara_per_tab(hasil: Hasil) -> dict[str, set[str]]:
    """Tab desain -> nama combo perantara yang benar-benar dirujuk di tab itu.

    Combo perantara hanya perlu ditulis ke tab yang memakainya. Ekstrem I
    misalnya hanya ada di tab Concrete, jadi ``C_EQ_X_000`` tidak perlu ikut
    muncul sebagai objek menganggur di tab General.
    """
    per_tab: dict[str, set[str]] = {}
    for k in hasil.kombinasi:
        dirujuk = {b.load_case for b in k.baris if b.anal == ANAL_COMBO}
        if not dirujuk:
            continue
        for kind in k.tab_desain:
            per_tab.setdefault(kind, set()).update(dirujuk)
    return per_tab


def _daftar_periksa_non_statik(hasil: Hasil) -> list[str]:
    """Komentar berisi load case yang harus sudah ada di model sebelum impor.

    Hasil response spectrum dan construction stage tidak ditulis tools ke
    ``*STLDCASE`` — keduanya dibuat MIDAS dari analisisnya sendiri. Bila
    namanya tidak cocok, MIDAS hanya melaporkan "load name ((null)) does not
    exist" tanpa menyebut nama yang dicari, jadi daftar ini yang menyebutkannya.
    """
    label = {"RS": "Response spectrum", "CS": "Construction stage"}
    per_jenis: dict[str, list[str]] = {}
    for c in hasil.registry.perantara:
        for anal, nama, _f in c.anggota:
            if anal in label and nama not in per_jenis.setdefault(anal, []):
                per_jenis[anal].append(nama)
    if not per_jenis:
        return []

    baris = [
        "; " + "-" * 60,
        "; PENTING: load case berikut TIDAK didefinisikan berkas ini dan harus",
        "; sudah ada di model sebelum impor. Tools hanya merujuknya.",
    ]
    for anal, nama_daftar in per_jenis.items():
        baris.append(f";   {label[anal]} ({anal}):")
        baris += [f";     {n}" for n in nama_daftar]
    baris += ["; " + "-" * 60, ""]
    return baris


# ---------------------------------------------------------------------------
# 02_beban_TD.mct
# ---------------------------------------------------------------------------
def _titik_bgt(proyek: Proyek, h: HasilPola) -> list[tuple[str, float]]:
    """Sasaran BGT: satu titik per bentang terbeban.

    Tanpa tabel elemen, posisi kritis tidak dapat ditentukan tools; daftar
    manual dipakai apa adanya dan rasio jatuh ke setelan pengguna.
    """
    if h.titik_bgt:
        return [(str(elem), rasio) for _b, elem, rasio in h.titik_bgt]
    rasio = proyek.beban_td.posisi_bgt_rasio
    return [(s, rasio) for s in (_sasaran_manual(proyek) or [PENANDA_ELEMEN])]


def _group_beban(proyek: Proyek) -> str:
    """Nama load group pada field GROUP.

    Mode *group* dulu menulis nama ini ke ELEM_LIST, yang selalu ditolak
    MIDAS: ELEM_LIST hanya menerima daftar bilangan bulat. Nama group
    sekarang menempati field GROUP, tempatnya yang benar.
    """
    el = proyek.beban_td.elemen
    return " ".join(el.nilai) if el.mode == "group" else ""


def _sasaran_manual(proyek: Proyek) -> list[str]:
    """Daftar elemen yang diketik manual, dipakai bila tabel elemen kosong."""
    el = proyek.beban_td.elemen
    return list(el.nilai) if el.mode == "id" else []


def _eccen(eksentrisitas_m: float = 0.0, arah: str = "LZ") -> str:
    """Blok ``[ECCEN]`` *BEAMLOAD.

    Tanpa eksentrisitas, MIDAS menulis empat field setelah ``bECCEN``
    (``NO, LY, , , ``). Dengan eksentrisitas aktif ada **lima** - satu field
    tambahan sebelum arah lengan (``YES, 1, LZ, e, e, NO``). Keduanya disalin
    dari export asli; menulis bentuk aktif dengan empat field menggeser nilai
    beban satu kolom.
    """
    if eksentrisitas_m <= 0:
        return BEAMLOAD_ECCEN
    e = angka(eksentrisitas_m)
    return f"YES, {BEAMLOAD_ECCEN_TIPE}, {arah}, {e}, {e}, NO"


def _eccen_centroid(arah: str = "LZ") -> str:
    """Blok ``[ECCEN]`` rujukan Centroid: ``YES, 0, LZ, 0, 0, NO``."""
    return f"YES, {BEAMLOAD_ECCEN_TIPE_CENTROID}, {arah}, 0, 0, NO"


def _baris_beamload(
    sasaran: str, tipe: str, arah: str, group: str, nilai: str, eccen: str = BEAMLOAD_ECCEN
) -> str:
    """Satu baris *BEAMLOAD mengikuti urutan field export MIDAS NX."""
    return (
        f"{INDENT}{sasaran}, BEAM   , {tipe}, {arah}, NO , "
        f"{eccen}, {nilai}, {group}{BEAMLOAD_ADDITIONAL}"
    )


def _elemen_btr(proyek: Proyek, h: HasilPola) -> list[str]:
    """Elemen yang menerima BTR pada satu pola."""
    if h.elemen_btr:
        return [str(i) for i in h.elemen_btr]
    return _sasaran_manual(proyek) or [PENANDA_ELEMEN]


def _blok_use_stld(nama: str, seksi: str, field: str) -> list[str]:
    """Pembuka satu load case.

    ``*USE-STLD`` adalah cara MCT menunjuk load case tujuan; ``LCNAME=``
    yang dipakai versi sebelumnya dibaca MIDAS sebagai field ELEM_LIST
    sehingga impor gagal dengan "The expression for the integer list is
    invalid".
    """
    return [f"*USE-STLD, {nama}", "", seksi, field]


def tulis_beban_td(
    proyek: Proyek,
    hasil_pola: list[HasilPola],
    reg: Registry,
    waktu: datetime | None = None,
) -> Berkas:
    """Beban lajur "D" riil: BTR + BGT (PRD §7.1, §8.4, F-9).

    BTR adalah beban terbagi rata pada seluruh elemen bentang yang terbeban;
    BGT satu beban terpusat per bentang terbeban, pada posisi yang dipilih
    pengguna. Keduanya ditulis sebagai **beban riil**, bukan beban satuan
    yang diskalakan di load case.
    """
    td = proyek.beban_td
    baris = header(proyek, 'Beban lajur "D" - BTR + BGT', waktu)
    baris += _version_unit(proyek)

    group = _group_beban(proyek)
    lebar = td.lebar_terbeban_m or proyek.geometri.lebar_terbeban_m
    punya_elemen = any(h.elemen_btr for h in hasil_pola)

    baris += [
        "; Beban riil per pola pembebanan",
        f"; Lebar terbeban B = {angka(lebar)} m; dibagi {td.jumlah_garis_girder} garis girder",
        *baris_komentar_mct(
            [
                "q_btr",
                "w_btr",
                "p_bgt",
                "fbd",
                *(["tb"] if proyek.aktif("TB") else []),
                *(["tr"] if _tr_ditulis(proyek) else []),
            ]
        ),
    ]
    if proyek.aktif("TR") and not proyek.alinemen.segmen:
        baris += [
            "; Gaya sentrifugal (TR) tidak ditulis: alinemen horizontal belum diisi, sehingga",
            "; jembatan dianggap lurus. Isi alinemen di halaman Beban Lalu Lintas bila "
            "jembatan melengkung.",
        ]
    if not punya_elemen:
        baris += [
            "; PERHATIAN: tabel panjang elemen belum diimpor, sehingga tools tidak",
            "; tahu elemen mana milik bentang mana. Seluruh pola memakai daftar yang",
            "; sama. Impor CSV panjang elemen di halaman Beban Lalu Lintas agar tiap pola "
            "membebani",
            "; bentangnya sendiri.",
        ]
    baris.append("")

    if td.target == "conload":
        seksi, field = "*CONLOAD", FIELD_CONLOAD
    elif td.target == "pressure":
        seksi, field = "*PRESSURE", FIELD_PRESSURE
    else:
        seksi, field = "*BEAMLOAD    ; Element Beam Loads", FIELD_BEAMLOAD

    for h in hasil_pola:
        nama_btr = f"BTR_{h.indeks}"
        nama_bgt = f"BGT_{h.indeks}"
        if not (reg.punya("TD", f"BTR{h.indeks}") or reg.punya("TD", str(h.indeks))):
            continue
        span = ", ".join(str(b) for b in h.bentang_terbeban)
        w = h.w_btr_per_garis
        p = h.p_bgt_per_garis

        # -- BTR ------------------------------------------------------------
        baris += [
            f"; --- pola {h.pola} (bentang {span}) : L = {angka(h.l_terbeban_m)} m, "
            f"q = {angka(h.q_kpa)} kPa, FBD = {angka(h.fbd * 100)}% ---",
            *_blok_use_stld(nama_btr, seksi, field),
        ]
        for sasaran in _elemen_btr(proyek, h):
            if td.target == "pressure":
                baris.append(
                    f"{INDENT}{sasaran}, PRES, , , {td.arah}, NO, {group}, , , , {angka(h.q_kpa)}"
                )
            elif td.target == "conload":
                baris.append(f"{INDENT}{sasaran}, 0, 0, {angka(-w)}, 0, 0, 0, {group}")
            else:
                baris.append(
                    _baris_beamload(
                        sasaran,
                        "UNILOAD",
                        td.arah,
                        group,
                        f"0, {angka(-w)}, 1, {angka(-w)}, 0, 0, 0, 0",
                    )
                )
        baris += ["", f"; [{nama_btr}] -------------------------", ""]

        # -- BGT ------------------------------------------------------------
        seksi_bgt = "*CONLOAD" if td.target in ("conload", "pressure") else seksi
        field_bgt = FIELD_CONLOAD if td.target in ("conload", "pressure") else FIELD_BEAMLOAD
        baris += _blok_use_stld(nama_bgt, seksi_bgt, field_bgt)
        for sasaran, rasio in _titik_bgt(proyek, h):
            if td.target in ("conload", "pressure"):
                baris.append(f"{INDENT}{sasaran}, 0, 0, {angka(-p)}, 0, 0, 0, {group}")
            else:
                baris.append(
                    _baris_beamload(
                        sasaran,
                        "CONLOAD",
                        td.arah,
                        group,
                        f"{angka(rasio)}, {angka(-p)}, 0, 0, 0, 0, 0, 0",
                    )
                )
        baris += ["", f"; [{nama_bgt}] -------------------------", ""]

        if td.bgt_kedua_untuk_momen_negatif and len(h.bentang_terbeban) > 1:
            baris += [
                "; BGT kedua untuk momen negatif maksimum pada bentang menerus "
                "(Ps.8.3.1) - posisi wajib ditentukan perencana",
                *[
                    "; "
                    + _baris_beamload(
                        sasaran,
                        "CONLOAD",
                        td.arah,
                        group,
                        f"<RASIO>, {angka(-p)}, 0, 0, 0, 0, 0, 0",
                    ).lstrip()
                    for sasaran, _r in _titik_bgt(proyek, h)
                ],
                "",
            ]

        baris += _blok_tb(proyek, h, reg, group)
        baris += _blok_tr(proyek, h, reg, group)

    return Berkas("02_beban_TD.mct", gabung(baris), 'Beban lajur "D"')


def _nama_lc(reg: Registry, kode: str, indeks: int) -> str | None:
    """Nama load case tipe ``kode`` pada pola ``indeks``; nama bisa diganti pengguna."""
    return next((lc.nama for lc in reg.load_cases if lc.kode == kode and lc.indeks == indeks), None)


def _nama_lc_tb(reg: Registry, indeks: int) -> str | None:
    """Nama load case gaya rem pada pola ``indeks``."""
    return _nama_lc(reg, "TB", indeks)


def _tr_ditulis(proyek: Proyek) -> bool:
    """True bila gaya sentrifugal dihitung tools: TR aktif dan alinemen terisi."""
    return proyek.aktif("TR") and bool(proyek.alinemen.segmen)


def _blok_tr(proyek: Proyek, h: HasilPola, reg: Registry, group: str) -> list[str]:
    """Gaya sentrifugal (Pasal 8.8) pada bentang terbeban yang melengkung.

    Satu truk per bentang terbeban, dengan jari-jari penentu bentang itu.
    Hanya bagian yang dilewati lengkung yang dibebani: elemen di bagian lurus
    tidak ikut, dan pola yang seluruh bentangnya lurus tidak menulis blok.
    """
    if not _tr_ditulis(proyek):
        return []
    if not h.tr_bentang:
        return [
            f"; --- gaya sentrifugal pola {h.pola} : seluruh bentang terbeban lurus, "
            f"TR = 0 - load case tidak berisi beban ---",
            "",
        ]
    nama = _nama_lc(reg, "TR", h.indeks)
    if nama is None:
        return []
    tr = proyek.beban_tr
    td = proyek.beban_td
    rincian = "; ".join(
        f"bentang {g.bentang}: R = {angka(g.r_m or 0)} m (STA {angka(g.sta_r_m or 0)}), "
        f"C = {angka(g.c)}, TR lengkung = {angka(h.tr_kn(g))} kN / "
        f"{angka(g.l_lengkung_m)} m, di bentang {angka(h.tr_bekerja_kn(g))} kN"
        for g in h.tr_bentang
    )
    ringkas = (
        f"; --- gaya sentrifugal pola {h.pola} : v = {angka(tr.kecepatan_kmh)} km/jam, "
        f"{h.n_lajur_tr} lajur x m {angka(h.faktor_lajur_tr)} -> TR = "
        f"{angka(h.tr_total_kn)} kN ---",
        f"; {rincian}",
    )
    if td.target != "beamload" or not any(g.elemen for g in h.tr_bentang):
        alasan = (
            "target beban bukan *BEAMLOAD"
            if td.target != "beamload"
            else "tabel panjang elemen belum diimpor"
        )
        return [
            *ringkas,
            f"; {nama}: tidak ditulis karena {alasan}. Terapkan gaya di atas "
            f"secara manual di model.",
            "",
        ]

    eccen = _eccen(tr.eksentrisitas_m, tr.arah_eksentrisitas)
    baris = [*ringkas, *_blok_use_stld(nama, "*BEAMLOAD    ; Element Beam Loads", FIELD_BEAMLOAD)]
    for g in h.tr_bentang:
        gaya = g.tanda * h.tr_bekerja_kn(g) / h.n_garis_girder
        if tr.bentuk == "merata":
            # TR satu lengkung dibagi panjang lengkung total: w sama di
            # sepanjang lengkung meskipun lengkung melintasi batas bentang.
            w = g.tanda * h.w_tr(g) / h.n_garis_girder
            for elem, d1, d2 in g.bagian:
                # D1/D2 rasio relatif seperti BTR (0 .. 1); elemen yang melintasi
                # awal spiral hanya dibebani pada bagian melengkungnya.
                baris.append(
                    _baris_beamload(
                        str(elem),
                        "UNILOAD",
                        tr.arah,
                        group,
                        f"{angka(d1)}, {angka(w)}, {angka(d2)}, {angka(w)}, 0, 0, 0, 0",
                        eccen,
                    )
                )
        elif g.elemen_titik is not None:
            baris.append(
                _baris_beamload(
                    str(g.elemen_titik),
                    "CONLOAD",
                    tr.arah,
                    group,
                    f"{angka(g.rasio_titik)}, {angka(gaya)}, 0, 0, 0, 0, 0, 0",
                    eccen,
                )
            )
    baris += ["", f"; [{nama}] -------------------------", ""]
    return baris


def _blok_tb(proyek: Proyek, h: HasilPola, reg: Registry, group: str) -> list[str]:
    """Gaya rem (Pasal 8.7) pada bentang yang terbeban pola ini.

    Ditulis di bawah BTR/BGT pola yang sama, karena bentang yang menerima
    beban lajur juga menerima gaya rem.
    """
    if not proyek.aktif("TB"):
        return []
    nama = _nama_lc_tb(reg, h.indeks)
    if nama is None:
        return []
    tb = proyek.beban_tb
    td = proyek.beban_td
    ringkas = (
        f"; --- gaya rem pola {h.pola} : TB_lajur = {angka(h.tb_lajur_kn)} kN "
        f"({h.tb_kriteria}), {h.n_lajur_rem} lajur searah x m {angka(h.faktor_lajur_rem)} "
        f"-> TB = {angka(h.tb_total_kn)} kN ---"
    )
    if td.target != "beamload":
        # Gaya rem longitudinal dengan lengan hanya dapat ditulis sebagai
        # beban balok; untuk target lain besarannya dicetak saja (V-25).
        return [
            ringkas,
            f"; {nama}: tidak ditulis karena target beban bukan *BEAMLOAD. Terapkan "
            f"{angka(h.tb_total_kn)} kN secara manual di model.",
            "",
        ]

    eccen = _eccen(tb.eksentrisitas_m, tb.arah_eksentrisitas)
    baris = [ringkas, *_blok_use_stld(nama, "*BEAMLOAD    ; Element Beam Loads", FIELD_BEAMLOAD)]
    if tb.bentuk == "merata":
        w = h.w_tb_per_garis
        for sasaran in _elemen_btr(proyek, h):
            baris.append(
                _baris_beamload(
                    sasaran,
                    "UNILOAD",
                    tb.arah,
                    group,
                    f"0, {angka(w)}, 1, {angka(w)}, 0, 0, 0, 0",
                    eccen,
                )
            )
    else:
        titik = [(str(e), r, p) for _b, e, r, p in h.p_tb_per_bentang]
        if not titik:
            # Tanpa tabel elemen titik BGT tidak diketahui; gaya total dibagi
            # rata ke daftar manual supaya jumlahnya tetap TB_total.
            manual = _titik_bgt(proyek, h)
            bagian = h.tb_total_kn / h.n_garis_girder / max(len(manual), 1)
            titik = [(sasaran, r, bagian) for sasaran, r in manual]
        for sasaran, rasio, gaya in titik:
            baris.append(
                _baris_beamload(
                    sasaran,
                    "CONLOAD",
                    tb.arah,
                    group,
                    f"{angka(rasio)}, {angka(gaya)}, 0, 0, 0, 0, 0, 0",
                    eccen,
                )
            )
    baris += ["", f"; [{nama}] -------------------------", ""]
    return baris


# ---------------------------------------------------------------------------
# 04_beban_angin.mct
# ---------------------------------------------------------------------------
def _angin_ditulis(proyek: Proyek) -> bool:
    return any(proyek.aktif(k) for k in KODE_ANGIN)


def tulis_beban_angin(
    proyek: Proyek, reg: Registry, waktu: datetime | None = None
) -> Berkas | None:
    """Beban angin pada struktur atas (EWS) dan kendaraan (EWL), Ps.9.6.

    Angin tidak ikut pola papan catur: setiap load case membebani seluruh
    elemen tabel. Dengan tinggi dari penampang model, beban EWS tiap elemen
    trapezoidal mengikuti tinggi di ujung I dan J. Komponen melintang dan memanjang satu
    sudut serang ditulis di load case yang sama (Ps.9.6.1.1a: diterapkan
    bersamaan). EWS bekerja di titik berat elemen (rujukan Centroid); EWL
    1,8 m di atas permukaan jalan dengan format eksentrisitas gaya rem.
    """
    if not _angin_ditulis(proyek):
        return None
    ba = proyek.beban_angin
    d = data_angin()
    hulu = d["tabel_28"][ba.kondisi_hulu]
    hasil = hitung_angin(proyek)
    n_garis = proyek.beban_td.jumlah_garis_girder
    group = _group_beban(proyek)
    tabel = elemen_proyek(proyek)
    elemen = [str(e.id) for e in tabel]
    sasaran = elemen or _sasaran_manual(proyek) or [PENANDA_ELEMEN]
    k = next(iter(hasil.values())).k_min if hasil else 1.0
    penampang = ba.sumber_tinggi == "penampang" and any(e.tinggi_i_m is not None for e in tabel)
    if penampang:
        h_pen = [
            h + ba.tinggi_tambahan_m
            for e in tabel
            for h in (e.tinggi_i_m, e.tinggi_j_m)
            if h is not None
        ]
        ket_h = (
            f"; H = tinggi penampang model + {angka(ba.tinggi_tambahan_m)} m di atas lantai "
            f"({angka(min(h_pen))} - {angka(max(h_pen))} m), beban trapezoidal per elemen; "
            f"minimum {angka(minimum_kn_m(ba))} kN/m per titik; "
            f"dibagi {n_garis} garis girder"
        )
    else:
        ket_h = (
            f"; H = {angka(ba.tinggi_m) if ba.tinggi_m else '-'} m, faktor minimum "
            f"{angka(minimum_kn_m(ba))} kN/m k = {angka(k)}; "
            f"dibagi {n_garis} garis girder"
        )

    baris = header(proyek, "Beban angin - EWS + EWL", waktu)
    baris += _version_unit(proyek)
    baris += [
        "; Beban angin per satuan panjang, bekerja di seluruh elemen (tidak ikut pola)",
        f"; Kondisi hulu {ba.kondisi_hulu}: V0 = {angka(float(hulu['v0_kmh']))} km/jam, "
        f"Z0 = {angka(float(hulu['z0_mm']))} mm",
        f"; VB = {angka(ba.v_b_kmh)} km/jam, V10 = {angka(ba.v_10)} km/jam, "
        f"Z = {angka(ba.z_m)} m -> V_DZ = {angka(kecepatan_rencana(ba))} km/jam",
        f"; Komponen bangunan atas (Tabel 29): {info_komponen(ba)['nama']}, P_B 0 derajat "
        f"{angka(pb_sudut(ba, 0)[0])} MPa",
        ket_h,
        *baris_komentar_mct(["v_dz", "p_d", "w_ews", "w_ewl"]),
    ]
    ews_ada = ews_dapat_ditulis(proyek, tabel)
    ewk_ada = ews_dapat_ditulis(proyek, tabel, konstruksi=True)
    if proyek.aktif("EWS") and not ews_ada:
        baris += [
            "; Angin pada struktur (EWS) tidak ditulis: tinggi bidang yang terkena angin H",
            "; belum diisi. Isi H di halaman Beban Angin.",
        ]
    if proyek.aktif("EWK"):
        r_k, r_0 = angka(ba.periode_ulang_konstruksi_tahun), angka(ba.periode_ulang_rencana_tahun)
        baris.append(
            f"; Angin saat konstruksi (EWK): periode ulang {r_k} tahun, tekanan x "
            f"(ln {r_k} / ln {r_0})^2 = {angka(faktor_konstruksi(ba))}; "
            f"tinggi di atas lantai {angka(ba.tinggi_tambahan_konstruksi_m)} m "
            "(PBM 13/P/BM/2025 Ps.5.1.9.3 l)"
        )
    if not elemen:
        baris += [
            "; PERHATIAN: tabel panjang elemen belum diimpor. Beban ditulis ke daftar",
            "; elemen manual; impor CSV panjang elemen di halaman Beban Lalu Lintas agar seluruh",
            "; elemen jembatan dibebani.",
        ]
    baris.append("")

    for lc in reg.load_cases:
        if lc.kode not in KODE_ANGIN or lc.varian is None:
            continue
        konstruksi = lc.kode == "EWK"
        if lc.kode in KODE_STRUKTUR and not (ewk_ada if konstruksi else ews_ada):
            continue
        v = cari_varian(proyek, lc.kode, lc.varian)
        if v is None or v.sudut not in hasil:
            continue
        h_sudut = hasil[v.sudut]
        if konstruksi:
            # Tanpa tabel elemen: H manual saat konstruksi, beban seragam.
            seragam = beban_ews_elemen(proyek, ElemenModel(id=0, panjang_m=1.0), h_sudut, True)
            b0 = seragam or (0.0, 0.0, 0.0, 0.0)
            lat, long = v.tanda_lateral * b0[0], v.tanda_memanjang * b0[2]
        else:
            lat, long = komponen(h_sudut, lc.kode, v)
        lat, long = lat / n_garis, long / n_garis
        # (sasaran, lat_I, lat_J, long_I, long_J) - trapezoidal bila tinggi
        # elemen berubah; EWL dan H konstan memberi nilai I = J.
        nilai: list[tuple[str, float, float, float, float]] = []
        if lc.kode in KODE_STRUKTUR and tabel:
            for e in tabel:
                b = beban_ews_elemen(proyek, e, h_sudut, konstruksi)
                if b is None:
                    continue  # tanpa tinggi penampang dan tanpa H manual (V-35)
                sl, sm = v.tanda_lateral / n_garis, v.tanda_memanjang / n_garis
                nilai.append((str(e.id), sl * b[0], sl * b[1], sm * b[2], sm * b[3]))
        else:
            nilai = [(s, lat, lat, long, long) for s in sasaran]
        if lc.kode in KODE_STRUKTUR:
            eccen = _eccen_centroid()
        else:
            eccen = _eccen(ba.ewl_eksentrisitas_m, ba.ewl_arah_eksentrisitas)
        if lc.kode in KODE_STRUKTUR and penampang:
            lat_semua = [x for n in nilai for x in n[1:3]]
            rincian = (
                f"sudut {v.sudut} derajat : melintang {angka(min(lat_semua, key=abs))} - "
                f"{angka(max(lat_semua, key=abs))} kN/m (trapezoidal)"
            )
        else:
            rincian = f"sudut {v.sudut} derajat : melintang {angka(lat)} kN/m"
            if v.sudut:
                rincian += f", memanjang {angka(long)} kN/m"
        baris += [f"; --- {lc.nama} {rincian} ---"]
        baris += _blok_use_stld(lc.nama, "*BEAMLOAD    ; Element Beam Loads", FIELD_BEAMLOAD)
        for s, lat_i, lat_j, long_i, long_j in nilai:
            baris.append(
                _baris_beamload(
                    s,
                    "UNILOAD",
                    ba.arah_lateral,
                    group,
                    f"0, {angka(lat_i)}, 1, {angka(lat_j)}, 0, 0, 0, 0",
                    eccen,
                )
            )
            if v.sudut:
                baris.append(
                    _baris_beamload(
                        s,
                        "UNILOAD",
                        ba.arah_longitudinal,
                        group,
                        f"0, {angka(long_i)}, 1, {angka(long_j)}, 0, 0, 0, 0",
                        eccen,
                    )
                )
        baris += ["", f"; [{lc.nama}] -------------------------", ""]

    return Berkas("04_beban_angin.mct", gabung(baris), "Beban angin")


# ---------------------------------------------------------------------------
# 05_spektrum.mct
# ---------------------------------------------------------------------------
#: Blok komentar dan nilai tetap disalin dari export MIDAS Civil NX pengguna
#: (fungsi PESANGRAHAN, load case EQ_X_000 / EQ_Y_000, kontrol eigen).
FIELD_EIGEN = "; TYPE, iFREQ, iITER, iDIM, TOL, bMINMAX, FRMIN, FRMAX, bSTRUM   ; TYPE=EIGEN"
EIGEN_TETAP = "20, 1, 1e-10, NO, 0, 0, NO"  # iITER, iDIM, TOL, bMINMAX, FRMIN, FRMAX, bSTRUM
FIELD_SFUNCTION = (
    "; FUNC=NAME, iTYPE, iMETHOD, SCALE/MAX, GRAV, DRATIO, DESC, RMF      ; line 1\n"
    ";   SPEC_CODE, [CODE_DATA]                                           ; line 2\n"
    ";      PERIOD1, VALUE1, PERIOD2, VALUE2, ...                         ; from line 3"
)
#: iTYPE 1 (percepatan ternormalisasi g), iMETHOD 0, SCALE 1, GRAV MIDAS 9,806.
SFUNCTION_TETAP = "1, 0, 1, 9.806"
FIELD_SPLDCASE = (
    "; NAME=NAME, DIR, ANGLE, SCALE, PMFT, bDAMP, bECC, INTERP, DESC, ANGLTYPE, dCQC  ; line 1\n"
    ";      COMTYPE, bADDSIGN, iSIGNTYPE, bMODE                             ; line 2\n"
    ";      FUNC1, FUNC2, FUNC3, ...                                        ; line 3\n"
    ";      bUSE1, dFACTOR1, bUSE2, dFACTOR2, ..., bUSEn, dFACTORn          ; line 4 (bMODE=YES)"
)
SPLDCASE_BARIS2 = "CQC, YES, 0, YES"


def _nilai_spektrum(v: float) -> str:
    """C_sm seperti export MIDAS: paling banyak 4 desimal, tanpa nol di belakang."""
    teks = f"{v:.4f}".rstrip("0").rstrip(".")
    return teks or "0"


def _baris_fungsi(titik: list[tuple[float, float]]) -> list[str]:
    """Dua pasang (T, C_sm) per baris, lebar kolom persis export MIDAS."""
    baris: list[str] = []
    for i in range(0, len(titik), 2):
        t1, v1 = titik[i]
        teks = f"{t1:18.6f},{_nilai_spektrum(v1):>14}"
        if i + 1 < len(titik):
            t2, v2 = titik[i + 1]
            teks += f",{t2:11.6f},{_nilai_spektrum(v2):>14}"
        baris.append(teks)
    return baris


def kasus_rs(proyek: Proyek) -> list[tuple[str, str, float, float, str]]:
    """Load case response spectrum ``(nama, DIR, ANGLE, SCALE, fungsi)``.

    Sumbu X memakai sudut serang theta, sumbu Y theta + 90 derajat, sama
    dengan contoh EQ_X_000 / EQ_Y_000. Nama mengikuti pemetaan ``nama_rs``
    sehingga kombinasi merujuk load case yang sama.
    """
    g = proyek.gempa
    sp = g.spektrum
    if g.mode_analisis != "response_spectrum":
        return []
    hasil: list[tuple[str, str, float, float, str]] = []
    for kode, awalan, fungsi in (
        ("EQ", "", sp.nama_fungsi),
        ("EQK", "K", nama_fungsi_konstruksi(proyek)),
    ):
        if not proyek.aktif(kode):
            continue
        nama_lc = proyek.load_cases[kode].nama
        for sudut in g.sudut_deg:
            for sumbu, tambah in (("X", 0.0), ("Y", 90.0)):
                bawaan = nama_lc_gempa(nama_lc, sumbu, sudut)
                nama = g.nama_rs_untuk(awalan + sumbu, sudut, bawaan)
                hasil.append((nama, "XY", (sudut + tambah) % 360, 1.0, fungsi))
    if proyek.aktif("EQKZ"):
        # Vertikal = 2/3 spektrum konstruksi tanpa R (PBM 13/P/BM/2025 Ps.5.1.7.2 b.4),
        # dengan fungsi spektrum sendiri sehingga SCALE load case tetap 1.
        nama = g.nama_rs_untuk("KZ", 0.0, nama_rs_vertikal(proyek))
        hasil.append((nama, "Z", 0.0, 1.0, nama_fungsi_vertikal(proyek)))
    return hasil


def nama_fungsi_vertikal(proyek: Proyek) -> str:
    """Fungsi spektrum vertikal saat konstruksi: ``<nama>_KV`` (2/3 x spektrum konstruksi)."""
    return f"{proyek.gempa.spektrum.nama_fungsi}_KV"


def nama_fungsi_konstruksi(proyek: Proyek) -> str:
    """Fungsi spektrum saat konstruksi: ``<nama>_K`` (C_sm rencana dibagi 2)."""
    return f"{proyek.gempa.spektrum.nama_fungsi}_K"


def tulis_spektrum(proyek: Proyek, waktu: datetime | None = None) -> Berkas | None:
    """Fungsi spektrum SNI 2833, load case response spectrum, dan kontrol eigen.

    Ditulis bila spektrum aktif. Kelas situs SF tidak punya spektrum umum;
    validator V-37 memblokirnya sebelum berkas ini ditulis.
    """
    sp = proyek.gempa.spektrum
    if not sp.aktif:
        return None
    try:
        par = parameter_spektrum(sp)
    except KelasSitusSpesifik:
        return None
    baris = header(proyek, "Fungsi spektrum dan load case response spectrum", waktu)
    baris += _version_unit(proyek)
    baris += [
        f"; SNI 2833:2016 kelas situs {sp.kelas_situs}: PGA = {angka(sp.pga)}, "
        f"Ss = {angka(sp.ss)}, S1 = {angka(sp.s1)}",
        f"; F_PGA = {angka(par.f_pga)}, Fa = {angka(par.f_a)}, Fv = {angka(par.f_v)} -> "
        f"As = {angka(par.a_s)}, SDS = {angka(par.s_ds)}, SD1 = {angka(par.s_d1)}, "
        f"T0 = {angka(par.t_0)} s, Ts = {angka(par.t_s)} s, zona {par.zona}",
        "",
    ]
    if sp.tulis_eigen:
        baris += [
            "*EIGEN-CTRL    ; Eigenvalue Analysis Control",
            FIELD_EIGEN,
            f"{INDENT}LANCZOS, {sp.jumlah_ragam}, {EIGEN_TETAP}",
            "",
        ]
    baris += ["*SFUNCTION    ; Spectrum Function", *FIELD_SFUNCTION.split("\n")]
    baris += [
        f"{INDENT}FUNC={sp.nama_fungsi}, {SFUNCTION_TETAP}, {angka(sp.redaman)}, , 1.000000",
        f"{INDENT}USER",
        *_baris_fungsi(kurva(sp)),
        "",
    ]
    bagi = pembagi_konstruksi()
    if proyek.aktif("EQK"):
        baris += [
            f"; Spektrum saat konstruksi = spektrum rencana / {angka(bagi)} "
            "(PBM 13/P/BM/2025 Ps.5.1.7.2; Buku 7.6.3)",
            f"{INDENT}FUNC={nama_fungsi_konstruksi(proyek)}, {SFUNCTION_TETAP}, "
            f"{angka(sp.redaman)}, , 1.000000",
            f"{INDENT}USER",
            *_baris_fungsi(kurva(sp, 1.0 / bagi)),
            "",
        ]
    if proyek.aktif("EQKZ"):
        baris += [
            f"; Spektrum vertikal saat konstruksi = {angka(rasio_vertikal_konstruksi())} x "
            f"spektrum konstruksi, tanpa R (PBM 13/P/BM/2025 Ps.5.1.7.2 b.4)",
            f"{INDENT}FUNC={nama_fungsi_vertikal(proyek)}, {SFUNCTION_TETAP}, "
            f"{angka(sp.redaman)}, , 1.000000",
            f"{INDENT}USER",
            *_baris_fungsi(kurva(sp, skala_vertikal_konstruksi())),
            "",
        ]
    kasus = kasus_rs(proyek)
    if kasus:
        ragam = ",".join(["YES, 1"] * sp.jumlah_ragam)
        baris += ["*SPLDCASE    ; Spectrum Load Cases", *FIELD_SPLDCASE.split("\n")]
        for nama, arah, sudut, skala, fungsi in kasus:
            baris += [
                f"{INDENT}NAME={nama}, {arah}, {angka(sudut)}, {angka(skala)}, 1, NO, NO, "
                "LOG, , ANGLE, 0.3",
                f"        {SPLDCASE_BARIS2}",
                f"        {fungsi}",
                f"        {ragam}",
            ]
        baris.append("")
    return Berkas("05_spektrum.mct", gabung(baris), "Fungsi spektrum dan load case RS")


# ---------------------------------------------------------------------------
# Titik masuk
# ---------------------------------------------------------------------------
def tulis_semua(
    proyek: Proyek,
    hasil: Hasil,
    hasil_pola: list[HasilPola] | None = None,
    waktu: datetime | None = None,
) -> list[Berkas]:
    """Seluruh berkas MCT untuk satu proyek (F-8.1)."""
    berkas = [tulis_loadcase(proyek, hasil.registry, waktu)]
    if hasil_pola and proyek.beban_td.mode == "midas":
        berkas.append(tulis_beban_td(proyek, hasil_pola, hasil.registry, waktu))
    berkas.append(tulis_loadcomb(proyek, hasil, waktu))
    angin = tulis_beban_angin(proyek, hasil.registry, waktu)
    if angin is not None:
        berkas.append(angin)
    spektrum = tulis_spektrum(proyek, waktu)
    if spektrum is not None:
        berkas.append(spektrum)
    return berkas
