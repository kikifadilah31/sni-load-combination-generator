"""Isian halaman Tekanan Tanah: pesan di bawah isian, penanda tab, dan lima tab isian."""

from __future__ import annotations

from collections.abc import Callable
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
    as_gempa,
    data_tanah,
)
from report.tanah_svg import angka, angka_gamma
from ui_nicegui import komponen as k
from ui_nicegui.halaman.tanah.dasar import hasil_hitung, rentang, tampilan
from ui_nicegui.state import SESI, GagalUbah

#: Keterangan rentang sah di bawah isian (abu-abu bila tidak ada peringatan).
BANTUAN = {
    "muka_air_m": "kosong = kering",
    "tebal_dinding_m": "di dasar dinding, tepat di atas telapak",
    "phi_deg": "sudut geser efektif urukan",
    "delta_deg": "dari uji atau Tabel 6; untuk pasif dibatasi φ'/2",
    "beta_deg": "harus ≤ φ'",
    "theta_deg": "90 = tegak, > 90 condong ke kaki",
    "jarak_tepi_lalu_lintas_m": "< 0,3 m memakai kolom 0 m Tabel 9",
    "kp_grafik": "dibaca pada kurva δ/φ' = −1",
    "kv": "SNI 2833: umumnya diambil 0",
    "as_manual": "percepatan puncak di permukaan, dalam g",
    "qs_kpa": "beban mati di atas urukan, mis. perkerasan atau pelat injak",
    "geofoam_sudut_deg": "dari horizontal, mulai dari ujung tumit; 90 = tegak",
    "geofoam_perkerasan_m": "seluruh lapisan di atas geofoam",
    "geofoam_gamma_kn_m3": "NCHRP 529: 1 kN/m³, termasuk serapan air",
}
#: Keterangan yang berbeda pada metode Geofoam.
BANTUAN_GEOFOAM = {
    "phi_deg": "sudut geser efektif tanah asli",
    "qs_kpa": "beban mati lain; perkerasan sudah diisi di tab Tanah",
}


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
            tampilan()["galat"][field] = pesan
    else:
        for field in nilai:
            tampilan()["galat"].pop(field, None)
    _info.refresh()
    tandai_tab()


def _tulis(field: str) -> Any:
    def tulis(e: Any) -> None:
        nilai = getattr(e, "value", e)
        if nilai is None or nilai == "":
            return
        if nilai == getattr(SESI.proyek.tekanan_tanah, field) and field not in tampilan()["galat"]:
            return
        _simpan(**{field: nilai})

    return tulis


@ui.refreshable
def _info(field: str) -> None:
    """Penolakan (merah), peringatan (kuning), atau keterangan (abu-abu)."""
    if field in tampilan()["galat"]:
        with (
            ui.row().classes("items-start gap-1 no-wrap text-negative").mark(f"tanah-galat-{field}")
        ):
            ui.icon("error", size="xs").classes("mt-[2px]")
            ui.label(tampilan()["galat"][field]).classes("text-xs")
        return
    pesan = hasil_hitung().peringatan_field.get(field, [])
    for teks in pesan:
        with (
            ui.row()
            .classes("items-start gap-1 no-wrap text-warning")
            .mark(f"tanah-peringatan-{field}")
        ):
            ui.icon("warning", size="xs").classes("mt-[2px]")
            ui.label(teks).classes("text-xs")
    bantuan = BANTUAN
    if SESI.proyek.tekanan_tanah.metode_lateral == "geofoam":
        bantuan = BANTUAN | BANTUAN_GEOFOAM
    if not pesan and field in bantuan:
        ui.label(bantuan[field]).classes("teks-bantu")


def _angka(field: str, label: str, suffix: str = "", **opsi: Any) -> ui.number:
    t = SESI.proyek.tekanan_tanah
    with ui.column().classes("flex-1 min-w-[120px] gap-0"):
        isian = (
            ui.number(label, value=getattr(t, field), suffix=suffix, format="%g", **opsi)
            .props("debounce=500")
            .classes("w-full")
            .on_value_change(_tulis(field))
            .mark(f"tanah-{field}")
        )
        _info(field)
    k.label_simbol(isian)
    tampilan()["isian"][field] = isian
    return isian


def _pilihan(field: str, opsi: dict[str, str], label: str, **lain: Any) -> ui.select:
    t = SESI.proyek.tekanan_tanah
    with ui.column().classes("w-full gap-0"):
        pilih = (
            ui.select(opsi, label=label, value=getattr(t, field), **lain)
            .classes("w-full")
            .on_value_change(_tulis(field))
            .mark(f"tanah-{field}")
        )
        _info(field)
    k.label_simbol(pilih)
    tampilan()["isian"][field] = pilih
    return pilih


@k.aman
def nyalakan(e: Any) -> None:
    SESI.ubah(lambda p: setattr(p.load_cases["TA"], "aktif", bool(e.value)))


@k.aman
def _nyalakan_eae(e: Any) -> None:
    SESI.ubah(lambda p: setattr(p.load_cases["EAE"], "aktif", bool(e.value)))


def _muka_air(e: Any) -> None:
    nilai = None if e.value is None or e.value == "" else float(e.value)
    if nilai != SESI.proyek.tekanan_tanah.muka_air_m or "muka_air_m" in tampilan()["galat"]:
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
    for field, isian in tampilan()["isian"].items():
        if field in tampilan()["galat"] or isian.is_deleted:
            continue
        nilai = getattr(t, field)
        if field == "material_geser":
            nilai = nilai or None
        if isian.value != nilai:
            isian.value = nilai


@ui.refreshable
def _gempa() -> None:
    """Parameter dan hasil tekanan tanah aktif gempa (SNI 2833 Ps.9.6)."""
    p = SESI.proyek
    if not p.aktif("EAE"):
        ui.label("Nyalakan saklar di atas untuk menghitung inkremen dinamis gempa.").classes(
            "teks-bantu"
        ).mark("tanah-eae-nonaktif")
        return
    hasil = hasil_hitung()
    koef = hasil.koefisien
    a_s, sumber = as_gempa(p)
    if p.tekanan_tanah.sumber_as == "spektrum" and not p.gempa.spektrum.aktif:
        ui.link("Isi spektrum di halaman Gempa", "/gempa").classes("text-sm text-primary")
    baris = [
        ("A_s", f"{angka(a_s, 3)} g", sumber),
        ("k_h", angka(koef.get("kh", 0.0), 3), "0,5 A_s (Pers.79)"),
        ("θ", f"{angka(koef.get('theta_s', 0.0), 2)}°", "arctan k_h / (1 − k_v)"),
        (
            "K_AE",
            "-" if "K_AE" not in koef else angka(koef["K_AE"], 3),
            f"statik ka = {angka(koef.get('ka', 0.0), 3)}",
        ),
    ]
    ae = hasil.ambil("AE")
    if ae is not None:
        lebar = p.tekanan_tanah.lebar_m
        komp = ae.komponen[0]
        p_atas = komp.titik[0][1]
        baris += [
            ("E_AE", f"{angka(koef['E_AE'], 1)} kN/m", "total (Pers.75)"),
            ("E_A", f"{angka(koef['E_A'], 1)} kN/m", "statik ½·γ·H²·ka"),
            (
                "ΔE_AE",
                f"{angka(ae.total(), 1)} kN/m",
                f"{angka(ae.total() * lebar, 0)} kN untuk B, "
                f"{angka(komp.lengan_m, 2)} m di atas dasar",
            ),
            (
                "p",
                f"{angka(p_atas, 2)} kPa",
                f"di puncak ({angka(p_atas * lebar, 1)} kN/m untuk B), nol di dasar",
            ),
        ]
    k.daftar_nilai(baris).mark("tanah-eae-hasil")


@ui.refreshable
def _heq() -> None:
    t = SESI.proyek.tekanan_tanah
    hasil = hasil_hitung()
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
            f"γ_s·h_eq = {angka_gamma(t.gamma_kn_m3)} × {angka(hasil.heq_m, 2)} = "
            f"{angka_gamma(round(t.gamma_kn_m3 * hasil.heq_m, 2))} kPa"
        )
    k.simbol(teks).classes("teks-bantu").mark("tanah-heq")


# ---------------------------------------------------------------------------
# Penanda tab
# ---------------------------------------------------------------------------
TAB = {
    "geometri": "Geometri",
    "tanah": "Tanah",
    "beban": "Beban",
    "air": "Air & pasif",
    "gempa": "Gempa",
}
#: Field isian per tab, supaya penolakan dan peringatan terlihat dari tab lain.
FIELD_TAB = {
    "geometri": (
        "tinggi_m",
        "lebar_m",
        "tebal_dinding_m",
        "tebal_telapak_m",
        "lebar_kaki_m",
        "lebar_tumit_m",
    ),
    "tanah": (
        "gamma_kn_m3",
        "gamma_sat_kn_m3",
        "phi_deg",
        "ocr",
        "material_geser",
        "delta_deg",
        "beta_deg",
        "theta_deg",
        "metode_lateral",
        "tanah_fluida",
        "geofoam_sudut_deg",
        "geofoam_perkerasan_m",
        "geofoam_gamma_perkerasan_kn_m3",
        "geofoam_gamma_kn_m3",
    ),
    "beban": ("qs_kpa", "beban_hidup", "jarak_tepi_lalu_lintas_m"),
    "air": (
        "muka_air_m",
        "gamma_w_kn_m3",
        "tinggi_pasif_m",
        "c_pasif_kpa",
        "kp_mode",
        "kp_grafik",
        "kp_manual",
    ),
    "gempa": ("sumber_as", "as_manual", "kv"),
}


def tandai_tab() -> None:
    """Titik merah (isian ditolak) atau kuning (peringatan) pada tab isian."""
    st = tampilan()
    peringatan = hasil_hitung().peringatan_field
    for nama, titik in st["tanda"].items():
        if titik.is_deleted:
            continue
        ditolak = any(f in st["galat"] for f in FIELD_TAB[nama])
        diperingatkan = any(f in peringatan for f in FIELD_TAB[nama])
        titik.props(f"color={'negative' if ditolak else 'warning'}")
        titik.set_visibility(ditolak or diperingatkan)


# ---------------------------------------------------------------------------
# Tab isian
# ---------------------------------------------------------------------------
def _baris() -> ui.row:
    return ui.row().classes("w-full gap-3 items-start")


def _isian_geometri() -> None:
    k.bagian(
        "Kepala jembatan",
        "Ps.7.4.4.5",
        "**H** diukur dari permukaan tanah di belakang dinding ke dasar fondasi.\n\n"
        "Gaya dihitung per meter lebar; gaya total = gaya × B.",
    )
    with _baris():
        _angka("tinggi_m", "Tinggi H", "m", min=0.1)
        _angka("lebar_m", "Lebar tinjau B", "m", min=0.1)
    with _baris():
        _angka("tebal_dinding_m", "Tebal dinding", "m", min=0.05)
        _angka("tebal_telapak_m", "Tebal telapak", "m", min=0.05)
    with _baris():
        _angka("lebar_kaki_m", "Lebar kaki", "m", min=0)
        _angka("lebar_tumit_m", "Lebar tumit", "m", min=0)


def _isian_tanah() -> None:
    k.bagian("Metode tekanan lateral", "Ps.7.4.4.9, Tabel 7; NCHRP 529")
    _pilihan("metode_lateral", LABEL_METODE_LATERAL, "Metode")
    with ui.column().classes("w-full gap-3") as khusus_fluida:
        _pilihan("tanah_fluida", LABEL_TANAH_FLUIDA, "Tipe tanah (fluida ekivalen)")
    with ui.column().classes("w-full gap-3").mark("tanah-geofoam") as khusus_geofoam:
        k.bagian(
            "Geofoam",
            "NCHRP Report 529 Bab 6",
            "- Dinding dianggap tegak dan permukaan datar.\n"
            "- Berat jenis dan φ' di bawah adalah milik **tanah asli** di belakang geofoam.\n"
            "- Tekanan perkerasan, q_s, dan beban hidup = 1/10 tegangan vertikalnya.\n"
            "- Tekanan tanah asli diteruskan penuh ke dinding.\n"
            "- Hanya kondisi aktif yang dihitung.",
        )
        with _baris():
            _angka("geofoam_sudut_deg", "Sudut galian tanah asli", "°")
            _angka("geofoam_gamma_kn_m3", "γ geofoam", "kN/m³")
        with _baris():
            _angka("geofoam_perkerasan_m", "Tebal perkerasan", "m")
            _angka("geofoam_gamma_perkerasan_kn_m3", "γ perkerasan", "kN/m³")
        k.bagian("Tanah asli di belakang geofoam")
    with ui.column().classes("w-full") as judul_urukan:
        k.bagian("Tanah urukan", "Ps.7.4.4.6 - 7.4.4.7")
    with _baris():
        # Tanpa batas bawah: timbunan ringan < 1 kN/m³ sah, dan 0 ditolak model dengan pesan, bukan
        # diganti diam-diam saat kursor keluar.
        _angka("gamma_kn_m3", "γ_s", "kN/m³")
        _angka("gamma_sat_kn_m3", "γ_sat", "kN/m³", min=1)
    with _baris():
        _angka("phi_deg", "φ'", "°", min=1, max=89)
        with ui.element("div").classes("flex-1") as kolom_ocr:
            _angka("ocr", "OCR", "", min=1)
    with ui.column().classes("w-full gap-3") as khusus_urukan:
        _sudut_urukan()

    def tampil_metode() -> None:
        metode = SESI.proyek.tekanan_tanah.metode_lateral
        khusus_fluida.set_visibility(metode == "fluida_ekivalen")
        khusus_geofoam.set_visibility(metode == "geofoam")
        for elemen in (judul_urukan, kolom_ocr, khusus_urukan):
            elemen.set_visibility(metode != "geofoam")

    tampil_metode()
    SESI.dengar_untuk(khusus_geofoam, tampil_metode)


def _sudut_urukan() -> None:
    """Tabel 6 dan sudut delta, beta, theta; tidak dipakai metode Geofoam."""
    t = SESI.proyek.tekanan_tanah
    k.bagian(
        "Sudut dinding dan urukan",
        "Tabel 6",
        "Pilih material untuk mengisi δ dengan nilai tengah rentang Tabel 6. Hanya dipakai "
        "bila tidak ada data uji.",
    )
    tabel_6 = {
        kunci: f"{v['label']} ({rentang(v['delta_deg'])}°)"
        for kunci, v in data_tanah()["tabel_6"].items()
    }
    tampilan()["isian"]["material_geser"] = (
        ui.select(
            tabel_6,
            label="Material dari Tabel 6 (opsional)",
            value=t.material_geser or None,
            clearable=True,
        )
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
    with _baris():
        _angka("delta_deg", "δ", "°", min=0, max=89)
        _angka("beta_deg", "β urukan", "°", min=0, max=89)
        _angka("theta_deg", "θ dinding", "°", min=1, max=180)


def _isian_beban() -> None:
    t = SESI.proyek.tekanan_tanah
    k.bagian("Beban merata", "Ps.7.4.5.1")
    _angka("qs_kpa", "Beban tambahan merata q_s", "kPa", min=0)
    k.bagian(
        "Beban hidup lalu lintas",
        "Ps.7.4.5.4",
        "Lalu lintas di atas urukan tidak diisi sebagai angka. SNI menggantinya dengan tinggi "
        "tanah ekivalen dari Tabel 8 / 9 (menurut H) atau tanah setebal 0,7 m.",
    )
    pilih = _pilihan("beban_hidup", LABEL_BEBAN_HIDUP_TANAH, "Sumber h_eq")
    pilih.mark("tanah-beban-hidup")
    with ui.row().classes("w-full") as baris_jarak:
        _angka("jarak_tepi_lalu_lintas_m", "Jarak ke tepi lalu lintas", "m", min=0)
    baris_jarak.set_visibility(t.beban_hidup == "tabel_9")
    pilih.on_value_change(lambda e: baris_jarak.set_visibility(e.value == "tabel_9"))
    _heq()


def _isian_air() -> None:
    t = SESI.proyek.tekanan_tanah
    k.bagian("Air tanah", "Ps.7.4.2")
    with _baris():
        with ui.column().classes("flex-1 min-w-[120px] gap-0"):
            tampilan()["isian"]["muka_air_m"] = (
                ui.number("Muka air dari dasar", value=t.muka_air_m, min=0, suffix="m", format="%g")
                .props("debounce=500 clearable")
                .classes("w-full")
                .on_value_change(_muka_air)
                .mark("tanah-muka-air")
            )
            _info("muka_air_m")
        _angka("gamma_w_kn_m3", "γ_w", "kN/m³", min=1)
    k.bagian(
        "Tanah pasif di depan dinding",
        "Ps.7.4.4.8",
        "Isi **Hp** = 0 bila tanah pasif tidak diperhitungkan. Pembacaan kp dari Gambar 2 / 3 "
        "dijelaskan di *Tabel bantu SNI* di bawah halaman.",
    )
    with _baris():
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


def _isian_gempa() -> None:
    p = SESI.proyek
    t = p.tekanan_tanah
    k.bagian(
        "Tekanan tanah aktif gempa",
        "SNI 2833 Ps.9.6",
        "- Load case **EAE** berisi inkremen **ΔE_AE = E_AE − E_A** saja: tekanan statik sudah "
        "ikut Ekstrem I lewat TA.\n"
        "- EAE hanya masuk **Ekstrem I** (faktor 1,0, tidak dibagi R) dan ASD gempa fondasi "
        "(0,70).\n"
        "- Bentuknya segitiga terbalik, resultan 2H/3 dari dasar.\n"
        "- Hanya berat tanah: beban tambahan, beban hidup, dan air tidak ikut; timbunan "
        "dianggap tidak jenuh.\n"
        "- Tekanan pasif gempa E_PE tidak ditinjau (OQ-30).",
    )
    saklar = (
        ui.switch("Load case EAE aktif", value=p.aktif("EAE"))
        .props("dense")
        .on_value_change(_nyalakan_eae)
        .mark("tanah-eae")
    )
    SESI.dengar_untuk(saklar, lambda: saklar.set_value(SESI.proyek.aktif("EAE")))
    pilih_as = _pilihan("sumber_as", LABEL_SUMBER_AS, "Sumber A_s")
    with _baris():
        with ui.row().classes("flex-1") as baris_as:
            _angka("as_manual", "A_s manual", "g", min=0, step=0.05)
        _angka("kv", "k_v", "", min=0, max=0.99, step=0.05)
    baris_as.set_visibility(t.sumber_as == "manual")
    pilih_as.on_value_change(lambda e: baris_as.set_visibility(e.value == "manual"))
    _gempa()


ISI_TAB = {
    "geometri": _isian_geometri,
    "tanah": _isian_tanah,
    "beban": _isian_beban,
    "air": _isian_air,
    "gempa": _isian_gempa,
}


def panel_isian(saat_pindah: Callable[[str], None]) -> None:
    """Kartu isian bertab; ``saat_pindah`` menerima nama tab yang dibuka."""
    st = tampilan()

    def pindah(e: Any) -> None:
        st["tab"] = e.value
        saat_pindah(e.value)

    with k.kartu():
        with (
            ui.tabs()
            .props("dense no-caps align=left breakpoint=0 active-color=primary")
            .classes("w-full tab-rapat")
            .mark("tanah-tab") as tabs
        ):
            for nama, judul in TAB.items():
                with ui.tab(nama, label=judul):
                    st["tanda"][nama] = (
                        ui.badge().props("floating rounded").mark(f"tanah-tanda-{nama}")
                    )
        with ui.tab_panels(tabs, value=st["tab"]).classes("w-full bg-transparent"):
            for nama, isi in ISI_TAB.items():
                with (
                    ui.tab_panel(nama).classes("p-0 pt-1"),
                    ui.column().classes("w-full gap-3"),
                ):
                    isi()
        tabs.on_value_change(pindah)
        tandai_tab()
        SESI.dengar_untuk(tabs, tandai_tab)
    _sinkron()


SEGARKAN = (_sinkron.refresh, _info.refresh, _heq.refresh, _gempa.refresh)
