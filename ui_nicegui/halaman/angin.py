"""Halaman Beban Angin: EWS, EWL, angin saat konstruksi, profil sepanjang jembatan."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import LABEL_KONDISI_HULU, LABEL_MODE_SUDUT_ANGIN, LABEL_SUMBER_TINGGI
from core.loads.angin import (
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
from ui_nicegui import grafik, shell
from ui_nicegui import komponen as k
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
    p = SESI.proyek
    ba = p.beban_angin
    if not (p.aktif("EWS") or p.aktif("EWL") or p.aktif("EWK")):
        ui.label("Beban angin nonaktif.").classes("text-sm opacity-70")
        return
    pb0 = pb_sudut(ba, 0)[0]
    with ui.row().classes("w-full gap-3"):
        k.metrik("V_DZ", f"{kecepatan_rencana(ba):.2f} km/jam", f"V_B {ba.v_b_kmh:g} km/jam", "air")
        k.metrik("P_B sudut 0", f"{pb0 * 1000:.2f} kPa", info_komponen(ba)["nama"], "compress")
        k.metrik(
            "Minimum",
            f"{minimum_kn_m(ba):g} kN/m",
            "faktor k per titik"
            if ba.sumber_tinggi == "penampang"
            else f"k = {faktor_minimum(ba):.3f}",
            "vertical_align_bottom",
        )
        if p.aktif("EWK"):
            k.metrik(
                "Pengali EWK", f"{faktor_konstruksi(ba):.4f}", "(ln R_K / ln R)^2", "construction"
            )
    baris = [
        {kunci: (round(v, 4) if isinstance(v, float) else v) for kunci, v in r.items()}
        for r in rekap_angin(p)
    ]
    k.tabel(baris, tinggi="h-56")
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


def halaman() -> None:
    k.judul_halaman(
        "Beban Angin",
        "Angin pada struktur (EWS), kendaraan (EWL), dan saat konstruksi (EWK) - SNI 1725 Ps.9.6",
        "air",
    )
    p = SESI.proyek
    ba = p.beban_angin
    with ui.row().classes("items-center gap-6"):
        for kode, label in (
            ("EWS", "Struktur (EWS)"),
            ("EWL", "Kendaraan (EWL)"),
            ("EWK", "Saat konstruksi (EWK)"),
        ):
            ui.switch(label, value=p.aktif(kode)).on_value_change(_nyalakan(kode))

    with ui.row().classes("w-full gap-5 items-start"):
        with ui.column().classes("flex-1 gap-5 min-w-[480px]"):
            with k.kartu("Kecepatan angin rencana", "speed", "Tabel 28, Pers. V_DZ"):
                ui.select(
                    LABEL_KONDISI_HULU, label="Kondisi permukaan hulu", value=ba.kondisi_hulu
                ).props("outlined dense").classes("w-full").on_value_change(
                    k.perbarui("beban_angin", "kondisi_hulu")
                )
                with ui.row().classes("w-full gap-3 no-wrap"):
                    ui.number("V_B", value=ba.v_b_kmh, min=1, suffix="km/jam", format="%g").props(
                        "outlined dense debounce=500"
                    ).classes("flex-1").on_value_change(k.perbarui("beban_angin", "v_b_kmh"))
                    ui.number(
                        "V_10 (0 = V_B)",
                        value=ba.v_10_kmh or 0,
                        min=0,
                        suffix="km/jam",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        _opsional("v_10_kmh")
                    )
                    ui.number("Elevasi Z", value=ba.z_m, min=0.1, suffix="m", format="%g").props(
                        "outlined dense debounce=500"
                    ).classes("flex-1").on_value_change(k.perbarui("beban_angin", "z_m"))

            with k.kartu("Struktur atas", "view_in_ar", "Tabel 29 - 30"):
                ui.select(
                    label_komponen(), label="Komponen bangunan atas", value=ba.komponen
                ).props("outlined dense").classes("w-full").on_value_change(
                    k.perbarui("beban_angin", "komponen")
                )
                ui.select(
                    LABEL_SUMBER_TINGGI, label="Sumber tinggi bidang angin", value=ba.sumber_tinggi
                ).props("outlined dense").classes("w-full").on_value_change(
                    k.perbarui("beban_angin", "sumber_tinggi")
                )
                with ui.row().classes("w-full gap-3 no-wrap"):
                    ui.number(
                        "H manual (0 = belum)",
                        value=ba.tinggi_m or 0,
                        min=0,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        _opsional("tinggi_m")
                    )
                    ui.number(
                        "Tinggi di atas lantai",
                        value=ba.tinggi_tambahan_m,
                        min=0,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("beban_angin", "tinggi_tambahan_m")
                    )
                ui.select(LABEL_MODE_SUDUT_ANGIN, label="Sudut serang", value=ba.mode_sudut).props(
                    "outlined dense"
                ).classes("w-full").on_value_change(k.perbarui("beban_angin", "mode_sudut"))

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
                ).props("outlined dense use-chips").classes("w-full").on_value_change(pilih_sudut)
                with ui.row().classes("w-full gap-3 no-wrap"):
                    for field, label, bantu in (
                        ("arah_lateral", "Arah melintang (DIR)", "mis. GY atau LY"),
                        ("arah_longitudinal", "Arah memanjang (DIR)", "mis. GX atau LX"),
                    ):
                        ui.input(label, value=getattr(ba, field)).props(
                            "outlined dense debounce=600"
                        ).classes("flex-1").on_value_change(_teks(field)).tooltip(bantu)

            with (
                k.kartu("Angin pada kendaraan (EWL)", "directions_car", "Pasal 9.6.1.2"),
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
                ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                    k.perbarui("beban_angin", "ewl_eksentrisitas_m")
                ).tooltip("Lengan angin kendaraan: 1,8 m di atas permukaan jalan")
                ui.input("Arah eksentrisitas", value=ba.ewl_arah_eksentrisitas).props(
                    "outlined dense debounce=600"
                ).classes("flex-1").on_value_change(_teks("ewl_arah_eksentrisitas"))

            with k.kartu("Angin saat konstruksi", "construction", "PBM 13/P/BM/2025 Ps.5.1.9"):
                with ui.row().classes("w-full gap-3 no-wrap"):
                    ui.number(
                        "Periode ulang rencana",
                        value=ba.periode_ulang_rencana_tahun,
                        min=1.1,
                        suffix="tahun",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("beban_angin", "periode_ulang_rencana_tahun")
                    )
                    ui.number(
                        "Periode ulang konstruksi",
                        value=ba.periode_ulang_konstruksi_tahun,
                        min=1.1,
                        suffix="tahun",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("beban_angin", "periode_ulang_konstruksi_tahun")
                    )
                with ui.row().classes("w-full gap-3 no-wrap"):
                    ui.number(
                        "H saat konstruksi (0 = H manual)",
                        value=ba.tinggi_konstruksi_m or 0,
                        min=0,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        _opsional("tinggi_konstruksi_m")
                    )
                    ui.number(
                        "Tinggi di atas lantai saat konstruksi",
                        value=ba.tinggi_tambahan_konstruksi_m,
                        min=0,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("beban_angin", "tinggi_tambahan_konstruksi_m")
                    ).tooltip("Umumnya 0 karena barrier/railing belum terpasang")
                ui.label(
                    "Besaran aksi sebanding ln periode ulang (Ps.5.1.9): tekanan konstruksi = "
                    "tekanan rencana x (ln R_K / ln R_0)^2."
                ).classes("text-xs opacity-70")

        with ui.column().classes("w-[440px] gap-5"), k.kartu("Dasar perhitungan", "school"):
            for kunci in ("v_dz", "p_d", "w_ews", "w_ewl", "angin_konstruksi"):
                k.rumus(kunci)
                ui.separator()

    with k.kartu(
        "Besaran beban angin",
        "table_chart",
        "Per sudut serang (kN/m); grafik bila H dari penampang",
    ):
        _hasil()
    SESI.dengar(_hasil.refresh)
