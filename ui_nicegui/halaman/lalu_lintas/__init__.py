"""Halaman Beban Lalu Lintas dengan dua mode.

"Untuk MIDAS" menulis beban ke elemen model (:mod:`.midas`); "Hitung beban saja"
hanya menghitung besarannya untuk perencana yang tidak memakai MIDAS (:mod:`.hitung`).
"""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.label import LABEL_MODE_LALU_LINTAS
from ui_nicegui import komponen as k
from ui_nicegui.halaman.lalu_lintas import hitung, midas
from ui_nicegui.halaman.lalu_lintas.bersama import impor_csv_alinemen
from ui_nicegui.halaman.lalu_lintas.midas import impor_csv_elemen, impor_mct_model
from ui_nicegui.state import SESI

__all__ = ["halaman", "impor_csv_alinemen", "impor_csv_elemen", "impor_mct_model"]


def _pemilih_mode() -> None:
    @k.aman
    def ganti(e: Any) -> None:
        SESI.perbarui("beban_td", mode=e.value)
        ui.navigate.reload()

    with ui.row().classes("w-full items-center gap-4"):
        ui.toggle(LABEL_MODE_LALU_LINTAS, value=SESI.proyek.beban_td.mode).props(
            "no-caps unelevated"
        ).mark("mode-lalu-lintas").on_value_change(ganti)
        ui.label(
            "Besaran beban per pola tanpa model MIDAS; diunduh sebagai CSV atau PDF."
            if SESI.proyek.beban_td.mode == "hitung"
            else "Beban ditulis ke elemen model lewat berkas MCT."
        ).classes("teks-sub")


def halaman() -> None:
    k.judul_halaman(
        "Beban Lalu Lintas",
        "Beban lajur D, truk T, gaya rem, gaya sentrifugal, dan pejalan kaki"
        if SESI.proyek.beban_td.mode == "hitung"
        else 'Lajur "D" (BTR + BGT), gaya rem TB, dan gaya sentrifugal TR',
        "local_shipping",
    )
    _pemilih_mode()
    if SESI.proyek.beban_td.mode == "hitung":
        hitung.isi()
    else:
        midas.isi()
