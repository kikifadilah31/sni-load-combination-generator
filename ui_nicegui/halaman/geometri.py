"""Halaman Geometri & Material: bentang, lebar, material, kepentingan, eta."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import LABEL_KEPENTINGAN, LABEL_KONDISI_MA, LABEL_MATERIAL, LABEL_TIPE
from core.loads.lane_d import ringkas_geometri
from report.geometri_svg import svg_potongan_melintang
from report.tanah_svg import GELAP, TERANG
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI


@ui.refreshable
def _turunan() -> None:
    p = SESI.proyek
    try:
        r = ringkas_geometri(p.geometri, p.material)
    except ValueError as exc:
        ui.label(str(exc)).classes("text-negative")
        return
    with ui.row().classes("w-full gap-3"):
        k.metrik(
            "Panjang total",
            f"{r['panjang_total_m']:g} m",
            f"{r['n_bentang']} bentang",
            "straighten",
        )
        k.metrik(
            "Bentang ekuivalen L_E", f"{r['le_m']:.3f} m", f"L_av {r['l_av_m']:.4g} m", "functions"
        )
        k.metrik("FBD", f"{r['fbd']:.0%}", "hanya untuk BGT", "speed")
        k.metrik(
            "Jumlah lajur",
            str(r["jumlah_lajur"]),
            f"Tabel 11: {r['keterangan_lajur']}",
            "view_week",
        )


def _svg_potongan() -> str:
    p = SESI.proyek
    try:
        r = ringkas_geometri(p.geometri, p.material)
        n, ket = int(r["jumlah_lajur"]), str(r["keterangan_lajur"])
    except ValueError:
        n, ket = 1, "-"
    pal = GELAP if shell.gelap() else TERANG
    svg = svg_potongan_melintang(
        p.geometri, n, ket, pal, override=p.geometri.jumlah_lajur_override is not None
    )
    return k.responsif(svg)


def _override_lajur() -> None:
    g = SESI.proyek.geometri
    with ui.row().classes("w-full gap-3 items-center no-wrap"):
        n = (
            ui.number(
                "Jumlah lajur dipakai",
                value=g.jumlah_lajur_override or 1,
                min=1,
                max=12,
                step=1,
                format="%d",
            )
            .props("outlined dense debounce=500")
            .classes("w-48")
        )
        saklar = ui.switch(
            "Override jumlah lajur Tabel 11", value=g.jumlah_lajur_override is not None
        )
        n.set_enabled(saklar.value)

        @k.aman
        def tulis(_e: Any = None) -> None:
            n.set_enabled(saklar.value)
            nilai = int(n.value) if saklar.value and n.value else None
            if nilai != SESI.proyek.geometri.jumlah_lajur_override:
                SESI.perbarui("geometri", jumlah_lajur_override=nilai)

        saklar.on_value_change(tulis)
        n.on_value_change(tulis)


@ui.refreshable
def _peringatan() -> None:
    p = SESI.proyek
    pesan: list[str] = []
    n = p.geometri.n_bentang
    if n > 6:
        pesan.append(
            f"{n} bentang: pola papan catur penuh menghasilkan {2**n - 1} pola - pertimbangkan "
            "mode tereduksi di halaman Pola Pembebanan."
        )
    if p.eta.terapkan and p.eta.total < 0.95:
        pesan.append(
            f"eta = {p.eta.total:.4f} < 0,95. Pasal 5.5-5.7 mensyaratkan >= 0,95 pada keadaan "
            "batas ultimit (V-12)."
        )
    ov = p.geometri.jumlah_lajur_override
    if ov is not None:
        try:
            tabel = ringkas_geometri(p.geometri, p.material)["jumlah_lajur_tabel"]
        except ValueError:
            tabel = ov
        if ov != tabel:
            pesan.append(
                f"Jumlah lajur di-override menjadi {ov}; Tabel 11 memberikan {tabel} untuk lebar "
                "bersih ini (V-14)."
            )
    for teks in pesan:
        with ui.row().classes("w-full items-center gap-2 no-wrap text-warning"):
            ui.icon("warning")
            ui.label(teks).classes("text-sm")


@ui.refreshable
def _editor_bentang() -> None:
    bentang = list(SESI.proyek.geometri.bentang_m)

    @k.aman
    def ubah(i: int, e: Any) -> None:
        if e.value is None or e.value <= 0:
            return
        baru = list(SESI.proyek.geometri.bentang_m)
        baru[i] = float(e.value)
        SESI.perbarui("geometri", bentang_m=baru)

    @k.aman
    def hapus(i: int) -> None:
        baru = list(SESI.proyek.geometri.bentang_m)
        if len(baru) <= 1:
            ui.notify("Minimal satu bentang", type="warning")
            return
        baru.pop(i)
        SESI.perbarui("geometri", bentang_m=baru)
        _editor_bentang.refresh()

    @k.aman
    def tambah() -> None:
        baru = list(SESI.proyek.geometri.bentang_m)
        baru.append(baru[-1] if baru else 30.0)
        SESI.perbarui("geometri", bentang_m=baru)
        _editor_bentang.refresh()

    with ui.row().classes("w-full gap-2 items-center"):
        for i, panjang in enumerate(bentang):
            with (
                ui.card().classes("kartu p-2 gap-1").props("flat"),
                ui.row().classes("items-center gap-1 no-wrap"),
            ):
                ui.label(f"B{i + 1}").classes("text-xs font-semibold opacity-70 w-6")
                ui.number(value=panjang, min=0.1, step=1, format="%g", suffix="m").props(
                    "dense borderless debounce=500 input-class=text-right"
                ).classes("w-24").on_value_change(lambda e, i=i: ubah(i, e))
                ui.button(icon="close", on_click=lambda i=i: hapus(i)).props(
                    "flat round dense size=sm"
                ).tooltip("Hapus bentang")
        ui.button("Bentang", icon="add", on_click=tambah).props("outline no-caps dense").classes(
            "rounded-lg"
        ).mark("tambah-bentang")


def halaman() -> None:
    k.judul_halaman(
        "Geometri & Material",
        "Bentang, lebar lantai, material bangunan atas, dan klasifikasi jembatan",
        "straighten",
    )
    p = SESI.proyek
    _turunan()
    _peringatan()

    with ui.row().classes("w-full gap-5 items-start"):
        with ui.column().classes("flex-1 gap-5 min-w-[420px]"):
            with k.kartu(
                "Bentang", "linear_scale", "Panjang tiap bentang (m), urut dari awal jembatan"
            ):
                ui.toggle(LABEL_TIPE, value=p.geometri.tipe).props(
                    "no-caps unelevated"
                ).on_value_change(k.perbarui("geometri", "tipe"))
                _editor_bentang()

            with k.kartu("Lebar lantai", "width_wide", "Semua lebar dalam meter"):
                with ui.row().classes("w-full gap-3 no-wrap"):
                    ui.number(
                        "Lebar bersih",
                        value=p.geometri.lebar_bersih_m,
                        min=0.1,
                        step=0.05,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("geometri", "lebar_bersih_m")
                    ).tooltip("Lebar jalur lalu lintas di antara kerb, dasar Tabel 11").mark(
                        "lebar-bersih"
                    )
                    ui.number(
                        "Lebar trotoar (per sisi)",
                        value=p.geometri.lebar_trotoar_m,
                        min=0,
                        step=0.05,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("geometri", "lebar_trotoar_m")
                    ).tooltip("Trotoar di kedua sisi lantai dengan lebar yang sama").mark(
                        "lebar-trotoar"
                    )
                with ui.row().classes("w-full gap-3 items-center no-wrap"):
                    ui.number(
                        "Lebar terbeban B",
                        value=p.geometri.lebar_terbeban_m,
                        min=0.1,
                        step=0.05,
                        suffix="m",
                        format="%g",
                    ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                        k.perbarui("geometri", "lebar_terbeban_m")
                    ).tooltip("Lebar beban lajur D: BTR q x B dan BGT p x B (Ps.8.3.3)")
                    ui.switch("Median", value=p.geometri.median).on_value_change(
                        k.perbarui("geometri", "median")
                    )
                _override_lajur()

            with k.kartu(
                "Potongan melintang",
                "view_column",
                "Arahkan mouse ke lajur, trotoar, atau garis ukur untuk melihat nilainya",
            ):
                gambar = (
                    ui.html(_svg_potongan(), sanitize=False)
                    .classes("w-full")
                    .mark("geometri-potongan")
                )

            with k.kartu("Material dan klasifikasi", "category"):
                ui.select(
                    LABEL_MATERIAL, label="Material bangunan atas", value=p.material.bangunan_atas
                ).props("outlined dense").classes("w-full").on_value_change(
                    k.perbarui("material", "bangunan_atas")
                )
                ui.switch("Boks girder baja", value=p.material.boks_girder_baja).on_value_change(
                    k.perbarui("material", "boks_girder_baja")
                )
                ui.select(
                    LABEL_KONDISI_MA,
                    label="Kondisi beban mati tambahan",
                    value=p.material.kondisi_ma,
                ).props("outlined dense").classes("w-full").on_value_change(
                    k.perbarui("material", "kondisi_ma")
                )
                ui.select(
                    LABEL_KEPENTINGAN,
                    label="Klasifikasi kepentingan",
                    value=p.klasifikasi.kepentingan,
                ).props("outlined dense").classes("w-full").on_value_change(
                    k.perbarui("klasifikasi", "kepentingan")
                )

            with k.kartu("Faktor pengubah respons", "tune", "SNI 1725 Ps.5.5 - 5.7"):
                ui.switch(
                    "Terapkan eta pada keadaan ultimit", value=p.eta.terapkan
                ).on_value_change(k.perbarui("eta", "terapkan"))
                with ui.row().classes("w-full gap-3 no-wrap"):
                    for field, label in (("d", "eta_D"), ("r", "eta_R"), ("i", "eta_I")):
                        ui.number(
                            label, value=getattr(p.eta, field), step=0.05, format="%.2f"
                        ).props("outlined dense debounce=500").classes("flex-1").on_value_change(
                            k.perbarui("eta", field)
                        )

        with ui.column().classes("w-[440px] gap-5"), k.kartu("Dasar perhitungan", "school"):
            k.rumus("le")
            ui.separator()
            k.rumus("fbd")
            ui.separator()
            k.rumus("jumlah_lajur")
            ui.separator()
            k.rumus("eta")

    SESI.dengar(_turunan.refresh)
    SESI.dengar(_peringatan.refresh)

    def perbarui_gambar() -> None:
        # Konten diganti di tempat: elemen (dan isian di sekitarnya) tidak dibangun ulang.
        svg = _svg_potongan()
        if gambar.content != svg:
            gambar.set_content(svg)

    SESI.dengar_untuk(gambar, perbarui_gambar)
