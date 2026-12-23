"""Ilustrasi beban angin sebagai SVG untuk lembar hitung.

- :func:`svg_angin` - potongan melintang skematis: bidang setinggi H yang terkena
  tekanan P_D, angin pada kendaraan 1,8 m di atas lantai, dan elevasi Z;
- :func:`svg_profil_angin` - tinggi bidang angin dan beban garis sepanjang jembatan
  bila tinggi diambil dari penampang model.
"""

from __future__ import annotations

import math
from itertools import pairwise

from core.loads.angin import ProfilAngin
from report.tanah_svg import FONT, LEBAR_PX, TERANG, Palet, _Kanvas, angka

WARNA_EWS = "#1c7ed6"
WARNA_EWL = "#e8590c"
WARNA_EWK = "#2f9e44"
WARNA_H = "#7048e8"


def svg_angin(
    lebar_m: float,
    h_m: float | None,
    h_barrier_m: float | None,
    z_m: float,
    pd_kpa: float | None,
    ewl_kn_m: float | None,
    lengan_ewl_m: float = 1.8,
    pal: Palet = TERANG,
) -> str:
    """Potongan melintang skematis dengan beban angin yang aktif.

    ``h_m`` None: tinggi belum diisi, bidang digambar tanpa angka. ``h_barrier_m`` None:
    tinggi barrier tidak diketahui (sudah termasuk H manual), digambar simbolis.
    """
    tinggi = h_m or 3.0
    barrier = min(1.0, 0.25 * tinggi) if h_barrier_m is None else min(h_barrier_m, 0.6 * tinggi)
    box = tinggi - barrier
    atas = max(barrier, 2.6 if ewl_kn_m is not None else 0.0, lengan_ewl_m + 0.4)
    s = min(400.0 / lebar_m, 190.0 / tinggi, 120.0 / atas)
    # y = 0 di permukaan lantai; x = 0 di tepi kiri lantai.
    k = _Kanvas(s, (LEBAR_PX - lebar_m * s) / 2, 52.0 + atas * s)
    kiri, kanan = k.x(0), k.x(lebar_m)
    y_lantai, y_bawah = k.y(0), k.y(-box)
    y_tanah = y_bawah + 92

    k.teks(24, 24, "Potongan melintang skematis", pal.teks, 13)

    # -- pilar dan muka tanah --------------------------------------------------
    tengah = (kiri + kanan) / 2
    setengah = min(26.0, 0.1 * lebar_m * s)
    k.poligon(
        [
            (tengah - setengah, y_bawah),
            (tengah + setengah, y_bawah),
            (tengah + setengah, y_tanah),
            (tengah - setengah, y_tanah),
        ],
        "#e9ecef",
        pal.garis,
        stroke_width="1",
    )
    k.garis(24, y_tanah, LEBAR_PX - 24, y_tanah, pal.garis, stroke_width="1.4")
    k.teks(28, y_tanah + 15, "muka tanah atau air", pal.redup, 11)

    # -- struktur atas ---------------------------------------------------------
    pelat = min(0.16 * box, 0.35)
    k.poligon(
        [
            (k.x(0), k.y(0)),
            (k.x(lebar_m), k.y(0)),
            (k.x(lebar_m), k.y(-pelat)),
            (k.x(0.8 * lebar_m), k.y(-pelat)),
            (k.x(0.72 * lebar_m), k.y(-box)),
            (k.x(0.28 * lebar_m), k.y(-box)),
            (k.x(0.2 * lebar_m), k.y(-pelat)),
            (k.x(0), k.y(-pelat)),
        ],
        pal.beton,
        pal.garis,
        stroke_width="1.2",
    )
    if barrier > 0:
        tebal = min(0.35, 0.05 * lebar_m)
        for xa in (0.0, lebar_m - tebal):
            k.poligon(
                [
                    (k.x(xa), k.y(0)),
                    (k.x(xa + tebal), k.y(0)),
                    (k.x(xa + tebal), k.y(barrier)),
                    (k.x(xa), k.y(barrier)),
                ],
                pal.beton,
                pal.garis,
                stroke_width="1",
            )

    # -- angin pada struktur ---------------------------------------------------
    y_atas = k.y(barrier)
    if pd_kpa is not None:
        n = max(3, min(7, round((y_bawah - y_atas) / 24)))
        x_awal = kiri - 78
        k.poligon(
            [(x_awal, y_atas), (kiri - 4, y_atas), (kiri - 4, y_bawah), (x_awal, y_bawah)],
            WARNA_EWS,
            WARNA_EWS,
            fill_opacity="0.10",
            stroke_width="0.8",
        )
        for i in range(n):
            y = y_atas + (i + 0.5) * (y_bawah - y_atas) / n
            k.panah(x_awal, y, kiri - 5, y, WARNA_EWS)
        k.teks(x_awal, y_bawah + 17, "EWS, sudut serang 0°", WARNA_EWS, 11)
        k.teks(x_awal, y_bawah + 32, f"tekanan {angka(pd_kpa, 3)} kPa", WARNA_EWS, 11)

    x_h = kanan + 40
    for y in (y_atas, y_bawah):
        k.garis(kanan + 6, y, x_h + 6, y, pal.redup, stroke_width="0.8", stroke_dasharray="4 3")
    label_h = f"H = {angka(h_m, 2)} m" if h_m else "H belum diisi"
    k.dimensi(x_h, y_atas, x_h, y_bawah, "", pal.teks)
    k.teks(x_h + 8, (y_atas + y_bawah) / 2 + 4, label_h, pal.teks, 12)

    # -- angin pada kendaraan --------------------------------------------------
    if ewl_kn_m is not None:
        lebar_truk = min(2.5, 0.3 * lebar_m)
        xa = 0.5 * lebar_m - lebar_truk / 2
        k.poligon(
            [
                (k.x(xa), k.y(0.35)),
                (k.x(xa + lebar_truk), k.y(0.35)),
                (k.x(xa + lebar_truk), k.y(2.6)),
                (k.x(xa), k.y(2.6)),
            ],
            "#ffe8cc",
            WARNA_EWL,
            stroke_width="1.2",
        )
        for x in (xa + 0.12 * lebar_truk, xa + 0.68 * lebar_truk):
            k.poligon(
                [
                    (k.x(x), k.y(0)),
                    (k.x(x + 0.2 * lebar_truk), k.y(0)),
                    (k.x(x + 0.2 * lebar_truk), k.y(0.35)),
                    (k.x(x), k.y(0.35)),
                ],
                pal.garis,
                pal.garis,
            )
        y_w = k.y(lengan_ewl_m)
        k.panah(k.x(xa) - 70, y_w, k.x(xa) - 2, y_w, WARNA_EWL, 2.2)
        k.teks(k.x(xa) - 76, y_w + 4, f"EWL {angka(ewl_kn_m, 2)} kN/m", WARNA_EWL, 11, "end")
        x_l = k.x(xa + lebar_truk) + 16
        k.garis(k.x(xa + lebar_truk), y_w, x_l + 6, y_w, pal.redup, stroke_width="0.8")
        k.dimensi(x_l, y_w, x_l, y_lantai, "", pal.teks)
        k.teks(x_l + 7, (y_w + y_lantai) / 2 + 4, f"{angka(lengan_ewl_m, 2)} m", pal.teks, 11)

    # -- elevasi ---------------------------------------------------------------
    x_z = tengah + setengah + 34
    k.garis(x_z, y_bawah + 8, x_z, y_tanah - 1, pal.teks, stroke_width="0.9")
    k.panah(x_z, y_bawah + 30, x_z, y_bawah + 5, pal.teks, 0.9)
    k.panah(x_z, y_tanah - 26, x_z, y_tanah - 1, pal.teks, 0.9)
    k.teks(
        x_z + 8, (y_bawah + y_tanah) / 2 + 4, f"Z = {angka(z_m, 2)} m (tidak berskala)", pal.teks
    )

    lebar = max(float(LEBAR_PX), k.kanan_teks + 12)
    return k.svg(lebar, y_tanah + 26, "Beban angin pada struktur atas", f" {FONT}")


def _langkah_sumbu(maks: float, banyak: int = 5) -> float:
    """Jarak garis bantu 1 / 2 / 5 x 10^n."""
    kasar = maks / banyak
    dasar: float = 10.0 ** math.floor(math.log10(kasar))
    return next(f * dasar for f in (1, 2, 5, 10) if f * dasar >= kasar - 1e-12)


def svg_profil_angin(profil: ProfilAngin, ews: bool = True, pal: Palet = TERANG) -> str:
    """Dua panel dengan sumbu x yang sama: H (m) di atas, w (kN/m) di bawah."""
    kiri, kanan, tinggi_panel = 58.0, LEBAR_PX - 18.0, 130.0
    k = _Kanvas(1.0, 0.0, 0.0)
    panjang = profil.panjang_m

    def px(x: float) -> float:
        return kiri + x / panjang * (kanan - kiri)

    beban = [("w EWS", profil.w, WARNA_EWS, "")] if ews else []
    if profil.w_konstruksi:
        beban.append(("w EWK", profil.w_konstruksi, WARNA_EWK, "6 4"))
    panel: list[tuple[str, list[tuple[str, tuple[float, ...], str, str]], float | None]] = [
        ("H (m)", [("H", profil.h, WARNA_H, "")], None)
    ]
    if beban:
        panel.append(("w (kN/m)", beban, profil.minimum_kn_m))

    dasar = 0.0
    for i, (judul, seri, minimum) in enumerate(panel):
        atas = 44.0 + i * (tinggi_panel + 44.0)
        dasar = atas + tinggi_panel
        nilai = [v for _, data, _, _ in seri for v in data] + ([minimum] if minimum else [])
        jarak = _langkah_sumbu(max(nilai))
        puncak = math.ceil(max(nilai) / jarak - 1e-9) * jarak

        def py(v: float, dasar: float = dasar, puncak: float = puncak) -> float:
            return dasar - v / puncak * tinggi_panel

        for j in range(round(puncak / jarak) + 1):
            y = py(j * jarak)
            k.garis(kiri, y, kanan, y, "#dee2e6", stroke_width="0.8")
            k.teks(kiri - 6, y + 4, angka(j * jarak, 0 if jarak >= 1 else 1), pal.redup, 10, "end")
        k.teks(kiri, atas - 18, judul, pal.teks, 12)
        for batas in profil.batas_bentang:
            k.garis(
                px(batas),
                atas,
                px(batas),
                dasar,
                pal.garis,
                stroke_width="1",
                stroke_dasharray="5 4",
            )
        if minimum:
            k.garis(
                kiri,
                py(minimum),
                kanan,
                py(minimum),
                "#e03131",
                stroke_width="1.1",
                stroke_dasharray="2 3",
            )
        x_legenda = kiri + 90
        legenda = [(nama, warna, putus) for nama, _, warna, putus in seri] if minimum else []
        if minimum:
            legenda.append((f"minimum {angka(minimum, 1)} kN/m", "#e03131", "2 3"))
        for nama, warna, putus in legenda:
            gaya = {"stroke_dasharray": putus} if putus else {}
            k.garis(
                x_legenda, atas - 22, x_legenda + 22, atas - 22, warna, stroke_width="2", **gaya
            )
            k.teks(x_legenda + 28, atas - 18, nama, pal.teks, 11)
            x_legenda += 50 + 6.5 * len(nama)
        for _, data, warna, putus in seri:
            titik = " ".join(
                f"{px(x):.1f},{py(v):.1f}" for x, v in zip(profil.x, data, strict=True)
            )
            gaya_garis = f" stroke-dasharray='{putus}'" if putus else ""
            k.tambah(
                f"<polyline points='{titik}' fill='none' stroke='{warna}' "
                f"stroke-width='1.8'{gaya_garis}/>"
            )
        k.garis(kiri, dasar, kanan, dasar, pal.garis, stroke_width="1.2")
        if i == 0:
            tepi = (0.0, *profil.batas_bentang, panjang)
            for nomor, (a, b) in enumerate(pairwise(tepi), start=1):
                k.teks((px(a) + px(b)) / 2, atas - 5, f"B{nomor}", pal.redup, 11, "middle")

    jarak = _langkah_sumbu(panjang, 8)
    for j in range(math.floor(panjang / jarak + 1e-9) + 1):
        k.garis(px(j * jarak), dasar, px(j * jarak), dasar + 5, pal.garis, stroke_width="1")
        k.teks(px(j * jarak), dasar + 18, angka(j * jarak, 0), pal.redup, 10, "middle")
    k.teks((kiri + kanan) / 2, dasar + 36, "Jarak dari awal jembatan (m)", pal.teks, 11, "middle")
    return k.svg(LEBAR_PX, dasar + 46, "Profil beban angin sepanjang jembatan", f" {FONT}")
