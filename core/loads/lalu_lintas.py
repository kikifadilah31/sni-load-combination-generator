"""Beban lalu lintas tanpa model MIDAS: mode "Hitung beban saja".

Beban lajur D, gaya rem, dan gaya sentrifugal memakai perhitungan yang sama dengan
mode MIDAS (:mod:`core.loads.lane_d`), tetapi panjang bentang selalu dari halaman
Geometri dan hasilnya untuk seluruh lebar jembatan. Truk "T" (Ps.8.4) dan pejalan
kaki (Ps.8.9) hanya dihitung di sini.

Semua angka adalah beban nominal: belum dikali faktor beban. Fungsi ``rekap_*``
dipakai bersama oleh antarmuka, CSV, dan laporan PDF.
"""

from __future__ import annotations

from dataclasses import dataclass

from core import sni_data
from core.loads.lane_d import (
    HasilPola,
    faktor_kepadatan_lajur,
    fbd_truk,
    hitung_proyek,
    jumlah_lajur_proyek,
    p_bgt_dasar,
)
from core.models import Proyek

Baris = dict[str, object]

CATATAN_NOMINAL = (
    "Semua nilai adalah beban nominal untuk seluruh lebar jembatan, belum dikali faktor beban. "
    "Momen, geser, dan reaksi tidak dihitung."
)
CATATAN_TRUK = (
    "Satu truk per lajur, di tengah lajur rencana. Jarak gandar belakang dipilih antara 4 dan 9 m "
    "yang memberi pengaruh terbesar. FBD berlaku untuk bagian di atas permukaan tanah. Faktor "
    "kepadatan lajur m (Tabel 14) tidak dipakai untuk keadaan batas fatik. Bila memakai faktor "
    "distribusi beban kendaraan untuk satu lajur, pengaruh truk dibagi 1,20 (Ps.8.4.3)."
)
CATATAN_PEJALAN = (
    "Tanpa faktor beban dinamis. Bekerja bersamaan dengan beban kendaraan, kecuali trotoar dapat "
    "dinaiki kendaraan (Ps.8.9)."
)


def mode_hitung(proyek: Proyek) -> bool:
    """True bila beban lalu lintas hanya dihitung, tidak ditulis ke MCT."""
    return proyek.beban_td.mode == "hitung"


def proyek_hitung(proyek: Proyek) -> Proyek:
    """Salinan proyek tanpa tabel elemen model dan dengan satu garis beban."""
    td = proyek.beban_td.model_copy(update={"elemen_model": [], "jumlah_garis_girder": 1})
    return proyek.model_copy(update={"beban_td": td})


def hitung_saja(proyek: Proyek, daftar_pola: list[str]) -> list[HasilPola]:
    """Beban D, TB, dan TR per pola, tidak bergantung model maupun load case aktif."""
    return hitung_proyek(proyek_hitung(proyek), daftar_pola)


def hitung_sesuai_mode(proyek: Proyek, daftar_pola: list[str]) -> list[HasilPola]:
    """Hasil per pola untuk pipeline, mengikuti mode halaman Beban Lalu Lintas."""
    if mode_hitung(proyek):
        return hitung_saja(proyek, daftar_pola)
    return hitung_proyek(proyek, daftar_pola)


def _bentang(h: HasilPola) -> str:
    return " ".join(str(b) for b in h.bentang_terbeban)


# ---------------------------------------------------------------------------
# Beban lajur "D", rem, dan sentrifugal
# ---------------------------------------------------------------------------
def rekap_d(hasil: list[HasilPola]) -> list[Baris]:
    """BTR dan BGT per pola untuk seluruh lebar terbeban."""
    return [
        {
            "Pola": h.pola,
            "Bentang": _bentang(h),
            "L (m)": round(h.l_terbeban_m, 4),
            "q BTR (kPa)": round(h.q_kpa, 4),
            "w BTR (kN/m)": round(h.w_btr_kn_per_m, 3),
            "p BGT + FBD (kN/m)": round(p_bgt_dasar() * (1.0 + h.fbd), 3),
            "P BGT + FBD (kN)": round(h.p_bgt_kn, 3),
        }
        for h in hasil
    ]


def rem_per_bentang(h: HasilPola) -> list[tuple[int, float]]:
    """Gaya rem per bentang terbeban, dibagi sebanding panjangnya; jumlahnya = TB."""
    total = sum(h.l_per_bentang)
    return [
        (b, h.tb_total_kn * panjang / total)
        for b, panjang in zip(h.bentang_terbeban, h.l_per_bentang, strict=True)
    ]


def rekap_rem(hasil: list[HasilPola]) -> list[Baris]:
    """Gaya rem per pola: total, merata, dan bagian tiap bentang."""
    return [
        {
            "Pola": h.pola,
            "Bentang": _bentang(h),
            "L (m)": round(h.l_terbeban_m, 4),
            "TB lajur (kN)": round(h.tb_lajur_kn, 3),
            "Kriteria": h.tb_kriteria,
            "n lajur": h.n_lajur_rem,
            "m": h.faktor_lajur_rem,
            "TB (kN)": round(h.tb_total_kn, 3),
            "w = TB/L (kN/m)": round(h.tb_total_kn / h.l_terbeban_m, 4),
            "TB per bentang (kN)": " / ".join(f"{p:.2f}" for _b, p in rem_per_bentang(h)),
        }
        for h in hasil
    ]


def rekap_sentrifugal(hasil: list[HasilPola]) -> list[Baris]:
    """Gaya sentrifugal per pola; kosong bila jembatan lurus."""
    return [
        {
            "Pola": h.pola,
            "Bentang": " ".join(str(g.bentang) for g in h.tr_bentang),
            "R (m)": " / ".join(f"{g.r_m:.1f}" for g in h.tr_bentang if g.r_m),
            "C": " / ".join(f"{g.c:.4f}" for g in h.tr_bentang),
            "TR lajur (kN)": " / ".join(f"{g.tr_lajur_kn:.2f}" for g in h.tr_bentang),
            "n lajur": h.n_lajur_tr,
            "m": h.faktor_lajur_tr,
            "TR (kN)": round(h.tr_total_kn, 3),
            "w (kN/m)": " / ".join(f"{h.w_tr(g):.4f}" for g in h.tr_bentang),
            "TR per bentang (kN)": " / ".join(f"{h.tr_bekerja_kn(g):.2f}" for g in h.tr_bentang),
        }
        for h in hasil
        if h.tr_bentang
    ]


# ---------------------------------------------------------------------------
# Beban truk "T" (Pasal 8.4)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Gandar:
    """Satu gandar truk "T" beserta bidang kontak satu rodanya."""

    nama: str
    berat_kn: float
    #: Ukuran bidang kontak (melintang, memanjang) dalam mm.
    kontak_mm: tuple[float, float]

    @property
    def roda_kn(self) -> float:
        """Beban satu roda: berat gandar dibagi dua bidang kontak."""
        return self.berat_kn / 2.0

    @property
    def tekanan_kpa(self) -> float:
        melintang, memanjang = self.kontak_mm
        return self.roda_kn / (melintang * memanjang / 1e6)


def gandar_truk() -> list[Gandar]:
    return [
        Gandar(str(g["nama"]), float(g["berat_kn"]), (float(g["kontak"][0]), float(g["kontak"][1])))
        for g in sni_data.sni()["beban_truk_t"]["gandar"]
    ]


def berat_truk_kn() -> float:
    return sum(g.berat_kn for g in gandar_truk())


def rekap_gandar() -> list[Baris]:
    """Beban gandar, roda, dan tekanan kontak truk "T", tanpa dan dengan FBD."""
    k = 1.0 + fbd_truk()
    return [
        {
            "Gandar": g.nama,
            "Gandar (kN)": g.berat_kn,
            "Roda (kN)": g.roda_kn,
            "Gandar + FBD (kN)": round(g.berat_kn * k, 3),
            "Roda + FBD (kN)": round(g.roda_kn * k, 3),
            "Bidang kontak (mm)": f"{g.kontak_mm[0]:g} x {g.kontak_mm[1]:g}",
            "Tekanan (kPa)": round(g.tekanan_kpa, 1),
            "Tekanan + FBD (kPa)": round(g.tekanan_kpa * k, 1),
        }
        for g in gandar_truk()
    ]


def rekap_truk_lajur(proyek: Proyek) -> list[Baris]:
    """Jumlah beban truk untuk 1 lajur sampai seluruh lajur rencana (Tabel 14)."""
    k = 1.0 + fbd_truk()
    w = berat_truk_kn()
    belakang = gandar_truk()[-1].berat_kn
    baris: list[Baris] = []
    for n in range(1, jumlah_lajur_proyek(proyek) + 1):
        m = faktor_kepadatan_lajur(n)
        baris.append(
            {
                "Lajur terbeban": n,
                "m": m,
                "n x m": round(n * m, 3),
                "Truk (kN)": round(n * m * w, 3),
                "Truk + FBD (kN)": round(n * m * w * k, 3),
                "Gandar belakang + FBD (kN)": round(n * m * belakang * k, 3),
            }
        )
    return baris


# ---------------------------------------------------------------------------
# Beban pejalan kaki (Pasal 8.9)
# ---------------------------------------------------------------------------
def q_pejalan(lebar_trotoar_m: float) -> float:
    """Intensitas pejalan kaki [kPa]; 0 untuk trotoar yang tidak lebih lebar dari 600 mm."""
    c = sni_data.sni()["beban_pejalan_kaki"]
    if lebar_trotoar_m * 1000.0 <= float(c["lebar_batas_mm"]) + 1e-6:
        return 0.0
    return float(c["q_kpa"])


def rekap_pejalan(proyek: Proyek, hasil: list[HasilPola]) -> list[Baris]:
    """Beban pejalan kaki per pola; kosong bila tidak perlu ditinjau."""
    b = proyek.geometri.lebar_trotoar_m
    q = q_pejalan(b)
    if q <= 0:
        return []
    return [
        {
            "Pola": h.pola,
            "Bentang": _bentang(h),
            "L (m)": round(h.l_terbeban_m, 4),
            "q (kPa)": q,
            "w per sisi (kN/m)": round(q * b, 3),
            "w dua sisi (kN/m)": round(2.0 * q * b, 3),
            "Total dua sisi (kN)": round(2.0 * q * b * h.l_terbeban_m, 3),
        }
        for h in hasil
    ]


def keterangan_pejalan(proyek: Proyek) -> str:
    """Alasan beban pejalan kaki tidak ditinjau; kosong bila ditinjau."""
    b = proyek.geometri.lebar_trotoar_m
    if q_pejalan(b) > 0:
        return ""
    if b <= 0:
        return "Jembatan tanpa trotoar. Lebar trotoar diisi di halaman Geometri & Material."
    return (
        f"Lebar trotoar {b:g} m tidak lebih dari 0,60 m, sehingga beban pejalan kaki tidak "
        "wajib ditinjau (Ps.8.9)."
    )


# ---------------------------------------------------------------------------
# Daftar panjang untuk CSV
# ---------------------------------------------------------------------------
#: beban -> (pasal, kolom yang menjadi nama kasus)
_BAGIAN = {
    "Lajur D": ("Ps.8.3", "Pola"),
    "Truk T (gandar)": ("Ps.8.4", "Gandar"),
    "Truk T (lajur)": ("Ps.8.4.3", "Lajur terbeban"),
    "Rem (TB)": ("Ps.8.7", "Pola"),
    "Sentrifugal (TR)": ("Ps.8.8", "Pola"),
    "Pejalan kaki (TP)": ("Ps.8.9", "Pola"),
}


def seluruh_rekap(proyek: Proyek, daftar_pola: list[str]) -> dict[str, list[Baris]]:
    """Semua tabel hasil mode hitung, urut seperti di antarmuka."""
    hasil = hitung_saja(proyek, daftar_pola)
    return {
        "Lajur D": rekap_d(hasil),
        "Truk T (gandar)": rekap_gandar(),
        "Truk T (lajur)": rekap_truk_lajur(proyek),
        "Rem (TB)": rekap_rem(hasil),
        "Sentrifugal (TR)": rekap_sentrifugal(hasil),
        "Pejalan kaki (TP)": rekap_pejalan(proyek, hasil),
    }


def daftar_nilai_csv(proyek: Proyek, daftar_pola: list[str]) -> list[dict[str, str]]:
    """Satu baris per besaran: beban, kasus, besaran, nilai, satuan, jenis, pasal."""
    baris: list[dict[str, str]] = []
    for beban, tabel in seluruh_rekap(proyek, daftar_pola).items():
        pasal, kolom_kasus = _BAGIAN[beban]
        for r in tabel:
            for kolom, nilai in r.items():
                if kolom == kolom_kasus:
                    continue
                nama, _, satuan = kolom.partition(" (")
                baris.append(
                    {
                        "beban": beban,
                        "kasus": str(r[kolom_kasus]),
                        "besaran": nama,
                        "nilai": f"{nilai:.10g}" if isinstance(nilai, float) else str(nilai),
                        "satuan": satuan.rstrip(")"),
                        "jenis": "nominal",
                        "pasal": pasal,
                    }
                )
    return baris
