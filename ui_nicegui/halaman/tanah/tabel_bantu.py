"""Tabel bantu SNI 1725 (Tabel 6 - 9, Gambar 2 / 3) halaman Tekanan Tanah."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import (
    LABEL_BEBAN_HIDUP_TANAH,
    LABEL_KP_MODE,
    LABEL_TANAH_FLUIDA,
)
from core.loads.tanah import (
    GeometriTidakValid,
    data_tanah,
    delta_pasif,
    faktor_r,
    gamma_eq,
    kp_coulomb,
    kp_rankine,
)
from report.tanah_svg import angka
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.halaman.tanah.dasar import hasil_hitung, rentang
from ui_nicegui.halaman.tanah.isian import pakai_tabel_6
from ui_nicegui.state import SESI


# ---------------------------------------------------------------------------
# Tabel bantu SNI
# ---------------------------------------------------------------------------
def _pengapit(xs: list[float], x: float) -> set[int]:
    """Indeks baris tabel yang dipakai interpolasi (atau baris ujung bila dijepit)."""
    if x <= xs[0]:
        return {0}
    if x >= xs[-1]:
        return {len(xs) - 1}
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            return {i} if x == xs[i] else ({i + 1} if x == xs[i + 1] else {i, i + 1})
    return set()  # pragma: no cover


def _tabel_html(
    kepala: list[str], baris: list[list[str]], sorot: dict[tuple[int, int], bool]
) -> str:
    """Tabel HTML kecil; sel (baris, kolom) di ``sorot`` diberi latar, -1 = sebaris."""
    gelap = shell.gelap()
    latar = "rgba(250,176,5,0.28)" if gelap else "rgba(250,176,5,0.30)"
    garis = "#495057" if gelap else "#dee2e6"
    sel = f"border:1px solid {garis};padding:3px 8px;font-size:12px"
    html = ["<table style='border-collapse:collapse;width:100%'><tr>"]
    html += [f"<th style='{sel};text-align:left;opacity:.8'>{h}</th>" for h in kepala]
    html.append("</tr>")
    for i, b in enumerate(baris):
        html.append("<tr>")
        for j, isi in enumerate(b):
            disorot = sorot.get((i, j)) or sorot.get((i, -1))
            gaya = f"{sel};background:{latar};font-weight:600" if disorot else sel
            html.append(f"<td style='{gaya}'>{isi}</td>")
        html.append("</tr>")
    html.append("</table>")
    return "".join(html)


@ui.refreshable
def _tab_6() -> None:
    t = SESI.proyek.tekanan_tanah
    baris = [
        {
            "kunci": kunci,
            "Material": v["label"],
            "δ (°)": rentang(v["delta_deg"]),
            "Dipakai": "◀ δ = " + angka(t.delta_deg, 1) + "°" if kunci == t.material_geser else "",
        }
        for kunci, v in data_tanah()["tabel_6"].items()
    ]
    ui.label(
        "Klik baris untuk mengisi δ dengan nilai tengah rentangnya. Hanya dipakai bila tidak "
        "ada data uji (catatan Tabel 6)."
    ).classes("teks-bantu")
    ui.table(
        columns=[
            {"name": c, "label": c, "field": c, "align": "left"}
            for c in ("Material", "δ (°)", "Dipakai")
        ],
        rows=baris,
        row_key="kunci",
    ).props("dense flat bordered wrap-cells").classes("w-full cursor-pointer").on(
        "rowClick", lambda e: pakai_tabel_6(e.args[1]["kunci"])
    ).mark("tanah-tabel6-tabel")


@ui.refreshable
def _tab_7() -> None:
    t = SESI.proyek.tekanan_tanah
    d = data_tanah()
    kunci = list(d["tabel_7"])
    baris = [
        [v["label"], *(angka(float(x), 2) for x in (*v["datar"], *v["miring_25"]))]
        for v in d["tabel_7"].values()
    ]
    ui.html(
        _tabel_html(
            ["Tipe tanah", "Diam, datar", "Aktif, datar", "Diam, β = 25°", "Aktif, β = 25°"],
            baris,
            {(kunci.index(t.tanah_fluida), -1): True},
        ),
        sanitize=False,
    ).classes("w-full").mark("tanah-tabel7")
    teks = (
        f"γeq terpakai untuk {LABEL_TANAH_FLUIDA[t.tanah_fluida].lower()}, β = "
        f"{angka(t.beta_deg, 1)}°: diam {angka(gamma_eq(t, 'D'), 2)}, aktif "
        f"{angka(gamma_eq(t, 'A'), 2)} kN/m³ (interpolasi β 0 - 25°, minimal "
        f"{angka(float(d['gamma_eq_min_kn_m3']), 1)} kN/m³)."
    )
    if t.metode_lateral != "fluida_ekivalen":
        teks += " Metode yang dipilih saat ini koefisien k0 / ka; tabel ini sebagai acuan."
    ui.label(teks).classes("teks-bantu")


@ui.refreshable
def _tab_89() -> None:
    t = SESI.proyek.tekanan_tanah
    d = data_tanah()
    hasil = hasil_hitung()
    t8 = d["tabel_8"]
    xs = [float(a) for a, _ in t8]
    sorot = {(i, -1): True for i in _pengapit(xs, t.tinggi_m)}
    ui.label("Tabel 8 - kepala jembatan tegak lurus lalu lintas").classes("text-sm font-medium")
    ui.html(
        _tabel_html(
            ["Tinggi kepala jembatan (m)", "h_eq (m)"],
            [[angka(float(a), 1), angka(float(b), 1)] for a, b in t8],
            sorot if t.beban_hidup == "tabel_8" else {},
        ),
        sanitize=False,
    ).classes("w-full").mark("tanah-tabel8")
    t9 = d["tabel_9"]
    kolom = 2 if t.jarak_tepi_lalu_lintas_m >= float(d["tabel_9_jarak_batas_m"]) else 1
    xs9 = [float(a) for a, _ in t9["jarak_0"]]
    sorot9 = {(i, kolom): True for i in _pengapit(xs9, t.tinggi_m)}
    ui.label("Tabel 9 - dinding penahan paralel lalu lintas").classes("text-sm font-medium mt-2")
    ui.html(
        _tabel_html(
            ["Tinggi dinding (m)", "h_eq, jarak 0 m", "h_eq, jarak ≥ 0,3 m"],
            [
                [angka(float(a), 1), angka(float(b), 1), angka(float(c), 1)]
                for (a, b), (_, c) in zip(t9["jarak_0"], t9["jarak_0_3"], strict=True)
            ],
            sorot9 if t.beban_hidup == "tabel_9" else {},
        ),
        sanitize=False,
    ).classes("w-full").mark("tanah-tabel9")
    ui.label(
        f"Dipakai: {LABEL_BEBAN_HIDUP_TANAH[t.beban_hidup]} -> h_eq = {angka(hasil.heq_m, 2)} m "
        f"(H = {angka(t.tinggi_m, 2)} m, interpolasi linier, dijepit di ujung tabel)."
    ).classes("teks-bantu")


@ui.refreshable
def _tab_kp() -> None:
    t = SESI.proyek.tekanan_tanah
    d = data_tanah()["faktor_reduksi_kp"]
    hasil = hasil_hitung()
    dp = delta_pasif(t)
    rasio = -dp / t.phi_deg
    ui.markdown(
        f"**Cara baca:** tanah pasif di depan dinding datar dan muka depan tegak, jadi pakai "
        f"**Gambar 2**, kurva **θ = 90°**, pada **φ' = {angka(t.phi_deg, 1)}°**. Nilai yang "
        "dibaca adalah kp untuk δ/φ' = −1. Isikan pada *kp dari Gambar 2 / 3* dengan mode "
        f"*{LABEL_KP_MODE['grafik'].split(':')[0]}*; tools mengalikannya dengan R untuk "
        f"δ_p/φ' = −{angka(dp, 1)}/{angka(t.phi_deg, 1)} = {angka(rasio, 3)}."
    ).classes("text-xs")
    kolom = [float(x) for x in d["rasio_delta_phi"]]
    phis = [float(b[0]) for b in d["baris"]]
    sorot = {(i, j + 1): True for i in _pengapit(phis, t.phi_deg) for j in _pengapit(kolom, rasio)}
    ui.html(
        _tabel_html(
            ["φ' \\ δ/φ'", *(angka(x, 1) for x in kolom)],
            [[f"{p:g}", *(f"{v:.3f}".replace(".", ",") for v in nilai)] for p, nilai in d["baris"]],
            sorot,
        ),
        sanitize=False,
    ).classes("w-full").mark("tanah-tabel-r")
    r = faktor_r(t.phi_deg, rasio)
    teks = f"R = {angka(r, 3)} (interpolasi bilinear)."
    if t.kp_mode == "grafik":
        teks += f" kp = R × {angka(t.kp_grafik, 2)} = {angka(hasil.koefisien['kp'], 3)}."
    ui.label(teks).classes("teks-bantu")

    # Grafik kp vs phi' dari rumus (bukan reproduksi Gambar 2).
    phi_x = list(range(5, 46))
    rankine = [[x, round(kp_rankine(x), 3)] for x in phi_x]
    seri: list[dict[str, Any]] = [
        {"name": "Rankine (δ = 0)", "type": "line", "showSymbol": False, "data": rankine}
    ]
    if dp > 0:
        coulomb = []
        for x in phi_x:
            try:
                coulomb.append([x, round(kp_coulomb(x, min(dp, x / 2), 0.0, 90.0), 3)])
            except GeometriTidakValid:
                continue
        seri.append(
            {
                "name": f"Coulomb (δ_p = {angka(dp, 1)}°)",
                "type": "line",
                "showSymbol": False,
                "data": coulomb,
            }
        )
    seri.append(
        {
            "name": "kp terpakai",
            "type": "scatter",
            "symbolSize": 11,
            "data": [[t.phi_deg, round(hasil.koefisien["kp"], 3)]],
        }
    )
    teks_warna = "#e9ecef" if shell.gelap() else "#343a40"
    ui.label("kp dari rumus terhadap φ' (bukan reproduksi Gambar 2)").classes(
        "text-sm font-medium mt-2"
    )
    ui.echart(
        {
            "tooltip": {"trigger": "item"},
            "legend": {"top": 0, "textStyle": {"color": teks_warna}},
            "grid": {"left": 50, "right": 20, "top": 36, "bottom": 40},
            "xAxis": {
                "type": "value",
                "name": "φ' (°)",
                "nameLocation": "middle",
                "nameGap": 26,
                "min": 5,
                "max": 45,
                "axisLabel": {"color": teks_warna},
            },
            "yAxis": {
                "type": "log",
                "name": "kp",
                "nameLocation": "middle",
                "nameGap": 34,
                "min": 1,
                "axisLabel": {"color": teks_warna},
            },
            "series": seri,
        }
    ).classes("w-full h-72").mark("tanah-grafik-kp")


def panel_tabel() -> None:
    """Tabel bantu SNI, tertutup sampai dibuka."""
    with k.panel_lipat("Tabel bantu SNI", "menu_book", "SNI 1725 Tabel 6 - 9, Gambar 2 - 3"):
        with (
            ui.tabs()
            .props("dense no-caps align=left breakpoint=0 active-color=primary")
            .classes("w-full tab-rapat") as tabs
        ):
            tab6 = ui.tab("Tabel 6")
            tab7 = ui.tab("Tabel 7")
            tab89 = ui.tab("Tabel 8 / 9")
            tabkp = ui.tab("Gambar 2 / 3")
        with (
            ui.tab_panels(tabs, value=tab6)
            .classes("w-full bg-transparent")
            .mark("tanah-tabel-bantu")
        ):
            for tab, isi in ((tab6, _tab_6), (tab7, _tab_7), (tab89, _tab_89), (tabkp, _tab_kp)):
                with ui.tab_panel(tab).classes("p-0 pt-2"):
                    isi()


SEGARKAN = (_tab_6.refresh, _tab_7.refresh, _tab_89.refresh, _tab_kp.refresh)
