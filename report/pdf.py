"""Laporan PDF (PRD §9) yang ditata Typst.

Isi laporan disiapkan sebagai data JSON oleh :mod:`report.data_laporan`, lalu
templat ``report/typst/laporan.typ`` menatanya: teks, tabel, dan rumus bernomor
yang tetap vektor, dengan dasar teori SNI di awal setiap bagian. Paket PyPI
``typst`` membawa compiler sendiri sehingga tidak perlu LaTeX atau instalasi
sistem. Font sistem diabaikan agar laporan identik di semua mesin.

Halaman A4 portrait untuk teks, landscape untuk matriks lebar. Footer memuat hash
konfigurasi dan nomor halaman "x dari y" di setiap halaman.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

from core.factors import kolom_tabel1
from core.patterns import bentang_terbeban
from report.data_laporan import (
    DISCLAIMER,
    LEBAR_HALAMAN_LANDSCAPE,
    LEBAR_KOLOM_LC_MIN,
    LEBAR_KOLOM_TETAP,
    blok_kolom,
    data_lalu_lintas,
    data_laporan,
    urutan_kolom,
)

if TYPE_CHECKING:
    from core.models import Proyek
    from core.pipeline import Paket

#: Folder templat Typst, ikut terpasang bersama paket ``report``.
TEMPLAT = Path(__file__).parent / "typst" / "laporan.typ"

# Nama lama tetap tersedia untuk uji dan skrip pengguna.
_urutan_kolom = urutan_kolom
_blok_kolom = blok_kolom


def sumber_laporan(paket: Paket) -> tuple[str, dict[str, Any], dict[str, bytes]]:
    """Templat Typst, data JSON, dan gambar grafik laporan."""
    data, gambar = data_laporan(paket)
    return TEMPLAT.read_text(encoding="utf-8"), data, gambar


def buat_pdf(paket: Paket) -> bytes:
    """Bangun laporan PDF lengkap dan kembalikan sebagai bytes."""
    return _kompilasi(*sumber_laporan(paket))


def buat_pdf_lalu_lintas(proyek: Proyek, daftar_pola: list[str]) -> bytes:
    """Laporan ringkas beban lalu lintas, tanpa menjalankan generate."""
    templat = TEMPLAT.with_name("lalu_lintas.typ").read_text(encoding="utf-8")
    return _kompilasi(templat, data_lalu_lintas(proyek, daftar_pola), {})


def buat_pdf_tekanan_tanah(proyek: Proyek) -> bytes:
    """Lembar hitung Tekanan Tanah; sumbernya sama dengan berkas .typ yang diunduh."""
    from report.lembar_tanah import sumber_lembar_tanah

    return _kompilasi(sumber_lembar_tanah(proyek), {}, {})


def buat_pdf_beban_angin(proyek: Proyek) -> bytes:
    """Lembar hitung Beban Angin; sumbernya sama dengan berkas .typ yang diunduh."""
    from report.lembar_angin import sumber_lembar_angin

    return _kompilasi(sumber_lembar_angin(proyek), {}, {})


def buat_pdf_beban_gempa(proyek: Proyek) -> bytes:
    """Lembar hitung Beban Gempa; sumbernya sama dengan berkas .typ yang diunduh."""
    from report.lembar_gempa import sumber_lembar_gempa

    return _kompilasi(sumber_lembar_gempa(proyek), {}, {})


def buat_pdf_lembar_lalu_lintas(proyek: Proyek) -> bytes:
    """Lembar hitung Beban Lalu Lintas; sumbernya sama dengan berkas .typ yang diunduh."""
    from report.lembar_lalu_lintas import sumber_lembar_lalu_lintas

    return _kompilasi(sumber_lembar_lalu_lintas(proyek), {}, {})


def _kompilasi(templat: str, data: dict[str, Any], gambar: dict[str, bytes]) -> bytes:
    """Kompilasi satu templat Typst bersama ``dasar.typ``, data JSON, dan gambarnya."""
    import typst

    with tempfile.TemporaryDirectory(prefix="laporan_") as folder:
        akar = Path(folder)
        (akar / "laporan.typ").write_text(templat, encoding="utf-8")
        shutil.copy(TEMPLAT.with_name("dasar.typ"), akar)
        (akar / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        for nama, isi in gambar.items():
            (akar / nama).write_bytes(isi)
        pdf = typst.compile(
            str(akar / "laporan.typ"),
            root=str(akar),
            format="pdf",
            ignore_system_fonts=True,
            # Tag aksesibilitas untuk ribuan sel tabel membengkakkan PDF ~25x
            # (mis. 0,4 MB menjadi 11 MB) tanpa manfaat bagi laporan teknis ini.
            pdf_tags=False,
        )
    assert isinstance(pdf, bytes)
    return pdf


__all__ = [
    "DISCLAIMER",
    "LEBAR_HALAMAN_LANDSCAPE",
    "LEBAR_KOLOM_LC_MIN",
    "LEBAR_KOLOM_TETAP",
    "bentang_terbeban",
    "buat_pdf",
    "buat_pdf_beban_angin",
    "buat_pdf_beban_gempa",
    "buat_pdf_lalu_lintas",
    "buat_pdf_lembar_lalu_lintas",
    "buat_pdf_tekanan_tanah",
    "kolom_tabel1",
    "sumber_laporan",
]
