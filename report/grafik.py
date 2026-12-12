"""Pemuatan matplotlib untuk grafik laporan PDF.

Matplotlib hanya dipakai untuk grafik (profil angin, respons spektra). Rumus
matematika ditata Typst, lihat :mod:`report.typst_rumus`.
"""

from __future__ import annotations


def _matplotlib():  # type: ignore[no-untyped-def]
    """Import matplotlib selambat mungkin agar impor modul tetap ringan."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt
