"""Ilustrasi tekanan tanah pada kepala jembatan sebagai SVG.

Dua gambar dari satu penampang abutmen yang digambar sesuai skala masukan:

- :func:`svg_geometri` - penampang berdimensi: H, tebal dinding, kaki, tumit,
  telapak, tanah pasif, muka air, sudut beta/theta/delta, dan lebar tinjau B;
- :func:`svg_beban` - penampang yang sama dengan diagram tekanan per komponen,
  panah beban merata, resultan beserta lengannya, tekanan pasif, dan berat
  tanah di atas tumit, untuk keadaan nominal atau terfaktor Tabel 5.

SVG dibangun sebagai teks murni (tanpa matplotlib) sehingga sama persis di
antarmuka (``ui.html``) dan laporan PDF (``image()`` Typst).
"""

from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass
from xml.sax.saxutils import escape, quoteattr

from core.loads.tanah import (
    KEADAAN,
    LABEL_KOMPONEN,
    HasilTanah,
    HasilVarian,
    hitung,
    segmen_lateral,
    sudut_resultan,
    tanah_efektif,
)
from core.models import Proyek, TekananTanah


@dataclass(frozen=True)
class Palet:
    garis: str
    teks: str
    redup: str
    beton: str
    tanah: str
    air: str
    geofoam: str
    perkerasan: str
    komponen: dict[str, str]


_KOMPONEN = {
    "tanah": "#b5762b",
    "timbunan": "#7048e8",
    "beban_hidup": "#e8590c",
    "air": "#1c7ed6",
    "pasif": "#2f9e44",
    "berat_tumit": "#c2255c",
    "gempa": "#e03131",
    "tanah_asli": "#b5762b",
    "perkerasan": "#5c677d",
    "berat_geofoam": "#c2255c",
}
TERANG = Palet(
    garis="#343a40",
    teks="#212529",
    redup="#868e96",
    beton="#ced4da",
    tanah="#f1e3c8",
    air="#1c7ed6",
    geofoam="#e7f0fb",
    perkerasan="#adb5bd",
    komponen=_KOMPONEN,
)
GELAP = Palet(
    garis="#ced4da",
    teks="#f1f3f5",
    redup="#868e96",
    beton="#495057",
    tanah="#5c4a2e",
    air="#4dabf7",
    geofoam="#2b4a6b",
    perkerasan="#6c757d",
    komponen={
        **_KOMPONEN,
        "tanah": "#e0a458",
        "timbunan": "#9775fa",
        "air": "#4dabf7",
        "tanah_asli": "#e0a458",
        "perkerasan": "#adb5bd",
    },
)

LEBAR_PX = 760
FONT = "font-family='Inter, Segoe UI, Arial, sans-serif'"


def angka(x: float, desimal: int = 1) -> str:
    """Angka berformat Indonesia (koma desimal)."""
    return f"{x:.{desimal}f}".replace(".", ",")


def angka_sudut(x: float) -> str:
    """Sudut bulat tanpa desimal; selain itu satu desimal (32,5 bukan 32)."""
    return angka(x, 0 if abs(x - round(x)) < 0.05 else 1)


def angka_gamma(x: float) -> str:
    """Berat jenis: satu desimal, atau dua bila perlu (geofoam 0,25)."""
    return angka(x, 1 if abs(round(x, 1) - x) < 1e-9 else 2)


class _Kanvas:
    """Transformasi meter -> piksel dan penampung elemen SVG."""

    def __init__(self, skala: float, x0_px: float, y0_px: float) -> None:
        self.s = skala
        self.x0 = x0_px
        self.y0 = y0_px
        self.isi: list[str] = []
        #: Perkiraan tepi kanan teks terjauh (px), untuk melebarkan gambar bila perlu.
        self.kanan_teks = 0.0

    def x(self, xm: float) -> float:
        return self.x0 + xm * self.s

    def y(self, ym: float) -> float:
        return self.y0 - ym * self.s

    def tambah(self, elemen: str) -> None:
        self.isi.append(elemen)

    def poligon(self, titik: list[tuple[float, float]], isi: str, garis: str, **atr: str) -> None:
        pts = " ".join(f"{px:.1f},{py:.1f}" for px, py in titik)
        ekstra = " ".join(f"{k.replace('_', '-')}='{v}'" for k, v in atr.items())
        self.tambah(f"<polygon points='{pts}' fill='{isi}' stroke='{garis}' {ekstra}/>")

    def garis(self, x1: float, y1: float, x2: float, y2: float, warna: str, **atr: str) -> None:
        ekstra = " ".join(f"{k.replace('_', '-')}='{v}'" for k, v in atr.items())
        self.tambah(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            f"stroke='{warna}' {ekstra}/>"
        )

    def teks(
        self,
        x: float,
        y: float,
        isi: str,
        warna: str,
        ukuran: int = 12,
        jangkar: str = "start",
        latar: str = "",
    ) -> None:
        """Teks; ``latar`` memberi tepi berwarna agar terbaca di atas garis."""
        # Perkiraan lebar teks proporsional: ~0,56 x ukuran huruf per karakter.
        lebar = 0.56 * ukuran * len(isi)
        geser = {"start": 1.0, "middle": 0.5}.get(jangkar, 0.0)
        self.kanan_teks = max(self.kanan_teks, x + geser * lebar)
        # Tepi digambar sebagai teks tersendiri: tidak semua perender kenal paint-order.
        if latar:
            self._tulis(x, y, isi, latar, ukuran, jangkar, f"stroke='{latar}' stroke-width='4' ")
        self._tulis(x, y, isi, warna, ukuran, jangkar)

    def _tulis(
        self, x: float, y: float, isi: str, warna: str, ukuran: int, jangkar: str, tepi: str = ""
    ) -> None:
        self.tambah(
            f"<text x='{x:.1f}' y='{y:.1f}' fill='{warna}' font-size='{ukuran}' {FONT} "
            f"{tepi}text-anchor='{jangkar}'>{escape(isi)}</text>"
        )

    def panah(
        self, x1: float, y1: float, x2: float, y2: float, warna: str, lebar: float = 1.4
    ) -> None:
        """Panah dari (x1, y1) ke (x2, y2) dengan kepala di ujung."""
        self.garis(x1, y1, x2, y2, warna, stroke_width=f"{lebar}")
        sudut = math.atan2(y2 - y1, x2 - x1)
        ukuran = 4.0 + lebar * 2
        kiri = (
            x2 - ukuran * math.cos(sudut - 0.45),
            y2 - ukuran * math.sin(sudut - 0.45),
        )
        kanan = (
            x2 - ukuran * math.cos(sudut + 0.45),
            y2 - ukuran * math.sin(sudut + 0.45),
        )
        self.poligon([(x2, y2), kiri, kanan], warna, warna)

    def dimensi(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        label: str,
        warna: str,
        bawah: bool = False,
    ) -> None:
        """Garis dimensi berpanah dua dengan label di tengah."""
        self.garis(x1, y1, x2, y2, warna, stroke_width="0.9")
        for ax, ay, bx, by in ((x1, y1, x2, y2), (x2, y2, x1, y1)):
            sudut = math.atan2(ay - by, ax - bx)
            for d in (-0.5, 0.5):
                self.garis(
                    ax,
                    ay,
                    ax - 6 * math.cos(sudut + d),
                    ay - 6 * math.sin(sudut + d),
                    warna,
                    stroke_width="0.9",
                )
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if abs(x2 - x1) < 1:  # vertikal
            self.tambah(
                f"<text x='{mx - 5:.1f}' y='{my:.1f}' fill='{warna}' font-size='11' {FONT} "
                f"text-anchor='middle' transform='rotate(-90 {mx - 5:.1f} {my:.1f})'>"
                f"{escape(label)}</text>"
            )
        else:
            self.teks(mx, my + 14 if bawah else my - 4, label, warna, 11, "middle")

    def svg(self, lebar: float, tinggi: float, judul: str, ekstra: str = "") -> str:
        return (
            f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {lebar:.0f} {tinggi:.0f}' "
            f"width='{lebar:.0f}' height='{tinggi:.0f}' role='img'{ekstra}>"
            f"<title>{escape(judul)}</title>" + "".join(self.isi) + "</svg>"
        )


@dataclass(frozen=True)
class _Ukur:
    """Posisi penting penampang dalam meter (x dari ujung kaki, y dari dasar)."""

    l_telapak: float
    x_depan: float  # muka depan dinding
    x_belakang: float  # muka belakang dinding di dasar dinding (atas telapak)
    x_kanan: float  # batas kanan urukan yang digambar
    y_permukaan_kanan: float
    x_belakang_atas: float  # puncak muka belakang (miring sebesar theta)
    tebal_telapak: float

    def x_muka(self, y: float) -> float:
        """x muka belakang pada tinggi y dari dasar (tegak di dalam telapak)."""
        if y <= self.tebal_telapak:
            return self.x_belakang
        tinggi = self.y_puncak - self.tebal_telapak
        r = (y - self.tebal_telapak) / tinggi if tinggi > 0 else 0.0
        return self.x_belakang + r * (self.x_belakang_atas - self.x_belakang)

    y_puncak: float = 0.0


def _ukur(t: TekananTanah) -> _Ukur:
    l_tel = t.lebar_kaki_m + t.tebal_dinding_m + t.lebar_tumit_m
    x_bel = t.lebar_kaki_m + t.tebal_dinding_m
    x_atas = x_bel + t.geser_puncak_m
    x_kanan = l_tel + max(0.6 * t.tinggi_m, 1.0)
    if t.metode_lateral == "geofoam":
        # Garis galian terlihat sampai permukaan, kecuali bila sangat landai.
        x_kanan += min(t.tinggi_m / math.tan(math.radians(t.geofoam_sudut_deg)), 2.0 * t.tinggi_m)
    naik = min((x_kanan - x_atas) * math.tan(math.radians(t.beta_deg)), 0.6 * t.tinggi_m)
    return _Ukur(
        l_tel,
        t.lebar_kaki_m,
        x_bel,
        x_kanan,
        t.tinggi_m + naik,
        x_atas,
        t.tebal_telapak_m,
        t.tinggi_m,
    )


def _penampang(k: _Kanvas, t: TekananTanah, u: _Ukur, pal: Palet, kiri_m: float) -> None:
    """Urukan, tanah pasif, telapak, dinding, dan muka air."""
    # Urukan di belakang dinding (di atas tumit dan sampai batas kanan).
    k.poligon(
        [
            (k.x(u.x_belakang), k.y(t.tebal_telapak_m)),
            (k.x(u.x_belakang_atas), k.y(t.tinggi_m)),
            (k.x(u.x_kanan), k.y(u.y_permukaan_kanan)),
            (k.x(u.x_kanan), k.y(0)),
            (k.x(u.l_telapak), k.y(0)),
            (k.x(u.l_telapak), k.y(t.tebal_telapak_m)),
        ],
        pal.tanah,
        "none",
    )
    k.garis(
        k.x(u.x_belakang_atas),
        k.y(t.tinggi_m),
        k.x(u.x_kanan),
        k.y(u.y_permukaan_kanan),
        pal.garis,
        stroke_width="1.2",
    )
    if t.metode_lateral == "geofoam":
        _geofoam(k, t, u, pal)
    if t.tinggi_pasif_m > 0:
        k.poligon(
            [
                (k.x(-kiri_m), k.y(0)),
                (k.x(-kiri_m), k.y(t.tinggi_pasif_m)),
                (k.x(u.x_depan), k.y(t.tinggi_pasif_m)),
                (k.x(u.x_depan), k.y(t.tebal_telapak_m)),
                (k.x(0), k.y(t.tebal_telapak_m)),
                (k.x(0), k.y(0)),
            ],
            pal.tanah,
            "none",
        )
        k.garis(
            k.x(-kiri_m),
            k.y(t.tinggi_pasif_m),
            k.x(u.x_depan),
            k.y(t.tinggi_pasif_m),
            pal.garis,
            stroke_width="1.2",
        )
    # Telapak dan dinding.
    k.poligon(
        [
            (k.x(0), k.y(0)),
            (k.x(u.l_telapak), k.y(0)),
            (k.x(u.l_telapak), k.y(t.tebal_telapak_m)),
            (k.x(u.x_belakang), k.y(t.tebal_telapak_m)),
            (k.x(u.x_belakang_atas), k.y(t.tinggi_m)),
            (k.x(u.x_depan), k.y(t.tinggi_m)),
            (k.x(u.x_depan), k.y(t.tebal_telapak_m)),
            (k.x(0), k.y(t.tebal_telapak_m)),
        ],
        pal.beton,
        pal.garis,
        stroke_width="1.6",
    )
    # Garis dasar.
    k.garis(k.x(-kiri_m), k.y(0), k.x(u.x_kanan), k.y(0), pal.redup, stroke_dasharray="4 3")
    if t.muka_air_m is not None:
        ya = k.y(t.muka_air_m)
        k.garis(
            k.x(u.x_muka(t.muka_air_m)),
            ya,
            k.x(u.x_kanan),
            ya,
            pal.air,
            stroke_width="1.4",
            stroke_dasharray="6 3",
        )
        xa = k.x(u.x_kanan) - 14
        k.poligon([(xa - 6, ya - 10), (xa + 6, ya - 10), (xa, ya - 1)], pal.air, pal.air)


def _geofoam(k: _Kanvas, t: TekananTanah, u: _Ukur, pal: Palet) -> None:
    """Blok EPS bertangga di atas tumit, perkerasan, dan garis galian tanah asli."""
    cot = 1.0 / math.tan(math.radians(t.geofoam_sudut_deg))
    y_eps = t.tinggi_m - t.geofoam_perkerasan_m

    def galian(y: float) -> float:
        return min(u.l_telapak + y * cot, u.x_kanan)

    n = min(max(round((y_eps - t.tebal_telapak_m) / 0.75), 2), 14)
    tebal = (y_eps - t.tebal_telapak_m) / n
    panjang = 2.4  # panjang blok EPS yang lazim
    for i in range(n):
        y1 = t.tebal_telapak_m + i * tebal
        x1, x2 = k.x(u.x_belakang), k.x(galian(y1))
        ya, yb = k.y(y1), k.y(y1 + tebal)
        k.poligon(
            [(x1, ya), (x2, ya), (x2, yb), (x1, yb)], pal.geofoam, pal.redup, stroke_width="0.8"
        )
        # Sambungan tegak antarblok diselang-seling tiap lapis.
        x = u.x_belakang + (panjang if i % 2 == 0 else panjang / 2)
        while x < galian(y1) - 0.3:
            k.garis(k.x(x), ya, k.x(x), yb, pal.redup, stroke_width="0.8")
            x += panjang
    k.poligon(
        [
            (k.x(u.x_belakang), k.y(y_eps)),
            (k.x(u.x_kanan), k.y(y_eps)),
            (k.x(u.x_kanan), k.y(t.tinggi_m)),
            (k.x(u.x_belakang), k.y(t.tinggi_m)),
        ],
        pal.perkerasan,
        pal.garis,
        stroke_width="0.8",
    )
    xg = galian(y_eps)
    k.garis(
        k.x(u.l_telapak),
        k.y(0),
        k.x(xg),
        k.y((xg - u.l_telapak) / cot if cot > 1e-9 else y_eps),
        pal.komponen["tanah_asli"],
        stroke_width="2.2",
    )


def _label_geofoam(k: _Kanvas, t: TekananTanah, u: _Ukur, pal: Palet) -> None:
    """Keterangan metode geofoam: bahan, sudut galian, dan arah P_A."""
    sudut = t.geofoam_sudut_deg
    cot = 1.0 / math.tan(math.radians(sudut))
    y_eps = t.tinggi_m - t.geofoam_perkerasan_m
    warna = pal.komponen["tanah_asli"]

    # Sudut galian di ujung tumit, dari horizontal dasar.
    x0, y0 = k.x(u.l_telapak), k.y(0)
    r = 38.0
    _busur(k, x0, y0, r, 0.0, sudut, pal.teks)
    miring = "tegak" if cot < 1e-6 else f"1V : {angka(cot, 2)}H"
    k.teks(
        x0 + r + 6,
        y0 - 7,
        f"θ galian = {angka_sudut(sudut)}° ({miring})",
        pal.teks,
        11,
        latar=pal.tanah,
    )

    # P_A tanah asli pada H/3, mendatar seperti yang diteruskan ke dinding.
    if sudut > t.phi_deg:
        y_p = t.tinggi_m / 3
        xp = min(k.x(u.l_telapak + y_p * cot), k.x(u.x_kanan) - 60)
        k.panah(xp + 52, k.y(y_p), xp + 2, k.y(y_p), warna, 1.8)
        k.teks(xp + 56, k.y(y_p) + 4, "P_A", pal.teks, 12, latar=pal.tanah)

    # Nama bahan: geofoam di tengah lapis atas, tanah asli di kanan garis galian.
    y_n = t.tebal_telapak_m + 0.72 * (y_eps - t.tebal_telapak_m)
    x_n = (u.x_belakang + min(u.l_telapak + y_n * cot, u.x_kanan)) / 2
    k.teks(k.x(x_n), k.y(y_n) - 2, "Geofoam", pal.teks, 12, "middle", latar=pal.geofoam)
    k.teks(k.x(x_n), k.y(y_n) + 13, "EPS", pal.teks, 12, "middle", latar=pal.geofoam)
    k.teks(
        k.x(u.x_kanan) - 6,
        k.y(0.62 * t.tinggi_m),
        "Tanah asli",
        pal.teks,
        12,
        "end",
        latar=pal.tanah,
    )
    # Tebal perkerasan di dalam penampang, dengan keterangan di atas permukaan.
    k.teks(
        k.x(u.x_belakang) + 4,
        k.y(t.tinggi_m) - 8,
        f"perkerasan {angka(t.geofoam_perkerasan_m, 2)} m",
        pal.teks,
        11,
    )


def _skala(t: TekananTanah, u: _Ukur, lebar_px: float, tinggi_px: float, kiri_m: float) -> float:
    lebar_m = u.x_kanan + kiri_m
    tinggi_m = u.y_permukaan_kanan
    return min(lebar_px / lebar_m, tinggi_px / tinggi_m)


def svg_geometri(t: TekananTanah, pal: Palet = TERANG) -> str:
    """Penampang abutmen berdimensi dari masukan halaman Tekanan Tanah."""
    t = tanah_efektif(t)
    geofoam = t.metode_lateral == "geofoam"
    u = _ukur(t)
    kiri_m = max(0.25 * t.tinggi_m, 1.0) if t.tinggi_pasif_m > 0 else 0.3
    s = _skala(t, u, 470, 300, kiri_m)
    kiri_px = 95.0
    atas_px = 56.0 if geofoam else 40.0
    k = _Kanvas(s, kiri_px + kiri_m * s, atas_px + u.y_permukaan_kanan * s)
    _penampang(k, t, u, pal, kiri_m)

    bawah = k.y(0)
    # Dimensi telapak di bawah dasar.
    yd = bawah + 22
    for i, (a, b, label) in enumerate(
        (
            (0.0, u.x_depan, f"kaki {angka(t.lebar_kaki_m, 2)} m"),
            (u.x_depan, u.x_belakang, f"dinding {angka(t.tebal_dinding_m, 2)} m"),
            (u.x_belakang, u.l_telapak, f"tumit {angka(t.lebar_tumit_m, 2)} m"),
        )
    ):
        if b - a > 0:
            # Label tengah di bawah garis agar tidak bertumpuk dengan tetangganya.
            k.dimensi(k.x(a), yd, k.x(b), yd, label, pal.teks, bawah=i == 1)
    k.dimensi(
        k.x(0), yd + 40, k.x(u.l_telapak), yd + 40, f"telapak {angka(u.l_telapak, 2)} m", pal.teks
    )
    # H di kanan.
    xh = k.x(u.x_kanan) + 26
    k.garis(
        k.x(u.x_belakang_atas),
        k.y(t.tinggi_m),
        xh + 6,
        k.y(t.tinggi_m),
        pal.redup,
        stroke_dasharray="2 3",
    )
    k.dimensi(xh, k.y(0), xh, k.y(t.tinggi_m), f"H = {angka(t.tinggi_m, 2)} m", pal.teks)
    # Tebal telapak di kiri.
    xt = k.x(0) - 18 if t.tinggi_pasif_m <= 0 else k.x(-kiri_m) - 18
    k.dimensi(xt, k.y(0), xt, k.y(t.tebal_telapak_m), f"{angka(t.tebal_telapak_m, 2)} m", pal.teks)
    if t.tinggi_pasif_m > 0:
        xp = xt - 26
        k.dimensi(
            xp,
            k.y(0),
            xp,
            k.y(t.tinggi_pasif_m),
            f"Hp = {angka(t.tinggi_pasif_m, 2)} m",
            pal.komponen["pasif"],
        )
    if t.muka_air_m is not None:
        xw = k.x(u.x_kanan) + 62
        k.dimensi(
            xw, k.y(0), xw, k.y(t.muka_air_m), f"muka air {angka(t.muka_air_m, 2)} m", pal.air
        )
    if geofoam:
        _label_geofoam(k, t, u, pal)
    else:
        _sudut(k, t, u, pal)
    k.teks(
        k.x(u.x_kanan) - 4,
        k.y(u.y_permukaan_kanan) - (24 if geofoam else 8),
        ("tanah asli: " if geofoam else "")
        + f"γ = {angka_gamma(t.gamma_kn_m3)} kN/m³, φ' = {angka_sudut(t.phi_deg)}°",
        pal.teks,
        11,
        "end",
    )
    if t.qs_kpa > 0 or t.beban_hidup != "tidak":
        teks = []
        if t.qs_kpa > 0:
            teks.append(f"q_s = {angka(t.qs_kpa, 1)} kPa")
        if t.beban_hidup != "tidak":
            teks.append("beban lalu lintas")
        k.teks(
            k.x(u.x_belakang) + 4 if geofoam else k.x(u.l_telapak),
            k.y(u.y_permukaan_kanan) - (40 if geofoam else 24),
            " + ".join(teks),
            pal.komponen["beban_hidup"],
            11,
        )

    # Sisipan tampak atas: lebar tinjau B.
    ix, iy = LEBAR_PX - 110, 14
    k.teks(ix, iy + 10, "Tampak atas", pal.redup, 10)
    k.tambah(
        f"<rect x='{ix}' y='{iy + 16}' width='{60}' height='{18}' fill='{pal.beton}' "
        f"stroke='{pal.garis}'/>"
    )
    k.dimensi(ix, iy + 44, ix + 60, iy + 44, f"B = {angka(t.lebar_m, 2)} m", pal.teks, bawah=True)

    tinggi = bawah + 80
    return k.svg(LEBAR_PX, tinggi, "Geometri kepala jembatan dan urukan")


def _busur(k: _Kanvas, x: float, y: float, r: float, a1: float, a2: float, warna: str) -> None:
    """Busur dari sudut a1 ke a2 (derajat, berlawanan jarum jam, sumbu y ke atas)."""
    if abs(a2 - a1) < 0.5:
        return
    p1 = (x + r * math.cos(math.radians(a1)), y - r * math.sin(math.radians(a1)))
    p2 = (x + r * math.cos(math.radians(a2)), y - r * math.sin(math.radians(a2)))
    besar = 1 if abs(a2 - a1) > 180 else 0
    arah = 0 if a2 > a1 else 1
    k.tambah(
        f"<path d='M {p1[0]:.1f} {p1[1]:.1f} A {r} {r} 0 {besar} {arah} {p2[0]:.1f} "
        f"{p2[1]:.1f}' fill='none' stroke='{warna}' stroke-width='0.9'/>"
    )


def _sudut(k: _Kanvas, t: TekananTanah, u: _Ukur, pal: Palet) -> None:
    """Busur beta, theta (Gambar 1) dan arah resultan aktif dengan delta."""
    # beta di puncak muka belakang, antara horizontal dan permukaan urukan.
    xb, yb = k.x(u.x_belakang_atas), k.y(t.tinggi_m)
    r = 34.0
    k.garis(xb, yb, xb + r + 14, yb, pal.redup, stroke_dasharray="2 3")
    _busur(k, xb, yb, r, 0.0, t.beta_deg, pal.teks)
    k.teks(xb + r + 6, yb + 15, f"β = {angka_sudut(t.beta_deg)}°", pal.teks)

    # theta di kaki muka belakang: dari horizontal sisi urukan ke muka belakang.
    x0, y0 = k.x(u.x_belakang), k.y(t.tebal_telapak_m)
    k.garis(x0, y0, x0 + 40, y0, pal.redup, stroke_dasharray="2 3")
    _busur(k, x0, y0, 24.0, 0.0, t.theta_deg, pal.teks)
    tengah = math.radians(t.theta_deg / 2)
    k.teks(
        x0 + 30 * math.cos(tengah) + 4,
        y0 - 30 * math.sin(tengah) + 4,
        f"θ = {angka_sudut(t.theta_deg)}°",
        pal.teks,
    )

    # Resultan aktif P di H/3, miring delta terhadap normal muka belakang.
    y_m = max(t.tinggi_m / 3, t.tebal_telapak_m + 0.15 * (t.tinggi_m - t.tebal_telapak_m))
    qx, qy = k.x(u.x_muka(y_m)), k.y(y_m)
    normal = t.theta_deg - 90.0  # arah normal ke urukan, derajat di atas horizontal
    arah = normal + t.delta_deg
    panjang = 58.0
    nx = qx + panjang * math.cos(math.radians(normal))
    ny = qy - panjang * math.sin(math.radians(normal))
    k.garis(qx, qy, nx, ny, pal.redup, stroke_dasharray="4 3")
    ax = qx + panjang * math.cos(math.radians(arah))
    ay = qy - panjang * math.sin(math.radians(arah))
    warna = pal.komponen["tanah"]
    k.panah(
        ax,
        ay,
        qx + 2 * math.cos(math.radians(arah)),
        qy - 2 * math.sin(math.radians(arah)),
        warna,
        1.8,
    )
    k.teks(ax + 4, ay - 4, "P", warna, 12)
    _busur(k, qx, qy, 40.0, normal, arah, pal.teks)
    tengah = math.radians((normal + arah) / 2)
    k.teks(
        qx + 64 * math.cos(tengah) + 2,
        qy - 64 * math.sin(tengah) + (14 if t.delta_deg < 8 else 4),
        f"δ = {angka_sudut(t.delta_deg)}°",
        pal.teks,
    )


def _nudge(ys: list[float], jarak: float) -> list[float]:
    """Geser posisi label agar tidak bertumpuk (urutan dipertahankan)."""
    urut = sorted(range(len(ys)), key=lambda i: ys[i])
    hasil = list(ys)
    for a, b in itertools.pairwise(urut):
        if hasil[b] - hasil[a] < jarak:
            hasil[b] = hasil[a] + jarak
    return hasil


def _per_b(nilai: float, lebar: float, satuan: str = "kN") -> str:
    """'108,0 kN/m (× B = 1080 kN)': gaya per meter lebar beserta totalnya."""
    return f"{angka(nilai)} {satuan}/m (× B = {angka(nilai * lebar, 0)} {satuan})"


def svg_beban(
    p: Proyek,
    varian: str = "A",
    keadaan: str = "nominal",
    pal: Palet = TERANG,
    hasil: HasilTanah | None = None,
    pisah: bool = False,
    interaktif: bool = False,
    penanda_m: float | None = None,
) -> str:
    """Diagram beban tekanan tanah digambar pada penampang abutmen.

    ``pisah``: resultan dibagi menjadi bagian dinding dan bagian telapak (batas di
    puncak telapak), untuk model dengan dua elemen berbeda.

    ``interaktif``: menyertakan data ``data-probe`` (JSON) dan area tangkap mouse agar
    antarmuka dapat menampilkan nilai pada ketinggian yang ditunjuk. ``penanda_m``:
    garis penanda pada elevasi itu (m dari dasar fondasi). Keduanya tidak dipakai PDF.
    """
    t = tanah_efektif(p.tekanan_tanah)
    hasil = hasil or hitung(p)
    segmen = segmen_lateral(p, keadaan, hasil) if pisah else []
    tf = t.tebal_telapak_m
    lateral = hasil.ambil(varian) or hasil.ambil("A") or hasil.ambil("D")
    pasif = hasil.ambil("P")
    vertikal = hasil.ambil("V")
    if lateral is not None and lateral.varian == "AE":
        # Load case EAE berdiri sendiri: hanya inkremen dinamis di belakang dinding.
        pasif = vertikal = None
    u = _ukur(t)
    kiri_m = max(0.3 * t.tinggi_m, 1.0) if pasif else 0.3

    # Skala tekanan: total diagram belakang maks. ~150 px.
    def maks_p(hv: HasilVarian | None) -> float:
        if hv is None:
            return 0.0
        nilai = []
        for kp in hv.komponen:
            f = hv.faktor_keadaan(keadaan, kp)
            nilai += [abs(pp) * f for _, pp in kp.titik]
        return max(nilai, default=0.0)

    total_bel = _total_tumpuk(lateral, keadaan) if lateral else 0.0
    # Skala tekanan terpisah: diagram belakang maks. ~150 px, pasif maks. ~110 px.
    skala_bel = min(150.0 / max(total_bel, 1e-9), 8.0)
    skala_pas = min(110.0 / max(maks_p(pasif), 1e-9), 8.0)

    s = _skala(t, u, 300, 320, kiri_m)
    kiri_px = 24.0 + (maks_p(pasif) * skala_pas if pasif else 0.0)
    atas_px = 50.0 + (30.0 if vertikal else 0.0)
    k = _Kanvas(s, kiri_px + kiri_m * s, atas_px + u.y_permukaan_kanan * s)
    _penampang(k, t, u, pal, kiri_m)
    judul = (
        f"{KEADAAN[keadaan]}  ·  tekanan kPa, gaya kN/m per meter lebar"
        f"  ·  B = {angka(t.lebar_m, 2)} m"
    )
    if lateral and (
        lateral.varian == "AE" or (lateral.varian == "A" and t.metode_lateral == "koefisien")
    ):
        judul += f"  ·  arah P: {angka_sudut(sudut_resultan(t))}° di bawah horizontal"
    k.teks(10, 18, judul, pal.redup, 11)

    label_resultan: list[tuple[float, str, str, float, float]] = []
    #: Batas bawah teks keterangan, agar legenda tidak menimpanya.
    y_teks_bawah = 0.0
    x_kolom = k.x(u.x_kanan) + 20
    if lateral:
        h = t.tinggi_m

        def xw_di(z: float) -> float:
            return k.x(u.x_muka(h - z))

        zs_semua = sorted(
            {z for kp in lateral.komponen for z, _ in kp.titik}
            | ({h - tf} if pisah or u.x_belakang_atas != u.x_belakang else set())
        )
        offset = dict.fromkeys(zs_semua, 0.0)
        # Beban merata konstan (q_s, beban hidup) digambar menempel ke dinding sebagai
        # persegi; komponen segitiga (tanah, air) ditumpuk di luarnya.
        urutan = sorted(
            lateral.komponen,
            key=lambda kp: 0 if len({round(pp, 9) for _, pp in kp.titik}) == 1 else 1,
        )
        for kp in urutan:
            f = lateral.faktor_keadaan(keadaan, kp)
            warna = pal.komponen[kp.kode]
            titik = [(z, pp * f) for z, pp in kp.titik]
            # Interpolasi komponen di seluruh z patahan agar tumpukan rapi.
            nilai = {z: _p_di(titik, z) for z in zs_semua}
            luar = [(xw_di(z) + offset[z] + nilai[z] * skala_bel, k.y(h - z)) for z in zs_semua]
            dalam = [(xw_di(z) + offset[z], k.y(h - z)) for z in reversed(zs_semua)]
            k.poligon(luar + dalam, warna, warna, fill_opacity="0.28", stroke_width="1.2")
            # Panah beban merata.
            n = 8
            for i in range(n + 1):
                z = t.tinggi_m * i / n
                pz = _p_di(titik, z)
                if pz * skala_bel < 7:
                    continue
                off = _off_di(offset, zs_semua, z) + xw_di(z)
                y = k.y(h - z)
                k.panah(off + pz * skala_bel, y, off + 1, y, warna, 1.0)
            for z in zs_semua:
                offset[z] += nilai[z] * skala_bel
            miring = math.degrees(math.atan2(kp.gaya_v_kn_m, kp.gaya_h_kn_m))
            if pisah:
                for sg in segmen:
                    if sg["varian"] != lateral.varian or sg["kode_komponen"] != kp.kode:
                        continue
                    label_resultan.append(
                        (
                            k.y(sg["lengan_dasar_m"]),
                            f"{kp.label} · {sg['bagian'].lower()}: "
                            f"{_per_b(sg['gaya_kn_m'], t.lebar_m)}"
                            f" @ {angka(sg['lengan_dasar_m'], 2)} m"
                            f" (lokal {angka(sg['lengan_lokal_m'], 2)} m)",
                            warna,
                            k.x(u.x_muka(sg["lengan_dasar_m"])),
                            miring,
                        )
                    )
            else:
                gaya = lateral.nilai(kp, keadaan)
                label_resultan.append(
                    (
                        k.y(kp.lengan_m),
                        f"{kp.label}: {_per_b(gaya, t.lebar_m)} @ {angka(kp.lengan_m, 2)} m",
                        warna,
                        k.x(u.x_muka(kp.lengan_m)),
                        miring,
                    )
                )
        # Nilai total di tepi luar diagram, pada puncak, patahan, dan dasar:
        # tekanan (kPa) dan tekanan x lebar B (beban garis, kN/m).
        tepi_teks = 0.0
        for z in zs_semua:
            total_z = offset[z] / skala_bel
            if total_z <= 0:
                continue
            y = k.y(h - z) + (11 if z == 0 else -3)
            teks_p = f"{angka(total_z)} kPa · {angka(total_z * t.lebar_m)} kN/m"
            x_teks = xw_di(z) + offset[z] + 4
            k.teks(x_teks, y, teks_p, pal.teks, 10)
            tepi_teks = max(tepi_teks, x_teks + 0.56 * 10 * len(teks_p))
        if pisah:
            # Batas elemen dinding / telapak.
            y_batas = k.y(tf)
            x_ujung = max(xw_di(z) + offset[z] for z in zs_semua) if zs_semua else 0.0
            k.garis(
                k.x(0) - 14,
                y_batas,
                x_ujung + 8,
                y_batas,
                pal.teks,
                stroke_dasharray="5 3",
                stroke_width="1",
            )
            k.teks(k.x(0) + 4, y_batas + 11, "puncak telapak", pal.redup, 9)
        x_kolom = max(
            x_kolom,
            max(xw_di(z) + offset[z] for z in zs_semua) + 40 if zs_semua else x_kolom,
            tepi_teks + 14,
        )
        # Resultan: garis penunjuk mendatar dari kolom label, ujung panah 40 px
        # terakhir miring sesuai arah gaya (delta terhadap normal muka belakang).
        ys = _nudge([y for y, *_ in label_resultan], 15)
        for (y_asli, teks, warna, x_muka, miring), y_lbl in zip(label_resultan, ys, strict=True):
            rad = math.radians(miring)
            ekor_x = x_muka + 40 * math.cos(rad)
            ekor_y = y_asli - 40 * math.sin(rad)
            k.garis(x_kolom, ekor_y, ekor_x, ekor_y, warna, stroke_width="1.2")
            k.panah(
                ekor_x, ekor_y, x_muka + 2 * math.cos(rad), y_asli - 2 * math.sin(rad), warna, 1.8
            )
            k.garis(x_kolom, ekor_y, x_kolom + 10, y_lbl - 4, warna, stroke_width="0.8")
            k.teks(x_kolom + 14, y_lbl, teks, warna, 11)
        k.teks(
            x_kolom + 14,
            max(ys, default=k.y(0)) + 22,
            f"Σ {_judul_sigma(lateral)}: {_per_b(lateral.total(keadaan), t.lebar_m)}",
            pal.teks,
            11,
        )
        y_teks_bawah = max(ys, default=k.y(0)) + 38
        k.teks(
            x_kolom + 14,
            y_teks_bawah,
            f"M terhadap dasar: {_per_b(lateral.momen(keadaan), t.lebar_m, 'kNm')}",
            pal.teks,
            11,
        )
        teks_k = f"{lateral.simbol_k} = {angka(lateral.k, 3)}"
        k.teks(
            # Rata kanan ke muka depan, tetapi tidak keluar dari tepi kiri gambar.
            max(k.x(u.x_depan), 4 + 6.5 * len(teks_k)),
            k.y(t.tinggi_m) - 8,
            teks_k,
            pal.teks,
            11,
            "end",
        )
        if lateral.varian == "D" and lateral.catatan and keadaan.startswith("ultimit"):
            k.teks(
                10,
                34,
                "Catatan: tekanan diam umumnya tidak ditinjau pada keadaan ultimit.",
                pal.redup,
                10,
            )

    if pasif:
        kp = pasif.komponen[0]
        f = pasif.faktor_keadaan(keadaan, kp)
        x0 = k.x(0)
        warna = pal.komponen["pasif"]
        titik = [(z, pp * f) for z, pp in kp.titik]
        hp = t.tinggi_pasif_m
        poli = [(x0 - pp * skala_pas, k.y(hp - z)) for z, pp in titik]
        poli += [(x0, k.y(0)), (x0, k.y(hp))]
        k.poligon(poli, warna, warna, fill_opacity="0.28", stroke_width="1.2")
        for i in range(6):
            z = hp * i / 5
            pz = _p_di(titik, z)
            if pz * skala_pas >= 7:
                k.panah(x0 - pz * skala_pas, k.y(hp - z), x0 - 1, k.y(hp - z), warna, 1.0)
        k.teks(
            x0 - titik[-1][1] * skala_pas,
            k.y(0) + 13,
            f"{angka(titik[-1][1])} kPa · {angka(titik[-1][1] * t.lebar_m)} kN/m",
            warna,
            10,
            "middle",
        )
        if pisah:
            baris_pasif = [
                (
                    sg["lengan_dasar_m"],
                    f"Pasif · {sg['bagian'].lower()}: {_per_b(sg['gaya_kn_m'], t.lebar_m)}"
                    f" @ {angka(sg['lengan_dasar_m'], 2)} m"
                    f" (lokal {angka(sg['lengan_lokal_m'], 2)} m)",
                )
                for sg in segmen
                if sg["varian"] == "P"
            ]
        else:
            baris_pasif = [
                (
                    kp.lengan_m,
                    f"Pasif (kp = {angka(pasif.k, 2)}): "
                    f"{_per_b(pasif.nilai(kp, keadaan), t.lebar_m)}"
                    f" @ {angka(kp.lengan_m, 2)} m",
                )
            ]
        for i, (lengan, teks) in enumerate(baris_pasif):
            y = k.y(lengan)
            k.panah(x0 - 34, y, x0 - 2, y, pal.garis, 1.8)
            k.teks(6, k.y(0) + 32 + 16 * i, teks, warna, 11)

    if vertikal:
        kv = vertikal.komponen[0]
        warna = pal.komponen[kv.kode]
        w_tumit = vertikal.nilai(kv, keadaan)
        xv = k.x(kv.lengan_m)
        ya = k.y(u.y_permukaan_kanan) - 24
        k.panah(xv, ya, xv, k.y(t.tebal_telapak_m) - 2, warna, 1.8)
        k.teks(
            xv + 6,
            ya + 2,
            f"W tumit: {_per_b(w_tumit, t.lebar_m)} @ {angka(kv.lengan_m, 2)} m dari ujung kaki",
            warna,
            11,
        )

    # Legenda.
    tampil = []
    if lateral:
        tampil += [kp.kode for kp in lateral.komponen]
    if pasif:
        tampil.append("pasif")
    if vertikal:
        tampil += [kp.kode for kp in vertikal.komponen]
    ly = max(k.y(0) + 56 + (16 if pisah and pasif else 0), y_teks_bawah + 24)
    lx = 10.0
    for kode in tampil:
        warna = pal.komponen[kode]
        label = LABEL_KOMPONEN[kode] + (" (bukan TA)" if kode == "air" else "")
        if lx + 24 + 6.8 * len(label) > LEBAR_PX:
            lx, ly = 10.0, ly + 18
        k.tambah(
            f"<rect x='{lx:.1f}' y='{ly - 9:.1f}' width='12' height='10' fill='{warna}' "
            f"fill-opacity='0.5' stroke='{warna}'/>"
        )
        k.teks(lx + 16, ly, label, pal.teks, 11)
        lx += 24 + 6.8 * len(label)
    lebar = max(LEBAR_PX, k.kanan_teks + 12)
    x_kiri, x_kanan = k.x(-kiri_m), max(x_kolom - 6, k.x(u.x_kanan))
    if penanda_m is not None and 0.0 <= penanda_m <= max(t.tinggi_m, t.tinggi_pasif_m):
        y_pen = k.y(penanda_m)
        k.garis(x_kiri, y_pen, x_kanan, y_pen, pal.teks, stroke_dasharray="6 3", stroke_width="1.4")
        k.tambah(f"<circle cx='{x_kiri:.1f}' cy='{y_pen:.1f}' r='3' fill='{pal.teks}'/>")
        k.teks(x_kiri + 4, y_pen - 4, f"el. {angka(penanda_m, 2)} m", pal.teks, 10)
    ekstra = ""
    if interaktif:
        komponen = []
        for hv, sisi in ((lateral, "belakang"), (pasif, "depan")):
            if hv is None:
                continue
            for kp in hv.komponen:
                f = hv.faktor_keadaan(keadaan, kp)
                komponen.append(
                    {
                        "label": kp.label,
                        "warna": pal.komponen[kp.kode],
                        "sisi": sisi,
                        "titik": [[round(z, 6), round(pp * f, 6)] for z, pp in kp.titik],
                    }
                )
        data = {
            "y0": round(k.y(0), 3),
            "skala": round(k.s, 6),
            "tinggi": t.tinggi_m,
            "tinggi_pasif": t.tinggi_pasif_m if pasif else 0.0,
            "telapak": t.tebal_telapak_m,
            "lebar": t.lebar_m,
            "x_kiri": round(x_kiri, 1),
            "x_kanan": round(x_kanan, 1),
            "komponen": komponen,
        }
        ekstra = f" data-probe={quoteattr(json.dumps(data, ensure_ascii=False))}"
        y_atas = k.y(max(u.y_permukaan_kanan, t.tinggi_m))
        # Garis bantu (digerakkan skrip antarmuka) dan area tangkap mouse transparan.
        k.tambah(
            f"<line class='probe-garis' x1='{x_kiri:.1f}' x2='{x_kanan:.1f}' y1='0' y2='0' "
            f"stroke='{pal.teks}' stroke-width='1' stroke-dasharray='3 3' "
            "visibility='hidden' pointer-events='none'/>"
        )
        k.tambah(
            f"<rect class='probe-area' x='{x_kiri:.1f}' y='{y_atas:.1f}' "
            f"width='{x_kanan - x_kiri:.1f}' height='{k.y(0) - y_atas:.1f}' "
            "fill='transparent' style='cursor:crosshair'/>"
        )
    return k.svg(lebar, ly + 14, "Beban tekanan tanah pada kepala jembatan", ekstra)


def _judul_sigma(hv: HasilVarian) -> str:
    """Nama total di gambar: label Tabel 5 huruf kecil, atau ΔE_AE untuk gempa."""
    return "inkremen dinamis ΔE_AE (EAE)" if hv.varian == "AE" else hv.label.lower()


def _total_tumpuk(hv: HasilVarian, keadaan: str) -> float:
    zs = sorted({z for kp in hv.komponen for z, _ in kp.titik})
    return max(
        (
            sum(_p_di(kp.titik, z) * hv.faktor_keadaan(keadaan, kp) for kp in hv.komponen)
            for z in zs
        ),
        default=0.0,
    )


def _p_di(titik: list[tuple[float, float]] | tuple[tuple[float, float], ...], z: float) -> float:
    for (z1, p1), (z2, p2) in itertools.pairwise(titik):
        if z1 <= z <= z2 and z2 > z1:
            return p1 + (p2 - p1) * (z - z1) / (z2 - z1)
    return 0.0


def _off_di(offset: dict[float, float], zs: list[float], z: float) -> float:
    titik = [(zz, offset[zz]) for zz in zs]
    return _p_di(titik, z)
