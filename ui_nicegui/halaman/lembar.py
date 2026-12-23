"""Baris unduh lembar hitung (Typst dan PDF), dipakai halaman-halaman beban."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import run, ui

from core.models import Proyek
from ui_nicegui import shell


def baris_unduh(
    awalan: str,
    tanda: str,
    proyek: Callable[[], Proyek],
    sumber: Callable[[Proyek], str],
    pdf: Callable[[Proyek], bytes],
) -> ui.row:
    """Tombol Unduh Typst dan Unduh PDF.

    ``awalan``: nama berkas sebelum hash. ``tanda``: awalan marker uji. ``proyek`` dibaca
    saat tombol ditekan sehingga berkas selalu memakai isian terakhir.
    """

    async def unduh_typst() -> None:
        p = proyek()
        try:
            teks = sumber(p)
        except ValueError as exc:
            ui.notify(f"Lembar hitung gagal dibuat: {exc}", type="negative", multi_line=True)
            return
        await shell.simpan_bytes(f"{awalan}_{p.hash8}.typ", teks.encode("utf-8"))

    async def unduh_pdf() -> None:
        p = proyek()
        tombol.props("loading")
        try:
            isi = await run.io_bound(pdf, p)
        except Exception as exc:
            ui.notify(f"PDF gagal dibuat: {exc}", type="negative", multi_line=True)
            return
        finally:
            tombol.props(remove="loading")
        await shell.simpan_bytes(f"{awalan}_{p.hash8}.pdf", isi)

    with ui.row().classes("w-full items-center gap-3") as baris:
        ui.label(
            "Lembar hitung memuat rumus, substitusi, dan hasil setiap langkah. "
            "Isian kopnya ada di halaman Proyek."
        ).classes("teks-bantu flex-1 min-w-[260px]")
        ui.button("Unduh Typst", icon="code", on_click=unduh_typst).props("outline no-caps").mark(
            f"{tanda}-typst"
        )
        tombol = (
            ui.button("Unduh PDF", icon="picture_as_pdf", on_click=unduh_pdf)
            .props("unelevated no-caps")
            .mark(f"{tanda}-pdf")
        )
    return baris
