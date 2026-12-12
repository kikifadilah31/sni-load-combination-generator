"""Halaman Tekanan Tanah: TA pada kepala jembatan (SNI 1725:2016 Ps.7.4).

Masukan geometri dan tanah, ilustrasi penampang berdimensi, gambar beban
pada abutmen, tabel bantu SNI (Tabel 6 - 9, alur Gambar 2/3), rekap gaya per
varian, dan diagram tekanan per kedalaman. Peringatan dan penolakan nilai
ditampilkan tepat di bawah isian penyebabnya. Hasilnya masuk laporan PDF dan
CSV; MCT tidak berubah.
"""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import (
    LABEL_BEBAN_HIDUP_TANAH,
    LABEL_KP_MODE,
    LABEL_METODE_LATERAL,
    LABEL_SUMBER_AS,
    LABEL_TANAH_FLUIDA,
)
from core.loads.tanah import (
    KEADAAN,
    LABEL_KOMPONEN,
    GeometriTidakValid,
    HasilTanah,
    as_gempa,
    data_tanah,
    delta_pasif,
    faktor_r,
    gamma_eq,
    hitung,
    kp_coulomb,
    kp_rankine,
    nilai_di_elevasi,
    rekap_tanah,
    segmen_lateral,
    sudut_resultan,
)
from report.tanah_svg import GELAP, TERANG, angka, svg_beban, svg_geometri
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI, GagalUbah

#: Pilihan tampilan halaman (bukan bagian proyek), disimpan per tab/jendela:
#:
#: - ``varian``, ``keadaan``: gambar beban yang ditampilkan;
#: - ``pisah``: gambar beban dipisah menjadi elemen dinding dan telapak;
#: - ``elevasi``: penanda (m dari dasar fondasi) yang diklik atau diketik;
#: - ``galat``: pesan penolakan validasi per field, ditampilkan di bawah isiannya;
#: - ``isian``: elemen isian per field, diselaraskan bila nilainya diubah dari
#:   tempat lain (mis. klik Tabel 6 mengisi delta);
#: - ``kontrol``: elemen kontrol gambar beban yang dibangun sekali per halaman.
BAWAAN = {
    "varian": "A",
    "keadaan": "nominal",
    "pisah": False,
    "elevasi": None,
    "galat": {},
    "isian": {},
    "kontrol": {},
}


def _st() -> dict[str, Any]:
    return k.state_halaman("tanah", BAWAAN)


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
#: Keterangan rentang sah di bawah isian (abu-abu bila tidak ada peringatan).
BANTUAN = {
    "tebal_dinding_m": "di dasar dinding, tepat di atas telapak",
    "phi_deg": "sudut geser efektif urukan",
    "delta_deg": "dari uji atau Tabel 6; untuk pasif dibatasi φ'/2",
    "beta_deg": "harus ≤ φ'",
    "theta_deg": "90 = tegak; > 90 puncak condong ke kaki (Gambar 1)",
    "jarak_tepi_lalu_lintas_m": "< 0,3 m memakai kolom 0 m Tabel 9",
    "kp_grafik": "dibaca pada kurva δ/φ' = −1",
    "kv": "SNI 2833: umumnya diambil 0",
    "as_manual": "percepatan puncak di permukaan, dalam g",
    "qs_kpa": (
        "beban mati merata di permukaan urukan, mis. perkerasan, pelat injak, timbunan "
        "tambahan; lalu lintas pakai beban hidup tambahan di bawah"
    ),
}


# ---------------------------------------------------------------------------
# Hasil hitung (sekali per perubahan proyek)
# ---------------------------------------------------------------------------
_CACHE: dict[str, Any] = {"kunci": None, "hasil": None}


def _hasil_hitung() -> HasilTanah:
    p = SESI.proyek
    lc = p.load_cases["TA"]
    kunci = (
        p.tekanan_tanah.model_dump_json()
        + ",".join(lc.varian)
        + f"|{p.aktif('EAE')}|"
        + p.gempa.spektrum.model_dump_json()
    )
    if _CACHE["kunci"] != kunci:
        _CACHE.update(kunci=kunci, hasil=hitung(p))
    hasil: HasilTanah = _CACHE["hasil"]
    return hasil


def _palet() -> Any:
    return GELAP if shell.gelap() else TERANG


def _responsif(svg: str) -> str:
    return k.responsif(svg)


# ---------------------------------------------------------------------------
# Isian dengan pesan di bawahnya
# ---------------------------------------------------------------------------
def _simpan(**nilai: Any) -> None:
    """Tulis ke proyek; penolakan disimpan per field, bukan notifikasi."""
    try:
        SESI.perbarui("tekanan_tanah", **nilai)
    except GagalUbah as exc:
        pesan = str(exc)
        for field in nilai:
            pesan = pesan.removeprefix(f"{field}: ")
        pesan = pesan.removeprefix("Value error, ")
        for field in nilai:
            _st()["galat"][field] = pesan
    else:
        for field in nilai:
            _st()["galat"].pop(field, None)
    _info.refresh()


def _tulis(field: str) -> Any:
    def tulis(e: Any) -> None:
        nilai = getattr(e, "value", e)
        if nilai is None or nilai == "":
            return
        if nilai == getattr(SESI.proyek.tekanan_tanah, field) and field not in _st()["galat"]:
            return
        _simpan(**{field: nilai})

    return tulis


@ui.refreshable
def _info(field: str) -> None:
    """Penolakan (merah), peringatan (kuning), atau keterangan (abu-abu)."""
    if field in _st()["galat"]:
        with (
            ui.row().classes("items-start gap-1 no-wrap text-negative").mark(f"tanah-galat-{field}")
        ):
            ui.icon("error", size="xs").classes("mt-[2px]")
            ui.label(_st()["galat"][field]).classes("text-xs")
        return
    pesan = _hasil_hitung().peringatan_field.get(field, [])
    for teks in pesan:
        with (
            ui.row()
            .classes("items-start gap-1 no-wrap text-warning")
            .mark(f"tanah-peringatan-{field}")
        ):
            ui.icon("warning", size="xs").classes("mt-[2px]")
            ui.label(teks).classes("text-xs")
    if not pesan and field in BANTUAN:
        ui.label(BANTUAN[field]).classes("text-xs opacity-60")


def _angka(field: str, label: str, suffix: str = "", **opsi: Any) -> ui.number:
    t = SESI.proyek.tekanan_tanah
    with ui.column().classes("flex-1 min-w-[130px] gap-0"):
        isian = (
            ui.number(label, value=getattr(t, field), suffix=suffix, format="%g", **opsi)
            .props("outlined dense debounce=500")
            .classes("w-full")
            .on_value_change(_tulis(field))
            .mark(f"tanah-{field}")
        )
        _info(field)
    _st()["isian"][field] = isian
    return isian


def _pilihan(field: str, opsi: dict[str, str], label: str, **lain: Any) -> ui.select:
    t = SESI.proyek.tekanan_tanah
    with ui.column().classes("w-full gap-0"):
        pilih = (
            ui.select(opsi, label=label, value=getattr(t, field), **lain)
            .props("outlined dense")
            .classes("w-full")
            .on_value_change(_tulis(field))
            .mark(f"tanah-{field}")
        )
        _info(field)
    _st()["isian"][field] = pilih
    return pilih


@k.aman
def _nyalakan(e: Any) -> None:
    SESI.ubah(lambda p: setattr(p.load_cases["TA"], "aktif", bool(e.value)))


@k.aman
def _nyalakan_eae(e: Any) -> None:
    SESI.ubah(lambda p: setattr(p.load_cases["EAE"], "aktif", bool(e.value)))


#: Label toggle varian lateral pada gambar beban.
LABEL_TOGGLE = {"A": "Aktif (A)", "D": "Diam (D)", "AE": "Gempa (AE)"}


def _muka_air(e: Any) -> None:
    nilai = None if e.value is None or e.value == "" else float(e.value)
    if nilai != SESI.proyek.tekanan_tanah.muka_air_m or "muka_air_m" in _st()["galat"]:
        _simpan(muka_air_m=nilai)


def pakai_tabel_6(kunci: str | None) -> None:
    """Tabel 6: isi delta dengan nilai tengah rentang material yang dipilih."""
    if not kunci:
        _simpan(material_geser="")
        return
    lo, hi = data_tanah()["tabel_6"][kunci]["delta_deg"]
    _simpan(material_geser=kunci, delta_deg=(float(lo) + float(hi)) / 2)


# ---------------------------------------------------------------------------
# Bagian yang diperbarui otomatis
# ---------------------------------------------------------------------------
@ui.refreshable
def _sinkron() -> None:
    """Samakan isian dengan proyek (kecuali yang sedang ditolak validasi)."""
    t = SESI.proyek.tekanan_tanah
    for field, isian in _st()["isian"].items():
        if field in _st()["galat"] or isian.is_deleted:
            continue
        nilai = getattr(t, field)
        if field == "material_geser":
            nilai = nilai or None
        if isian.value != nilai:
            isian.value = nilai


@ui.refreshable
def _status_ta() -> None:
    if not SESI.proyek.aktif("TA"):
        with ui.row().classes("items-center gap-2 text-warning").mark("tanah-nonaktif"):
            ui.icon("info")
            ui.label("Load case TA nonaktif: hasil tidak ikut laporan PDF dan CSV.")
            ui.link("Aktifkan di halaman Load Case", "/loadcase").classes("text-primary")


@ui.refreshable
def _koefisien() -> None:
    """Koefisien terpakai, diperbarui setiap sudut atau phi' berubah."""
    t = SESI.proyek.tekanan_tanah
    koef = _hasil_hitung().koefisien
    isi = [(nama, koef.get(nama)) for nama in ("k0", "ka", "kp", "R")]
    with ui.row().classes("items-center gap-2").mark("tanah-koefisien"):
        for nama, nilai in isi:
            if nilai is not None:
                ui.chip(f"{nama} = {angka(nilai, 3)}", icon="functions").props(
                    "dense outline color=primary"
                ).classes("text-xs")
        if t.metode_lateral == "koefisien" and "ka" in koef:
            ui.chip(
                f"arah P_A {angka(sudut_resultan(t), 0)}° di bawah horizontal",
                icon="south_west",
            ).props("dense outline").classes("text-xs")


@ui.refreshable
def _gempa() -> None:
    """Parameter dan hasil tekanan tanah aktif gempa (SNI 2833 Ps.9.6)."""
    p = SESI.proyek
    if not p.aktif("EAE"):
        ui.label(
            "Nyalakan saklar di atas untuk menghitung inkremen dinamis Mononobe-Okabe dan "
            "membuat load case EAE (hanya Ekstrem I)."
        ).classes("text-xs opacity-60").mark("tanah-eae-nonaktif")
        return
    hasil = _hasil_hitung()
    koef = hasil.koefisien
    a_s, sumber = as_gempa(p)
    ui.label(f"A_s = {angka(a_s, 3)} ({sumber})").classes("text-xs opacity-70").mark("tanah-eae-as")
    if p.tekanan_tanah.sumber_as == "spektrum" and not p.gempa.spektrum.aktif:
        ui.link("Isi spektrum di halaman Gempa", "/gempa").classes("text-xs text-primary")
    ae = hasil.ambil("AE")
    with ui.row().classes("w-full gap-3").mark("tanah-eae-hasil"):
        k.metrik("k_h", angka(koef.get("kh", 0.0), 3), "0,5 A_s (Pers.79)", ikon="vibration")
        k.metrik("θ", f"{angka(koef.get('theta_s', 0.0), 2)}°", "arctan k_h/(1 − k_v)")
        k.metrik(
            "K_AE",
            "-" if "K_AE" not in koef else angka(koef["K_AE"], 3),
            f"ka = {angka(koef.get('ka', 0.0), 3)}",
            ikon="functions",
        )
    if ae is None:
        return
    komp = ae.komponen[0]
    lebar = p.tekanan_tanah.lebar_m
    with ui.row().classes("w-full gap-3"):
        k.metrik("E_AE", f"{angka(koef['E_AE'], 1)} kN/m", "Pers.75, total")
        k.metrik("E_A", f"{angka(koef['E_A'], 1)} kN/m", "statik ½γH²ka")
        k.metrik(
            "ΔE_AE",
            f"{angka(ae.total(), 1)} kN/m",
            f"{angka(ae.total() * lebar, 0)} kN total, @ {angka(komp.lengan_m, 2)} m",
            ikon="south_west",
        )
    p_atas = komp.titik[0][1]
    ui.label(
        f"Load case EAE: segitiga terbalik, p = {angka(p_atas, 2)} kPa "
        f"({angka(p_atas * lebar, 1)} kN/m untuk B) di puncak, nol di dasar; resultan 2H/3 "
        "dari dasar."
    ).classes("text-xs opacity-70")


@ui.refreshable
def _heq() -> None:
    t = SESI.proyek.tekanan_tanah
    hasil = _hasil_hitung()
    if t.beban_hidup == "tidak":
        teks = "Beban hidup tambahan tidak ditinjau."
    else:
        sumber = {
            "tabel_8": f"Tabel 8, H = {angka(t.tinggi_m, 2)} m",
            "tabel_9": f"Tabel 9, H = {angka(t.tinggi_m, 2)} m",
            "tebal_0_7": "Ps.7.4",
        }[t.beban_hidup]
        teks = (
            f"h_eq = {angka(hasil.heq_m, 2)} m ({sumber}), setara beban merata "
            f"γ_s·h_eq = {angka(t.gamma_kn_m3, 1)} × {angka(hasil.heq_m, 2)} = "
            f"{angka(t.gamma_kn_m3 * hasil.heq_m, 1)} kPa"
        )
    ui.label(teks).classes("text-xs opacity-70").mark("tanah-heq")


@ui.refreshable
def _geometri() -> None:
    ui.html(_responsif(svg_geometri(SESI.proyek.tekanan_tanah, _palet())), sanitize=False).classes(
        "w-full"
    ).mark("tanah-geometri")


def _ubah_pilihan(kunci: str) -> Any:
    def tulis(e: Any) -> None:
        _st()[kunci] = e.value
        _beban.refresh()

    return tulis


def _kontrol_beban() -> None:
    """Kontrol gambar beban, dibangun sekali per halaman.

    Tidak ikut di-refresh saat proyek berubah sehingga panel tips yang terbuka,
    fokus, dan nilai isian tetap; :func:`_selaraskan_kontrol` memperbarui
    opsinya di tempat.
    """
    st = _st()
    kontrol: dict[str, Any] = {}
    lateral = [h.varian for h in _hasil_hitung().varian if h.sisi == "belakang"]
    if lateral and st["varian"] not in lateral:
        st["varian"] = lateral[0]
    opsi = {v: LABEL_TOGGLE.get(v, v) for v in lateral} or {"A": "Aktif (A)"}
    with ui.column().classes("w-full gap-2") as wadah:
        with ui.row().classes("items-center gap-4"):
            kontrol["varian"] = (
                ui.toggle(opsi, value=st["varian"] if st["varian"] in opsi else None)
                .props("dense no-caps")
                .on_value_change(_ubah_pilihan("varian"))
                .mark("tanah-varian")
            )
            ui.select(KEADAAN, value=st["keadaan"], label="Nilai").props("outlined dense").classes(
                "min-w-[220px]"
            ).on_value_change(_ubah_pilihan("keadaan"))
            ui.switch("Pisahkan dinding dan telapak (2 elemen)", value=st["pisah"]).on_value_change(
                _ubah_pisah
            ).mark("tanah-pisah").tooltip(
                "Resultan dibagi di puncak telapak: bagian dinding dan bagian telapak, "
                "dengan lengan dari dasar fondasi dan dari dasar elemennya sendiri"
            )
        with ui.element("div").classes("w-full") as kontrol["tips"]:
            k.tips_aktif_diam()
        with ui.row().classes("items-center gap-2"):
            isian = (
                ui.number(
                    "Elevasi (m dari dasar)",
                    value=st["elevasi"],
                    min=0,
                    step=0.1,
                    format="%.2f",
                )
                .props("outlined dense clearable")
                .classes("w-48")
                .mark("tanah-elevasi")
            )
            isian.on("keydown.enter", lambda: _pakai_elevasi(isian.value))
            isian.on("blur", lambda: _pakai_elevasi(isian.value))
            isian.on("clear", lambda: _pakai_elevasi(None))
            kontrol["elevasi"] = isian
            ui.label(
                "Arahkan mouse ke gambar untuk melihat nilai pada ketinggian itu; klik untuk "
                "menyematkan, atau ketik elevasinya."
            ).classes("text-xs opacity-60")
    kontrol["wadah"] = wadah
    st["kontrol"] = kontrol
    _selaraskan_kontrol()
    SESI.dengar_untuk(wadah, _selaraskan_kontrol)


def _selaraskan_kontrol() -> None:
    """Samakan opsi kontrol dengan proyek tanpa membangun ulang elemennya."""
    st = _st()
    kontrol = st["kontrol"]
    if not kontrol:
        return
    hasil = _hasil_hitung()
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


@ui.refreshable
def _beban() -> None:
    """Gambar beban, panel nilai pada elevasi, dan tabel per elemen."""
    p = SESI.proyek
    hasil = _hasil_hitung()
    if not hasil.varian:
        ui.label("Belum ada varian yang dapat dihitung.").classes("text-sm opacity-70")
        return
    st = _st()
    _selaraskan_kontrol()
    t = p.tekanan_tanah
    pisah = st["pisah"]
    ui.html(
        _responsif(
            svg_beban(
                p,
                st["varian"],
                st["keadaan"],
                _palet(),
                hasil,
                pisah=pisah,
                interaktif=True,
                penanda_m=st["elevasi"],
            )
        ),
        sanitize=False,
    ).classes("w-full").mark("tanah-beban")
    if st["elevasi"] is not None:
        _panel_probe(st["elevasi"], hasil)
    if not pisah:
        return
    ui.label(
        f"Beban per elemen ({KEADAAN[st['keadaan']].lower()}). Dinding: elevasi "
        f"{angka(t.tebal_telapak_m, 2)} - {angka(t.tinggi_m, 2)} m dari dasar fondasi; "
        f"telapak: 0 - {angka(t.tebal_telapak_m, 2)} m. p × B adalah beban garis sepanjang "
        "tinggi elemen untuk lebar tinjau B; lengan lokal diukur dari dasar elemen."
    ).classes("text-xs opacity-70")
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
    st = _st()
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
    keadaan = _st()["keadaan"]
    data = nilai_di_elevasi(p, elevasi, _st()["varian"], keadaan, hasil)
    with ui.card().classes("w-full q-pa-sm").props("flat bordered").mark("tanah-probe"):
        with ui.row().classes("items-center w-full"):
            ui.label(
                f"Elevasi {angka(elevasi, 2)} m dari dasar fondasi, elemen "
                f"{data['elemen'].lower()} ({KEADAAN[keadaan].lower()})"
            ).classes("text-sm font-medium")
            ui.space()
            ui.button("Hapus penanda", icon="close", on_click=lambda: _pakai_elevasi(None)).props(
                "flat dense no-caps size=sm"
            )
        if not data["sisi"]:
            ui.label("Tidak ada tekanan pada elevasi ini.").classes("text-xs opacity-70")
        with ui.row().classes("w-full gap-6 items-start"):
            for sisi in data["sisi"]:
                with ui.column().classes("gap-1"):
                    ui.label(
                        f"{sisi['nama_varian']}, z = {angka(sisi['z_m'], 2)} m dari permukaan"
                    ).classes("text-xs opacity-70")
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
    _st()["pisah"] = bool(e.value)
    _beban.refresh()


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
            "δ (°)": _rentang(v["delta_deg"]),
            "Dipakai": "◀ δ = " + angka(t.delta_deg, 1) + "°" if kunci == t.material_geser else "",
        }
        for kunci, v in data_tanah()["tabel_6"].items()
    ]
    ui.label(
        "Klik baris untuk mengisi δ dengan nilai tengah rentangnya. Hanya dipakai bila tidak "
        "ada data uji (catatan Tabel 6)."
    ).classes("text-xs opacity-70")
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
    ui.label(teks).classes("text-xs opacity-80")


@ui.refreshable
def _tab_89() -> None:
    t = SESI.proyek.tekanan_tanah
    d = data_tanah()
    hasil = _hasil_hitung()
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
    ).classes("text-xs opacity-80")


@ui.refreshable
def _tab_kp() -> None:
    t = SESI.proyek.tekanan_tanah
    d = data_tanah()["faktor_reduksi_kp"]
    hasil = _hasil_hitung()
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
    ui.label(teks).classes("text-xs opacity-80")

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


# ---------------------------------------------------------------------------
# Rekap
# ---------------------------------------------------------------------------
@ui.refreshable
def _hasil() -> None:
    p = SESI.proyek
    hasil = _hasil_hitung()
    with ui.row().classes("w-full gap-3"):
        for simbol, kunci, ket in (
            ("k0", "k0", f"OCR {angka(p.tekanan_tanah.ocr, 2)}"),
            ("ka", "ka", "Coulomb"),
            ("kp", "kp", LABEL_KP_MODE[p.tekanan_tanah.kp_mode].split(":")[0]),
        ):
            nilai = hasil.koefisien.get(kunci)
            k.metrik(simbol, "-" if nilai is None else angka(nilai, 3), ket, ikon="functions")
        k.metrik(
            "h_eq", f"{angka(hasil.heq_m, 2)} m", "beban hidup tambahan", ikon="local_shipping"
        )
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
            ui.label(f"{hv.label}: {hv.catatan}").classes("text-xs opacity-60")

    # Diagram tekanan per kedalaman, varian yang dipilih.
    terpilih = hasil.ambil(_st()["varian"]) or next(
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
            },
            "yAxis": {
                "type": "value",
                "name": "z (m)",
                "inverse": True,
                "axisLabel": {"color": teks},
            },
            "series": seri,
        }
    ).classes("w-full h-80")


def _rentang(nilai: list[float]) -> str:
    lo, hi = nilai
    return f"{lo:g}" if lo == hi else f"{lo:g}-{hi:g}"


# ---------------------------------------------------------------------------
# Halaman
# ---------------------------------------------------------------------------
def halaman() -> None:
    k.judul_halaman(
        "Tekanan Tanah",
        "Beban akibat tekanan tanah (TA) pada kepala jembatan - SNI 1725 Ps.7.4",
        "landscape",
    )
    st = _st()
    st["galat"].clear()
    st["isian"].clear()
    st["kontrol"] = {}
    ui.add_head_html(SKRIP_PROBE)
    ui.on("tanah_probe", _klik_probe)
    p = SESI.proyek
    t = p.tekanan_tanah
    with ui.column().classes("gap-1"):
        with ui.row().classes("items-center gap-6"):
            ui.switch("Tekanan tanah (TA) aktif", value=p.aktif("TA")).on_value_change(
                _nyalakan
            ).mark("tanah-aktif")
            ui.label(
                "Varian dihitung sesuai load case TA: " + ", ".join(p.load_cases["TA"].varian)
            ).classes("text-sm opacity-70")
        _status_ta()

    with ui.row().classes("w-full gap-5 items-start"):
        with ui.column().classes("flex-1 gap-5 min-w-[480px]"):
            with k.kartu("Geometri kepala jembatan", "straighten", "Ps.7.4.4.5"):
                with ui.row().classes("w-full gap-3 items-start"):
                    _angka("tinggi_m", "Tinggi H", "m", min=0.1)
                    _angka("lebar_m", "Lebar tinjau B", "m", min=0.1)
                    _angka("tebal_dinding_m", "Tebal dinding", "m", min=0.05)
                with ui.row().classes("w-full gap-3 items-start"):
                    _angka("tebal_telapak_m", "Tebal telapak", "m", min=0.05)
                    _angka("lebar_kaki_m", "Lebar kaki", "m", min=0)
                    _angka("lebar_tumit_m", "Lebar tumit", "m", min=0)
                ui.label(
                    "H diukur dari permukaan tanah di belakang dinding ke dasar fondasi. "
                    "Gaya dihitung per meter lebar; gaya total = gaya x B."
                ).classes("text-xs opacity-60")

            with k.kartu("Tanah urukan", "terrain", "Ps.7.4.4.6 - 7.4.4.7, Tabel 6"):
                with ui.row().classes("w-full gap-3 items-start"):
                    _angka("gamma_kn_m3", "γ_s", "kN/m³", min=1)
                    _angka("gamma_sat_kn_m3", "γ_sat", "kN/m³", min=1)
                    _angka("phi_deg", "φ'", "°", min=1, max=89)
                    _angka("ocr", "OCR", "", min=1)
                tabel_6 = {
                    kunci: f"{v['label']} ({_rentang(v['delta_deg'])}°)"
                    for kunci, v in data_tanah()["tabel_6"].items()
                }
                _st()["isian"]["material_geser"] = (
                    ui.select(
                        tabel_6,
                        label="Sudut geser dinding dari Tabel 6 (opsional)",
                        value=t.material_geser or None,
                        clearable=True,
                    )
                    .props("outlined dense")
                    .classes("w-full")
                    .on_value_change(
                        lambda e: (
                            pakai_tabel_6(e.value)
                            if (e.value or "") != SESI.proyek.tekanan_tanah.material_geser
                            else None
                        )
                    )
                    .mark("tanah-tabel6")
                )
                with ui.row().classes("w-full gap-3 items-start"):
                    _angka("delta_deg", "δ", "°", min=0, max=89)
                    _angka("beta_deg", "β urukan", "°", min=0, max=89)
                    _angka("theta_deg", "θ dinding", "°", min=1, max=180)
                _koefisien()

            with k.kartu("Metode tekanan lateral", "tune", "Ps.7.4.4.9, Tabel 7"):
                _pilihan("metode_lateral", LABEL_METODE_LATERAL, "Metode")
                _pilihan("tanah_fluida", LABEL_TANAH_FLUIDA, "Tipe tanah (fluida ekivalen)")

            with k.kartu("Beban tambahan", "local_shipping", "Ps.7.4.5.1, 7.4.5.4, Tabel 8 - 9"):
                ui.label("Beban tambahan merata (Ps.7.4.5.1)").classes("text-sm font-medium")
                _angka("qs_kpa", "Beban tambahan merata q_s", "kPa", min=0)
                ui.label("Beban hidup tambahan - lalu lintas di atas urukan (Ps.7.4.5.4)").classes(
                    "text-sm font-medium mt-2"
                )
                ui.label(
                    "Tidak diisi sebagai angka: tinggi tanah ekivalen h_eq ditentukan SNI dari "
                    "Tabel 8 / 9 (menurut H) atau tanah setebal 0,7 m. Pilih sumbernya:"
                ).classes("text-xs opacity-60")
                pilih_hidup = _pilihan(
                    "beban_hidup", LABEL_BEBAN_HIDUP_TANAH, "Sumber h_eq beban hidup tambahan"
                )
                pilih_hidup.mark("tanah-beban-hidup")
                with ui.row().classes("w-full") as baris_jarak:
                    _angka("jarak_tepi_lalu_lintas_m", "Jarak ke tepi lalu lintas", "m", min=0)
                baris_jarak.set_visibility(t.beban_hidup == "tabel_9")
                pilih_hidup.on_value_change(
                    lambda e: baris_jarak.set_visibility(e.value == "tabel_9")
                )
                _heq()

            with k.kartu("Air dan tanah pasif", "water", "Ps.7.4.2, 7.4.4.8, Gambar 2 - 3"):
                with ui.row().classes("w-full gap-3 items-start"):
                    with ui.column().classes("flex-1 min-w-[200px] gap-0"):
                        _st()["isian"]["muka_air_m"] = (
                            ui.number(
                                "Muka air dari dasar (kosong = kering)",
                                value=t.muka_air_m,
                                min=0,
                                suffix="m",
                                format="%g",
                            )
                            .props("outlined dense debounce=500 clearable")
                            .classes("w-full")
                            .on_value_change(_muka_air)
                            .mark("tanah-muka-air")
                        )
                        _info("muka_air_m")
                    _angka("gamma_w_kn_m3", "γ_w", "kN/m³", min=1)
                with ui.row().classes("w-full gap-3 items-start"):
                    _angka("tinggi_pasif_m", "Tinggi tanah pasif Hp", "m", min=0)
                    _angka("c_pasif_kpa", "Kohesi c", "kPa", min=0)
                pilih_kp = _pilihan("kp_mode", LABEL_KP_MODE, "Koefisien pasif kp")
                with ui.row().classes("w-full") as baris_grafik:
                    _angka("kp_grafik", "kp dari Gambar 2 / 3 (δ/φ' = −1)", "", min=0.01)
                with ui.row().classes("w-full") as baris_manual:
                    _angka("kp_manual", "kp akhir (manual)", "", min=0.01)

                def tampil_kp(mode: str) -> None:
                    baris_grafik.set_visibility(mode == "grafik")
                    baris_manual.set_visibility(mode == "manual")

                tampil_kp(t.kp_mode)
                pilih_kp.on_value_change(lambda e: tampil_kp(e.value))

            with k.kartu(
                "Tekanan tanah akibat gempa", "vibration", "SNI 2833:2016 Ps.9.6, Pers.75-79"
            ):
                ui.switch(
                    "Tekanan tanah aktif gempa (load case EAE)", value=p.aktif("EAE")
                ).on_value_change(_nyalakan_eae).mark("tanah-eae")
                pilih_as = _pilihan("sumber_as", LABEL_SUMBER_AS, "Sumber A_s")
                with ui.row().classes("w-full gap-3 items-start"):
                    with ui.row().classes("flex-1") as baris_as:
                        _angka("as_manual", "A_s manual", "g", min=0, step=0.05)
                    _angka("kv", "k_v", "", min=0, max=0.99, step=0.05)
                baris_as.set_visibility(t.sumber_as == "manual")
                pilih_as.on_value_change(lambda e: baris_as.set_visibility(e.value == "manual"))
                _gempa()
                with ui.expansion("Tentang inkremen dinamis", icon="lightbulb").classes(
                    "w-full text-sm"
                ):
                    ui.markdown(
                        "- Load case **EAE** berisi **ΔE_AE = E_AE − E_A** saja: TA statik "
                        "sudah ikut Ekstrem I lewat γ_p, jadi E_AE total akan menghitung "
                        "bagian statik dua kali.\n"
                        "- EAE hanya masuk **Ekstrem I** (faktor 1,0, tidak dibagi R) dan "
                        "ASD gempa fondasi (0,70).\n"
                        "- Hanya berat tanah: beban tambahan, beban hidup, dan air tidak ikut; "
                        "timbunan dianggap tidak jenuh.\n"
                        "- Tekanan pasif gempa E_PE tidak ditinjau (OQ-30)."
                    ).classes("text-xs")

        with ui.column().classes("flex-1 gap-5 min-w-[520px]"):
            with k.kartu("Ilustrasi geometri", "architecture", "penampang sesuai skala masukan"):
                _geometri()
            with k.kartu("Tabel bantu SNI", "menu_book", "SNI 1725:2016 Tabel 6 - 9, Gambar 2 - 3"):
                with ui.tabs().props("dense no-caps align=left").classes("w-full") as tabs:
                    tab6 = ui.tab("Tabel 6")
                    tab7 = ui.tab("Tabel 7")
                    tab89 = ui.tab("Tabel 8 / 9")
                    tabkp = ui.tab("Gambar 2 / 3")
                with ui.tab_panels(tabs, value=tab6).classes("w-full").mark("tanah-tabel-bantu"):
                    with ui.tab_panel(tab6).classes("p-0 pt-2"):
                        _tab_6()
                    with ui.tab_panel(tab7).classes("p-0 pt-2"):
                        _tab_7()
                    with ui.tab_panel(tab89).classes("p-0 pt-2"):
                        _tab_89()
                    with ui.tab_panel(tabkp).classes("p-0 pt-2"):
                        _tab_kp()
            with k.kartu("Rumus", "functions", "SNI 1725:2016 Ps.7.4"):
                for kunci in (
                    "ta_lateral",
                    "ta_k0",
                    "ta_ka",
                    "ta_kp",
                    "ta_fluida",
                    "ta_timbunan",
                    "ta_beban_hidup",
                    "ta_gempa_kae",
                    "ta_gempa_eae",
                ):
                    k.rumus(kunci)

    with k.kartu("Beban pada kepala jembatan", "south_west", "diagram tekanan dan resultan"):
        _kontrol_beban()
        _beban()
    with k.kartu("Rekap gaya per varian", "table_chart", "Tabel 5"):
        _hasil()

    _sinkron()
    for fn in (
        _sinkron.refresh,
        _status_ta.refresh,
        _info.refresh,
        _koefisien.refresh,
        _heq.refresh,
        _gempa.refresh,
        _geometri.refresh,
        _tab_6.refresh,
        _tab_7.refresh,
        _tab_89.refresh,
        _tab_kp.refresh,
        _beban.refresh,
        _hasil.refresh,
    ):
        SESI.dengar(fn)
