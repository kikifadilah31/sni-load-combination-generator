"""Sanitasi dan pemendekan nama load case / kombinasi untuk MCT.

MIDAS membatasi panjang nama dan tidak menerima koma di dalam nama (koma
adalah pemisah field MCT). Batas panjang diambil dari
``data/sni1725_2016.yaml`` -> ``batas_mct.panjang_nama_maks`` (OQ-1).
"""

from __future__ import annotations

import hashlib
import re

_ILEGAL = re.compile(r"[^A-Za-z0-9_\-]")
_GANDA = re.compile(r"_{2,}")


def sanitasi_nama(nama: str) -> str:
    """Ubah nama bebas menjadi nama yang legal untuk MCT.

    Spasi menjadi ``_``, karakter selain huruf/angka/``_``/``-`` dibuang,
    garis bawah berulang dirapatkan.
    """
    bersih = _ILEGAL.sub("_", nama.strip().replace(" ", "_"))
    bersih = _GANDA.sub("_", bersih).strip("_")
    return bersih


def _sidik(nama: str, panjang: int = 3) -> str:
    return hashlib.sha256(nama.encode("utf-8")).hexdigest()[:panjang].upper()


def potong_nama(nama: str, maks: int, dipakai: set[str] | None = None) -> tuple[str, bool]:
    """Pendekkan ``nama`` ke ``maks`` karakter, jaga keunikan.

    Mengembalikan ``(nama_final, dipotong)``. Bila pemendekan diperlukan,
    ekor nama diganti ``_<3 hex>`` yang diturunkan dari nama asli sehingga
    hasilnya deterministik. Bila tetap bentrok dengan ``dipakai``, sidik
    diperpanjang satu karakter sampai unik.
    """
    dipakai = dipakai or set()
    if len(nama) <= maks and nama not in dipakai:
        return nama, False

    dipotong = len(nama) > maks
    for panjang_sidik in range(3, 9):
        sidik = _sidik(nama, panjang_sidik)
        pangkal = nama[: maks - panjang_sidik - 1].rstrip("_")
        kandidat = f"{pangkal}_{sidik}"
        if kandidat not in dipakai:
            return kandidat, dipotong
    # Sangat tidak mungkin tercapai; jaga-jaga agar tidak mengembalikan duplikat.
    raise ValueError(f"Gagal membuat nama unik untuk {nama!r} dengan batas {maks} karakter")
