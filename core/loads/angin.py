"""Beban angin pada struktur atas (EWS) dan pada kendaraan (EWL) - Ps.9.6.

Dua hal dijawab modul ini:

1. **Varian load case.** Pada mode transversal varian angin tetap ``P`` /
   ``N`` seperti sebelumnya. Bila komponen memanjang ikut ditinjau, setiap
   sudut serang Tabel 30 di atas 0 menghasilkan empat varian - sisi melintang
   x tanda memanjang, mis. ``P15N`` = melintang positif, sudut 15 derajat,
   memanjang negatif. EWS dan EWL memakai kunci yang sama, sehingga angin
   pada struktur dan pada kendaraan selalu searah dalam satu kombinasi.
2. **Besaran.** Beban garis per satuan panjang jembatan, untuk tiap sudut:
   komponen melintang dan memanjang EWS (dari tekanan rencana dan tinggi
   bidang angin) dan EWL (Tabel 31).

Angin tidak ikut pola papan catur; bebannya bekerja di seluruh elemen tabel.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from core import sni_data
from core.models import BebanAngin, ElemenModel, Proyek

KODE_ANGIN = ("EWS", "EWL", "EWK")
#: Tipe beban angin yang bekerja pada struktur (bergantung tinggi bidang angin).
KODE_STRUKTUR = ("EWS", "EWK")


def data_angin() -> dict[str, Any]:
    """Blok ``beban_angin`` data SNI."""
    return dict(sni_data.sni()["beban_angin"])


def info_komponen(ba: BebanAngin) -> dict[str, Any]:
    """Baris Tabel 29 untuk komponen bangunan atas yang dipilih."""
    return dict(data_angin()["tabel_29"][ba.komponen])


def pb_sudut(ba: BebanAngin, sudut: int) -> tuple[float, float]:
    """P_B (lateral, longitudinal) MPa satu sudut serang menurut Tabel 29 / 30."""
    info = info_komponen(ba)
    tabel = data_angin()[info["tabel_30"]]
    skala = 1.0
    if info.get("skala_dari_tekan"):
        skala = float(info["tekan_mpa"]) / float(tabel[0][0])
    lat, long = (float(x) * skala for x in tabel[sudut])
    return lat, long


def minimum_kn_m(ba: BebanAngin) -> float:
    """Gaya total angin minimum (kN/m) komponen yang dipilih (Ps.9.6.1.1)."""
    return float(info_komponen(ba)["minimum_kn_m"])


def label_komponen() -> dict[str, str]:
    """Label pilihan komponen untuk kedua antarmuka."""
    hasil: dict[str, str] = {}
    for kunci, info in data_angin()["tabel_29"].items():
        teks = f"{info['nama']} - tekan {float(info['tekan_mpa']):g} MPa"
        if info.get("hisap_mpa"):
            teks += f", hisap {float(info['hisap_mpa']):g} MPa"
        hasil[kunci] = teks.replace(".", ",")
    return hasil


def sudut_tabel() -> list[int]:
    """Sudut serang yang tersedia di Tabel 30."""
    return sorted(int(s) for s in data_angin()["tabel_30_gelagar"])


# ---------------------------------------------------------------------------
# Varian
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class VarianAngin:
    """Satu varian load case angin."""

    kunci: str
    #: Sisi melintang dari centang varian halaman Load Case (``P`` / ``N``).
    sisi: str
    sudut: int
    #: Tanda komponen memanjang; ``""`` pada sudut 0 (tidak ada komponen).
    memanjang: str = ""

    @property
    def tanda_lateral(self) -> int:
        return 1 if self.sisi == "P" else -1

    @property
    def tanda_memanjang(self) -> int:
        if not self.memanjang:
            return 0
        return 1 if self.memanjang == "P" else -1


def kunci_varian(sisi: str, sudut: int, memanjang: str = "") -> str:
    """``P`` pada sudut 0; ``P15N`` = sisi P, sudut 15, memanjang negatif."""
    return sisi if sudut == 0 else f"{sisi}{sudut:02d}{memanjang}"


def varian_angin(proyek: Proyek, kode: str) -> list[VarianAngin]:
    """Varian load case ``kode`` (EWS / EWL), terurut per sudut lalu sisi."""
    sisi_dipilih = list(proyek.load_cases[kode].varian)
    hasil: list[VarianAngin] = []
    for sudut in proyek.beban_angin.sudut_dipakai:
        for sisi in sisi_dipilih:
            if sudut == 0:
                hasil.append(VarianAngin(kunci_varian(sisi, 0), sisi, 0))
                continue
            for m in ("P", "N"):
                hasil.append(VarianAngin(kunci_varian(sisi, sudut, m), sisi, sudut, m))
    return hasil


def deskripsi_varian(kode: str, v: VarianAngin) -> str:
    """Deskripsi load case; sudut 0 memakai teks data SNI apa adanya."""
    dasar = str(sni_data.info_beban(kode).get("varian", {}).get(v.sisi, kode))
    if v.sudut == 0:
        return dasar
    arah = "positif" if v.tanda_memanjang > 0 else "negatif"
    return f"{dasar}, sudut {v.sudut} derajat, memanjang {arah}"


def cari_varian(proyek: Proyek, kode: str, kunci: str) -> VarianAngin | None:
    return next((v for v in varian_angin(proyek, kode) if v.kunci == kunci), None)


# ---------------------------------------------------------------------------
# Besaran
# ---------------------------------------------------------------------------
def kecepatan_rencana(ba: BebanAngin) -> float:
    """V_DZ (km/jam), Ps.9.6.1 persamaan 37."""
    d = data_angin()
    if ba.z_m <= float(d["z_batas_m"]):
        return ba.v_10
    hulu = d["tabel_28"][ba.kondisi_hulu]
    v0 = float(hulu["v0_kmh"])
    z0_m = float(hulu["z0_mm"]) / 1000.0
    return 2.5 * v0 * (ba.v_10 / ba.v_b_kmh) * math.log(ba.z_m / z0_m)


def tekanan_rencana(p_b_mpa: float, v_dz: float, v_b: float) -> float:
    """P_D (MPa), Ps.9.6.1.1 persamaan 38."""
    return p_b_mpa * (v_dz / v_b) ** 2


@dataclass(frozen=True)
class HasilAngin:
    """Besaran angin satu sudut serang, per satuan panjang jembatan."""

    sudut: int
    v_dz: float
    pd_lat: float
    pd_long: float
    #: Faktor pembesar minimum 4,4 kN/m, sama untuk semua sudut (OQ-17).
    k_min: float
    #: Beban garis EWS (kN/m) sesudah faktor minimum; 0 bila H belum diisi.
    w_lat: float
    w_long: float
    ewl_lat: float
    ewl_long: float


def faktor_minimum(ba: BebanAngin) -> float:
    """k = maks(1, 4,4 / w_lateral sudut 0). 1 bila H belum diisi."""
    if not ba.tinggi_m:
        return 1.0
    pb0 = pb_sudut(ba, 0)[0]
    w0 = tekanan_rencana(pb0, kecepatan_rencana(ba), ba.v_b_kmh) * 1000.0 * ba.tinggi_m
    return max(1.0, minimum_kn_m(ba) / w0)


def hitung_angin(proyek: Proyek) -> dict[int, HasilAngin]:
    """Besaran angin untuk setiap sudut yang ditinjau proyek."""
    ba = proyek.beban_angin
    d = data_angin()
    v_dz = kecepatan_rencana(ba)
    k = faktor_minimum(ba)
    h = ba.tinggi_m or 0.0
    hasil: dict[int, HasilAngin] = {}
    for sudut in ba.sudut_dipakai:
        pb_lat, pb_long = pb_sudut(ba, sudut)
        ewl_lat, ewl_long = (float(x) for x in d["tabel_31_kendaraan"][sudut])
        pd_lat = tekanan_rencana(pb_lat, v_dz, ba.v_b_kmh)
        pd_long = tekanan_rencana(pb_long, v_dz, ba.v_b_kmh)
        hasil[sudut] = HasilAngin(
            sudut=sudut,
            v_dz=v_dz,
            pd_lat=pd_lat,
            pd_long=pd_long,
            k_min=k,
            # MPa x 1000 = kPa; kPa x m = kN/m.
            w_lat=k * pd_lat * 1000.0 * h,
            w_long=k * pd_long * 1000.0 * h,
            ewl_lat=ewl_lat,
            ewl_long=ewl_long,
        )
    return hasil


def komponen(hasil: HasilAngin, kode: str, v: VarianAngin) -> tuple[float, float]:
    """Beban garis bertanda (melintang, memanjang) kN/m untuk satu varian."""
    lat, long = (hasil.w_lat, hasil.w_long) if kode == "EWS" else (hasil.ewl_lat, hasil.ewl_long)
    return v.tanda_lateral * lat, v.tanda_memanjang * long


# ---------------------------------------------------------------------------
# Tinggi per elemen (mode penampang)
# ---------------------------------------------------------------------------
def faktor_konstruksi(ba: BebanAngin) -> float:
    """Pengali tekanan angin saat konstruksi: (ln R_konstruksi / ln R_rencana)^2.

    PBM 13/P/BM/2025 Ps.5.1.9: besaran aksi sebanding ln periode ulang;
    pada kecepatan angin, tekanan sebanding kuadratnya (30 / 50 tahun: 0,756).
    """
    return (
        math.log(ba.periode_ulang_konstruksi_tahun) / math.log(ba.periode_ulang_rencana_tahun)
    ) ** 2


def tinggi_elemen(
    ba: BebanAngin, e: ElemenModel, konstruksi: bool = False
) -> tuple[float, float] | None:
    """Tinggi bidang angin di ujung I dan J elemen.

    Mode penampang: tinggi penampang dari MCT model ditambah tinggi di atas
    lantai (barrier, railing; saat konstruksi umumnya 0). Elemen tanpa tinggi
    penampang - atau mode manual - memakai H konstan; None bila tidak ada.
    """
    tambahan = ba.tinggi_tambahan_konstruksi_m if konstruksi else ba.tinggi_tambahan_m
    if ba.sumber_tinggi == "penampang" and e.tinggi_i_m is not None:
        hj = e.tinggi_j_m if e.tinggi_j_m is not None else e.tinggi_i_m
        return e.tinggi_i_m + tambahan, hj + tambahan
    manual = (ba.tinggi_konstruksi_m or ba.tinggi_m) if konstruksi else ba.tinggi_m
    if manual:
        return manual, manual
    return None


def _di_titik(pd: float, pd0: float, h: float, minimum: float) -> tuple[float, bool]:
    """Beban garis di satu titik dan apakah minimum 4,4 kN/m yang menentukan.

    ``k = maks(1, 4,4 / (P_D,0 . H))`` dihitung dari sudut 0 di titik itu dan
    dipakai juga untuk sudut lain, sehingga rasio Tabel 30 tetap (OQ-17).
    Untuk H konstan hasilnya identik dengan :func:`faktor_minimum`.
    """
    w0 = pd0 * 1000.0 * h
    k = max(1.0, minimum / w0) if w0 > 0 else 1.0
    return k * pd * 1000.0 * h, k > 1.0


def _pd0(ba: BebanAngin) -> float:
    return tekanan_rencana(pb_sudut(ba, 0)[0], kecepatan_rencana(ba), ba.v_b_kmh)


def beban_ews_elemen(
    proyek: Proyek, e: ElemenModel, hasil: HasilAngin, konstruksi: bool = False
) -> tuple[float, float, float, float] | None:
    """Beban angin struktur tak bertanda ``(lat_I, lat_J, long_I, long_J)`` kN/m.

    ``konstruksi`` memberi EWK: tekanan dikali faktor periode ulang
    konstruksi dan tinggi bidang tanpa barrier. Minimum 4,4 kN/m tetap
    diperiksa per titik terhadap tekanan yang berlaku.
    """
    ba = proyek.beban_angin
    h = tinggi_elemen(ba, e, konstruksi)
    if h is None:
        return None
    f = faktor_konstruksi(ba) if konstruksi else 1.0
    pd0 = _pd0(ba) * f
    lat_i, _ = _di_titik(hasil.pd_lat * f, pd0, h[0], minimum_kn_m(ba))
    lat_j, _ = _di_titik(hasil.pd_lat * f, pd0, h[1], minimum_kn_m(ba))
    long_i, _ = _di_titik(hasil.pd_long * f, pd0, h[0], minimum_kn_m(ba))
    long_j, _ = _di_titik(hasil.pd_long * f, pd0, h[1], minimum_kn_m(ba))
    return lat_i, lat_j, long_i, long_j


def ews_dapat_ditulis(proyek: Proyek, elemen: list[ElemenModel], konstruksi: bool = False) -> bool:
    """True bila sekurangnya satu elemen (atau H manual) memberi tinggi bidang angin."""
    ba = proyek.beban_angin
    if ba.tinggi_m or (konstruksi and ba.tinggi_konstruksi_m):
        return True
    return ba.sumber_tinggi == "penampang" and any(e.tinggi_i_m is not None for e in elemen)


def rekap_angin_elemen(
    proyek: Proyek, elemen: list[ElemenModel] | None = None
) -> list[dict[str, object]]:
    """Tinggi dan beban EWS lateral sudut 0 per elemen (kN/m, belum dibagi garis girder)."""
    from core.loads.lane_d import elemen_proyek

    elemen = elemen_proyek(proyek) if elemen is None else elemen
    ba = proyek.beban_angin
    pd = tekanan_rencana(pb_sudut(ba, 0)[0], kecepatan_rencana(ba), ba.v_b_kmh)
    baris: list[dict[str, object]] = []
    for e in elemen:
        h = tinggi_elemen(ba, e)
        if h is None:
            baris.append({"No": e.id, "Bentang": e.bentang, "H_I (m)": None, "H_J (m)": None})
            continue
        wi, min_i = _di_titik(pd, pd, h[0], minimum_kn_m(ba))
        wj, min_j = _di_titik(pd, pd, h[1], minimum_kn_m(ba))
        rec: dict[str, object] = {
            "No": e.id,
            "Bentang": e.bentang,
            "H_I (m)": round(h[0], 4),
            "H_J (m)": round(h[1], 4),
            "w_I (kN/m)": round(wi, 4),
            "w_J (kN/m)": round(wj, 4),
            "Minimum": "ya" if (min_i or min_j) else "",
            "Sumber H": (
                "penampang"
                if ba.sumber_tinggi == "penampang" and e.tinggi_i_m is not None
                else "manual"
            ),
        }
        if proyek.aktif("EWK"):
            rec.update(_ewk_elemen(ba, e, pd))
        baris.append(rec)
    return baris


def _ewk_elemen(ba: BebanAngin, e: ElemenModel, pd: float) -> dict[str, object]:
    """Tinggi tanpa barrier dan beban EWK lateral sudut 0 satu elemen."""
    hk = tinggi_elemen(ba, e, konstruksi=True)
    if hk is None:
        return {"H konstruksi I (m)": None, "H konstruksi J (m)": None}
    pd_k = pd * faktor_konstruksi(ba)
    wi, _ = _di_titik(pd_k, pd_k, hk[0], minimum_kn_m(ba))
    wj, _ = _di_titik(pd_k, pd_k, hk[1], minimum_kn_m(ba))
    return {
        "H konstruksi I (m)": round(hk[0], 4),
        "H konstruksi J (m)": round(hk[1], 4),
        "EWK_I (kN/m)": round(wi, 4),
        "EWK_J (kN/m)": round(wj, 4),
    }


@dataclass(frozen=True)
class ProfilAngin:
    """Tinggi bidang angin dan beban EWS lateral sudut 0 sepanjang jembatan.

    Titik di ujung I dan J tiap elemen, berurutan menurut ``x`` (jarak dari
    awal jembatan, m). ``w`` belum dibagi jumlah garis girder - sama dengan
    tabel per elemen. ``batas_bentang`` = posisi pilar (akhir tiap bentang
    kecuali yang terakhir).
    """

    x: tuple[float, ...]
    h: tuple[float, ...]
    w: tuple[float, ...]
    batas_bentang: tuple[float, ...]
    minimum_kn_m: float
    #: Beban angin saat konstruksi (EWK) pada titik yang sama; kosong bila EWK nonaktif.
    w_konstruksi: tuple[float, ...] = ()

    @property
    def panjang_m(self) -> float:
        return self.x[-1] if self.x else 0.0


def profil_angin(proyek: Proyek, elemen: list[ElemenModel] | None = None) -> ProfilAngin | None:
    """Profil H dan w untuk grafik; None bila bukan mode penampang atau tanpa elemen."""
    from core.loads.lane_d import elemen_proyek

    ba = proyek.beban_angin
    elemen = elemen_proyek(proyek) if elemen is None else elemen
    if ba.sumber_tinggi != "penampang" or not elemen:
        return None
    pd = tekanan_rencana(pb_sudut(ba, 0)[0], kecepatan_rencana(ba), ba.v_b_kmh)
    ewk = proyek.aktif("EWK")
    f = faktor_konstruksi(ba)
    xs: list[float] = []
    hs: list[float] = []
    ws: list[float] = []
    wk: list[float] = []
    batas: list[float] = []
    x = 0.0
    for i, e in enumerate(elemen):
        h = tinggi_elemen(ba, e)
        if h is not None:
            hk = tinggi_elemen(ba, e, konstruksi=True) or h
            for posisi, tinggi, tinggi_k in ((x, h[0], hk[0]), (x + e.panjang_m, h[1], hk[1])):
                xs.append(posisi)
                hs.append(tinggi)
                ws.append(_di_titik(pd, pd, tinggi, minimum_kn_m(ba))[0])
                if ewk:
                    wk.append(_di_titik(pd * f, pd * f, tinggi_k, minimum_kn_m(ba))[0])
        x += e.panjang_m
        nxt = elemen[i + 1] if i + 1 < len(elemen) else None
        if nxt is not None and e.bentang is not None and nxt.bentang not in (None, e.bentang):
            batas.append(x)
    if not xs:
        return None
    return ProfilAngin(
        x=tuple(xs),
        h=tuple(hs),
        w=tuple(ws),
        batas_bentang=tuple(batas),
        minimum_kn_m=minimum_kn_m(ba),
        w_konstruksi=tuple(wk),
    )


def rekap_angin(proyek: Proyek, elemen: list[ElemenModel] | None = None) -> list[dict[str, object]]:
    """Tabel besaran angin per sudut - dipakai kedua antarmuka, laporan, dan CSV.

    Pada mode penampang beban EWS berubah per elemen; kolom EWS lalu berisi
    nilai terbesar dan kolom ``min`` nilai terkecil di seluruh elemen.
    """
    from core.loads.lane_d import elemen_proyek

    elemen = elemen_proyek(proyek) if elemen is None else elemen
    penampang = proyek.beban_angin.sumber_tinggi == "penampang" and bool(elemen)
    baris: list[dict[str, object]] = []
    for sudut, h in hitung_angin(proyek).items():
        lat_min, lat_maks, long_min, long_maks = h.w_lat, h.w_lat, h.w_long, h.w_long
        if penampang and elemen:
            nilai = [b for e in elemen if (b := beban_ews_elemen(proyek, e, h)) is not None]
            if nilai:
                lat = [x for b in nilai for x in b[:2]]
                lon = [x for b in nilai for x in b[2:]]
                lat_min, lat_maks, long_min, long_maks = min(lat), max(lat), min(lon), max(lon)
        r: dict[str, object] = {
            "Sudut (deg)": sudut,
            "V_DZ (km/jam)": round(h.v_dz, 3),
            "P_D lateral (MPa)": round(h.pd_lat, 6),
            "P_D longitudinal (MPa)": round(h.pd_long, 6),
            "k minimum": round(h.k_min, 4),
            "EWS lateral (kN/m)": round(lat_maks, 4),
            "EWS longitudinal (kN/m)": round(long_maks, 4),
            "EWL lateral (kN/m)": round(h.ewl_lat, 4),
            "EWL longitudinal (kN/m)": round(h.ewl_long, 4),
        }
        if penampang:
            r["k minimum"] = "per titik"
            r["EWS lateral min (kN/m)"] = round(lat_min, 4)
            r["EWS longitudinal min (kN/m)"] = round(long_min, 4)
        if proyek.aktif("EWK"):
            r.update(_rentang_ewk(proyek, elemen if penampang else [], h, penampang))
        baris.append(r)
    return baris


def _rentang_ewk(
    proyek: Proyek, elemen: list[ElemenModel], h: HasilAngin, penampang: bool
) -> dict[str, object]:
    """Beban EWK satu sudut: terbesar (dan terkecil pada mode penampang) di seluruh elemen.

    Tanpa tinggi penampang dipakai H manual saat konstruksi secara seragam,
    sama dengan yang ditulis ke MCT.
    """
    daftar = elemen or [ElemenModel(id=0, panjang_m=1.0)]
    nilai = [b for e in daftar if (b := beban_ews_elemen(proyek, e, h, konstruksi=True))]
    if not nilai:
        return {"EWK lateral (kN/m)": None, "EWK longitudinal (kN/m)": None}
    lat = [x for b in nilai for x in b[:2]]
    lon = [x for b in nilai for x in b[2:]]
    r: dict[str, object] = {
        "EWK lateral (kN/m)": round(max(lat), 4),
        "EWK longitudinal (kN/m)": round(max(lon), 4),
    }
    if penampang:
        r["EWK lateral min (kN/m)"] = round(min(lat), 4)
    return r


# ---------------------------------------------------------------------------
# Gaya total
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GayaBentang:
    """Gaya angin total satu bentang (kN), seluruh garis girder, satu sudut serang."""

    #: Nomor bentang; None untuk elemen yang belum dipetakan ke bentang.
    bentang: int | None
    panjang_m: float
    #: Kode beban aktif -> (melintang, memanjang). Tanpa tinggi bidang angin
    #: EWS dan EWK tidak dicantumkan.
    gaya_kn: dict[str, tuple[float, float]]


def gaya_per_bentang(proyek: Proyek, sudut: int) -> list[GayaBentang]:
    """Beban garis dikali panjang, dijumlahkan per bentang.

    Dengan tabel elemen beban tiap elemen berubah linear dari ujung I ke J seperti yang
    ditulis ke MCT; tanpa tabel dipakai panjang bentang Geometri dan beban seragam.
    """
    from core.loads.lane_d import elemen_proyek

    elemen = elemen_proyek(proyek) or [
        ElemenModel(id=i, panjang_m=l_m, bentang=i)
        for i, l_m in enumerate(proyek.geometri.bentang_m, start=1)
    ]
    h = hitung_angin(proyek)[sudut]
    panjang: dict[int | None, float] = {}
    gaya: dict[int | None, dict[str, tuple[float, float]]] = {}
    for e in elemen:
        panjang[e.bentang] = panjang.get(e.bentang, 0.0) + e.panjang_m
        kumpulan = gaya.setdefault(e.bentang, {})
        for kode in KODE_ANGIN:
            if not proyek.aktif(kode):
                continue
            if kode == "EWL":
                lat, long = h.ewl_lat, h.ewl_long
            else:
                b = beban_ews_elemen(proyek, e, h, konstruksi=kode == "EWK")
                if b is None:
                    continue
                lat, long = (b[0] + b[1]) / 2, (b[2] + b[3]) / 2
            lama = kumpulan.get(kode, (0.0, 0.0))
            kumpulan[kode] = (lama[0] + lat * e.panjang_m, lama[1] + long * e.panjang_m)
    return [GayaBentang(b, panjang[b], gaya[b]) for b in panjang]
