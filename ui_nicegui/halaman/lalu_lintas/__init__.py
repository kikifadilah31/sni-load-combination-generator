"""Halaman Beban Lalu Lintas, mengikuti mode proyek (halaman Proyek).

"Hitung beban + MIDAS" menulis beban ke elemen model (:mod:`.midas`); "Hitung beban saja"
hanya menghitung besarannya untuk perencana yang tidak memakai MIDAS (:mod:`.hitung`).
"""

from __future__ import annotations

from report.lembar_lalu_lintas import kode_ditulis, sumber_lembar_lalu_lintas
from report.pdf import buat_pdf_lembar_lalu_lintas
from ui_nicegui import komponen as k
from ui_nicegui.halaman.lalu_lintas import hitung, midas
from ui_nicegui.halaman.lalu_lintas.bersama import impor_csv_alinemen
from ui_nicegui.halaman.lembar import baris_unduh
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
    unduh = baris_unduh(
        "lembar_lalu_lintas",
        "lalu-lintas",
        lambda: SESI.efektif,
        sumber_lembar_lalu_lintas,
        buat_pdf_lembar_lalu_lintas,
    )

    def selaraskan_unduh() -> None:
        unduh.set_visibility(bool(kode_ditulis(SESI.proyek)))

    selaraskan_unduh()
    SESI.dengar_untuk(unduh, selaraskan_unduh)
    if SESI.hanya_hitung:
        hitung.isi()
    else:
        midas.isi()
