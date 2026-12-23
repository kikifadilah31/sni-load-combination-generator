"""Data model MIDAS (tabel elemen) dan beban yang memakainya.

Tabel elemen disimpan di ``beban_td`` karena alasan sejarah, tetapi dipakai bersama
oleh beban lalu lintas dan beban angin. Modul ini menjawab: apa yang sudah diimpor,
beban mana yang memerlukannya, dan apakah datanya sudah cukup.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from core.loads.angin import ews_dapat_ditulis
from core.models import Proyek

Keadaan = Literal["siap", "perhatian", "nonaktif"]

#: Beban yang ditulis ke elemen model: (kode, nama, halaman asal).
BEBAN_ELEMEN: tuple[tuple[str, str, Literal["lalu_lintas", "angin"]], ...] = (
    ("TD", 'Lajur "D"', "lalu_lintas"),
    ("TB", "Gaya rem", "lalu_lintas"),
    ("TR", "Gaya sentrifugal", "lalu_lintas"),
    ("EWS", "Angin pada struktur", "angin"),
    ("EWK", "Angin saat konstruksi", "angin"),
    ("EWL", "Angin pada kendaraan", "angin"),
)


@dataclass(frozen=True)
class Pemakai:
    """Satu beban yang memakai data model."""

    kode: str
    nama: str
    asal: Literal["lalu_lintas", "angin"]
    #: Data yang diambil dari model.
    data: str
    keadaan: Keadaan
    keterangan: str


def nomor_manual(proyek: Proyek) -> list[str]:
    """Nomor elemen yang diketik manual; nama Structure Group bukan nomor elemen."""
    el = proyek.beban_td.elemen
    return list(el.nilai) if el.mode == "id" else []


def bertinggi(proyek: Proyek) -> bool:
    """True bila tabel elemen memuat tinggi penampang."""
    return any(e.tinggi_i_m is not None for e in proyek.beban_td.elemen_model)


def _data(proyek: Proyek, kode: str) -> str:
    if kode == "TD":
        return "elemen per bentang, titik BGT"
    if kode == "TB":
        merata = proyek.beban_tb.bentuk == "merata"
        return "elemen per bentang" if merata else "titik BGT"
    if kode == "TR":
        return "elemen di bagian lengkung"
    if kode in ("EWS", "EWK") and proyek.beban_angin.sumber_tinggi == "penampang":
        return "seluruh elemen, tinggi penampang"
    return "seluruh elemen"


def _keadaan(proyek: Proyek, kode: str) -> tuple[Keadaan, str]:
    if not proyek.aktif(kode):
        return "nonaktif", "beban nonaktif"
    if kode in ("TB", "TR") and not proyek.aktif("TD"):
        return "nonaktif", "tidak ditulis selama TD nonaktif"
    if kode == "TR" and not proyek.alinemen.segmen:
        return "nonaktif", "jembatan lurus, alinemen kosong"

    tabel = proyek.beban_td.elemen_model
    if kode in ("TB", "TR") and proyek.beban_td.target != "beamload":
        return "perhatian", "hanya dapat ditulis sebagai beban balok"
    if not tabel and (kode == "TR" or not nomor_manual(proyek)):
        return "perhatian", "elemen belum ada"
    if kode in ("EWS", "EWK") and not ews_dapat_ditulis(proyek, tabel, kode == "EWK"):
        return "perhatian", "tinggi bidang angin belum ada"
    if not tabel:
        seluruh = kode in ("EWS", "EWK", "EWL")
        return "siap", "daftar manual" if seluruh else "daftar manual, sama untuk semua pola"
    if (
        kode in ("EWS", "EWK")
        and proyek.beban_angin.sumber_tinggi == "penampang"
        and not bertinggi(proyek)
    ):
        return "siap", "tanpa tinggi penampang, memakai H manual"
    return "siap", "dari tabel elemen"


def pemakai_model(proyek: Proyek) -> list[Pemakai]:
    """Keadaan data model untuk setiap beban yang ditulis ke elemen."""
    return [
        Pemakai(kode, nama, asal, _data(proyek, kode), *_keadaan(proyek, kode))
        for kode, nama, asal in BEBAN_ELEMEN
    ]


def ringkas_model(proyek: Proyek) -> str:
    """Isi tabel elemen dalam satu baris, mis. "83 elemen, 270 m, ..."; kosong = belum ada."""
    tabel = proyek.beban_td.elemen_model
    if tabel:
        tinggi = "tinggi penampang tersedia" if bertinggi(proyek) else "tanpa tinggi penampang"
        return f"{len(tabel)} elemen, {round(sum(e.panjang_m for e in tabel), 3):g} m, {tinggi}"
    manual = nomor_manual(proyek)
    return f"{len(manual)} sasaran manual" if manual else ""


def status_model(proyek: Proyek) -> tuple[Literal["lengkap", "perhatian", "kosong"], str]:
    """Status langkah "Model MIDAS"; hanya perlu perhatian bila ada beban yang membutuhkannya."""
    if ringkas := ringkas_model(proyek):
        return "lengkap", ringkas
    perlu = [p.kode for p in pemakai_model(proyek) if p.keadaan != "nonaktif"]
    if perlu:
        return "perhatian", f"elemen belum ada untuk {', '.join(perlu)}"
    return "kosong", "opsional"
