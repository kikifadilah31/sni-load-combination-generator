"""Halaman Beban Angin: EWS, EWL, angin saat konstruksi, profil sepanjang jembatan."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import LABEL_KONDISI_HULU, LABEL_MODE_SUDUT_ANGIN, LABEL_SUMBER_TINGGI
from core.loads.angin import (
    KODE_ANGIN,
    faktor_konstruksi,
    faktor_minimum,
    info_komponen,
    kecepatan_rencana,
    label_komponen,
    minimum_kn_m,
    pb_sudut,
    profil_angin,
    rekap_angin,
    sudut_tabel,
)
from report.lembar_angin import sumber_lembar_angin
from report.pdf import buat_pdf_beban_angin
from ui_nicegui import grafik, shell
from ui_nicegui import komponen as k
from ui_nicegui.halaman.lembar import baris_unduh
from ui_nicegui.halaman.model import baris_model
from ui_nicegui.state import SESI


def _nyalakan(kode: str) -> Any:
    @k.aman
    def tulis(e: Any) -> None:
        SESI.ubah(lambda p: setattr(p.load_cases[kode], "aktif", bool(e.value)))

    return tulis


def _opsional(field: str) -> Any:
    """Field float opsional: 0 atau kosong berarti None."""

    @k.aman
    def tulis(e: Any) -> None:
        nilai = e.value if e.value else None
        if nilai != getattr(SESI.proyek.beban_angin, field):
            SESI.perbarui("beban_angin", **{field: nilai})

    return tulis


@ui.refreshable
def _hasil() -> None:
    p = SESI.efektif
    ba = p.beban_angin
    if not (p.aktif("EWS") or p.aktif("EWL") or p.aktif("EWK")):
        ui.label("Beban angin nonaktif.").classes("teks-sub")
        return
    pb0 = pb_sudut(ba, 0)[0]
    if ba.sumber_tinggi == "penampang":
        ket_minimum = "faktor k dihitung per titik"
    else:
        ket_minimum = f"k = {faktor_minimum(ba):.3f}"
    nilai = [
        ("V_DZ", f"{kecepatan_rencana(ba):.2f} km/jam", f"dari V_B = {ba.v_b_kmh:g} km/jam"),
        ("P_B", f"{pb0 * 1000:.2f} kPa", f"{info_komponen(ba)['nama']}, sudut serang 0"),
        ("Minimum", f"{minimum_kn_m(ba):g} kN/m", ket_minimum),
    ]
    if p.aktif("EWK"):
        nilai.append(("Pengali EWK", f"{faktor_konstruksi(ba):.4f}", "(ln R_K / ln R_0)²"))
    k.baris_nilai(nilai)
    baris = [
        {kunci: (round(v, 4) if isinstance(v, float) else v) for kunci, v in r.items()}
        for r in rekap_angin(p)
    ]
    k.tabel(baris, tinggi="h-32" if len(baris) == 1 else "h-72")
    profil = profil_angin(p)
    if profil is not None:
        ui.echart(grafik.opsi_profil_angin(profil, gelap=shell.gelap())).classes("w-full h-96")


def _teks(field: str) -> Any:
    """Handler teks: string kosong tidak ditulis (field arah wajib terisi)."""

    @k.aman
    def tulis(e: Any) -> None:
        nilai = str(e.value or "").strip().upper()
        if nilai and nilai != getattr(SESI.proyek.beban_angin, field):
            SESI.perbarui("beban_angin", **{field: nilai})

    return tulis


def _kartu_kecepatan() -> None:
    ba = SESI.proyek.beban_angin
    with k.kartu("Kecepatan angin rencana", "speed", rujukan="Tabel 28"):
        ui.select(
            LABEL_KONDISI_HULU, label="Kondisi permukaan hulu", value=ba.kondisi_hulu
        ).classes("w-full").on_value_change(k.perbarui("beban_angin", "kondisi_hulu"))
        with ui.row().classes("w-full gap-3 no-wrap"):
            for label, nilai, simpan in (
                ("V_B", ba.v_b_kmh, k.perbarui("beban_angin", "v_b_kmh")),
                ("V_10 (0 = V_B)", ba.v_10_kmh or 0, _opsional("v_10_kmh")),
            ):
                isian = (
                    ui.number(label, value=nilai, min=0, suffix="km/jam", format="%g")
                    .props("debounce=500")
                    .classes("flex-1 min-w-0")
                    .on_value_change(simpan)
                )
                k.label_simbol(isian)
        ui.number("Elevasi Z", value=ba.z_m, min=0.1, suffix="m", format="%g").props(
            "debounce=500"
        ).classes("w-full").on_value_change(k.perbarui("beban_angin", "z_m"))


def _kartu_struktur() -> None:
    ba = SESI.proyek.beban_angin
    with k.kartu("Struktur atas", "view_in_ar", rujukan="Tabel 29 - 30"):
        ui.select(label_komponen(), label="Komponen bangunan atas", value=ba.komponen).classes(
            "w-full"
        ).on_value_change(k.perbarui("beban_angin", "komponen"))
        if not SESI.hanya_hitung:
            ui.select(
                LABEL_SUMBER_TINGGI, label="Sumber tinggi bidang angin", value=ba.sumber_tinggi
            ).classes("w-full").on_value_change(k.perbarui("beban_angin", "sumber_tinggi"))
        with ui.row().classes("w-full gap-3 no-wrap"):
            ui.number(
                "Tinggi bidang H (0 = belum)" if SESI.hanya_hitung else "H manual (0 = belum)",
                value=ba.tinggi_m or 0,
                min=0,
                suffix="m",
                format="%g",
            ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(_opsional("tinggi_m"))
            if not SESI.hanya_hitung:
                ui.number(
                    "Tinggi di atas lantai",
                    value=ba.tinggi_tambahan_m,
                    min=0,
                    suffix="m",
                    format="%g",
                ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
                    k.perbarui("beban_angin", "tinggi_tambahan_m")
                )
        ui.select(LABEL_MODE_SUDUT_ANGIN, label="Sudut serang", value=ba.mode_sudut).classes(
            "w-full"
        ).on_value_change(k.perbarui("beban_angin", "mode_sudut"))

        @k.aman
        def pilih_sudut(e: Any) -> None:
            nilai = sorted(int(x) for x in (e.value or []))
            if nilai != SESI.proyek.beban_angin.sudut_deg:
                SESI.perbarui("beban_angin", sudut_deg=nilai)

        ui.select(
            {s: f"{s}°" for s in sudut_tabel() if s},
            label="Sudut longitudinal",
            value=[s for s in ba.sudut_deg if s],
            multiple=True,
        ).props("use-chips").classes("w-full").on_value_change(pilih_sudut)
        if SESI.hanya_hitung:
            ui.label("H mencakup gelagar, pelat, dan barrier atau railing.").classes("teks-bantu")
            return
        with ui.row().classes("w-full gap-3 no-wrap"):
            for field, label, bantu in (
                ("arah_lateral", "Arah melintang (DIR)", "mis. GY atau LY"),
                ("arah_longitudinal", "Arah memanjang (DIR)", "mis. GX atau LX"),
            ):
                ui.input(label, value=getattr(ba, field)).props("debounce=600").classes(
                    "flex-1 min-w-0"
                ).on_value_change(_teks(field)).tooltip(bantu)


def _kartu_kendaraan() -> None:
    ba = SESI.proyek.beban_angin
    with (
        k.kartu("Angin pada kendaraan (EWL)", "directions_car", rujukan="Ps.9.6.1.2"),
        ui.row().classes("w-full gap-3 no-wrap"),
    ):
        ui.number(
            "Eksentrisitas",
            value=ba.ewl_eksentrisitas_m,
            min=0,
            max=20,
            step=0.1,
            suffix="m",
            format="%.3f",
        ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
            k.perbarui("beban_angin", "ewl_eksentrisitas_m")
        ).tooltip("Lengan angin kendaraan: 1,8 m di atas permukaan jalan")
        ui.input("Arah eksentrisitas", value=ba.ewl_arah_eksentrisitas).props(
            "debounce=600"
        ).classes("flex-1 min-w-0").on_value_change(_teks("ewl_arah_eksentrisitas"))


def _kartu_konstruksi() -> None:
    ba = SESI.proyek.beban_angin
    with k.kartu(
        "Angin saat konstruksi",
        "construction",
        rujukan="PBM 13/2025 Ps.5.1.9",
        bantuan=(
            "Besaran aksi sebanding ln periode ulang: tekanan konstruksi = tekanan rencana × "
            "(ln R_K / ln R_0)²."
        ),
    ):
        with ui.row().classes("w-full gap-3 no-wrap"):
            ui.number(
                "Periode ulang rencana",
                value=ba.periode_ulang_rencana_tahun,
                min=1.1,
                suffix="tahun",
                format="%g",
            ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
                k.perbarui("beban_angin", "periode_ulang_rencana_tahun")
            )
            ui.number(
                "Periode ulang konstruksi",
                value=ba.periode_ulang_konstruksi_tahun,
                min=1.1,
                suffix="tahun",
                format="%g",
            ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
                k.perbarui("beban_angin", "periode_ulang_konstruksi_tahun")
            )
        with ui.row().classes("w-full gap-3 no-wrap"):
            ui.number(
                "H konstruksi (0 = sama dengan H)"
                if SESI.hanya_hitung
                else "H konstruksi (0 = manual)",
                value=ba.tinggi_konstruksi_m or 0,
                min=0,
                suffix="m",
                format="%g",
            ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
                _opsional("tinggi_konstruksi_m")
            )
            if not SESI.hanya_hitung:
                ui.number(
                    "Di atas lantai",
                    value=ba.tinggi_tambahan_konstruksi_m,
                    min=0,
                    suffix="m",
                    format="%g",
                ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
                    k.perbarui("beban_angin", "tinggi_tambahan_konstruksi_m")
                ).tooltip("Saat konstruksi umumnya 0 karena railing belum terpasang")


def halaman() -> None:
    k.judul_halaman(
        "Beban Angin",
        "Angin pada struktur, kendaraan, dan saat konstruksi (SNI 1725 Ps.9.6)",
        "air",
    )
    p = SESI.proyek
    with ui.row().classes("items-center gap-6"):
        for kode, label in (
            ("EWS", "Struktur (EWS)"),
            ("EWL", "Kendaraan (EWL)"),
            ("EWK", "Saat konstruksi (EWK)"),
        ):
            ui.switch(label, value=p.aktif(kode)).props("dense").on_value_change(_nyalakan(kode))
    unduh = baris_unduh(
        "beban_angin",
        "angin",
        lambda: SESI.efektif,
        sumber_lembar_angin,
        buat_pdf_beban_angin,
    )

    def selaraskan_unduh() -> None:
        unduh.set_visibility(any(SESI.proyek.aktif(kode) for kode in KODE_ANGIN))

    selaraskan_unduh()
    SESI.dengar_untuk(unduh, selaraskan_unduh)
    if not SESI.hanya_hitung:
        baris_model()

    with k.tata_letak() as (kiri, kanan):
        with kiri:
            _kartu_kecepatan()
            _kartu_struktur()
            if not SESI.hanya_hitung:
                _kartu_kendaraan()
            _kartu_konstruksi()
        with (
            kanan,
            k.kartu(
                "Besaran beban angin",
                "table_chart",
                bantuan="Per sudut serang (kN/m), untuk seluruh lebar jembatan. EWL bekerja "
                "1,8 m di atas lantai."
                if SESI.hanya_hitung
                else "Per sudut serang (kN/m). Grafik tampil bila H diambil dari penampang.",
            ),
        ):
            _hasil()
    k.panel_rumus(
        ("v_dz", "p_d", "w_ews", "w_ewl", "angin_konstruksi"), "SNI 1725 Ps.9.6, PBM 13/P/BM/2025"
    )
    SESI.dengar(_hasil.refresh)
