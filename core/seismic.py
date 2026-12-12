"""Kombinasi arah gempa (PRD §6.6.3, §6.6.4, §7.4).

Aturan ortogonal 100 % / 30 %: untuk setiap sudut serang θ dan setiap
sumbu dominan, komponen dominan dipakai penuh (1/R) dan komponen
ortogonalnya dipakai sebesar rasio r (default 0,30) dikali 1/R.

**Ekspansi tanda.** Dengan ``ekspansi_tanda`` aktif, tiap sumbu dominan
menghasilkan 4 kombinasi tanda sehingga totalnya 8 per sudut (PRD F-6.3.4);
tanpa itu, 2 per sudut dengan seluruh faktor positif. Tanda negatif
diwujudkan sebagai faktor negatif pada baris kombinasi, bukan load case
terpisah (F-6.3.5).

Ekspansi berlaku di kedua mode analisis. Hasil response spectrum MIDAS
tidak selalu positif: dengan opsi *Signs of Results: Along the Major Mode
Direction* hasilnya membawa tanda ragam dominan. Bila model memakai
SRSS/CQC tanpa opsi itu, hasilnya absolut dan kombinasi bertanda negatif
hanya menjadi cermin - tetap aman, sekadar lebih banyak.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.loadcases import nama_lc_gempa
from core.models import Gempa, GempaTarget, LoadCaseConfig

_TANDA_TOKEN = {1: "P", -1: "N"}


@dataclass(frozen=True)
class KomponenGempa:
    """Satu load case gempa beserta faktornya di dalam kombinasi."""

    load_case: str
    sumbu: str
    faktor: float


@dataclass(frozen=True)
class VarianGempa:
    """Satu kombinasi arah gempa lengkap."""

    token: str
    sudut: float
    sumbu_dominan: str
    tanda: tuple[int, int] | None
    komponen: list[KomponenGempa]
    deskripsi: str


def rasio_ortogonal(gempa: Gempa, target: GempaTarget) -> float:
    """Rasio ortogonal yang berlaku — target boleh punya nilai sendiri."""
    if target.rasio_ortogonal_khusus is not None:
        return float(target.rasio_ortogonal_khusus)
    return float(gempa.rasio_ortogonal)


def _sudut_token(sudut: float) -> str:
    return f"{round(sudut):03d}"


def varian_gempa(
    gempa: Gempa,
    target: GempaTarget,
    lc_gempa: LoadCaseConfig,
) -> list[VarianGempa]:
    """Seluruh kombinasi arah gempa untuk satu target desain."""
    r = rasio_ortogonal(gempa, target)
    inv_r = target.faktor_gempa  # 1 / R_d
    ekspansi = gempa.ekspansi_tanda
    hasil: list[VarianGempa] = []

    for sudut in gempa.sudut_deg:
        lc_x = nama_lc_gempa(lc_gempa.nama, "X", sudut)
        lc_y = nama_lc_gempa(lc_gempa.nama, "Y", sudut)
        for dominan in ("X", "Y"):
            pasangan = [(1, 1), (1, -1), (-1, 1), (-1, -1)] if ekspansi else [(1, 1)]
            for s_dom, s_ort in pasangan:
                f_dom = s_dom * inv_r
                f_ort = s_ort * r * inv_r
                if dominan == "X":
                    komponen = [
                        KomponenGempa(lc_x, "X", f_dom),
                        KomponenGempa(lc_y, "Y", f_ort),
                    ]
                else:
                    komponen = [
                        KomponenGempa(lc_x, "X", f_ort),
                        KomponenGempa(lc_y, "Y", f_dom),
                    ]
                if ekspansi:
                    token = f"{dominan}{_sudut_token(sudut)}"
                    token += f"{_TANDA_TOKEN[s_dom]}{_TANDA_TOKEN[s_ort]}"
                    tanda: tuple[int, int] | None = (s_dom, s_ort)
                    ket_tanda = f", tanda ({_TANDA_TOKEN[s_dom]}{_TANDA_TOKEN[s_ort]})"
                else:
                    token = f"{dominan}{_sudut_token(sudut)}"
                    tanda = None
                    ket_tanda = ""
                hasil.append(
                    VarianGempa(
                        token=token,
                        sudut=sudut,
                        sumbu_dominan=dominan,
                        tanda=tanda,
                        komponen=komponen,
                        deskripsi=(
                            f"Gempa {dominan} dominan, sudut {_sudut_token(sudut)} derajat, "
                            f"ortogonal {r:.0%}, R={target.R:g}{ket_tanda}"
                        ),
                    )
                )
    return hasil


def jumlah_varian(gempa: Gempa) -> int:
    """Berapa kombinasi arah gempa per target desain (untuk estimasi)."""
    per_sudut = 8 if gempa.ekspansi_tanda else 2
    return len(gempa.sudut_deg) * per_sudut
