"""Grafik profil beban angin sepanjang jembatan (mode tinggi dari penampang).

Dipakai bagian 4c laporan PDF (antarmuka menggambar ulang grafik yang sama
secara interaktif dengan ECharts, lihat ``ui_nicegui.grafik``). Dua panel
berbagi sumbu x - tinggi bidang angin H di atas, beban EWS lateral sudut 0 di
bawah - dengan batas bentang sebagai garis putus-putus, sehingga bentuk beban
trapezoidal di sekitar pilar dapat diperiksa sekilas.
"""

from __future__ import annotations

import io
from itertools import pairwise

from core.loads.angin import ProfilAngin
from report.grafik import _matplotlib

#: Resolusi bawaan: tajam di layar HiDPI dan di cetak A4.
DPI = 150
WARNA = "#1a1a1a"
#: Warna garis data; netral terhadap tema terang maupun gelap.
WARNA_H = "#4c78a8"
WARNA_W = "#e45756"
WARNA_K = "#54a24b"


def png_profil_angin(
    profil: ProfilAngin,
    warna: str = WARNA,
    dpi: int = DPI,
    lebar_in: float = 9.0,
    tinggi_in: float = 4.2,
) -> bytes:
    """PNG transparan dua panel: H (m) dan w EWS (kN/m) terhadap jarak dari awal jembatan."""
    plt = _matplotlib()
    fig, (ax_h, ax_w) = plt.subplots(
        2, 1, sharex=True, figsize=(lebar_in, tinggi_in), constrained_layout=True
    )
    try:
        ax_h.plot(profil.x, profil.h, color=WARNA_H, linewidth=1.6)
        ax_h.set_ylabel("H (m)", color=warna)
        ax_w.plot(profil.x, profil.w, color=WARNA_W, linewidth=1.6, label="w EWS")
        if profil.w_konstruksi:
            ax_w.plot(
                profil.x,
                profil.w_konstruksi,
                color=WARNA_K,
                linewidth=1.3,
                linestyle="--",
                label="w EWK saat konstruksi",
            )
        ax_w.axhline(
            profil.minimum_kn_m, color=warna, linewidth=0.8, linestyle=":", label="minimum"
        )
        ax_w.set_ylabel("w (kN/m)", color=warna)
        ax_w.set_xlabel("Jarak dari awal jembatan (m)", color=warna)
        ax_w.legend(loc="upper right", fontsize=8, frameon=False, labelcolor=warna)

        tepi = (0.0, *profil.batas_bentang, profil.panjang_m)
        for ax in (ax_h, ax_w):
            ax.set_xlim(0.0, profil.panjang_m)
            ax.tick_params(colors=warna, labelsize=8)
            for sisi in ax.spines.values():
                sisi.set_color(warna)
                sisi.set_alpha(0.4)
            ax.grid(True, alpha=0.15, color=warna)
            for x in profil.batas_bentang:
                ax.axvline(x, color=warna, linewidth=0.9, linestyle="--", alpha=0.6)
        # Label bentang di tengah tiap bentang, di panel atas.
        for i, (a, b) in enumerate(pairwise(tepi), start=1):
            ax_h.text(
                (a + b) / 2,
                1.02,
                f"B{i}",
                transform=ax_h.get_xaxis_transform(),
                ha="center",
                va="bottom",
                fontsize=8,
                color=warna,
            )
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, transparent=True)
    finally:
        plt.close(fig)
    return buf.getvalue()
