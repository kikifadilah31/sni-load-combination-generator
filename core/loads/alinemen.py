"""Alinemen horizontal untuk gaya sentrifugal (SNI 1725:2016 Pasal 8.8).

Gaya sentrifugal bergantung pada jari-jari lajur ``R_l``, padahal satu bentang
dapat memuat peralihan: lurus, spiral, lalu busur, dengan jari-jari berbeda di
tiap titik. Modul ini menyimpan alinemen sebagai deret segmen per STA dan
menjawab dua pertanyaan: berapa jari-jari **di satu titik**, dan berapa
jari-jari **terkecil dalam satu rentang**.

Kelengkungan ``kappa = 1/R`` - bukan ``R`` - yang berubah linier terhadap STA
pada spiral (klotoid). Karena itu perbandingan dan interpolasi dilakukan pada
kelengkungan, dan jari-jari tak hingga (lurus) menjadi ``kappa = 0`` tanpa
kasus khusus.

Modul ini murni perhitungan: tidak meng-import antarmuka apa pun.
"""

from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass
from itertools import pairwise

from core.models import Alinemen, SegmenAlinemen

#: Nama kolom yang diterima parser, huruf kecil tanpa spasi atau garis bawah.
KOLOM_TIPE = ("tipe", "type", "jenis", "elemen")
KOLOM_STA_AWAL = ("staawal", "stastart", "stamulai", "stadari", "sta1", "start")
KOLOM_STA_AKHIR = ("staakhir", "staend", "stasampai", "stahingga", "sta2", "end")
KOLOM_R_AWAL = ("rawal", "rstart", "r1", "radiusawal", "radiusstart")
KOLOM_R_AKHIR = ("rakhir", "rend", "r2", "radiusakhir", "radiusend")
KOLOM_R = ("r", "radius", "jarijari")
KOLOM_ARAH = ("arah", "sisi", "direction", "dir")

_TIPE = {
    "lurus": "lurus",
    "tangent": "lurus",
    "straight": "lurus",
    "spiral": "spiral",
    "transisi": "spiral",
    "peralihan": "spiral",
    "clothoid": "spiral",
    "klotoid": "spiral",
    "busur": "busur",
    "lingkaran": "busur",
    "circular": "busur",
    "arc": "busur",
    "curve": "busur",
}
_ARAH = {
    "kiri": "kiri",
    "left": "kiri",
    "l": "kiri",
    "kanan": "kanan",
    "right": "kanan",
    "r": "kanan",
}
#: Penanda jari-jari tak hingga. Angka 0 sengaja tidak termasuk: ambigu.
_TAK_HINGGA = {"", "inf", "infinity", "∞", "-", "~", "tak hingga", "lurus", "none", "null"}

_RE_STA = re.compile(r"^\s*(\d+)\s*\+\s*([\d.,]+)\s*$")


class FormatAlinemenSalah(ValueError):
    """CSV alinemen tidak dapat dibaca."""


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------
def baca_sta(teks: str) -> float:
    """STA sebagai meter. Menerima ``12345.6`` maupun ``12+345.6``."""
    mentah = teks.strip()
    cocok = _RE_STA.match(mentah)
    if cocok:
        return int(cocok.group(1)) * 1000.0 + float(cocok.group(2).replace(",", "."))
    return float(mentah.replace(",", "."))


def _baca_radius(teks: str) -> float | None:
    mentah = teks.strip().lower()
    if mentah in _TAK_HINGGA:
        return None
    nilai = float(mentah.replace(",", "."))
    if nilai <= 0:
        raise ValueError("jari-jari harus lebih besar dari 0; kosongkan atau tulis inf untuk lurus")
    return nilai


def _kunci(nama: str) -> str:
    return re.sub(r"[\s_\-().]", "", nama.strip().lower())


def _pilih(kepala: list[str], kandidat: tuple[str, ...]) -> str | None:
    peta = {_kunci(k): k for k in kepala if k}
    for c in kandidat:
        if c in peta:
            return peta[c]
    return None


def baca_csv(teks: str) -> list[SegmenAlinemen]:
    """Baca tabel segmen alinemen.

    Kolom: ``Tipe, STA_awal, STA_akhir, R_awal, R_akhir, Arah``. Selain itu
    diterima satu kolom ``R`` untuk busur (R awal = R akhir). Toleran terhadap
    BOM, pemisah ``,`` ``;`` atau tab, STA berformat ``12+345.6``, dan desimal
    berkoma.
    """
    teks = teks.lstrip("﻿")
    baris_isi = [b for b in teks.splitlines() if b.strip() and not b.lstrip().startswith("#")]
    if not baris_isi:
        raise FormatAlinemenSalah("Berkas CSV kosong.")
    try:
        pemisah = csv.Sniffer().sniff(baris_isi[0], delimiters=",;\t").delimiter
    except csv.Error:
        pemisah = ","

    pembaca = csv.DictReader(io.StringIO("\n".join(baris_isi)), delimiter=pemisah)
    kepala = [k for k in (pembaca.fieldnames or []) if k]
    kol_tipe = _pilih(kepala, KOLOM_TIPE)
    kol_a = _pilih(kepala, KOLOM_STA_AWAL)
    kol_b = _pilih(kepala, KOLOM_STA_AKHIR)
    if kol_a is None or kol_b is None:
        raise FormatAlinemenSalah(
            f"CSV harus memuat kolom STA awal dan STA akhir. Kolom terbaca: "
            f"{', '.join(kepala) or '(tidak ada)'}."
        )
    kol_ra = _pilih(kepala, KOLOM_R_AWAL)
    kol_rb = _pilih(kepala, KOLOM_R_AKHIR)
    kol_r = _pilih(kepala, KOLOM_R)
    if kol_r is None and (kol_ra is None or kol_rb is None):
        raise FormatAlinemenSalah(
            "CSV harus memuat kolom R (busur) atau pasangan R_awal dan R_akhir."
        )
    kol_arah = _pilih(kepala, KOLOM_ARAH)

    hasil: list[SegmenAlinemen] = []
    for n, rek in enumerate(pembaca, start=2):
        if not any((v or "").strip() for v in rek.values() if v is not None):
            continue
        try:
            sta_a = baca_sta(rek.get(kol_a) or "")
            sta_b = baca_sta(rek.get(kol_b) or "")
            if kol_r is not None and kol_ra is None:
                r_a = r_b = _baca_radius(rek.get(kol_r) or "")
            else:
                r_a = _baca_radius(rek.get(kol_ra or "") or "")
                r_b = _baca_radius(rek.get(kol_rb or "") or "")
        except ValueError as exc:
            raise FormatAlinemenSalah(f"Baris {n}: {exc}") from exc

        mentah_tipe = (rek.get(kol_tipe) or "").strip().lower() if kol_tipe else ""
        if mentah_tipe:
            tipe = _TIPE.get(mentah_tipe)
            if tipe is None:
                raise FormatAlinemenSalah(
                    f"Baris {n}: tipe '{mentah_tipe}' tidak dikenal (lurus, spiral, atau busur)."
                )
        else:
            tipe = _tebak_tipe(r_a, r_b)
        mentah_arah = (rek.get(kol_arah) or "").strip().lower() if kol_arah else ""
        arah = _ARAH.get(mentah_arah, "kanan") if mentah_arah else "kanan"
        if mentah_arah and mentah_arah not in _ARAH:
            raise FormatAlinemenSalah(f"Baris {n}: arah '{mentah_arah}' bukan kiri atau kanan.")
        hasil.append(
            SegmenAlinemen(
                tipe=tipe,  # type: ignore[arg-type]
                sta_awal_m=sta_a,
                sta_akhir_m=sta_b,
                r_awal_m=r_a,
                r_akhir_m=r_b,
                arah=arah,  # type: ignore[arg-type]
            )
        )
    if not hasil:
        raise FormatAlinemenSalah("CSV tidak memuat satu pun segmen.")
    return hasil


def _tebak_tipe(r_awal: float | None, r_akhir: float | None) -> str:
    if r_awal is None and r_akhir is None:
        return "lurus"
    return "busur" if r_awal == r_akhir else "spiral"


# ---------------------------------------------------------------------------
# Tabel UI <-> segmen
# ---------------------------------------------------------------------------
#: Judul kolom tabel segmen di kedua antarmuka.
KOLOM_TABEL = ("Tipe", "STA awal (m)", "STA akhir (m)", "R awal (m)", "R akhir (m)", "Arah")
TIPE_PILIHAN = ("lurus", "spiral", "busur")
ARAH_PILIHAN = ("kiri", "kanan")


def ke_baris_tabel(segmen: list[SegmenAlinemen]) -> list[dict[str, object]]:
    """Segmen sebagai baris tabel; jari-jari tak hingga ditulis 0."""
    return [
        {
            "Tipe": s.tipe,
            "STA awal (m)": s.sta_awal_m,
            "STA akhir (m)": s.sta_akhir_m,
            "R awal (m)": s.r_awal_m or 0.0,
            "R akhir (m)": s.r_akhir_m or 0.0,
            "Arah": s.arah,
        }
        for s in segmen
    ]


def dari_baris_tabel(baris: list[dict[str, object]]) -> tuple[list[SegmenAlinemen], list[str]]:
    """Baris tabel menjadi segmen beserta daftar baris yang tidak terbaca.

    Pada tabel, jari-jari 0 atau kosong berarti tak hingga (lurus). Baris yang
    tidak valid dilewati dan dilaporkan, bukan dilempar, karena pengguna
    sedang mengetik dan baris separuh jadi adalah keadaan normal.
    """
    segmen: list[SegmenAlinemen] = []
    masalah: list[str] = []

    def radius(nilai: object) -> float | None:
        try:
            r = float(nilai)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
        return r if r > 0 else None

    for n, b in enumerate(baris, start=1):
        tipe = str(b.get("Tipe") or "").strip().lower()
        arah = str(b.get("Arah") or "kanan").strip().lower()
        if tipe not in TIPE_PILIHAN:
            masalah.append(f"Baris {n}: tipe '{tipe}' bukan lurus, spiral, atau busur.")
            continue
        if arah not in ARAH_PILIHAN:
            masalah.append(f"Baris {n}: arah '{arah}' bukan kiri atau kanan.")
            continue
        try:
            segmen.append(
                SegmenAlinemen(
                    tipe=tipe,  # type: ignore[arg-type]
                    sta_awal_m=float(b.get("STA awal (m)") or 0.0),  # type: ignore[arg-type]
                    sta_akhir_m=float(b.get("STA akhir (m)") or 0.0),  # type: ignore[arg-type]
                    r_awal_m=radius(b.get("R awal (m)")),
                    r_akhir_m=radius(b.get("R akhir (m)")),
                    arah=arah,  # type: ignore[arg-type]
                )
            )
        except (TypeError, ValueError) as exc:
            masalah.append(f"Baris {n}: {exc}")
    return segmen, masalah


# ---------------------------------------------------------------------------
# Kelengkungan dan radius
# ---------------------------------------------------------------------------
def _kappa(r: float | None) -> float:
    return 0.0 if r is None else 1.0 / r


def kelengkungan(seg: SegmenAlinemen, sta_m: float) -> float:
    """Kelengkungan ``1/R`` [1/m] pada ``sta_m``; linier terhadap STA dalam segmen."""
    panjang = seg.sta_akhir_m - seg.sta_awal_m
    if panjang <= 0:
        return _kappa(seg.r_awal_m)
    t = min(max((sta_m - seg.sta_awal_m) / panjang, 0.0), 1.0)
    k0, k1 = _kappa(seg.r_awal_m), _kappa(seg.r_akhir_m)
    return k0 + (k1 - k0) * t


@dataclass(frozen=True)
class TitikRadius:
    """Jari-jari pada satu titik; ``r_m`` None = lurus atau di luar alinemen."""

    r_m: float | None
    arah: str | None = None
    sta_m: float | None = None

    @property
    def lurus(self) -> bool:
        return self.r_m is None


def _titik(kappa: float, arah: str, sta_m: float) -> TitikRadius:
    if kappa <= 1e-12:
        return TitikRadius(None, None, sta_m)
    return TitikRadius(1.0 / kappa, arah, sta_m)


def radius_di_sta(alinemen: Alinemen, sta_m: float) -> TitikRadius:
    """Jari-jari di ``sta_m``. Di luar seluruh segmen dianggap lurus."""
    for seg in alinemen.segmen:
        if seg.sta_awal_m - 1e-9 <= sta_m <= seg.sta_akhir_m + 1e-9:
            return _titik(kelengkungan(seg, sta_m), seg.arah, sta_m)
    return TitikRadius(None, None, sta_m)


def radius_minimum(alinemen: Alinemen, sta_awal_m: float, sta_akhir_m: float) -> TitikRadius:
    """Jari-jari terkecil pada rentang ``[sta_awal_m, sta_akhir_m]``.

    Kelengkungan linier di tiap segmen, jadi maksimumnya (jari-jari
    terkecilnya) selalu jatuh di ujung irisan segmen dengan rentang itu.
    """
    terbaik = TitikRadius(None, None, None)
    k_maks = 0.0
    for seg in alinemen.segmen:
        lo = max(seg.sta_awal_m, sta_awal_m)
        hi = min(seg.sta_akhir_m, sta_akhir_m)
        if hi < lo:
            continue
        for titik in (lo, hi):
            k = kelengkungan(seg, titik)
            if k > k_maks + 1e-12:
                k_maks = k
                terbaik = _titik(k, seg.arah, titik)
    return terbaik


#: Irisan lebih pendek dari ini dianggap titik, bukan bagian elemen yang
#: dilewati lengkung - menghindari elemen yang hanya menyentuh awal spiral.
_IRISAN_MIN_M = 1e-3


def porsi_melengkung(
    alinemen: Alinemen, sta_awal_m: float, sta_akhir_m: float
) -> list[tuple[float, float]]:
    """Bagian rentang yang dilewati lengkung, sebagai rasio lokal ``(d1, d2)`` 0..1.

    Dipakai untuk beban parsial dalam satu elemen: elemen yang melintasi awal
    spiral hanya dibebani pada bagian melengkungnya, sehingga panjang yang
    dibebani tepat sama dengan panjang lengkung - bukan panjang elemen utuh.
    Bagian yang bersambung digabung.
    """
    panjang = sta_akhir_m - sta_awal_m
    if panjang <= 0:
        return []
    bagian: list[tuple[float, float]] = []
    for seg in sorted(alinemen.segmen, key=lambda s: s.sta_awal_m):
        lo = max(seg.sta_awal_m, sta_awal_m)
        hi = min(seg.sta_akhir_m, sta_akhir_m)
        if hi - lo < _IRISAN_MIN_M:
            continue
        if max(kelengkungan(seg, lo), kelengkungan(seg, hi)) <= 1e-12:
            continue  # segmen lurus
        d1, d2 = (lo - sta_awal_m) / panjang, (hi - sta_awal_m) / panjang
        if bagian and d1 - bagian[-1][1] < _IRISAN_MIN_M / panjang:
            bagian[-1] = (bagian[-1][0], d2)
        else:
            bagian.append((d1, d2))
    return bagian


def melengkung(alinemen: Alinemen, sta_awal_m: float, sta_akhir_m: float) -> bool:
    """True bila sebagian rentang dilewati lengkung (kelengkungan > 0).

    Elemen yang berakhir tepat di awal spiral tidak terhitung, karena
    kelengkungan di titik itu masih 0.
    """
    return bool(porsi_melengkung(alinemen, sta_awal_m, sta_akhir_m))


def titik_terkecil_terdekat(
    alinemen: Alinemen, sta_awal_m: float, sta_akhir_m: float, sta_acuan_m: float
) -> TitikRadius:
    """Titik berjari-jari terkecil pada rentang, yang paling dekat ke ``sta_acuan_m``.

    Jari-jari terkecil sering berlaku sepanjang busur, bukan di satu titik;
    dari seluruh kandidat dipilih yang terdekat ke titik acuan (titik BGT),
    sehingga beban terpusat tidak tergeser jauh tanpa alasan.
    """
    terkecil = radius_minimum(alinemen, sta_awal_m, sta_akhir_m)
    if terkecil.r_m is None:
        return terkecil
    k_maks = 1.0 / terkecil.r_m
    toleransi = k_maks * 1e-9
    terbaik: TitikRadius = terkecil
    jarak_terbaik = math.inf
    for seg in alinemen.segmen:
        lo = max(seg.sta_awal_m, sta_awal_m)
        hi = min(seg.sta_akhir_m, sta_akhir_m)
        if hi < lo:
            continue
        k_lo, k_hi = kelengkungan(seg, lo), kelengkungan(seg, hi)
        kandidat: list[float] = []
        if abs(k_lo - k_maks) <= toleransi and abs(k_hi - k_maks) <= toleransi:
            kandidat.append(min(max(sta_acuan_m, lo), hi))  # busur: bebas di [lo, hi]
        else:
            kandidat += [t for t, k in ((lo, k_lo), (hi, k_hi)) if abs(k - k_maks) <= toleransi]
        for t in kandidat:
            if abs(t - sta_acuan_m) < jarak_terbaik:
                jarak_terbaik = abs(t - sta_acuan_m)
                terbaik = TitikRadius(terkecil.r_m, seg.arah, t)
    return terbaik


# ---------------------------------------------------------------------------
# Pemeriksaan
# ---------------------------------------------------------------------------
def periksa_segmen(segmen: list[SegmenAlinemen]) -> list[str]:
    """Pelanggaran yang membuat alinemen tidak dapat dipakai (V-27, error)."""
    masalah: list[str] = []
    for i, s in enumerate(segmen, start=1):
        if s.sta_akhir_m <= s.sta_awal_m:
            masalah.append(
                f"Segmen {i}: STA akhir {s.sta_akhir_m:g} tidak lebih besar dari STA awal "
                f"{s.sta_awal_m:g}."
            )
        if s.tipe == "lurus" and (s.r_awal_m is not None or s.r_akhir_m is not None):
            masalah.append(f"Segmen {i} bertipe lurus tetapi memiliki jari-jari.")
        if s.tipe == "busur" and (s.r_awal_m is None or s.r_awal_m != s.r_akhir_m):
            masalah.append(f"Segmen {i} bertipe busur harus memiliki R awal sama dengan R akhir.")
        if s.tipe == "spiral" and s.r_awal_m == s.r_akhir_m:
            masalah.append(f"Segmen {i} bertipe spiral harus memiliki R awal berbeda dari R akhir.")
    return masalah


def periksa_urutan(segmen: list[SegmenAlinemen]) -> list[str]:
    """Celah atau tumpang tindih antar segmen (V-28, warning)."""
    masalah: list[str] = []
    urut = sorted(segmen, key=lambda s: s.sta_awal_m)
    for a, b in pairwise(urut):
        selisih = b.sta_awal_m - a.sta_akhir_m
        if selisih > 0.01:
            masalah.append(
                f"Celah {selisih:g} m antara STA {a.sta_akhir_m:g} dan {b.sta_awal_m:g}; "
                f"dianggap lurus."
            )
        elif selisih < -0.01:
            masalah.append(
                f"Segmen tumpang tindih {-selisih:g} m pada STA {b.sta_awal_m:g} - "
                f"{a.sta_akhir_m:g}; segmen pertama yang cocok dipakai."
            )
    return masalah


def bagian_tak_tercakup(
    alinemen: Alinemen, sta_awal_m: float, sta_akhir_m: float
) -> list[tuple[float, float]]:
    """Bagian rentang jembatan yang tidak tercakup segmen mana pun."""
    sisa = [(sta_awal_m, sta_akhir_m)]
    for seg in sorted(alinemen.segmen, key=lambda s: s.sta_awal_m):
        baru: list[tuple[float, float]] = []
        for a, b in sisa:
            if seg.sta_akhir_m <= a or seg.sta_awal_m >= b:
                baru.append((a, b))
                continue
            if seg.sta_awal_m > a:
                baru.append((a, seg.sta_awal_m))
            if seg.sta_akhir_m < b:
                baru.append((seg.sta_akhir_m, b))
        sisa = baru
    return [(a, b) for a, b in sisa if b - a > 0.01]


def format_sta(sta_m: float) -> str:
    """STA dalam bentuk ``12+345.60``; sebelum titik nol ditulis ``-0+010.00``."""
    km, m = divmod(abs(round(sta_m, 3)), 1000.0)
    return f"{'-' if sta_m < -5e-4 else ''}{int(km)}+{m:06.2f}"
