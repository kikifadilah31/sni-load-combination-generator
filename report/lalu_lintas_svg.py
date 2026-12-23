"""Ilustrasi beban lalu lintas sebagai SVG untuk lembar hitung: pola pembebanan dan truk "T"."""

from __future__ import annotations

from core.loads.lalu_lintas import Gandar
from core.loads.lane_d import HasilPola
from report.tanah_svg import FONT, LEBAR_PX, TERANG, Palet, _Kanvas, angka

WARNA_BTR = "#1c7ed6"
WARNA_BGT = "#e8590c"
#: Pola yang masih terbaca dalam satu gambar.
MAKS_POLA = 12


def svg_pola(
    bentang_m: list[float], hasil: list[HasilPola], rasio_bgt: float, pal: Palet = TERANG
) -> str:
    """Bentang yang dibebani BTR dan letak BGT pada tiap pola."""
    kiri, kanan, tinggi_baris = 74.0, LEBAR_PX - 178.0, 46.0
    total = sum(bentang_m)
    k = _Kanvas(1.0, 0.0, 0.0)
    tepi = [0.0]
    for panjang in bentang_m:
        tepi.append(tepi[-1] + panjang)

    def px(x: float) -> float:
        return kiri + x / total * (kanan - kiri)

    k.poligon(
        [(kiri, 12), (kiri + 22, 12), (kiri + 22, 22), (kiri, 22)],
        WARNA_BTR,
        WARNA_BTR,
        fill_opacity="0.35",
    )
    k.teks(kiri + 28, 21, "BTR", pal.teks, 11)
    k.panah(kiri + 82, 8, kiri + 82, 25, WARNA_BGT, 1.8)
    k.teks(kiri + 92, 21, "BGT", pal.teks, 11)
    # Label bentang dilewati bila terlalu rapat untuk dibaca.
    for i, panjang in enumerate(bentang_m):
        a, b = px(tepi[i]), px(tepi[i + 1])
        if b - a >= 48:
            k.teks((a + b) / 2, 44, f"B{i + 1}, {angka(panjang, 1)} m", pal.redup, 11, "middle")
        elif b - a >= 16:
            k.teks((a + b) / 2, 44, str(i + 1), pal.redup, 10, "middle")
    y = 44.0
    for h in hasil[:MAKS_POLA]:
        y += tinggi_baris
        k.teks(16, y + 4, h.pola, pal.teks, 12)
        for b in h.bentang_terbeban:
            x1, x2 = px(tepi[b - 1]), px(tepi[b])
            k.poligon(
                [(x1, y - 12), (x2, y - 12), (x2, y - 2), (x1, y - 2)],
                WARNA_BTR,
                WARNA_BTR,
                fill_opacity="0.35",
                stroke_width="0.8",
            )
            x = x1 + rasio_bgt * (x2 - x1)
            k.panah(x, y - 28, x, y - 2, WARNA_BGT, 1.8)
        k.garis(kiri, y, kanan, y, pal.garis, stroke_width="2")
        for x_m in tepi:
            x = px(x_m)
            k.poligon([(x, y + 1), (x - 4, y + 8), (x + 4, y + 8)], pal.beton, pal.garis)
        k.teks(kanan + 14, y - 5, f"L = {angka(h.l_terbeban_m, 2)} m", pal.teks, 11)
        k.teks(kanan + 14, y + 9, f"q = {angka(h.q_kpa, 3)} kPa", pal.redup, 11)
    if len(hasil) > MAKS_POLA:
        y += 28
        k.teks(16, y, f"Digambar {MAKS_POLA} dari {len(hasil)} pola.", pal.redup, 11)
    return k.svg(LEBAR_PX, y + 20, "Pola pembebanan BTR dan BGT", f" {FONT}")


def svg_truk(
    gandar: list[Gandar],
    jarak_depan_m: float,
    jarak_belakang_m: tuple[float, float],
    jarak_roda_m: float,
    pal: Palet = TERANG,
) -> str:
    """Beban gandar truk "T" dilihat dari samping dan dari belakang."""
    k = _Kanvas(1.0, 0.0, 0.0)
    y = 132.0
    # Jarak belakang digambar pada nilai tengah karena besarnya dapat berubah.
    skala = 330.0 / (jarak_depan_m + sum(jarak_belakang_m) / 2)
    x = [70.0, 70.0 + jarak_depan_m * skala, 400.0]
    k.teks(24, 22, "Arah memanjang", pal.teks, 12)
    k.garis(36, y, 440, y, pal.garis, stroke_width="2")
    for posisi, g in zip(x, gandar, strict=True):
        k.panah(posisi, y - 62, posisi, y - 2, WARNA_BGT, 2.4)
        k.teks(posisi, y - 68, f"{angka(g.berat_kn, 0)} kN", pal.teks, 12, "middle")
    k.dimensi(x[0], y + 20, x[1], y + 20, f"{angka(jarak_depan_m, 0)} m", pal.redup, bawah=True)
    rentang = f"{angka(jarak_belakang_m[0], 0)} - {angka(jarak_belakang_m[1], 0)} m"
    k.dimensi(x[1], y + 20, x[2], y + 20, rentang, pal.redup, bawah=True)
    k.teks(500, 22, "Arah melintang", pal.teks, 12)
    k.garis(510, y, 720, y, pal.garis, stroke_width="2")
    for posisi in (565.0, 665.0):
        k.panah(posisi, y - 62, posisi, y - 2, WARNA_BGT, 2.4)
        k.teks(posisi, y - 68, "P gandar / 2", pal.teks, 11, "middle")
    k.dimensi(565, y + 20, 665, y + 20, f"{angka(jarak_roda_m, 2)} m", pal.redup, bawah=True)
    return k.svg(LEBAR_PX, y + 52, "Beban truk T", f" {FONT}")
