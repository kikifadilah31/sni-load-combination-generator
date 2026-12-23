"""Gambar geometri, diagram beban interaktif, dan rekap gaya halaman Tekanan Tanah."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import (
    LABEL_KP_MODE,
)
from core.loads.tanah import (
    KEADAAN,
    LABEL_KOMPONEN,
    HasilTanah,
    nilai_di_elevasi,
    rekap_tanah,
    segmen_lateral,
    sudut_resultan,
)
from core.models import Proyek, TekananTanah
from report.tanah_svg import angka, svg_beban, svg_geometri
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.halaman.tanah.dasar import hasil_hitung, palet, tampilan
from ui_nicegui.state import SESI

#: Skrip probe gambar beban: tooltip dan garis bantu mengikuti mouse (dihitung di
#: browser dari atribut data-probe), klik mengirim elevasi ke server.
SKRIP_PROBE = """<script>
(function () {
  if (window.__tanahProbe) return;
  window.__tanahProbe = true;
  const fmt = (v, d) =>
    v.toLocaleString('id-ID', {minimumFractionDigits: d, maximumFractionDigits: d});
  function pDi(t, z) {
    for (let i = 0; i < t.length - 1; i++) {
      const [z1, p1] = t[i], [z2, p2] = t[i + 1];
      if (z1 <= z && z <= z2 && z2 > z1) return p1 + (p2 - p1) * (z - z1) / (z2 - z1);
    }
    return 0;
  }
  let tip = null;
  function tooltip() {
    if (!tip) {
      tip = document.createElement('div');
      tip.style.cssText = 'position:fixed;z-index:9999;pointer-events:none;display:none;' +
        'background:rgba(33,37,41,.94);color:#fff;font:12px Inter,Segoe UI,sans-serif;' +
        'padding:6px 9px;border-radius:6px;white-space:nowrap;line-height:1.5';
      document.body.appendChild(tip);
    }
    return tip;
  }
  function baca(ev) {
    const area = ev.target && ev.target.closest ? ev.target.closest('rect.probe-area') : null;
    if (!area) return null;
    const svg = area.ownerSVGElement;
    const d = JSON.parse(svg.dataset.probe);
    const pt = svg.createSVGPoint();
    pt.x = ev.clientX; pt.y = ev.clientY;
    const lok = pt.matrixTransform(svg.getScreenCTM().inverse());
    let el = (d.y0 - lok.y) / d.skala;
    el = Math.max(0, Math.min(el, Math.max(d.tinggi, d.tinggi_pasif)));
    el = Math.round(el * 100) / 100;
    return {svg, d, el, y: d.y0 - el * d.skala};
  }
  document.addEventListener('mousemove', (ev) => {
    const r = baca(ev);
    const t = tooltip();
    document.querySelectorAll('svg[data-probe] line.probe-garis').forEach((l) => {
      if (!r || l.ownerSVGElement !== r.svg) l.setAttribute('visibility', 'hidden');
    });
    if (!r) { t.style.display = 'none'; return; }
    const garis = r.svg.querySelector('line.probe-garis');
    garis.setAttribute('y1', r.y); garis.setAttribute('y2', r.y);
    garis.setAttribute('visibility', 'visible');
    let html = '<b>el. ' + fmt(r.el, 2) + ' m</b> dari dasar fondasi (' +
      (r.el > r.d.telapak ? 'dinding' : 'telapak') + ')';
    for (const sisi of ['belakang', 'depan']) {
      const tinggi = sisi === 'belakang' ? r.d.tinggi : r.d.tinggi_pasif;
      const ks = r.d.komponen.filter((k) => k.sisi === sisi);
      if (!ks.length || r.el > tinggi) continue;
      const z = tinggi - r.el;
      let total = 0;
      for (const k of ks) {
        const p = pDi(k.titik, z);
        total += p;
        html += '<br><span style="color:' + k.warna + '">&#9632;</span> ' + k.label + ': ' +
          fmt(p, 2) + ' kPa &middot; ' + fmt(p * r.d.lebar, 1) + ' kN/m';
      }
      html += '<br><b>' + (sisi === 'belakang' ? 'Total' : 'Pasif') + ': ' + fmt(total, 2) +
        ' kPa &middot; ' + fmt(total * r.d.lebar, 1) + ' kN/m</b>';
    }
    html += '<br><i style="opacity:.7">klik untuk menyematkan</i>';
    t.innerHTML = html;
    t.style.display = 'block';
    const kiri = ev.clientX + 16 + t.offsetWidth > window.innerWidth;
    t.style.left = (kiri ? ev.clientX - 16 - t.offsetWidth : ev.clientX + 16) + 'px';
    t.style.top = Math.min(ev.clientY + 16, window.innerHeight - t.offsetHeight - 8) + 'px';
  });
  document.addEventListener('click', (ev) => {
    const r = baca(ev);
    if (r) { tooltip().style.display = 'none'; emitEvent('tanah_probe', {elevasi: r.el}); }
  });
})();
</script>"""
#: Label toggle varian lateral pada gambar beban.
LABEL_TOGGLE = {"A": "Aktif (A)", "D": "Diam (D)", "AE": "Gempa (AE)"}


@ui.refreshable
def _geometri() -> None:
    ui.html(k.responsif(svg_geometri(SESI.proyek.tekanan_tanah, palet())), sanitize=False).classes(
        "w-full"
    ).mark("tanah-geometri")


def _ubah_pilihan(kunci: str) -> Any:
    def tulis(e: Any) -> None:
        tampilan()[kunci] = e.value
        _beban.refresh()
        _segmen.refresh()
        _diagram.refresh()

    return tulis


def kontrol_beban() -> None:
    """Kontrol gambar beban, dibangun sekali per halaman.

    Tidak ikut di-refresh saat proyek berubah sehingga panel tips yang terbuka,
    fokus, dan nilai isian tetap; :func:`_selaraskan_kontrol` memperbarui
    opsinya di tempat.
    """
    st = tampilan()
    kontrol: dict[str, Any] = {}
    lateral = [h.varian for h in hasil_hitung().varian if h.sisi == "belakang"]
    if lateral and st["varian"] not in lateral:
        st["varian"] = lateral[0]
    opsi = {v: LABEL_TOGGLE.get(v, v) for v in lateral} or {"A": "Aktif (A)"}
    with ui.column().classes("w-full gap-2") as wadah:
        with ui.row().classes("w-full items-center gap-3"):
            kontrol["varian"] = (
                ui.toggle(opsi, value=st["varian"] if st["varian"] in opsi else None)
                .props("dense no-caps unelevated")
                .on_value_change(_ubah_pilihan("varian"))
                .mark("tanah-varian")
            )
            ui.select(KEADAAN, value=st["keadaan"], label="Nilai").classes(
                "flex-1 min-w-[180px]"
            ).on_value_change(_ubah_pilihan("keadaan"))
        with ui.row().classes("w-full items-center gap-3"):
            isian = (
                ui.number(
                    "Elevasi dari dasar",
                    value=st["elevasi"],
                    min=0,
                    step=0.1,
                    suffix="m",
                    format="%.2f",
                )
                .props("clearable")
                .classes("w-40")
                .tooltip(
                    "Arahkan mouse ke gambar untuk membaca nilainya; klik untuk menyematkan, "
                    "atau ketik elevasinya di sini"
                )
                .mark("tanah-elevasi")
            )
            isian.on("keydown.enter", lambda: _pakai_elevasi(isian.value))
            isian.on("blur", lambda: _pakai_elevasi(isian.value))
            isian.on("clear", lambda: _pakai_elevasi(None))
            kontrol["elevasi"] = isian
            ui.switch("Pisah dinding dan telapak", value=st["pisah"]).on_value_change(
                _ubah_pisah
            ).mark("tanah-pisah").tooltip(
                "Resultan dibagi di puncak telapak. Tabel per elemen tampil di bawah halaman."
            )
            ui.space()
            ui.button(icon="open_in_full", on_click=_perbesar).props(
                'flat round dense aria-label="Perbesar gambar"'
            ).tooltip("Perbesar gambar").mark("tanah-perbesar")
    _beban()
    with ui.element("div").classes("w-full") as kontrol["tips"]:
        k.tips_aktif_diam()
    kontrol["wadah"] = wadah
    st["kontrol"] = kontrol
    _selaraskan_kontrol()
    SESI.dengar_untuk(wadah, _selaraskan_kontrol)


def _selaraskan_kontrol() -> None:
    """Samakan opsi kontrol dengan proyek tanpa membangun ulang elemennya."""
    st = tampilan()
    kontrol = st["kontrol"]
    if not kontrol:
        return
    hasil = hasil_hitung()
    lateral = [h.varian for h in hasil.varian if h.sisi == "belakang"]
    if lateral and st["varian"] not in lateral:
        st["varian"] = lateral[0]
    toggle = kontrol["varian"]
    opsi = {v: LABEL_TOGGLE.get(v, v) for v in lateral}
    if opsi and toggle.options != opsi:
        toggle.set_options(opsi, value=st["varian"])
    toggle.set_visibility(bool(lateral))
    kontrol["tips"].set_visibility(bool(lateral))
    kontrol["wadah"].set_visibility(bool(hasil.varian))
    t = SESI.proyek.tekanan_tanah
    puncak = max(t.tinggi_m, t.tinggi_pasif_m)
    kontrol["elevasi"].props(f"max={puncak:g}")
    if st["elevasi"] is not None and not 0.0 <= st["elevasi"] <= puncak:
        st["elevasi"] = None
        kontrol["elevasi"].value = None


def _svg_beban() -> str:
    st = tampilan()
    return svg_beban(
        SESI.proyek,
        st["varian"],
        st["keadaan"],
        palet(),
        hasil_hitung(),
        pisah=st["pisah"],
        interaktif=True,
        penanda_m=st["elevasi"],
    )


def _perbesar() -> None:
    """Diagram beban selebar jendela, dengan pembacaan nilai yang sama."""
    with (
        ui.dialog(value=True).props("full-width") as d,
        ui.card().classes("kartu w-full p-5 gap-2").mark("tanah-beban-besar"),
    ):
        with ui.row().classes("w-full items-center justify-between no-wrap"):
            ui.label("Diagram beban").classes("judul-kartu")
            ui.button(icon="close", on_click=d.close).props('flat round dense aria-label="Tutup"')
        ui.html(k.responsif(_svg_beban(), 1800), sanitize=False).classes("w-full")
    d.on("hide", d.delete)


@ui.refreshable
def _beban() -> None:
    """Gambar beban, panel nilai pada elevasi, dan tabel per elemen."""
    hasil = hasil_hitung()
    if not hasil.varian:
        ui.label("Belum ada varian yang dapat dihitung.").classes("teks-sub")
        return
    st = tampilan()
    _selaraskan_kontrol()
    ui.html(k.responsif(_svg_beban()), sanitize=False).classes("w-full").mark("tanah-beban")
    if st["elevasi"] is not None:
        _panel_probe(st["elevasi"], hasil)


@ui.refreshable
def _segmen() -> None:
    """Beban per elemen (dinding dan telapak), bila gambar dipisah."""
    st = tampilan()
    hasil = hasil_hitung()
    if not st["pisah"] or not hasil.varian:
        return
    p = SESI.proyek
    t = p.tekanan_tanah
    with k.kartu(
        "Beban per elemen",
        "view_agenda",
        bantuan=(
            "p × B adalah beban garis sepanjang tinggi elemen untuk lebar tinjau B. Lengan "
            "lokal diukur dari dasar elemen."
        ),
    ):
        _isi_segmen(p, t, st, hasil)


def _isi_segmen(p: Proyek, t: TekananTanah, st: dict[str, Any], hasil: HasilTanah) -> None:
    ui.label(
        f"Nilai {KEADAAN[st['keadaan']].lower()}. Dinding: elevasi "
        f"{angka(t.tebal_telapak_m, 2)} - {angka(t.tinggi_m, 2)} m dari dasar fondasi; "
        f"telapak: 0 - {angka(t.tebal_telapak_m, 2)} m."
    ).classes("teks-bantu")
    baris = [
        {
            "Varian": r["nama_varian"],
            "Komponen": r["komponen"],
            "Elemen": r["bagian"],
            "Elevasi (m)": f"{angka(r['elevasi_bawah_m'], 2)} - {angka(r['elevasi_atas_m'], 2)}",
            "p atas (kPa)": round(r["p_atas_kpa"], 2),
            "p bawah (kPa)": round(r["p_bawah_kpa"], 2),
            "p atas × B (kN/m)": round(r["p_atas_b_kn_m"], 2),
            "p bawah × B (kN/m)": round(r["p_bawah_b_kn_m"], 2),
            "Gaya (kN/m)": round(r["gaya_kn_m"], 2),
            "Gaya × B (kN)": round(r["gaya_total_kn"], 1),
            "Lengan dari dasar (m)": round(r["lengan_dasar_m"], 3),
            "Lengan lokal (m)": round(r["lengan_lokal_m"], 3),
        }
        for r in segmen_lateral(p, st["keadaan"], hasil)
        if r["varian"] in (st["varian"], "P")
    ]
    k.tabel(baris, tinggi="h-64").mark("tanah-segmen")


def _pakai_elevasi(nilai: Any) -> None:
    st = tampilan()
    baru = None if nilai is None or nilai == "" else round(float(nilai), 3)
    isian = st["kontrol"].get("elevasi")
    if isian is not None and isian.value != baru:
        isian.value = baru
    if baru == st["elevasi"]:
        return
    st["elevasi"] = baru
    _beban.refresh()


def _klik_probe(e: Any) -> None:
    _pakai_elevasi(e.args.get("elevasi") if isinstance(e.args, dict) else None)


def _panel_probe(elevasi: float, hasil: HasilTanah) -> None:
    """Nilai pada elevasi penanda: tekanan per komponen dan gaya di atas potongan."""
    p = SESI.proyek
    keadaan = tampilan()["keadaan"]
    data = nilai_di_elevasi(p, elevasi, tampilan()["varian"], keadaan, hasil)
    with ui.card().classes("w-full q-pa-sm").props("flat bordered").mark("tanah-probe"):
        with ui.row().classes("items-center w-full no-wrap"):
            ui.label(
                f"Elevasi {angka(elevasi, 2)} m dari dasar fondasi, elemen "
                f"{data['elemen'].lower()} ({KEADAAN[keadaan].lower()})"
            ).classes("text-sm font-medium")
            ui.space()
            ui.button("Hapus penanda", icon="close", on_click=lambda: _pakai_elevasi(None)).props(
                "flat dense no-caps size=sm"
            )
        if not data["sisi"]:
            ui.label("Tidak ada tekanan pada elevasi ini.").classes("teks-bantu")
        with ui.row().classes("w-full gap-6 items-start"):
            for sisi in data["sisi"]:
                with ui.column().classes("gap-1"):
                    ui.label(
                        f"{sisi['nama_varian']}, z = {angka(sisi['z_m'], 2)} m dari permukaan"
                    ).classes("teks-bantu")
                    baris = [
                        {
                            "Komponen": c["komponen"],
                            "p (kPa)": angka(c["p_kpa"], 2),
                            "p × B (kN/m)": angka(c["p_b_kn_m"], 1),
                        }
                        for c in sisi["komponen"]
                    ]
                    baris.append(
                        {
                            "Komponen": "Total",
                            "p (kPa)": angka(sisi["p_total_kpa"], 2),
                            "p × B (kN/m)": angka(sisi["p_total_b_kn_m"], 1),
                        }
                    )
                    ui.table(
                        columns=[
                            {
                                "name": c,
                                "label": c,
                                "field": c,
                                "align": "left" if i == 0 else "right",
                            }
                            for i, c in enumerate(baris[0])
                        ],
                        rows=baris,
                    ).props("dense flat bordered hide-bottom").classes("text-xs")
                    ui.label(
                        f"Gaya di atas potongan: H = {angka(sisi['gaya_kn_m'], 2)} kN/m "
                        f"(× B = {angka(sisi['gaya_total_kn'], 1)} kN), "
                        f"M = {angka(sisi['momen_kn_m_m'], 2)} kNm/m "
                        f"(× B = {angka(sisi['momen_total_kn_m'], 1)} kNm)"
                    ).classes("text-xs")


def _ubah_pisah(e: Any) -> None:
    tampilan()["pisah"] = bool(e.value)
    _beban.refresh()
    _segmen.refresh()


# ---------------------------------------------------------------------------
# Rekap
# ---------------------------------------------------------------------------
@ui.refreshable
def _hasil() -> None:
    p = SESI.proyek
    hasil = hasil_hitung()
    baris = [
        {
            "Varian": r["nama_varian"],
            "Komponen": r["komponen"],
            "Arah": r["arah"],
            "Koefisien": f"{r['simbol_k']} = {r['k']:.4f}",
            "p atas (kPa)": None if r["p_atas_kpa"] is None else round(r["p_atas_kpa"], 2),
            "p bawah (kPa)": None if r["p_bawah_kpa"] is None else round(r["p_bawah_kpa"], 2),
            "p atas × B (kN/m)": None
            if r["p_atas_b_kn_m"] is None
            else round(r["p_atas_b_kn_m"], 2),
            "p bawah × B (kN/m)": None
            if r["p_bawah_b_kn_m"] is None
            else round(r["p_bawah_b_kn_m"], 2),
            "Gaya (kN/m)": round(r["gaya_kn_m"], 2),
            "Lengan (m)": round(r["lengan_m"], 3),
            "Acuan lengan": r["acuan_lengan"],
            "Gaya total (kN)": round(r["gaya_total_kn"], 1),
            "γ layan": r["faktor_layan"],
            "γ ult. biasa": r["faktor_ultimit_biasa"],
            "γ ult. terkurangi": r["faktor_ultimit_terkurangi"],
            "Ult. biasa (kN/m)": round(r["gaya_ultimit_biasa_kn_m"], 2),
        }
        for r in rekap_tanah(p)
    ]
    k.tabel(baris, tinggi="h-72").mark("tanah-rekap")
    for hv in hasil.varian:
        if hv.catatan:
            ui.label(f"{hv.label}: {hv.catatan}").classes("teks-bantu")


@ui.refreshable
def _diagram() -> None:
    """Diagram tekanan per kedalaman untuk varian yang dipilih."""
    hasil = hasil_hitung()
    terpilih = hasil.ambil(tampilan()["varian"]) or next(
        (h for h in hasil.varian if h.sisi == "belakang"), None
    )
    if terpilih is None:
        return
    seri = [
        {
            "name": LABEL_KOMPONEN[kp.kode],
            "type": "line",
            "data": [[round(pp, 3), round(z, 3)] for z, pp in kp.titik],
            "areaStyle": {"opacity": 0.15},
        }
        for kp in terpilih.komponen
    ]
    teks = "#e9ecef" if shell.gelap() else "#343a40"
    ui.echart(
        {
            "tooltip": {"trigger": "item"},
            "legend": {"top": 0, "textStyle": {"color": teks}},
            "grid": {"left": 60, "right": 30, "top": 40, "bottom": 40},
            "xAxis": {
                "type": "value",
                "name": "p (kPa)",
                "nameLocation": "middle",
                "nameGap": 26,
                "axisLabel": {"color": teks},
                "nameTextStyle": {"color": teks},
                "splitLine": {"lineStyle": {"color": "#343c4d" if shell.gelap() else "#e2e6ed"}},
            },
            "yAxis": {
                "type": "value",
                "name": "z (m)",
                "inverse": True,
                "axisLabel": {"color": teks},
                "nameTextStyle": {"color": teks},
                "splitLine": {"lineStyle": {"color": "#343c4d" if shell.gelap() else "#e2e6ed"}},
            },
            "series": seri,
        }
    ).classes("w-full h-80")


# ---------------------------------------------------------------------------
# Panel hasil
# ---------------------------------------------------------------------------
@ui.refreshable
def _koefisien() -> None:
    """Koefisien terpakai, diperbarui setiap sudut atau phi' berubah."""
    t = SESI.proyek.tekanan_tanah
    hasil = hasil_hitung()
    koef = hasil.koefisien
    isi: list[tuple[str, str, str]] = [
        (nama, angka(koef[kunci], 3), ket)
        for nama, kunci, ket in (
            ("k0", "k0", f"Koefisien tekanan tanah diam, OCR {angka(t.ocr, 2)}"),
            (
                "ka",
                "ka",
                "Tanah asli di belakang geofoam (NCHRP 529 Pers.51)"
                if t.metode_lateral == "geofoam"
                else "Koefisien aktif Coulomb",
            ),
            ("kp", "kp", f"Koefisien pasif: {LABEL_KP_MODE[t.kp_mode].split(':')[0]}"),
            ("R", "R", "Faktor reduksi kp"),
            ("K_AE", "K_AE", "Koefisien aktif gempa Mononobe-Okabe"),
        )
        if koef.get(kunci) is not None
    ]
    isi.append(("h_eq", f"{angka(hasil.heq_m, 2)} m", "Tinggi tanah ekivalen beban hidup"))
    if t.metode_lateral == "koefisien" and "ka" in koef:
        isi.append(
            ("P_A", f"{angka(sudut_resultan(t), 0)}°", "Arah resultan aktif, di bawah horizontal")
        )
    k.baris_nilai(isi).mark("tanah-koefisien")


def panel_hasil() -> ui.tabs:
    """Koefisien dan dua gambar; mengembalikan tab-nya agar bisa dipindah halaman."""
    st = tampilan()
    with k.kartu():
        _koefisien()
        with (
            ui.tabs()
            .props("dense no-caps align=left breakpoint=0 active-color=primary")
            .classes("w-full tab-rapat")
            .mark("tanah-tab-hasil") as tabs
        ):
            ui.tab("gambar", label="Ilustrasi geometri")
            ui.tab("diagram", label="Diagram beban")
        with ui.tab_panels(tabs, value=st["tab_hasil"]).classes("w-full bg-transparent"):
            with ui.tab_panel("gambar").classes("p-0 pt-1"):
                _geometri()
            with (
                ui.tab_panel("diagram").classes("p-0 pt-1"),
                ui.column().classes("w-full gap-3"),
            ):
                kontrol_beban()
        tabs.on_value_change(lambda e: st.update(tab_hasil=e.value))
    return tabs


def rekap() -> None:
    """Tabel per elemen (bila dipisah) dan rekap gaya, selebar halaman."""
    _segmen()
    with k.kartu("Rekap gaya per varian", "table_chart", rujukan="Tabel 5"):
        _hasil()
        _diagram()


SEGARKAN = (
    _koefisien.refresh,
    _geometri.refresh,
    _beban.refresh,
    _segmen.refresh,
    _hasil.refresh,
    _diagram.refresh,
)
