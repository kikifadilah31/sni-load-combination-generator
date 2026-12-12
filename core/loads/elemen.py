"""Tabel panjang elemen model MIDAS (PRD F-9, OQ-7).

Tools semula hanya tahu panjang bentang yang diketik pengguna, sehingga tidak
dapat menyebut **elemen mana** yang dibebani pada tiap pola papan catur.
Akibatnya seluruh pola memakai daftar elemen yang sama, dan beban terpusat BGT
mendarat di setiap elemen.

Modul ini menutup celah itu: pengguna mengekspor tabel panjang elemen dari
model (``No, Type, L``), lalu elemen dipetakan ke bentang lewat **jumlah
panjang kumulatif**. Dari sana diketahui daftar elemen per pola, panjang
bentang sebenarnya menurut model, dan titik tempat BGT dijatuhkan.

Modul ini murni perhitungan: tidak meng-import antarmuka apa pun.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from core.models import ElemenModel

#: Nama kolom yang diterima parser, dalam huruf kecil tanpa spasi.
KOLOM_ID = ("no", "id", "elem", "element", "elemno", "elementno", "nomor")
KOLOM_TIPE = ("type", "tipe", "etype", "elemtype")
KOLOM_PANJANG = ("l", "length", "panjang", "lm", "l(m)", "length(m)", "panjang(m)")

#: Selisih relatif Σ L elemen terhadap Σ bentang yang masih dianggap wajar.
TOLERANSI_PANJANG = 0.005
#: Toleransi batas bentang pada panjang kumulatif. Panjang dari koordinat node
#: MCT menyisakan galat pembulatan (74,99999 m untuk bentang 75 m); tanpa
#: toleransi ini elemen pertama bentang berikutnya ikut terpetakan.
TOLERANSI_BATAS_M = 1e-3


class FormatCSVSalah(ValueError):
    """CSV tidak memuat kolom nomor elemen dan panjang."""


def _kunci(nama: str) -> str:
    return nama.strip().lower().replace(" ", "").replace("_", "")


def _pilih_kolom(kepala: list[str], kandidat: tuple[str, ...]) -> str | None:
    peta = {_kunci(k): k for k in kepala if k}
    for c in kandidat:
        if c in peta:
            return peta[c]
    return None


def baca_csv(teks: str) -> list[ElemenModel]:
    """Baca tabel panjang elemen hasil ekspor MIDAS.

    Toleran terhadap variasi yang biasa muncul di lapangan: BOM UTF-8,
    pemisah ``,`` atau ``;``, nama kolom berbeda ejaan, baris kosong, dan
    desimal berkoma.
    """
    teks = teks.lstrip("﻿")
    baris_isi = [b for b in teks.splitlines() if b.strip()]
    if not baris_isi:
        raise FormatCSVSalah("Berkas CSV kosong.")

    try:
        dialek = csv.Sniffer().sniff(baris_isi[0], delimiters=",;\t")
        pemisah = dialek.delimiter
    except csv.Error:
        pemisah = ","

    pembaca = csv.DictReader(io.StringIO("\n".join(baris_isi)), delimiter=pemisah)
    kepala = [k for k in (pembaca.fieldnames or []) if k]
    kol_id = _pilih_kolom(kepala, KOLOM_ID)
    kol_panjang = _pilih_kolom(kepala, KOLOM_PANJANG)
    if kol_id is None or kol_panjang is None:
        raise FormatCSVSalah(
            f"CSV harus memuat kolom nomor elemen dan panjang. Kolom terbaca: "
            f"{', '.join(kepala) or '(tidak ada)'}."
        )
    kol_tipe = _pilih_kolom(kepala, KOLOM_TIPE)

    hasil: list[ElemenModel] = []
    for n, rekaman in enumerate(pembaca, start=2):
        mentah_id = (rekaman.get(kol_id) or "").strip()
        mentah_l = (rekaman.get(kol_panjang) or "").strip().replace(",", ".")
        if not mentah_id and not mentah_l:
            continue
        try:
            nomor = int(float(mentah_id))
            panjang = float(mentah_l)
        except ValueError as exc:
            raise FormatCSVSalah(f"Baris {n}: nomor atau panjang bukan angka ({exc}).") from exc
        if panjang <= 0:
            raise FormatCSVSalah(f"Baris {n}: panjang elemen {nomor} harus lebih besar dari 0.")
        tipe = (rekaman.get(kol_tipe) or "BEAM").strip() or "BEAM"
        hasil.append(ElemenModel(id=nomor, tipe=tipe, panjang_m=panjang))

    if not hasil:
        raise FormatCSVSalah("CSV tidak memuat satu pun baris elemen.")
    return hasil


def petakan_bentang(elemen: list[ElemenModel], bentang_m: list[float]) -> list[ElemenModel]:
    """Tetapkan bentang pemilik tiap elemen lewat jumlah panjang kumulatif.

    Elemen diasumsikan **terurut sepanjang sumbu jembatan**, persis urutan
    ekspor MIDAS. Elemen yang bentangnya sudah diisi pengguna tidak disentuh:
    pemetaan otomatis hanya titik awal yang boleh dikoreksi manual.
    """
    if not elemen or not bentang_m:
        return list(elemen)

    batas: list[float] = []
    kumulatif = 0.0
    for L in bentang_m:
        kumulatif += L
        batas.append(kumulatif)

    hasil: list[ElemenModel] = []
    indeks = 0
    panjang_berjalan = 0.0
    for e in elemen:
        panjang_berjalan += e.panjang_m
        hasil.append(e if e.bentang is not None else e.model_copy(update={"bentang": indeks + 1}))
        # Pindah ke bentang berikutnya tepat saat batas terlampaui, sehingga
        # elemen yang menutup satu bentang tetap menjadi milik bentang itu.
        if indeks < len(batas) - 1 and panjang_berjalan >= batas[indeks] - TOLERANSI_BATAS_M:
            indeks += 1
    return hasil


def panjang_per_bentang(elemen: list[ElemenModel], n_bentang: int) -> list[float]:
    """Σ panjang elemen per bentang; 0 untuk bentang tanpa elemen."""
    total = [0.0] * n_bentang
    for e in elemen:
        if e.bentang is not None and 1 <= e.bentang <= n_bentang:
            total[e.bentang - 1] += e.panjang_m
    return total


def elemen_bentang(elemen: list[ElemenModel], bentang: int) -> list[ElemenModel]:
    """Elemen milik satu bentang, urutan asli dipertahankan."""
    return [e for e in elemen if e.bentang == bentang]


def elemen_pola(elemen: list[ElemenModel], bentang_terbeban: list[int]) -> list[int]:
    """Nomor elemen yang dibebani pada satu pola papan catur."""
    terbeban = set(bentang_terbeban)
    return [e.id for e in elemen if e.bentang in terbeban]


@dataclass(frozen=True)
class TitikBGT:
    """Tempat satu beban terpusat BGT dijatuhkan."""

    bentang: int
    elemen: int
    #: Rasio jarak dari ujung awal elemen, 0..1 - field D1 pada MCT.
    rasio: float


def posisi_bgt(elemen: list[ElemenModel], bentang: int, rasio_bentang: float) -> TitikBGT | None:
    """Titik BGT pada satu bentang.

    ``rasio_bentang`` diukur sepanjang **bentang**, lalu diterjemahkan ke
    elemen yang memuat titik itu beserta rasio lokal di dalamnya. Tanpa ini
    BGT harus ditulis ke seluruh elemen, yang berarti satu beban terpusat
    penuh mendarat berkali-kali.
    """
    milik = elemen_bentang(elemen, bentang)
    if not milik:
        return None
    total = sum(e.panjang_m for e in milik)
    sasaran = total * min(max(rasio_bentang, 0.0), 1.0)

    berjalan = 0.0
    for e in milik:
        if berjalan + e.panjang_m >= sasaran - 1e-9:
            lokal = (sasaran - berjalan) / e.panjang_m
            return TitikBGT(bentang, e.id, min(max(lokal, 0.0), 1.0))
        berjalan += e.panjang_m
    terakhir = milik[-1]
    return TitikBGT(bentang, terakhir.id, 1.0)


def ringkas(elemen: list[ElemenModel], bentang_m: list[float]) -> list[dict[str, object]]:
    """Perbandingan panjang model vs panjang ketik, per bentang (UI halaman Beban Lalu Lintas)."""
    dari_model = panjang_per_bentang(elemen, len(bentang_m))
    baris: list[dict[str, object]] = []
    for i, (model_L, ketik_L) in enumerate(zip(dari_model, bentang_m, strict=True), start=1):
        milik = elemen_bentang(elemen, i)
        selisih = (model_L - ketik_L) / ketik_L if ketik_L else 0.0
        # Panjang dari koordinat MCT menyisakan galat pembulatan (74,99999 m);
        # ditampilkan 3 desimal dan selisih sekecil itu ditulis 0.00% tanpa tanda.
        teks_selisih = "0.00%" if abs(selisih) < 0.00005 else f"{selisih:+.2%}"
        baris.append(
            {
                "Bentang": i,
                "Elemen": f"{milik[0].id}-{milik[-1].id}" if milik else "-",
                "Jumlah elemen": len(milik),
                "Sigma L elemen (m)": round(model_L, 3),
                "Bentang Geometri (m)": round(ketik_L, 3),
                "Selisih": teks_selisih if ketik_L else "-",
            }
        )
    return baris


def id_duplikat(elemen: list[ElemenModel]) -> list[int]:
    """Nomor elemen yang muncul lebih dari sekali."""
    terlihat: dict[int, int] = {}
    for e in elemen:
        terlihat[e.id] = terlihat.get(e.id, 0) + 1
    return sorted(i for i, n in terlihat.items() if n > 1)


def selisih_panjang(elemen: list[ElemenModel], bentang_m: list[float]) -> float:
    """Selisih relatif Σ L elemen terhadap Σ bentang; 0 bila belum ada elemen."""
    total_ketik = sum(bentang_m)
    if not elemen or total_ketik <= 0:
        return 0.0
    return (sum(e.panjang_m for e in elemen) - total_ketik) / total_ketik
