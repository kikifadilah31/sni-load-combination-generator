"""Pola pembebanan papan catur (PRD F-4).

Pola direpresentasikan sebagai string biner sepanjang jumlah bentang;
bentang 1 adalah bit paling kiri. Contoh untuk 3 bentang: ``"101"`` berarti
bentang 1 dan 3 terbeban, bentang 2 kosong.
"""

from __future__ import annotations

from core.models import ModePola

#: Di atas jumlah bentang ini, mode "auto" beralih ke pola tereduksi (F-4.2).
BATAS_POLA_PENUH = 3


def pola_penuh(n: int) -> list[str]:
    """Seluruh 2ⁿ−1 kombinasi bentang terbeban (pola kosong dikecualikan)."""
    if n < 1:
        raise ValueError("Jumlah bentang minimal 1")
    return [format(i, f"0{n}b") for i in range(1, 2**n)]


def pola_tereduksi(n: int) -> list[str]:
    """Himpunan pola tereduksi (F-4.3), duplikat dihapus, urutan stabil.

    Berisi: (a) semua bentang terbeban, (b) tiap bentang tunggal,
    (c) selang-seling ganjil, (d) selang-seling genap,
    (e) tiap pasangan bentang bersebelahan.
    """
    if n < 1:
        raise ValueError("Jumlah bentang minimal 1")
    kandidat: list[str] = ["1" * n]

    for i in range(n):  # (b) bentang tunggal
        kandidat.append("".join("1" if j == i else "0" for j in range(n)))

    kandidat.append("".join("1" if j % 2 == 0 else "0" for j in range(n)))  # (c) ganjil
    kandidat.append("".join("1" if j % 2 == 1 else "0" for j in range(n)))  # (d) genap

    for i in range(n - 1):  # (e) pasangan bersebelahan
        kandidat.append("".join("1" if j in (i, i + 1) else "0" for j in range(n)))

    hasil: list[str] = []
    for p in kandidat:
        if "1" in p and p not in hasil:
            hasil.append(p)
    return hasil


def pilih_pola(n: int, mode: ModePola, kustom: list[str] | None = None) -> list[str]:
    """Tentukan daftar pola akhir sesuai mode yang dipilih pengguna."""
    if mode == "kustom":
        daftar = [p for p in (kustom or []) if "1" in p]
        if not daftar:
            raise ValueError("Mode kustom membutuhkan minimal satu pola dengan bentang terbeban")
        salah = [p for p in daftar if len(p) != n]
        if salah:
            raise ValueError(f"Pola {salah} tidak sepanjang jumlah bentang ({n})")
        terurut: list[str] = []
        for p in daftar:  # buang duplikat, pertahankan urutan input pengguna
            if p not in terurut:
                terurut.append(p)
        return terurut
    if mode == "penuh":
        return pola_penuh(n)
    if mode == "tereduksi":
        return pola_tereduksi(n)
    return pola_penuh(n) if n <= BATAS_POLA_PENUH else pola_tereduksi(n)


def bentang_terbeban(pola: str) -> list[int]:
    """Nomor bentang (1-based) yang terbeban pada suatu pola."""
    return [i + 1 for i, bit in enumerate(pola) if bit == "1"]


def panjang_terbeban(pola: str, bentang_m: list[float]) -> float:
    """Total panjang bentang yang terbeban — nilai L untuk rumus BTR (§7.1)."""
    if len(pola) != len(bentang_m):
        raise ValueError(f"Pola {pola!r} tidak sepanjang daftar bentang ({len(bentang_m)})")
    return sum(L for bit, L in zip(pola, bentang_m, strict=True) if bit == "1")
