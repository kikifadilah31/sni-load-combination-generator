"""Tombol impor berkas yang dipakai beberapa halaman."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from core.loads.alinemen import FormatAlinemenSalah
from core.loads.elemen import FormatCSVSalah
from core.loads.model_mct import FormatMCTSalah
from ui_nicegui import shell

TIPE_CSV = ("CSV (*.csv)", "Semua berkas (*.*)")


def aman_impor(
    judul: str,
    tipe: tuple[str, ...],
    accept: str,
    proses: Any,
    segarkan: Callable[[], Any],
) -> Any:
    """Bungkus impor berkas: pilih berkas, proses, toast sukses / gagal."""

    async def jalankan() -> None:
        dipilih = await shell.pilih_berkas(judul, tipe, accept)
        if dipilih is None:
            return
        nama, data = dipilih
        try:
            pesan, peringatan = proses(data)
        except (FormatCSVSalah, FormatMCTSalah, FormatAlinemenSalah, ValueError, OSError) as exc:
            ui.notify(f"{nama} tidak dapat dibaca: {exc}", type="negative", multi_line=True)
            return
        ui.notify(pesan, type="positive", position="bottom-right", multi_line=True)
        for teks in peringatan:
            ui.notify(teks, type="warning", multi_line=True, timeout=0, close_button=True)
        segarkan()

    return jalankan


def teks_csv(data: bytes) -> str:
    return data.decode("utf-8-sig")
