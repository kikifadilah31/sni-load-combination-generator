"""Ilustrasi potongan melintang lantai jembatan sebagai SVG.

Menggambar lebar bersih yang dibagi menjadi lajur rencana (Tabel 11 atau
override), trotoar di kedua sisi, median simbolis, dan garis ukur lebar total,
lebar bersih, serta lebar terbeban B. Setiap bagian membawa ``data-tip``
(tooltip di antarmuka) dan ``<title>`` (cadangan bawaan peramban).

Skala mendatar mengikuti lebar masukan; tebal pelat dan tinggi trotoar hanya
simbolis (piksel tetap).
"""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from core.models import Geometri
from report.tanah_svg import FONT, LEBAR_PX, TERANG, Palet, _Kanvas, angka

#: Warna garis B bila lebih lebar dari lebar bersih.
PERINGATAN = "#e03131"

_TEPI_PX = 50.0
_TEBAL_PELAT_PX = 18.0
_TINGGI_TROTOAR_PX = 12.0


def _m(x: float) -> str:
    return f"{angka(x, 2)} m"


def _grup(k: _Kanvas, tip: str, kelas: str = "tip") -> None:
    """Buka grup bertooltip; tutup dengan :func:`_tutup`."""
    k.tambah(f"<g class={quoteattr(kelas)} data-tip={quoteattr(tip)}><title>{escape(tip)}</title>")


def _tutup(k: _Kanvas) -> None:
    k.tambah("</g>")


def svg_potongan_melintang(
    g: Geometri,
    n_lajur: int,
    keterangan: str,
    pal: Palet = TERANG,
    override: bool = False,
) -> str:
    """Potongan melintang lantai: trotoar, lajur rencana, median, dan garis ukur."""
    bersih = g.lebar_bersih_m
    trotoar = max(0.0, g.lebar_trotoar_m)
    total = bersih + 2 * trotoar
    b = g.lebar_terbeban_m
    lebar_gambar = max(total, b)
    skala = (LEBAR_PX - 2 * _TEPI_PX) / lebar_gambar
    # x = 0 di tepi kiri lantai; gambar dipusatkan bila B lebih lebar dari lantai.
    x0 = _TEPI_PX + (lebar_gambar - total) / 2 * skala
    y_jalan = 150.0
    k = _Kanvas(skala, x0, y_jalan)

    sumber = "override" if override else "Tabel 11"
    judul = f"Potongan melintang lantai - {sumber}: {keterangan}, n = {n_lajur} lajur"
    k.teks(_TEPI_PX, 22, judul, pal.teks, 13)

    # -- pelat lantai --------------------------------------------------------
    _grup(k, f"Pelat lantai, lebar total {_m(total)} (bersih + 2 x trotoar)")
    k.poligon(
        [
            (k.x(0), y_jalan),
            (k.x(total), y_jalan),
            (k.x(total), y_jalan + _TEBAL_PELAT_PX),
            (k.x(0), y_jalan + _TEBAL_PELAT_PX),
        ],
        pal.beton,
        pal.garis,
        stroke_width="1",
    )
    _tutup(k)

    # -- trotoar -------------------------------------------------------------
    if trotoar > 0:
        for sisi, xa in (("kiri", 0.0), ("kanan", trotoar + bersih)):
            _grup(k, f"Trotoar {sisi} {_m(trotoar)} (tidak termasuk lebar bersih)")
            k.poligon(
                [
                    (k.x(xa), y_jalan),
                    (k.x(xa + trotoar), y_jalan),
                    (k.x(xa + trotoar), y_jalan - _TINGGI_TROTOAR_PX),
                    (k.x(xa), y_jalan - _TINGGI_TROTOAR_PX),
                ],
                pal.redup,
                pal.garis,
                stroke_width="1",
                fill_opacity="0.55",
            )
            k.teks(
                k.x(xa + trotoar / 2),
                y_jalan - _TINGGI_TROTOAR_PX - 5,
                "trotoar",
                pal.redup,
                10,
                "middle",
            )
            _tutup(k)

    # -- lajur ---------------------------------------------------------------
    n = max(1, n_lajur)
    w = bersih / n
    for i in range(n):
        xa = trotoar + i * w
        _grup(
            k,
            f"Lajur {i + 1} dari {n}, lebar {_m(w)} (lebar bersih {_m(bersih)} / {n})",
        )
        k.poligon(
            [
                (k.x(xa), y_jalan),
                (k.x(xa + w), y_jalan),
                (k.x(xa + w), y_jalan - 34),
                (k.x(xa), y_jalan - 34),
            ],
            pal.komponen["air"],
            "none",
            fill_opacity="0.10" if i % 2 else "0.18",
        )
        lebar_px = w * skala
        label = f"Lajur {i + 1}" if lebar_px >= 58 else str(i + 1)
        k.teks(k.x(xa + w / 2), y_jalan - 18, label, pal.teks, 11, "middle")
        if lebar_px >= 58:
            k.teks(k.x(xa + w / 2), y_jalan - 5, _m(w), pal.redup, 10, "middle")
        _tutup(k)
    for i in range(1, n):
        xg = k.x(trotoar + i * w)
        k.garis(xg, y_jalan - 34, xg, y_jalan, pal.garis, stroke_dasharray="6 4")
    for xa in (trotoar, trotoar + bersih):  # kerb
        k.garis(k.x(xa), y_jalan - 36, k.x(xa), y_jalan, pal.garis, stroke_width="1.6")

    # -- median --------------------------------------------------------------
    if g.median:
        xm = k.x(trotoar + bersih / 2)
        _grup(k, "Median (simbolis): jumlah lajur memakai Tabel 11 dengan median")
        k.poligon(
            [(xm - 4, y_jalan), (xm + 4, y_jalan), (xm + 4, y_jalan - 40), (xm - 4, y_jalan - 40)],
            pal.komponen["pasif"],
            pal.garis,
            stroke_width="0.8",
        )
        k.teks(xm, y_jalan - 44, "median", pal.komponen["pasif"], 10, "middle")
        _tutup(k)

    # -- garis ukur ----------------------------------------------------------
    y_ukur = y_jalan + _TEBAL_PELAT_PX + 22
    _grup(k, f"Lebar bersih {_m(bersih)}: dasar jumlah lajur Tabel 11")
    k.dimensi(k.x(trotoar), y_ukur, k.x(trotoar + bersih), y_ukur, f"bersih {_m(bersih)}", pal.teks)
    _tutup(k)
    y_ukur += 26
    if trotoar > 0:
        _grup(k, f"Lebar total lantai {_m(total)} = {_m(bersih)} + 2 x {_m(trotoar)}")
        k.dimensi(k.x(0), y_ukur, k.x(total), y_ukur, f"total {_m(total)}", pal.redup)
        _tutup(k)
        y_ukur += 26

    lebih = b > bersih + 1e-9
    warna_b = PERINGATAN if lebih else pal.komponen["beban_hidup"]
    tip_b = f"B = {_m(b)}: lebar terbeban untuk BTR (q x B) dan BGT (p x B)"
    if lebih:
        tip_b += f"; lebih lebar dari lebar bersih {_m(bersih)}"
    _grup(k, tip_b, "tip peringatan" if lebih else "tip")
    xb = trotoar + bersih / 2 - b / 2
    k.dimensi(k.x(xb), y_ukur, k.x(xb + b), y_ukur, f"B = {_m(b)}", warna_b)
    _tutup(k)
    y_ukur += 18
    if lebih:
        k.teks(_TEPI_PX, y_ukur + 4, "B lebih lebar dari lebar bersih", PERINGATAN, 11)
        y_ukur += 16

    lebar = max(float(LEBAR_PX), k.kanan_teks + 12)
    return k.svg(lebar, y_ukur + 8, judul, f" class='potongan-melintang' {FONT}")
