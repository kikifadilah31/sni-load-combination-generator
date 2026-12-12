"""Pemformatan teks MCT (PRD §8.3).

Aturan yang dijaga modul ini:

* angka maksimum 4 desimal, tanpa notasi ilmiah, pemisah desimal titik —
  faktor gempa 1/3 ditulis ``0.3333``, bukan ``0.333333333333333``;
* maksimum 4 pasang ``ANAL, LCNAME, FACT`` per baris;
* koma adalah pemisah field MCT sehingga tidak boleh muncul di dalam nama
  maupun deskripsi; field ``DESC`` juga menolak tanda kutip, garis miring,
  dan tanda baca khusus lain (lihat :func:`teks_deskripsi`);
* akhir baris CRLF, encoding UTF-8 tanpa BOM.
"""

from __future__ import annotations

from core import sni_data

CRLF = "\r\n"
INDENT = "   "
INDENT_ANGGOTA = "        "


def angka(nilai: float, desimal: int | None = None) -> str:
    """Format satu faktor beban untuk MCT.

    Nol di belakang koma dibuang sehingga ``2.0`` menjadi ``"2"`` dan
    ``1.80`` menjadi ``"1.8"``, mengikuti gaya export MIDAS.
    """
    if desimal is None:
        desimal = int(sni_data.batas_mct()["desimal_maks"])
    teks = f"{nilai:.{desimal}f}"
    if "." in teks:
        teks = teks.rstrip("0").rstrip(".")
    if teks in ("", "-", "-0"):
        teks = "0"
    return teks


#: Pengganti karakter yang ditolak MIDAS di dalam field deskripsi MCT.
#: Koma adalah pemisah field, titik koma mengawali komentar, bintang mengawali
#: nama section, dan tanda kutip serta garis miring ditolak parser MCT.
#: Pemetaan diterapkan lebih dulu agar teks tetap terbaca sebelum karakter di
#: luar daftar putih dibuang.
GANTI_DESKRIPSI = {
    ",": " ",
    ";": " ",
    '"': "",
    "'": "",
    "`": "",
    "/": "-",
    "\\": "-",
    "|": "-",
    "*": "",
    "=": " ",
    "&": " dan ",
    "%": " persen",
    "#": "No.",
    "@": "at",
    "$": "",
    "~": "-",
    "^": "",
    "<": "kurang dari",
    ">": "lebih dari",
    "[": "(",
    "]": ")",
    "{": "(",
    "}": ")",
    "!": "",
    "?": "",
}

#: Karakter yang dipertahankan apa adanya pada field deskripsi. Sengaja sempit:
#: MIDAS menolak sebagian tanda baca dan tidak semua versi menerima non-ASCII.
#: Longgarkan daftar ini bila export MIDAS Anda terbukti menerima lebih banyak.
KARAKTER_DESKRIPSI_LEGAL = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .-_()+:"
)


def teks_komentar(nilai: str) -> str:
    """Rapikan teks untuk baris komentar MCT (baris yang diawali ``;``).

    Komentar diabaikan parser MIDAS, jadi cukup dijaga agar tetap satu baris.
    """
    return " ".join(nilai.replace("\r", " ").replace("\n", " ").split())


def bersihkan_deskripsi(nilai: str) -> str:
    """Bersihkan karakter terlarang dari teks ``DESC`` tanpa memotong panjangnya.

    Berbeda dari komentar, field ini benar-benar dibaca parser MCT dan menolak
    sejumlah karakter khusus - antara lain tanda kutip dan garis miring. Yang
    tidak punya pengganti di :data:`GANTI_DESKRIPSI` dan berada di luar
    :data:`KARAKTER_DESKRIPSI_LEGAL` dibuang.
    """
    hasil = nilai.replace("\r", " ").replace("\n", " ")
    for lama, baru in GANTI_DESKRIPSI.items():
        hasil = hasil.replace(lama, baru)
    hasil = "".join(c for c in hasil if c in KARAKTER_DESKRIPSI_LEGAL)
    return " ".join(hasil.split()).strip(" -")


def teks_deskripsi(nilai: str, maks: int | None = None) -> str:
    """Teks siap tulis untuk field ``DESC`` pada ``*STLDCASE`` dan ``*LOADCOMB``.

    Selain dibersihkan (:func:`bersihkan_deskripsi`), panjangnya dibatasi
    ``maks`` - default ``batas_mct.panjang_deskripsi_maks`` - karena MIDAS
    menolak deskripsi yang terlalu panjang. Pemotongan di batas kata.
    """
    if maks is None:
        maks = sni_data.panjang_deskripsi_maks()
    hasil = bersihkan_deskripsi(nilai)
    if len(hasil) <= maks:
        return hasil
    potong = hasil[: maks + 1]
    spasi = potong.rfind(" ")
    potong = potong[:spasi] if spasi > maks // 2 else hasil[:maks]
    return potong.rstrip(" -(,.:")


def baris_pasangan(
    pasangan: list[tuple[str, str, float]],
    per_baris: int | None = None,
    indent: str = INDENT_ANGGOTA,
) -> list[str]:
    """Pecah daftar ``(ANAL, LCNAME, FACT)`` menjadi baris-baris MCT."""
    if per_baris is None:
        per_baris = int(sni_data.batas_mct()["pasangan_per_baris"])
    baris: list[str] = []
    for i in range(0, len(pasangan), per_baris):
        potongan = pasangan[i : i + per_baris]
        isi = ", ".join(f"{anal}, {nama}, {angka(f)}" for anal, nama, f in potongan)
        baris.append(f"{indent}{isi}")
    return baris


def gabung(baris: list[str]) -> str:
    """Gabungkan baris menjadi satu dokumen MCT (CRLF, diakhiri newline)."""
    return CRLF.join(baris) + CRLF
