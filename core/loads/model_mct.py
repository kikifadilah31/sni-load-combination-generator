"""Pembaca MCT model MIDAS: elemen, panjang, dan tinggi penampang.

Pengganti CSV panjang elemen yang lebih lengkap. Dari satu berkas MCT hasil
export model (``*NODE``, ``*ELEMENT``, ``*SECT-PSCVALUE``) tools memperoleh:

- panjang elemen, dari jarak node ujung I dan J;
- urutan elemen sepanjang jembatan, dari rantai sambungan node;
- tinggi penampang di ujung I dan J, dari poligon luar penampang - dipakai
  beban angin trapezoidal yang mengikuti tinggi gelagar.

Penampang selain ``*SECT-PSCVALUE`` tidak memberi tinggi (OQ-20). Modul ini
murni perhitungan: tidak meng-import antarmuka apa pun.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from core.models import ElemenModel


class FormatMCTSalah(ValueError):
    """MCT tidak memuat node / elemen, atau daftar elemen tidak cocok."""


@dataclass
class HasilMCT:
    """Elemen hasil baca beserta catatan untuk pengguna."""

    elemen: list[ElemenModel]
    peringatan: list[str] = field(default_factory=list)

    @property
    def bertinggi(self) -> int:
        return sum(1 for e in self.elemen if e.tinggi_i_m is not None)


def dekode(data: bytes) -> str:
    """Teks MCT: UTF-8 (dengan / tanpa BOM), cadangan cp1252."""
    for kode in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(kode)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _blok(teks: str) -> dict[str, list[str]]:
    """Baris data per section ``*NAMA``; komentar ``;`` dan baris kosong dibuang."""
    hasil: dict[str, list[str]] = {}
    aktif: list[str] | None = None
    for mentah in teks.splitlines():
        baris = mentah.split(";", 1)[0].rstrip()
        if not baris.strip():
            continue
        if baris.lstrip().startswith("*"):
            nama = baris.strip().split()[0].upper()
            aktif = hasil.setdefault(nama, [])
            continue
        if aktif is not None:
            aktif.append(baris)
    return hasil


def urai_daftar_elemen(teks: str) -> set[int]:
    """Daftar elemen gaya MIDAS: ``1001to1083 1090by2...``, pemisah spasi atau koma.

    ``AtoB`` = A sampai B; ``AtoBbyC`` = langkah C.
    """
    hasil: set[int] = set()
    for token in re.split(r"[\s,]+", teks.strip()):
        if not token:
            continue
        m = re.fullmatch(r"(\d+)(?:to(\d+)(?:by(\d+))?)?", token, re.IGNORECASE)
        if not m:
            raise FormatMCTSalah(f"Daftar elemen tidak dikenali: {token!r}")
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        langkah = int(m.group(3)) if m.group(3) else 1
        if b < a or langkah < 1:
            raise FormatMCTSalah(f"Rentang elemen tidak sah: {token!r}")
        hasil.update(range(a, b + 1, langkah))
    return hasil


def _angka(teks: str) -> list[float]:
    return [float(x) for x in (s.strip() for s in teks.split(",")) if x]


def _tinggi(poligon: list[float]) -> float | None:
    """Y maks - Y min poligon ``X1, Y1, X2, Y2, ...``."""
    ys = poligon[1::2]
    return max(ys) - min(ys) if len(ys) >= 2 else None


def _tinggi_penampang(baris: list[str]) -> dict[int, tuple[float, float]]:
    """Tinggi ujung I dan J tiap penampang ``*SECT-PSCVALUE``.

    Penampang tapered menulis ``OPOLY=YES, ...`` untuk ujung I dan
    ``OPOLY=NO, ...`` untuk ujung J; non-tapered menulis satu ``OPOLY=``
    tanpa penanda, dipakai untuk kedua ujung. Baris lanjutan poligon tidak
    berawalan kata kunci. ``IPOLY`` (rongga) tidak memengaruhi tinggi luar.
    """
    poligon: dict[int, dict[str, list[float]]] = {}
    sect: int | None = None
    tujuan: str | None = None
    for b in baris:
        s = b.strip()
        if s.upper().startswith("SECT="):
            sect = int(s[5:].split(",")[0])
            poligon[sect] = {"I": [], "J": []}
            tujuan = None
            continue
        if sect is None:
            continue
        kunci, _, sisa = s.partition("=")
        if sisa and re.fullmatch(r"[A-Z]+", kunci.strip().upper()):
            tujuan = None
            if kunci.strip().upper() != "OPOLY":
                continue
            bagian = [x.strip() for x in sisa.split(",")]
            if bagian and bagian[0].upper() in ("YES", "NO"):
                tujuan = "I" if bagian[0].upper() == "YES" else "J"
                bagian = bagian[1:]
            else:
                tujuan = "IJ"
            nilai = [float(x) for x in bagian if x]
        elif tujuan is not None and re.match(r"^-?[\d.]", s):
            nilai = _angka(s)
        else:
            tujuan = None
            continue
        for ujung in tujuan:
            poligon[sect][ujung] += nilai
    hasil: dict[int, tuple[float, float]] = {}
    for sid, p in poligon.items():
        hi, hj = _tinggi(p["I"]), _tinggi(p["J"])
        if hi is not None and hj is not None:
            hasil[sid] = (hi, hj)
        elif hi is not None or hj is not None:
            h = hi if hi is not None else hj
            assert h is not None
            hasil[sid] = (h, h)
    return hasil


def _urut_rantai(
    elemen: list[tuple[int, int, int]],
) -> tuple[list[tuple[int, int, int]], bool]:
    """Urutkan ``(id, n1, n2)`` menurut sambungan node.

    Mulai dari node berderajat 1 yang paling awal muncul di berkas. Bila
    elemen tidak membentuk satu rantai tak bercabang, urutan berkas dipakai.
    """
    derajat: dict[int, int] = {}
    tetangga: dict[int, list[tuple[int, int, int]]] = {}
    for e in elemen:
        for n in (e[1], e[2]):
            derajat[n] = derajat.get(n, 0) + 1
            tetangga.setdefault(n, []).append(e)
    ujung = [n for n in (x for e in elemen for x in (e[1], e[2])) if derajat[n] == 1]
    if len(ujung) != 2 or any(d > 2 for d in derajat.values()):
        return elemen, False
    hasil: list[tuple[int, int, int]] = []
    terpakai: set[int] = set()
    node = ujung[0]
    while True:
        lanjut = [e for e in tetangga[node] if e[0] not in terpakai]
        if not lanjut:
            break
        e = lanjut[0]
        hasil.append(e)
        terpakai.add(e[0])
        node = e[2] if e[1] == node else e[1]
    if len(hasil) != len(elemen):
        return elemen, False
    return hasil, True


def baca_mct(teks: str, daftar: str = "") -> HasilMCT:
    """Elemen BEAM dari MCT model, terurut sepanjang jembatan.

    ``daftar`` menyaring elemen lantai jembatan dengan sintaks MIDAS
    (``1001to1083``); kosong berarti semua elemen BEAM.
    """
    blok = _blok(teks.lstrip("﻿"))
    if "*NODE" not in blok or "*ELEMENT" not in blok:
        raise FormatMCTSalah("MCT harus memuat section *NODE dan *ELEMENT.")

    node: dict[int, tuple[float, float, float]] = {}
    for b in blok["*NODE"]:
        f = [x.strip() for x in b.split(",")]
        if len(f) >= 4:
            node[int(f[0])] = (float(f[1]), float(f[2]), float(f[3]))

    pilihan = urai_daftar_elemen(daftar) if daftar.strip() else None
    mentah: list[tuple[int, int, int]] = []
    penampang: dict[int, int] = {}
    for b in blok["*ELEMENT"]:
        f = [x.strip() for x in b.split(",")]
        if len(f) < 6 or f[1].upper() != "BEAM":
            continue
        eid = int(f[0])
        if pilihan is not None and eid not in pilihan:
            continue
        mentah.append((eid, int(f[4]), int(f[5])))
        penampang[eid] = int(f[3])
    if not mentah:
        raise FormatMCTSalah(
            "Tidak ada elemen BEAM yang cocok"
            + (f" dengan daftar {daftar!r}." if pilihan is not None else " di *ELEMENT.")
        )

    peringatan: list[str] = []
    hilang = sorted({n for _e, a, b in mentah for n in (a, b) if n not in node})
    if hilang:
        raise FormatMCTSalah(f"Node {hilang[:5]} dirujuk elemen tetapi tidak ada di *NODE.")
    urut, rantai = _urut_rantai(mentah)
    if not rantai:
        peringatan.append(
            "Elemen tidak membentuk satu rantai sambungan node; dipakai urutan di *ELEMENT. "
            "Periksa urutan elemen sepanjang jembatan (OQ-9)."
        )

    tinggi = _tinggi_penampang(blok.get("*SECT-PSCVALUE", []))
    hasil: list[ElemenModel] = []
    for eid, n1, n2 in urut:
        L = math.dist(node[n1], node[n2])
        if L <= 0:
            raise FormatMCTSalah(f"Elemen {eid} berpanjang nol.")
        h = tinggi.get(penampang[eid])
        hasil.append(
            ElemenModel(
                id=eid,
                tipe="BEAM",
                panjang_m=round(L, 6),
                penampang=penampang[eid],
                tinggi_i_m=round(h[0], 6) if h else None,
                tinggi_j_m=round(h[1], 6) if h else None,
            )
        )
    tanpa = [e.id for e in hasil if e.tinggi_i_m is None]
    if tanpa:
        peringatan.append(
            f"{len(tanpa)} elemen tidak memakai penampang *SECT-PSCVALUE, sehingga tingginya "
            f"tidak terbaca (mis. {tanpa[0]})."
        )
    return HasilMCT(elemen=hasil, peringatan=peringatan)
