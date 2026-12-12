"""Opsi grafik ECharts sebagai fungsi murni (mudah diuji, tanpa NiceGUI).

Grafik di antarmuka NiceGUI interaktif: tooltip, zoom, legenda yang dapat
dimatikan per seri. Data berasal dari fungsi core yang sama dengan laporan PDF.
"""

from __future__ import annotations

from typing import Any

from core.loads.angin import ProfilAngin
from core.loads.spektrum import (
    kurva,
    parameter_spektrum,
    pembagi_konstruksi,
    skala_vertikal_konstruksi,
)
from core.models import SpektrumSNI2833

BIRU = "#3b82f6"
MERAH = "#ef4444"
UNGU = "#a855f7"
HIJAU = "#10b981"
JINGGA = "#f59e0b"
#: Zoom hanya dengan Ctrl + roda mouse, supaya menggulir halaman di atas grafik
#: tidak ikut memperbesar sumbu.
ZOOM: dict[str, Any] = {
    "type": "inside",
    "zoomOnMouseWheel": "ctrl",
    "moveOnMouseWheel": False,
    "moveOnMouseMove": True,
}


def _dasar(gelap: bool) -> dict[str, Any]:
    teks = "#e5e7eb" if gelap else "#374151"
    garis = "#374151" if gelap else "#e5e7eb"
    return {
        "backgroundColor": "transparent",
        "textStyle": {"color": teks, "fontFamily": "Inter, Roboto, sans-serif"},
        "grid": {"left": 56, "right": 24, "top": 48, "bottom": 56},
        "tooltip": {"trigger": "axis"},
        "legend": {"top": 8, "textStyle": {"color": teks}},
        "_garis": garis,
    }


def _sumbu(nama: str, garis: str, **lain: Any) -> dict[str, Any]:
    return {
        "type": "value",
        "name": nama,
        "nameLocation": "middle",
        "nameGap": 34,
        "splitLine": {"lineStyle": {"color": garis}},
        **lain,
    }


def opsi_spektrum(
    sp: SpektrumSNI2833, konstruksi: bool = True, vertikal: bool = True, gelap: bool = False
) -> dict[str, Any]:
    """Respons spektra rencana, saat konstruksi, dan vertikal konstruksi."""
    par = parameter_spektrum(sp)
    opsi = _dasar(gelap)
    garis = opsi.pop("_garis")
    seri: list[dict[str, Any]] = [
        {
            "name": f"Rencana (SDS {par.s_ds:.3f} g)",
            "type": "line",
            "showSymbol": False,
            "data": [[t, c] for t, c in kurva(sp)],
            "lineStyle": {"width": 2.5, "color": BIRU},
            "itemStyle": {"color": BIRU},
            "areaStyle": {"opacity": 0.08, "color": BIRU},
            "markLine": {
                "symbol": "none",
                "lineStyle": {"type": "dotted", "color": "#9ca3af"},
                "label": {"formatter": "{b}", "color": opsi["textStyle"]["color"]},
                # Label sejajar garis (vertikal) agar T0 dan Ts yang berdekatan
                # tidak saling menimpa.
                "data": [
                    {
                        "name": f"T0 = {par.t_0:.3f} s",
                        "xAxis": round(par.t_0, 4),
                        "label": {"position": "insideEndTop"},
                    },
                    {
                        "name": f"Ts = {par.t_s:.3f} s",
                        "xAxis": round(par.t_s, 4),
                        "label": {"position": "insideEndTop"},
                    },
                ],
            },
        }
    ]
    if konstruksi:
        seri.append(
            {
                "name": f"Konstruksi (rencana / {pembagi_konstruksi():g})",
                "type": "line",
                "showSymbol": False,
                "data": [[t, c] for t, c in kurva(sp, 1.0 / pembagi_konstruksi())],
                "lineStyle": {"width": 2, "type": "dashed", "color": MERAH},
                "itemStyle": {"color": MERAH},
            }
        )
    if vertikal:
        seri.append(
            {
                "name": "Vertikal konstruksi (2/3)",
                "type": "line",
                "showSymbol": False,
                "data": [[t, c] for t, c in kurva(sp, skala_vertikal_konstruksi())],
                "lineStyle": {"width": 2, "type": "dotted", "color": UNGU},
                "itemStyle": {"color": UNGU},
            }
        )
    opsi.update(
        {
            "xAxis": _sumbu("Periode T (detik)", garis, min=0, max=sp.t_maks),
            "yAxis": _sumbu("Csm (g)", garis, min=0),
            "dataZoom": [ZOOM],
            "series": seri,
        }
    )
    opsi["tooltip"] = {"trigger": "axis"}
    return opsi


def opsi_profil_angin(profil: ProfilAngin, gelap: bool = False) -> dict[str, Any]:
    """Tinggi bidang angin H dan beban w sepanjang jembatan (dua sumbu y)."""
    opsi = _dasar(gelap)
    garis = opsi.pop("_garis")
    seri: list[dict[str, Any]] = [
        {
            "name": "w EWS (kN/m)",
            "type": "line",
            "showSymbol": False,
            "data": [[x, round(w, 3)] for x, w in zip(profil.x, profil.w, strict=True)],
            "lineStyle": {"width": 2.5, "color": MERAH},
            "itemStyle": {"color": MERAH},
            "markLine": {
                "symbol": "none",
                "silent": True,
                "lineStyle": {"type": "dashed", "color": "#9ca3af"},
                "label": {"show": False},
                "data": [{"xAxis": round(b, 3)} for b in profil.batas_bentang]
                + [{"yAxis": profil.minimum_kn_m, "name": "minimum"}],
            },
        },
        {
            "name": "H (m)",
            "type": "line",
            "yAxisIndex": 1,
            "showSymbol": False,
            "data": [[x, round(h, 3)] for x, h in zip(profil.x, profil.h, strict=True)],
            "lineStyle": {"width": 2, "color": BIRU},
            "itemStyle": {"color": BIRU},
            "areaStyle": {"opacity": 0.06, "color": BIRU},
        },
    ]
    if profil.w_konstruksi:
        seri.append(
            {
                "name": "w EWK (kN/m)",
                "type": "line",
                "showSymbol": False,
                "data": [
                    [x, round(w, 3)] for x, w in zip(profil.x, profil.w_konstruksi, strict=True)
                ],
                "lineStyle": {"width": 2, "type": "dashed", "color": JINGGA},
                "itemStyle": {"color": JINGGA},
            }
        )
    opsi.update(
        {
            "xAxis": _sumbu("Jarak dari awal jembatan (m)", garis, min=0),
            "yAxis": [_sumbu("w (kN/m)", garis, min=0), _sumbu("H (m)", garis, min=0)],
            "dataZoom": [ZOOM, {"type": "slider", "height": 16, "bottom": 8}],
            "series": seri,
        }
    )
    opsi["grid"]["bottom"] = 72
    return opsi


def opsi_estimasi(rekap: dict[str, int], gelap: bool = False) -> dict[str, Any]:
    """Perkiraan jumlah kombinasi per kombinasi dasar (bar horizontal)."""
    opsi = _dasar(gelap)
    garis = opsi.pop("_garis")
    data = [(k, v) for k, v in rekap.items() if k != "TOTAL" and v]
    opsi.update(
        {
            "legend": {"show": False},
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
            "grid": {"left": 64, "right": 32, "top": 16, "bottom": 32},
            "xAxis": {"type": "value", "splitLine": {"lineStyle": {"color": garis}}},
            "yAxis": {"type": "category", "data": [k for k, _ in data], "inverse": True},
            "series": [
                {
                    "type": "bar",
                    "data": [v for _, v in data],
                    "itemStyle": {"color": HIJAU, "borderRadius": [0, 4, 4, 0]},
                    "label": {"show": True, "position": "right"},
                    "barMaxWidth": 18,
                }
            ],
        }
    )
    return opsi
