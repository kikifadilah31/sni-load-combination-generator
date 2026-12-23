"""Halaman Beban Lalu Lintas, mengikuti mode proyek (halaman Proyek).

"Hitung beban + MIDAS" menulis beban ke elemen model (:mod:`.midas`); "Hitung beban saja"
hanya menghitung besarannya untuk perencana yang tidak memakai MIDAS (:mod:`.hitung`).
"""

from __future__ import annotations

from ui_nicegui import komponen as k
from ui_nicegui.halaman.lalu_lintas import hitung, midas
from ui_nicegui.halaman.lalu_lintas.bersama import impor_csv_alinemen
from ui_nicegui.state import SESI

__all__ = ["halaman", "impor_csv_alinemen"]


def halaman() -> None:
    k.judul_halaman(
        "Beban Lalu Lintas",
        "Beban lajur D, truk T, gaya rem, gaya sentrifugal, dan pejalan kaki"
        if SESI.hanya_hitung
        else 'Lajur "D" (BTR + BGT), gaya rem TB, dan gaya sentrifugal TR',
        "local_shipping",
    )
    if SESI.hanya_hitung:
        hitung.isi()
    else:
        midas.isi()
