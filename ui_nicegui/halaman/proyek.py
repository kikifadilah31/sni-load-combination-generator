"""Halaman Proyek: identitas dokumen dan dasbor status seluruh langkah."""

from __future__ import annotations

from datetime import date

from nicegui import ui

from core.status import LANGKAH
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI


@ui.refreshable
def _dasbor() -> None:
    status = SESI.status()
    rute = {h.langkah: h for h in shell.HALAMAN if h.langkah}
    with ui.grid(columns="repeat(auto-fill, minmax(230px, 1fr))").classes("w-full gap-3"):
        for langkah in LANGKAH:
            kode, teks = status[langkah]
            h = rute[langkah]
            with (
                ui.card()
                .classes("kartu p-4 gap-2 cursor-pointer hover:shadow-md transition-shadow")
                .props("flat")
                .on("click", lambda r=h.rute: ui.navigate.to(r))
            ):
                with ui.row().classes("w-full items-center justify-between no-wrap"):
                    with ui.row().classes("items-center gap-2 no-wrap"):
                        ui.icon(h.ikon).classes("text-primary")
                        ui.label(langkah).classes("font-medium")
                    ui.icon(k.IKON_STATUS[kode], color=k.WARNA_STATUS[kode])
                ui.label(teks).classes("text-xs opacity-70")


def halaman() -> None:
    k.judul_halaman("Proyek", "Identitas dokumen dan status alur kerja", "folder_open")
    m = SESI.proyek.meta

    with ui.row().classes("w-full gap-5 items-stretch"):
        with (
            k.kartu("Identitas dokumen", "badge", kelas="flex-1"),
            ui.column().classes("w-full gap-2"),
        ):
            ui.input("Nama proyek", value=m.nama_proyek).props(
                "outlined dense debounce=400"
            ).classes("w-full").on_value_change(k.perbarui("meta", "nama_proyek"))
            ui.input("Lokasi", value=m.lokasi).props("outlined dense debounce=400").classes(
                "w-full"
            ).on_value_change(k.perbarui("meta", "lokasi"))
            with ui.row().classes("w-full gap-2 no-wrap"):
                ui.input("Nomor dokumen", value=m.no_dokumen).props(
                    "outlined dense debounce=400"
                ).classes("flex-1").on_value_change(k.perbarui("meta", "no_dokumen"))
                ui.input("Revisi", value=m.revisi).props("outlined dense debounce=400").classes(
                    "w-24"
                ).on_value_change(k.perbarui("meta", "revisi"))
            with ui.row().classes("w-full gap-2 no-wrap"):
                ui.input("Penyusun", value=m.penyusun).props("outlined dense debounce=400").classes(
                    "flex-1"
                ).on_value_change(k.perbarui("meta", "penyusun"))
                ui.input("Pemeriksa", value=m.pemeriksa).props(
                    "outlined dense debounce=400"
                ).classes("flex-1").on_value_change(k.perbarui("meta", "pemeriksa"))

            def tanggal(e: object) -> None:
                nilai = getattr(e, "value", None)
                if nilai:
                    k.perbarui("meta", "tanggal")(date.fromisoformat(str(nilai)))

            with (
                ui.input("Tanggal", value=m.tanggal.isoformat())
                .props("outlined dense")
                .classes("w-full") as masukan_tgl
            ):
                with ui.menu().props("no-parent-event") as menu:
                    ui.date(on_change=tanggal).bind_value(masukan_tgl).props("minimal")
                with masukan_tgl.add_slot("append"):
                    ui.icon("event").on("click", menu.open).classes("cursor-pointer")
            ui.textarea("Catatan", value=m.catatan).props(
                "outlined dense autogrow debounce=600"
            ).classes("w-full").on_value_change(k.perbarui("meta", "catatan"))

        with k.kartu("Berkas proyek", "description", kelas="max-w-sm"):
            ui.label(str(SESI.berkas) if SESI.berkas else "Belum disimpan ke berkas").classes(
                "text-sm opacity-80 break-all"
            )
            with ui.column().classes("w-full gap-2 mt-2"):
                ui.button("Proyek baru", icon="note_add", on_click=shell.aksi_baru).props(
                    "outline no-caps"
                ).classes("w-full")
                ui.button("Buka proyek...", icon="file_open", on_click=shell.aksi_buka).props(
                    "outline no-caps"
                ).classes("w-full")
                ui.button("Simpan", icon="save", on_click=shell.aksi_simpan).props(
                    "unelevated no-caps color=primary"
                ).classes("w-full")
                ui.button(
                    "Simpan sebagai...", icon="save_as", on_click=lambda: shell.aksi_simpan(True)
                ).props("flat no-caps").classes("w-full")
            terakhir = [j for j in shell.berkas_terakhir() if j != SESI.berkas]
            if terakhir:
                ui.label("Berkas terakhir").classes("text-sm font-medium mt-3")
                with ui.list().props("dense separator").classes("w-full"):
                    for jalur in terakhir:
                        with (
                            ui.item(on_click=lambda j=jalur: shell.aksi_buka_jalur(j)),
                            ui.item_section(),
                        ):
                            ui.item_label(jalur.name)
                            ui.item_label(str(jalur.parent)).props("caption").classes("break-all")
            ui.label(
                "Format .sniproj.json tidak berubah antarversi; proyek lama dimigrasikan otomatis."
            ).classes("text-xs opacity-60 mt-2")

    with k.kartu("Status alur kerja", "insights", "Klik kartu untuk membuka langkahnya."):
        _dasbor()
    SESI.dengar(_dasbor.refresh)
