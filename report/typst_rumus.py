"""Render rumus matematika dengan Typst.

Rumus disimpan dalam sintaks matematika Typst di :mod:`core.rumus`. Paket PyPI
``typst`` membawa compiler sendiri, jadi tidak perlu LaTeX atau instalasi sistem.
Font sistem diabaikan sehingga rumus tampak identik di semua mesin (font
matematika bawaan Typst: New Computer Modern Math).

Modul ini dipakai antarmuka, yang menampilkan rumus sebagai gambar SVG.
Laporan PDF tidak memakainya: di sana rumus ditata langsung oleh dokumen Typst
sehingga tetap vektor dan bernomor.
"""

from __future__ import annotations

from functools import lru_cache

from core import rumus as rumus_mod

#: Ukuran huruf rumus dalam titik.
UKURAN_PT = 11
WARNA = "#1a1a1a"


def sumber_rumus(matematika: str, ukuran_pt: float = UKURAN_PT, warna: str = WARNA) -> str:
    """Dokumen Typst satu halaman yang hanya berisi satu rumus display."""
    return (
        "#set page(width: auto, height: auto, margin: 2pt, fill: none)\n"
        f'#set text(size: {ukuran_pt}pt, fill: rgb("{warna}"))\n'
        f"$ {matematika} $\n"
    )


@lru_cache(maxsize=256)
def _svg(matematika: str, ukuran_pt: float, warna: str) -> str:
    import typst

    data = typst.compile(
        sumber_rumus(matematika, ukuran_pt, warna).encode("utf-8"),
        format="svg",
        ignore_system_fonts=True,
    )
    assert isinstance(data, bytes)
    return data.decode("utf-8")


def svg_rumus(kunci_atau_typst: str, ukuran_pt: float = UKURAN_PT, warna: str = WARNA) -> str:
    """Satu rumus sebagai dokumen SVG (vektor), untuk antarmuka berbasis web."""
    matematika = (
        rumus_mod.SEMUA[kunci_atau_typst].typst
        if kunci_atau_typst in rumus_mod.SEMUA
        else kunci_atau_typst
    )
    return _svg(matematika, float(ukuran_pt), warna)


def bersihkan_cache() -> None:
    """Kosongkan cache render (dipakai uji)."""
    _svg.cache_clear()
