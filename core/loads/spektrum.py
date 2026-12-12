"""Respons spektra rencana SNI 2833:2016 Ps.5.3 - 5.4.

Dari PGA, S_s, S_1 (peta gempa 7 % dalam 75 tahun) dan kelas situs:

- faktor situs F_PGA, F_a (Tabel 3) dan F_v (Tabel 4), interpolasi linier;
- A_s = F_PGA . PGA, S_DS = F_a . S_s, S_D1 = F_v . S_1 (pers. 8 - 10);
- T_s = S_D1 / S_DS, T_0 = 0,2 T_s; C_sm per pers. 11 - 12;
- zona gempa dari S_D1 (Tabel 5).

Spektrum saat konstruksi adalah spektrum rencana dibagi 2 (SNI 2833 Ps.5.12,
PBM 13/P/BM/2025 Ps.5.1.7.2, AASHTO 3.10.10). Modul ini murni perhitungan.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from typing import Any

from core import sni_data
from core.models import SpektrumSNI2833


class KelasSitusSpesifik(ValueError):
    """Kelas situs SF: spektrum umum tidak berlaku, wajib analisis spesifik situs."""


def data_spektrum() -> dict[str, Any]:
    return sni_data.sni2833()


def interpolasi(x: float, xs: list[float], ys: list[float]) -> float:
    """Interpolasi linier pada tabel; di luar rentang dijepit ke nilai tepi."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    x0, x1, y0, y1 = xs[i - 1], xs[i], ys[i - 1], ys[i]
    return y0 + (x - x0) / (x1 - x0) * (y1 - y0)


@dataclass(frozen=True)
class ParameterSpektrum:
    f_pga: float
    f_a: float
    f_v: float
    a_s: float
    s_ds: float
    s_d1: float
    t_0: float
    t_s: float
    zona: int

    def csm(self, t: float) -> float:
        """Koefisien respons gempa elastis C_sm pada periode ``t`` (pers. 11 - 12)."""
        if t < self.t_0:
            return (self.s_ds - self.a_s) * t / self.t_0 + self.a_s
        if t <= self.t_s:
            return self.s_ds
        return self.s_d1 / t


def faktor_situs(sp: SpektrumSNI2833) -> tuple[float, float, float]:
    """(F_PGA, F_a, F_v) dari Tabel 3 dan 4."""
    d = data_spektrum()
    if sp.kelas_situs in d["kelas_spesifik"]:
        raise KelasSitusSpesifik(
            f"Kelas situs {sp.kelas_situs} memerlukan penyelidikan geoteknik dan analisis "
            "respons dinamik spesifik situs (SNI 2833 Tabel 2); spektrum umum tidak berlaku."
        )
    t3, t4 = d["tabel_3"], d["tabel_4"]
    baris3 = [float(v) for v in t3["nilai"][sp.kelas_situs]]
    baris4 = [float(v) for v in t4["nilai"][sp.kelas_situs]]
    f_pga = interpolasi(sp.pga, [float(x) for x in t3["pga"]], baris3)
    f_a = interpolasi(sp.ss, [float(x) for x in t3["ss"]], baris3)
    f_v = interpolasi(sp.s1, [float(x) for x in t4["s1"]], baris4)
    return f_pga, f_a, f_v


def zona_gempa(s_d1: float) -> int:
    for batas in data_spektrum()["zona"]:
        if batas["sd1_maks"] is None or s_d1 <= float(batas["sd1_maks"]):
            return int(batas["zona"])
    return 4  # pragma: no cover - baris terakhir YAML tanpa batas atas


def parameter_spektrum(sp: SpektrumSNI2833) -> ParameterSpektrum:
    """Parameter spektrum rencana. ``KelasSitusSpesifik`` untuk kelas SF."""
    f_pga, f_a, f_v = faktor_situs(sp)
    a_s, s_ds, s_d1 = f_pga * sp.pga, f_a * sp.ss, f_v * sp.s1
    t_s = s_d1 / s_ds if s_ds > 0 else 0.0
    t_0 = float(data_spektrum()["rasio_t0"]) * t_s
    return ParameterSpektrum(f_pga, f_a, f_v, a_s, s_ds, s_d1, t_0, t_s, zona_gempa(s_d1))


def pembagi_konstruksi() -> float:
    return float(data_spektrum()["pembagi_konstruksi"])


def rasio_vertikal_konstruksi() -> float:
    return float(data_spektrum()["rasio_vertikal_konstruksi"])


def skala_vertikal_konstruksi() -> float:
    """Pengali spektrum vertikal saat konstruksi terhadap spektrum rencana: (2/3) / 2."""
    return rasio_vertikal_konstruksi() / pembagi_konstruksi()


def kurva(sp: SpektrumSNI2833, skala: float = 1.0) -> list[tuple[float, float]]:
    """Titik (T, C_sm) fungsi spektrum, dibulatkan seperti export MIDAS.

    T bergerak dengan ``langkah_t`` sampai ``t_maks`` ditambah titik patah
    T_0 dan T_s; keduanya dan nilai C_sm dibulatkan 4 desimal. ``skala``
    0,5 memberi spektrum saat konstruksi.
    """
    par = parameter_spektrum(sp)
    jumlah = round(sp.t_maks / sp.langkah_t)
    ts = {round(i * sp.langkah_t, 6) for i in range(jumlah + 1)}
    ts |= {round(par.t_0, 4), round(par.t_s, 4)}
    hasil: list[tuple[float, float]] = []
    for t in sorted(x for x in ts if x <= sp.t_maks + 1e-9):
        nilai = par.csm(t) if t > 0 or par.t_0 > 0 else par.a_s
        hasil.append((t, round(nilai * skala, 4)))
    return hasil


def rekap_spektrum(sp: SpektrumSNI2833) -> list[dict[str, object]]:
    """Tabel T - C_sm rencana, konstruksi, dan vertikal konstruksi (UI, laporan, CSV)."""
    konstruksi = dict(kurva(sp, 1.0 / pembagi_konstruksi()))
    vertikal = dict(kurva(sp, skala_vertikal_konstruksi()))
    return [
        {
            "T (detik)": t,
            "C_sm rencana (g)": c,
            "C_sm konstruksi (g)": konstruksi.get(t),
            "C_sm vertikal konstruksi (g)": vertikal.get(t),
        }
        for t, c in kurva(sp)
    ]
