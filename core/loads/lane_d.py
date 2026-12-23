"""Beban lajur "D" — BTR + BGT (SNI 1725:2016 Pasal 8.3, 8.6) — PRD §7.1.

Seluruh fungsi di modul ini murni: menerima angka, mengembalikan angka.
Tidak ada pembulatan diam-diam — pembulatan tampilan adalah urusan lapisan
UI/laporan (PRD §13.2).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from core import sni_data
from core.loads.alinemen import (
    TitikRadius,
    format_sta,
    porsi_melengkung,
    radius_di_sta,
    radius_minimum,
    titik_terkecil_terdekat,
)
from core.loads.elemen import (
    elemen_bentang,
    elemen_pola,
    panjang_per_bentang,
    petakan_bentang,
    posisi_bgt,
)
from core.models import ElemenModel, Geometri, Material, Proyek
from core.patterns import bentang_terbeban, panjang_terbeban


# ---------------------------------------------------------------------------
# Tabel 11 — jumlah lajur lalu lintas rencana
# ---------------------------------------------------------------------------
def baris_tabel_11(lebar_bersih_m: float, median: bool = False) -> dict[str, Any] | None:
    """Baris Tabel 11 yang berlaku (batas ``min`` dalam mm); None di bawah baris pertama.

    Tabel "dengan median" memiliki celah di antara dua baris (mis. 8000-8250 mm);
    di celah itu dipakai baris terdekat di bawahnya.
    """
    hasil: dict[str, Any] | None = None
    for r in sni_data.sni()["tabel_11"]["dengan_median" if median else "tanpa_median"]:
        if lebar_bersih_m * 1000.0 < r["min"] - 1e-6:
            break
        hasil = r
    return hasil


def jumlah_lajur(lebar_bersih_m: float, median: bool = False) -> int:
    """Jumlah lajur lalu lintas rencana menurut Tabel 11 (lebar bersih dalam m).

    Untuk lebar di bawah baris pertama tabel, dikembalikan 1 lajur.
    """
    baris = baris_tabel_11(lebar_bersih_m, median)
    return 1 if baris is None else int(baris["n"])


def keterangan_lajur(lebar_bersih_m: float, median: bool = False) -> str:
    """Label tipe jembatan dari Tabel 11, untuk ditampilkan di UI & laporan."""
    pertama = sni_data.sni()["tabel_11"]["dengan_median" if median else "tanpa_median"][0]
    return str((baris_tabel_11(lebar_bersih_m, median) or pertama)["tipe"])


def faktor_kepadatan_lajur(n_lajur: int) -> float:
    """Faktor kepadatan lajur (Tabel 14): 1 lajur = 1,20; ≥ 2 lajur = 1,00."""
    nilai = sni_data.sni()["tabel_14"]["nilai"]
    return float(nilai.get(n_lajur, 1.00))


# ---------------------------------------------------------------------------
# Panjang bentang ekuivalen & FBD (Pasal 8.6)
# ---------------------------------------------------------------------------
def panjang_ekuivalen(bentang_m: list[float], tipe: str) -> float:
    """L_E — bentang tunggal: panjang sebenarnya; menerus: √(L_av · L_max)."""
    if not bentang_m:
        raise ValueError("Daftar bentang kosong")
    if tipe == "sederhana" or len(bentang_m) == 1:
        return float(max(bentang_m))
    l_av = sum(bentang_m) / len(bentang_m)
    return math.sqrt(l_av * max(bentang_m))


def fbd(le_m: float) -> float:
    """Faktor beban dinamis sebagai pecahan (0,40 = 40 %) — Pasal 8.6.

    40 % untuk L_E ≤ 50 m, turun linier sampai 30 % pada L_E = 90 m, lalu
    tetap 30 %. Hanya dikenakan pada BGT, tidak pada BTR.
    """
    c = sni_data.sni()["fbd"]
    bawah, atas = float(c["le_bawah_m"]), float(c["le_atas_m"])
    v_bawah, v_atas = float(c["nilai_bawah_persen"]), float(c["nilai_atas_persen"])
    if le_m <= bawah:
        persen = v_bawah
    elif le_m >= atas:
        persen = v_atas
    else:
        persen = v_bawah - (v_bawah - v_atas) * (le_m - bawah) / (atas - bawah)
    return persen / 100.0


def fbd_truk() -> float:
    """FBD beban truk "T" tetap 30 % (Pasal 8.6)."""
    return float(sni_data.sni()["fbd"]["truk_t_persen"]) / 100.0


# ---------------------------------------------------------------------------
# BTR & BGT (Pasal 8.3.1)
# ---------------------------------------------------------------------------
def q_btr(l_terbeban_m: float) -> float:
    """Intensitas BTR [kPa].

    ``q = 9,0`` untuk L ≤ 30 m; ``q = 9,0·(0,5 + 15/L)`` untuk L > 30 m,
    dengan L = **total panjang yang dibebani** pada pola papan catur, bukan
    panjang total jembatan.
    """
    if l_terbeban_m <= 0:
        raise ValueError("Panjang terbeban harus lebih besar dari 0 m")
    c = sni_data.sni()["beban_lajur_d"]["btr"]
    q0, batas = float(c["q_kpa_dasar"]), float(c["l_batas_m"])
    if l_terbeban_m <= batas:
        return q0
    return q0 * (float(c["koef_a"]) + float(c["koef_b"]) / l_terbeban_m)


def p_bgt_dasar() -> float:
    """Intensitas BGT dasar p = 49,0 kN/m (sebelum FBD)."""
    return float(sni_data.sni()["beban_lajur_d"]["bgt"]["p_kn_per_m"])


def w_btr(q_kpa: float, lebar_terbeban_m: float) -> float:
    """BTR sebagai beban garis pada balok [kN/m]: ``w = q · B``."""
    return q_kpa * lebar_terbeban_m


def p_bgt(lebar_terbeban_m: float, nilai_fbd: float) -> float:
    """BGT sebagai beban terpusat [kN]: ``P = 49 · B · (1 + FBD)``."""
    return p_bgt_dasar() * lebar_terbeban_m * (1.0 + nilai_fbd)


# ---------------------------------------------------------------------------
# Gaya rem (Pasal 8.7)
# ---------------------------------------------------------------------------
KRITERIA_TB_TRUK = "25 % berat truk"
KRITERIA_TB_BTR = "5 % (truk + BTR)"


def lebar_lajur_m() -> float:
    """Lebar lajur nominal (Tabel 11), dipakai BTR pada kriteria rem 5 %."""
    return float(sni_data.sni()["tabel_11"]["lebar_lajur_nominal_mm"]) / 1000.0


def tb_lajur(q_kpa: float, l_terbeban_m: float) -> tuple[float, str]:
    """Gaya rem satu lajur [kN] beserta kriteria yang menentukan.

    Diambil yang terbesar dari 25 % berat gandar truk desain, atau 5 % berat
    truk rencana ditambah BTR satu lajur sepanjang ``L``.
    """
    c = sni_data.sni()["gaya_rem"]
    w_truk = float(c["berat_truk_kn"])
    dari_truk = float(c["persen_gandar_truk"]) / 100.0 * w_truk
    btr_lajur = q_kpa * lebar_lajur_m() * l_terbeban_m
    dari_btr = float(c["persen_truk_btr"]) / 100.0 * (w_truk + btr_lajur)
    if dari_btr > dari_truk:
        return dari_btr, KRITERIA_TB_BTR
    return dari_truk, KRITERIA_TB_TRUK


# ---------------------------------------------------------------------------
# Gaya sentrifugal (Pasal 8.8)
# ---------------------------------------------------------------------------
def koefisien_sentrifugal(kecepatan_kmh: float, r_m: float | None, fatik: bool = False) -> float:
    """``C = f . v^2 / (g . R)``; 0 untuk lurus (R tak hingga).

    ``f`` = 4/3 selain keadaan batas fatik dan 1,0 untuk fatik. Load case TR
    ditulis dengan ``f`` selain fatik; kombinasi fatik mengoreksinya.
    """
    if r_m is None or r_m <= 0:
        return 0.0
    c = sni_data.sni()["gaya_sentrifugal"]
    f = float(c["f_fatik"] if fatik else c["f_selain_fatik"])
    v = kecepatan_kmh / 3.6
    return f * v * v / (float(c["g_mps2"]) * r_m)


@dataclass(frozen=True)
class GayaSentrifugalBentang:
    """Bagian gaya sentrifugal satu lengkung yang jatuh pada satu bentang.

    Satu truk menempati satu titik di lengkung, jadi gayanya disebar merata
    sepanjang **seluruh lengkung** di jembatan, bukan per bentang. Bentang
    yang hanya dilewati sebagian lengkung menerima bagian sebanding panjang
    lengkung di dalamnya (:attr:`porsi`), sehingga w sama di sepanjang
    lengkung meskipun lengkung melintasi batas bentang.
    """

    bentang: int
    sta_awal_m: float
    sta_akhir_m: float
    sta_bgt_m: float
    #: Jari-jari penentu (None = lurus), sisi pusat lengkung, dan STA tempatnya.
    r_m: float | None
    arah: str | None
    sta_r_m: float | None
    r_terkecil_m: float | None
    r_titik_bgt_m: float | None
    c: float
    tr_lajur_kn: float
    #: +1 / -1 terhadap sumbu y lokal elemen: gaya menjauhi pusat lengkung.
    tanda: int
    #: Bagian elemen yang dilewati lengkung: ``(elemen, d1, d2)`` rasio lokal.
    #: Elemen di bagian lurus tidak ikut; elemen yang melintasi awal spiral
    #: hanya dibebani pada bagian melengkungnya.
    bagian: tuple[tuple[int, float, float], ...]
    #: Panjang bagian melengkung elemen bentang ini (dari tabel elemen).
    l_elemen_m: float
    #: Panjang total lengkung di jembatan yang dilewati bentang ini - pembagi
    #: beban merata, sama untuk semua bentang pada lengkung yang sama.
    l_lengkung_m: float
    #: Panjang lengkung di dalam bentang ini, dari STA.
    l_lengkung_bentang_m: float
    #: Tempat beban terpusat: titik berjari-jari penentu, bukan sekadar titik BGT.
    sta_titik_m: float | None
    elemen_titik: int | None
    rasio_titik: float

    @property
    def elemen(self) -> tuple[int, ...]:
        """Nomor elemen yang menerima beban merata, tanpa duplikat."""
        return tuple(dict.fromkeys(e for e, _d1, _d2 in self.bagian))

    @property
    def porsi(self) -> float:
        """Bagian satu truk yang jatuh di bentang ini (0 .. 1)."""
        if self.l_lengkung_m <= 0:
            return 0.0
        return min(self.l_lengkung_bentang_m / self.l_lengkung_m, 1.0)


def rentang_sta_bentang(proyek: Proyek) -> list[tuple[float, float]]:
    """STA awal dan akhir tiap bentang.

    Panjang diambil dari tabel elemen bila ada - itulah letak fisik di model -
    dan dari halaman Geometri bila belum diimpor.
    """
    g = proyek.geometri
    elemen = elemen_proyek(proyek)
    dari_model = panjang_per_bentang(elemen, g.n_bentang) if elemen else [0.0] * g.n_bentang
    panjang = [m if m > 0 else k for m, k in zip(dari_model, g.bentang_m, strict=True)]
    sta = proyek.alinemen.sta_awal_jembatan_m
    hasil: list[tuple[float, float]] = []
    for L in panjang:
        hasil.append((sta, sta + L))
        sta += L
    return hasil


def _tanda_sentrifugal(arah_tikungan: str | None, sumbu_y_lokal: str) -> int:
    """Gaya menjauhi pusat lengkung: berlawanan sisi tikungan."""
    if arah_tikungan is None:
        return 1
    keluar = "kanan" if arah_tikungan == "kiri" else "kiri"
    return 1 if keluar == sumbu_y_lokal else -1


def rentang_lengkung(proyek: Proyek) -> list[tuple[float, float]]:
    """STA awal dan akhir tiap lengkung di jembatan.

    Lengkung = rangkaian segmen berkelengkungan > 0 yang bersambung, mis.
    spiral - busur - spiral. Dipotong pada ujung jembatan: bagian lengkung di
    luar jembatan tidak memikul truk yang sedang berada di atas jembatan.
    """
    rentang = rentang_sta_bentang(proyek)
    if not proyek.alinemen.segmen or not rentang:
        return []
    awal, akhir = rentang[0][0], rentang[-1][1]
    panjang = akhir - awal
    return [
        (awal + d1 * panjang, awal + d2 * panjang)
        for d1, d2 in porsi_melengkung(proyek.alinemen, awal, akhir)
    ]


def _irisan(a: tuple[float, float], b: tuple[float, float]) -> float:
    return max(0.0, min(a[1], b[1]) - max(a[0], b[0]))


def gaya_sentrifugal_per_bentang(proyek: Proyek) -> dict[int, GayaSentrifugalBentang]:
    """Bagian gaya sentrifugal per bentang; kosong bila alinemen belum diisi.

    Satu TR per lengkung: jari-jari penentu (mode *terkecil*) diambil dari
    seluruh lengkung, dan pembagi beban merata adalah panjang total lengkung
    di jembatan - jadi w sama di sepanjang lengkung, apa pun batas bentangnya.
    """
    if not proyek.alinemen.segmen:
        return {}
    tr = proyek.beban_tr
    alin = proyek.alinemen
    berat = float(sni_data.sni()["gaya_sentrifugal"]["berat_truk_kn"])
    elemen = elemen_proyek(proyek)
    sta_elemen = _sta_elemen(proyek, elemen)
    lengkung = rentang_lengkung(proyek)
    hasil: dict[int, GayaSentrifugalBentang] = {}
    for b, (sta_a, sta_b) in enumerate(rentang_sta_bentang(proyek), start=1):
        sta_bgt = sta_a + proyek.beban_td.posisi_bgt_rasio * (sta_b - sta_a)
        # Lengkung yang dilewati bentang ini beserta panjangnya di dalam bentang.
        dilewati = [lk for lk in lengkung if _irisan(lk, (sta_a, sta_b)) > 0]
        l_total = sum(lk[1] - lk[0] for lk in dilewati)
        l_di_bentang = sum(_irisan(lk, (sta_a, sta_b)) for lk in dilewati)
        terkecil: TitikRadius = titik_terkecil_terdekat(alin, sta_a, sta_b, sta_bgt)
        di_bgt: TitikRadius = radius_di_sta(alin, sta_bgt)
        if tr.radius_penentu == "terkecil":
            # Jari-jari terkecil seluruh lengkung; tempat gaya terpusat tetap
            # titik berjari-jari terkecil di dalam bentang ini.
            r_ada = [t for t in (radius_minimum(alin, *lk) for lk in dilewati) if t.r_m]
            penentu = min(r_ada, key=lambda t: t.r_m or math.inf) if r_ada else terkecil
            titik_gaya = terkecil
        else:
            penentu = titik_gaya = di_bgt
        c = koefisien_sentrifugal(tr.kecepatan_kmh, penentu.r_m)
        # Hanya bagian elemen yang dilewati lengkung yang dibebani.
        bagian: list[tuple[int, float, float]] = []
        l_lengkung = 0.0
        for e in elemen_bentang(elemen, b):
            for d1, d2 in porsi_melengkung(alin, *sta_elemen[e.id]):
                bagian.append((e.id, d1, d2))
                l_lengkung += (d2 - d1) * e.panjang_m
        titik = _elemen_di_sta(elemen_bentang(elemen, b), sta_elemen, titik_gaya.sta_m)
        hasil[b] = GayaSentrifugalBentang(
            bentang=b,
            sta_awal_m=sta_a,
            sta_akhir_m=sta_b,
            sta_bgt_m=sta_bgt,
            r_m=penentu.r_m,
            arah=penentu.arah,
            sta_r_m=penentu.sta_m,
            r_terkecil_m=terkecil.r_m,
            r_titik_bgt_m=di_bgt.r_m,
            c=c,
            tr_lajur_kn=c * berat,
            tanda=_tanda_sentrifugal(penentu.arah, tr.sumbu_y_lokal),
            bagian=tuple(bagian),
            l_elemen_m=l_lengkung,
            l_lengkung_m=l_total,
            l_lengkung_bentang_m=l_di_bentang,
            sta_titik_m=titik_gaya.sta_m,
            elemen_titik=titik[0] if titik else None,
            rasio_titik=titik[1] if titik else 0.0,
        )
    return hasil


def _sta_elemen(proyek: Proyek, elemen: list[ElemenModel]) -> dict[int, tuple[float, float]]:
    """STA awal dan akhir tiap elemen, dari panjang kumulatif sejak awal jembatan."""
    sta = proyek.alinemen.sta_awal_jembatan_m
    hasil: dict[int, tuple[float, float]] = {}
    for e in elemen:
        hasil[e.id] = (sta, sta + e.panjang_m)
        sta += e.panjang_m
    return hasil


def _elemen_di_sta(
    milik: list[ElemenModel], sta_elemen: dict[int, tuple[float, float]], sta_m: float | None
) -> tuple[int, float] | None:
    """Elemen bentang yang memuat ``sta_m`` beserta rasio lokal di dalamnya."""
    if sta_m is None or not milik:
        return None
    for e in milik:
        a, b = sta_elemen[e.id]
        if a - 1e-9 <= sta_m <= b + 1e-9:
            return e.id, min(max((sta_m - a) / (b - a), 0.0), 1.0)
    # Di luar seluruh elemen bentang: ambil ujung terdekat.
    awal, akhir = milik[0], milik[-1]
    if sta_m < sta_elemen[awal.id][0]:
        return awal.id, 0.0
    return akhir.id, 1.0


def ringkas_alinemen(proyek: Proyek) -> list[dict[str, object]]:
    """Per bentang: STA, jari-jari terkecil dan di titik BGT, C, dan TR per lajur."""
    baris: list[dict[str, object]] = []
    for b, g in gaya_sentrifugal_per_bentang(proyek).items():
        baris.append(
            {
                "Bentang": b,
                "STA": f"{format_sta(g.sta_awal_m)} - {format_sta(g.sta_akhir_m)}",
                "R terkecil (m)": "lurus" if g.r_terkecil_m is None else round(g.r_terkecil_m, 1),
                "R di titik BGT (m)": (
                    "lurus" if g.r_titik_bgt_m is None else round(g.r_titik_bgt_m, 1)
                ),
                "C": round(g.c, 5),
                "TR lajur (kN)": round(g.tr_lajur_kn, 3),
                "Arah": g.arah or "-",
                # Hanya bagian ini yang dibebani beban merata.
                "Bagian melengkung": (
                    f"{g.elemen[0]}-{g.elemen[-1]} ({g.l_elemen_m:g} m)" if g.bagian else "-"
                ),
                "R penentu (m)": "lurus" if g.r_m is None else round(g.r_m, 1),
                "L lengkung total (m)": round(g.l_lengkung_m, 3),
                "Porsi TR": round(g.porsi, 4),
            }
        )
    return baris


# ---------------------------------------------------------------------------
# Rekap per pola
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class HasilPola:
    """Hasil hitung beban D untuk satu pola papan catur (PRD F-9.7)."""

    indeks: int
    pola: str
    bentang_terbeban: list[int]
    l_terbeban_m: float
    q_kpa: float
    fbd: float
    w_btr_kn_per_m: float
    p_bgt_kn: float
    n_garis_girder: int
    #: Nomor elemen model yang dibebani BTR pada pola ini. Kosong bila tabel
    #: panjang elemen belum diimpor - MCT lalu memakai daftar manual.
    elemen_btr: tuple[int, ...] = ()
    #: Satu titik BGT per bentang terbeban: (bentang, elemen, rasio lokal).
    titik_bgt: tuple[tuple[int, int, float], ...] = ()
    #: Panjang tiap bentang terbeban, urut sama dengan ``bentang_terbeban``.
    l_per_bentang: tuple[float, ...] = ()
    #: Σ panjang elemen yang dibebani; 0 bila tabel elemen belum diimpor.
    l_elemen_m: float = 0.0
    # -- gaya rem (Pasal 8.7) -----------------------------------------------
    tb_lajur_kn: float = 0.0
    tb_kriteria: str = ""
    n_lajur_rem: int = 1
    faktor_lajur_rem: float = 1.0
    # -- gaya sentrifugal (Pasal 8.8) ---------------------------------------
    #: Satu entri per bentang terbeban yang melengkung; kosong bila lurus atau
    #: alinemen belum diisi.
    tr_bentang: tuple[GayaSentrifugalBentang, ...] = ()
    n_lajur_tr: int = 1
    faktor_lajur_tr: float = 1.0

    @property
    def w_btr_per_garis(self) -> float:
        return self.w_btr_kn_per_m / self.n_garis_girder

    @property
    def p_bgt_per_garis(self) -> float:
        return self.p_bgt_kn / self.n_garis_girder

    @property
    def tb_total_kn(self) -> float:
        """Gaya rem seluruh lajur searah pada pola ini."""
        return self.n_lajur_rem * self.faktor_lajur_rem * self.tb_lajur_kn

    def tr_kn(self, g: GayaSentrifugalBentang) -> float:
        """Gaya sentrifugal satu truk per lajur, seluruh lajur, pada lengkung ``g``."""
        return self.n_lajur_tr * self.faktor_lajur_tr * g.tr_lajur_kn

    def w_tr(self, g: GayaSentrifugalBentang) -> float:
        """Beban merata TR (kN/m, seluruh garis): TR dibagi panjang lengkung total."""
        return self.tr_kn(g) / g.l_lengkung_m if g.l_lengkung_m > 0 else 0.0

    def tr_bekerja_kn(self, g: GayaSentrifugalBentang) -> float:
        """Bagian TR yang bekerja di bentang ``g``: w x panjang lengkung di bentang."""
        return self.tr_kn(g) * g.porsi

    @property
    def tr_total_kn(self) -> float:
        """Jumlah gaya sentrifugal yang bekerja pada bentang terbeban pola ini."""
        return sum(self.tr_bekerja_kn(g) for g in self.tr_bentang)

    @property
    def l_pembagi_tb_m(self) -> float:
        """Panjang tempat gaya rem merata disebar.

        Memakai Σ panjang elemen yang benar-benar dibebani, sehingga jumlah
        gaya di model tepat sama dengan ``tb_total_kn`` meskipun L pada
        rumus diambil dari angka halaman Geometri.
        """
        return self.l_elemen_m or self.l_terbeban_m

    @property
    def w_tb_per_garis(self) -> float:
        """Gaya rem merata per garis girder [kN/m]."""
        return self.tb_total_kn / self.l_pembagi_tb_m / self.n_garis_girder

    @property
    def p_tb_per_bentang(self) -> list[tuple[int, int, float, float]]:
        """Gaya rem terpusat per bentang terbeban per garis girder.

        ``(bentang, elemen, rasio, P)`` - dibagi sebanding panjang bentang,
        diletakkan di titik BGT bentang itu. Jumlah P = ``tb_total_kn``.
        """
        if not self.titik_bgt:
            return []
        panjang = dict(zip(self.bentang_terbeban, self.l_per_bentang, strict=False))
        total = sum(panjang.get(b, 0.0) for b, _e, _r in self.titik_bgt) or 1.0
        return [
            (
                b,
                e,
                r,
                self.tb_total_kn * panjang.get(b, 0.0) / total / self.n_garis_girder,
            )
            for b, e, r in self.titik_bgt
        ]


def hitung_per_pola(
    daftar_pola: list[str],
    geometri: Geometri,
    lebar_terbeban_m: float | None = None,
    n_garis_girder: int = 1,
    elemen: list[ElemenModel] | None = None,
    panjang_bentang_m: list[float] | None = None,
    rasio_bgt: float = 0.5,
    n_lajur_rem: int = 1,
    gaya_tr: dict[int, GayaSentrifugalBentang] | None = None,
    n_lajur_tr: int = 1,
) -> list[HasilPola]:
    """Tabel BTR/BGT per pola pembebanan.

    ``panjang_bentang_m`` memungkinkan L pada rumus BTR diambil dari panjang
    elemen model, bukan dari angka yang diketik di halaman Geometri; bila
    None, ``geometri.bentang_m`` yang dipakai. ``elemen`` hanya menentukan
    nomor elemen yang dibebani dan titik BGT - tidak memengaruhi L.
    """
    le = panjang_ekuivalen(geometri.bentang_m, geometri.tipe)
    nilai_fbd = fbd(le)
    lebar = lebar_terbeban_m if lebar_terbeban_m is not None else geometri.lebar_terbeban_m
    panjang = panjang_bentang_m or geometri.bentang_m
    daftar_elemen = elemen or []
    faktor_rem = faktor_kepadatan_lajur(n_lajur_rem)
    faktor_tr = faktor_kepadatan_lajur(n_lajur_tr)
    gaya_tr = gaya_tr or {}
    panjang_elemen = {e.id: e.panjang_m for e in daftar_elemen}
    hasil: list[HasilPola] = []
    for i, pola in enumerate(daftar_pola, start=1):
        terbeban = bentang_terbeban(pola)
        l_beban = panjang_terbeban(pola, panjang)
        q = q_btr(l_beban)
        titik: list[tuple[int, int, float]] = []
        for b in terbeban:
            t = posisi_bgt(daftar_elemen, b, rasio_bgt) if daftar_elemen else None
            if t is not None:
                titik.append((t.bentang, t.elemen, t.rasio))
        dibebani = elemen_pola(daftar_elemen, terbeban)
        tb, kriteria = tb_lajur(q, l_beban)
        hasil.append(
            HasilPola(
                indeks=i,
                pola=pola,
                bentang_terbeban=terbeban,
                l_terbeban_m=l_beban,
                q_kpa=q,
                fbd=nilai_fbd,
                w_btr_kn_per_m=w_btr(q, lebar),
                p_bgt_kn=p_bgt(lebar, nilai_fbd),
                n_garis_girder=n_garis_girder,
                elemen_btr=tuple(dibebani),
                titik_bgt=tuple(titik),
                l_per_bentang=tuple(panjang[b - 1] for b in terbeban),
                l_elemen_m=sum(panjang_elemen[e] for e in dibebani),
                tb_lajur_kn=tb,
                tb_kriteria=kriteria,
                n_lajur_rem=n_lajur_rem,
                faktor_lajur_rem=faktor_rem,
                tr_bentang=tuple(gaya_tr[b] for b in terbeban if b in gaya_tr and gaya_tr[b].c > 0),
                n_lajur_tr=n_lajur_tr,
                faktor_lajur_tr=faktor_tr,
            )
        )
    return hasil


def panjang_bentang_dipakai(proyek: Proyek) -> list[float]:
    """Panjang bentang untuk rumus BTR, sesuai pilihan pengguna (F-9.3).

    Setelan ``model`` memakai jumlah panjang elemen hasil impor; bila tabel
    elemen belum ada, nilainya jatuh ke angka halaman Geometri agar proyek
    lama tetap menghasilkan keluaran yang sama.
    """
    td = proyek.beban_td
    bentang = list(proyek.geometri.bentang_m)
    if td.sumber_panjang_bentang != "model" or not td.elemen_model:
        return bentang
    dari_model = panjang_per_bentang(elemen_proyek(proyek), len(bentang))
    return [m if m > 0 else k for m, k in zip(dari_model, bentang, strict=True)]


def elemen_proyek(proyek: Proyek) -> list[ElemenModel]:
    """Tabel elemen proyek yang sudah dipetakan ke bentang."""
    return petakan_bentang(proyek.beban_td.elemen_model, proyek.geometri.bentang_m)


def rekap_tb(hasil: list[HasilPola], bentuk: str) -> list[dict[str, object]]:
    """Tabel gaya rem per pola - dipakai kedua antarmuka, laporan, dan CSV."""
    baris: list[dict[str, object]] = []
    for h in hasil:
        if bentuk == "terpusat" and h.p_tb_per_bentang:
            penerapan = "P = " + " / ".join(f"{p:.3f}" for *_x, p in h.p_tb_per_bentang) + " kN"
        else:
            penerapan = f"w = {h.w_tb_per_garis:.4f} kN/m"
        baris.append(
            {
                "Pola": h.pola,
                "Bentang": " ".join(str(b) for b in h.bentang_terbeban),
                "L (m)": round(h.l_terbeban_m, 4),
                "q (kPa)": round(h.q_kpa, 4),
                "TB lajur (kN)": round(h.tb_lajur_kn, 3),
                "Kriteria": h.tb_kriteria,
                "n lajur": h.n_lajur_rem,
                "m": h.faktor_lajur_rem,
                "TB (kN)": round(h.tb_total_kn, 3),
                "Penerapan per garis": penerapan,
            }
        )
    return baris


def jumlah_lajur_proyek(proyek: Proyek) -> int:
    """Jumlah lajur rencana: override pengguna atau Tabel 11."""
    g = proyek.geometri
    return g.jumlah_lajur_override or jumlah_lajur(g.lebar_bersih_m, g.median)


def jumlah_lajur_rem(proyek: Proyek) -> int:
    """Lajur berisi lalu lintas searah untuk gaya rem (Pasal 8.7).

    Bawaannya setengah lajur rencana dibulatkan ke atas - jembatan dua arah
    hanya menampung rem searah pada separuh lajurnya. Pengguna dapat
    mengisi angka sendiri, mis. seluruh lajur untuk jalan satu arah.
    """
    isi = proyek.beban_tb.jumlah_lajur_searah
    return isi if isi is not None else max(1, math.ceil(jumlah_lajur_proyek(proyek) / 2))


def jumlah_lajur_tr(proyek: Proyek) -> int:
    """Lajur yang menerima gaya sentrifugal: semua lajur rencana.

    Berbeda dari gaya rem, yang hanya bekerja pada lajur searah, gaya
    sentrifugal menjauhi pusat lengkung untuk kendaraan di arah mana pun.
    """
    isi = proyek.beban_tr.jumlah_lajur
    return isi if isi is not None else jumlah_lajur_proyek(proyek)


def rekap_tr(hasil: list[HasilPola], bentuk: str) -> list[dict[str, object]]:
    """Tabel gaya sentrifugal per pola - dipakai kedua antarmuka, laporan, dan CSV."""
    baris: list[dict[str, object]] = []
    for h in hasil:
        if not h.tr_bentang:
            continue
        baris.append(
            {
                "Pola": h.pola,
                "Bentang": " ".join(str(g.bentang) for g in h.tr_bentang),
                "R penentu (m)": " / ".join(f"{g.r_m:.1f}" for g in h.tr_bentang if g.r_m),
                "C": " / ".join(f"{g.c:.4f}" for g in h.tr_bentang),
                "TR lajur (kN)": " / ".join(f"{g.tr_lajur_kn:.3f}" for g in h.tr_bentang),
                "n lajur": h.n_lajur_tr,
                "m": h.faktor_lajur_tr,
                "TR (kN)": round(h.tr_total_kn, 3),
                "Penerapan per garis": " / ".join(
                    (
                        f"P = {h.tr_bekerja_kn(g) / h.n_garis_girder:.3f} kN"
                        if bentuk == "terpusat"
                        else f"w = {h.w_tr(g) / h.n_garis_girder:.4f} kN/m"
                    )
                    for g in h.tr_bentang
                ),
            }
        )
    return baris


def hitung_proyek(proyek: Proyek, daftar_pola: list[str]) -> list[HasilPola]:
    """Bungkus :func:`hitung_per_pola` memakai konfigurasi proyek."""
    return hitung_per_pola(
        daftar_pola,
        proyek.geometri,
        lebar_terbeban_m=proyek.beban_td.lebar_terbeban_m,
        n_garis_girder=proyek.beban_td.jumlah_garis_girder,
        elemen=elemen_proyek(proyek),
        panjang_bentang_m=panjang_bentang_dipakai(proyek),
        rasio_bgt=proyek.beban_td.posisi_bgt_rasio,
        n_lajur_rem=jumlah_lajur_rem(proyek),
        gaya_tr=gaya_sentrifugal_per_bentang(proyek),
        n_lajur_tr=jumlah_lajur_tr(proyek),
    )


def ringkas_geometri(geometri: Geometri, material: Material) -> dict[str, float | int | str]:
    """Nilai turunan yang ditampilkan di sebelah input geometri (PRD §11)."""
    le = panjang_ekuivalen(geometri.bentang_m, geometri.tipe)
    n = geometri.jumlah_lajur_override or jumlah_lajur(geometri.lebar_bersih_m, geometri.median)
    return {
        "n_bentang": geometri.n_bentang,
        "panjang_total_m": sum(geometri.bentang_m),
        "l_av_m": sum(geometri.bentang_m) / geometri.n_bentang,
        "l_max_m": max(geometri.bentang_m),
        "le_m": le,
        "fbd": fbd(le),
        "jumlah_lajur": n,
        "jumlah_lajur_tabel": jumlah_lajur(geometri.lebar_bersih_m, geometri.median),
        "keterangan_lajur": keterangan_lajur(geometri.lebar_bersih_m, geometri.median),
        "faktor_kepadatan_lajur": faktor_kepadatan_lajur(n),
        "gamma_ll_kunci": material.kunci_gamma_ll,
    }
