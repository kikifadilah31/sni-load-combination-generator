"""Ilustrasi beban gempa sebagai SVG untuk lembar hitung: arah gempa dan respons spektra."""

from __future__ import annotations

import math

from core.loads.spektrum import (
    kurva,
    parameter_spektrum,
    pembagi_konstruksi,
    skala_vertikal_konstruksi,
)
from core.models import SpektrumSNI2833
from report.angin_svg import langkah_sumbu
from report.tanah_svg import FONT, LEBAR_PX, TERANG, Palet, _Kanvas, angka, angka_sudut

WARNA_X = "#1c7ed6"
WARNA_Y = "#e8590c"
WARNA_KONSTRUKSI = "#2f9e44"
WARNA_VERTIKAL = "#7048e8"
#: Sudut serang yang masih terbaca bila digambar bersama.
MAKS_SUDUT = 4


def svg_arah_gempa(sudut_deg: list[float], pal: Palet = TERANG) -> str:
    """Denah jembatan dengan arah E_X (theta) dan E_Y (theta + 90) tiap sudut serang."""
    k = _Kanvas(1.0, 0.0, 0.0)
    arah_semua = [s + tambah for s in sudut_deg[:MAKS_SUDUT] for tambah in (0.0, 90.0)]
    r = 112.0
    # Ruang di atas dan di bawah sumbu mengikuti panah yang benar-benar digambar.
    naik_maks = max(0.0, *(r * math.sin(math.radians(a)) for a in arah_semua))
    turun_maks = max(0.0, *(-r * math.sin(math.radians(a)) for a in arah_semua))
    cx, cy = LEBAR_PX / 2, max(naik_maks, 40.0) + 60.0
    tinggi = cy + max(turun_maks + 12.0, 26.0) + 24.0
    k.teks(24, 24, "Denah arah gempa", pal.teks, 13)
    k.poligon(
        [(cx - 230, cy - 26), (cx + 230, cy - 26), (cx + 230, cy + 26), (cx - 230, cy + 26)],
        pal.beton,
        pal.garis,
        stroke_width="1.2",
        fill_opacity="0.6",
    )
    k.garis(cx - 300, cy, cx + 262, cy, pal.garis, stroke_width="1", stroke_dasharray="10 4 2 4")
    k.panah(cx + 262, cy, cx + 296, cy, pal.garis, 1.0)
    k.teks(cx + 302, cy + 4, "sumbu X", pal.teks, 11)
    for s in sudut_deg[:MAKS_SUDUT]:
        for nama, arah, warna in (("E_X", s, WARNA_X), ("E_Y", s + 90, WARNA_Y)):
            rad = math.radians(arah)
            ux, uy = math.cos(rad), -math.sin(rad)
            k.panah(cx, cy, cx + r * ux, cy + r * uy, warna, 2.2)
            jangkar = "middle" if abs(ux) < 0.3 else "start" if ux > 0 else "end"
            # Label di luar ujung panah; yang mendatar digeser ke atas sumbu.
            naik = -8 if abs(uy) < 0.1 else 4
            sumbu = nama.removeprefix("E_")
            k.teks(
                cx + (r + 8) * ux,
                cy + (r + 12) * uy + naik,
                f"E{sumbu} {angka_sudut(arah % 360)}°",
                warna,
                12,
                jangkar,
                latar="#ffffff",
            )
    if len(sudut_deg) > MAKS_SUDUT:
        k.teks(
            24,
            tinggi - 8,
            f"Digambar {MAKS_SUDUT} dari {len(sudut_deg)} sudut serang.",
            pal.redup,
            11,
        )
    lebar = max(float(LEBAR_PX), k.kanan_teks + 12)
    return k.svg(lebar, tinggi, "Arah gempa pada denah jembatan", f" {FONT}")


def svg_spektrum(
    sp: SpektrumSNI2833,
    konstruksi: bool = False,
    vertikal: bool = False,
    pal: Palet = TERANG,
) -> str:
    """Kurva C_sm terhadap T dengan penanda T_0 dan T_s."""
    kiri, kanan, atas, tinggi = 58.0, LEBAR_PX - 18.0, 62.0, 210.0
    dasar = atas + tinggi
    k = _Kanvas(1.0, 0.0, 0.0)
    par = parameter_spektrum(sp)
    seri = [("rencana", kurva(sp), WARNA_X, "")]
    if konstruksi:
        seri.append(
            ("saat konstruksi", kurva(sp, 1.0 / pembagi_konstruksi()), WARNA_KONSTRUKSI, "7 4")
        )
    if vertikal:
        seri.append(
            ("vertikal konstruksi", kurva(sp, skala_vertikal_konstruksi()), WARNA_VERTIKAL, "2 3")
        )
    terbesar = max(par.s_ds, par.a_s)
    jarak = langkah_sumbu(terbesar)
    puncak = math.ceil(terbesar / jarak - 1e-9) * jarak

    def px(t: float) -> float:
        return kiri + t / sp.t_maks * (kanan - kiri)

    def py(c: float) -> float:
        return dasar - c / puncak * tinggi

    for j in range(round(puncak / jarak) + 1):
        y = py(j * jarak)
        k.garis(kiri, y, kanan, y, "#dee2e6", stroke_width="0.8")
        k.teks(kiri - 6, y + 4, angka(j * jarak, 2), pal.redup, 10, "end")
    k.teks(24, 22, "Csm (g)", pal.teks, 12)
    x = 110.0
    for nama, _, warna, putus in seri:
        gaya = {"stroke_dasharray": putus} if putus else {}
        k.garis(x, 18, x + 22, 18, warna, stroke_width="2", **gaya)
        k.teks(x + 28, 22, nama, pal.teks, 11)
        x += 50 + 6.5 * len(nama)
    # Label T0 di kiri dan Ts di kanan garisnya, sehingga tidak berimpit saat berdekatan.
    for t, nama, jangkar, geser in ((par.t_0, "T0", "end", 14), (par.t_s, "Ts", "start", -4)):
        if t > sp.t_maks:
            continue
        k.garis(px(t), atas - 8, px(t), dasar, pal.redup, stroke_width="1", stroke_dasharray="3 3")
        k.teks(px(t) + geser, atas - 13, f"{nama} = {angka(t, 3)}", pal.teks, 11, jangkar)
    for _, titik, warna, putus in seri:
        isi = " ".join(f"{px(t):.1f},{py(c):.1f}" for t, c in titik)
        gaya_garis = f" stroke-dasharray='{putus}'" if putus else ""
        k.tambah(
            f"<polyline points='{isi}' fill='none' stroke='{warna}' stroke-width='2'{gaya_garis}/>"
        )
    k.garis(kiri, dasar, kanan, dasar, pal.garis, stroke_width="1.2")
    jarak_t = langkah_sumbu(sp.t_maks, 8)
    for j in range(math.floor(sp.t_maks / jarak_t + 1e-9) + 1):
        t = j * jarak_t
        k.garis(px(t), dasar, px(t), dasar + 5, pal.garis, stroke_width="1")
        k.teks(px(t), dasar + 18, angka(t, 0 if jarak_t >= 1 else 1), pal.redup, 10, "middle")
    k.teks((kiri + kanan) / 2, dasar + 36, "Periode T (detik)", pal.teks, 11, "middle")
    return k.svg(LEBAR_PX, dasar + 46, "Respons spektra rencana", f" {FONT}")
