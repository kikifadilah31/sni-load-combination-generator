"""Grafik respons spektra SNI 2833:2016 - rencana dan saat konstruksi.

Dipakai laporan PDF, seperti :mod:`report.profil_gambar`; antarmuka memakai
ECharts interaktif (``ui_nicegui.grafik``).
"""

from __future__ import annotations

import io

from core.loads.spektrum import (
    kurva,
    parameter_spektrum,
    pembagi_konstruksi,
    skala_vertikal_konstruksi,
)
from core.models import SpektrumSNI2833
from report.grafik import _matplotlib

DPI = 150
WARNA = "#1a1a1a"
WARNA_RENCANA = "#4c78a8"
WARNA_KONSTRUKSI = "#e45756"


def png_spektrum(
    sp: SpektrumSNI2833,
    warna: str = WARNA,
    dpi: int = DPI,
    lebar_in: float = 9.0,
    tinggi_in: float = 3.6,
    konstruksi: bool = True,
) -> bytes:
    """PNG transparan: C_sm terhadap T, dengan penanda T_0 dan T_s."""
    plt = _matplotlib()
    par = parameter_spektrum(sp)
    rencana = kurva(sp)
    fig, ax = plt.subplots(figsize=(lebar_in, tinggi_in), constrained_layout=True)
    try:
        ax.plot(
            [t for t, _ in rencana],
            [c for _, c in rencana],
            color=WARNA_RENCANA,
            linewidth=1.8,
            label=f"rencana (SDS = {par.s_ds:.3f} g)",
        )
        if konstruksi:
            k = kurva(sp, 1.0 / pembagi_konstruksi())
            ax.plot(
                [t for t, _ in k],
                [c for _, c in k],
                color=WARNA_KONSTRUKSI,
                linewidth=1.4,
                linestyle="--",
                label=f"saat konstruksi (rencana / {pembagi_konstruksi():g})",
            )
            v = kurva(sp, skala_vertikal_konstruksi())
            ax.plot(
                [t for t, _ in v],
                [c for _, c in v],
                color=WARNA_KONSTRUKSI,
                linewidth=1.2,
                linestyle=":",
                label="vertikal saat konstruksi (2/3 x konstruksi)",
            )
        for t, nama in ((par.t_0, "T0"), (par.t_s, "Ts")):
            ax.axvline(t, color=warna, linewidth=0.8, linestyle=":", alpha=0.7)
            ax.text(
                t,
                1.01,
                f"{nama} = {t:.3f}",
                transform=ax.get_xaxis_transform(),
                ha="center",
                va="bottom",
                fontsize=8,
                color=warna,
            )
        ax.set_xlim(0.0, sp.t_maks)
        ax.set_ylim(bottom=0.0)
        ax.set_xlabel("Periode T (detik)", color=warna)
        ax.set_ylabel("Csm (g)", color=warna)
        ax.tick_params(colors=warna, labelsize=8)
        for sisi in ax.spines.values():
            sisi.set_color(warna)
            sisi.set_alpha(0.4)
        ax.grid(True, alpha=0.15, color=warna)
        ax.legend(loc="upper right", fontsize=8, frameon=False, labelcolor=warna)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, transparent=True)
    finally:
        plt.close(fig)
    return buf.getvalue()
