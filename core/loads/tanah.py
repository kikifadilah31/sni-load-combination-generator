"""Beban akibat tekanan tanah (TA) pada kepala jembatan - SNI 1725:2016 Ps.7.4.

Modul ini menghitung, per meter lebar dinding:

- koefisien tekanan tanah: diam k0 (Pers.6-7), aktif Coulomb ka (Pers.8-9),
  pasif kp (Rankine / Coulomb atau isian manual dari Gambar 2-3);
- diagram tekanan lateral di belakang dinding untuk varian aktif (A) dan diam
  (D): tanah (berat terendam di bawah muka air, Ps.7.4.2), timbunan merata
  (Pers.21), beban hidup tambahan (Pers.26, h_eq Tabel 8/9 atau tanah 0,7 m),
  dan tekanan air hidrostatik;
- tekanan pasif di depan dinding (P, Pers.10) dan berat tanah di atas tumit (V),
  termasuk baji tanah di atas muka belakang yang miring (theta != 90);
- resultan, lengan, dan nilai terfaktor Tabel 5.

Bila load case EAE aktif, ditambahkan varian AE: inkremen dinamis tekanan tanah
aktif gempa Mononobe-Okabe (SNI 2833:2016 Ps.9.6, Pers.75-76, 79),
Delta E_AE = E_AE - E_A, berdistribusi segitiga terbalik.

Metode fluida ekivalen (Ps.7.4.4.9, Tabel 7) dapat menggantikan koefisien
untuk varian A dan D. Tekanan air bukan TA: dilaporkan, tetapi tidak dikalikan
faktor Tabel 5. Modul ini murni perhitungan: tidak meng-import antarmuka dan
tidak mengubah keluaran MCT.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from core import sni_data
from core.models import Proyek, TekananTanah

#: NCHRP Report 529 Bab 6.2: tekanan horizontal geofoam = 1/10 tegangan vertikal.
RASIO_LATERAL_GEOFOAM = 0.1
#: Sudut geser antarblok EPS (derajat) untuk menahan gaya inersia perkerasan (Bab 6.3).
DELTA_GEOFOAM_DEG = 30.0

#: Urutan varian TA (sama dengan YAML ``tipe_beban.TA.varian``).
URUTAN_VARIAN = ("A", "D", "P", "V")
#: Keadaan nilai yang dapat ditampilkan: nominal dan tiga kolom Tabel 5.
KEADAAN = {
    "nominal": "Nominal",
    "layan": "Layan (γ_S)",
    "ultimit_biasa": "Ultimit biasa (γ_U)",
    "ultimit_terkurangi": "Ultimit terkurangi (γ_U)",
}
LABEL_KOMPONEN = {
    "tanah": "Tanah urukan",
    "timbunan": "Beban tambahan merata q_s",
    "beban_hidup": "Beban hidup tambahan",
    "air": "Tekanan air",
    "pasif": "Tanah pasif",
    "berat_tumit": "Tanah di atas tumit",
    "gempa": "Inkremen dinamis ΔE_AE",
    "tanah_asli": "Tanah asli di belakang geofoam",
    "perkerasan": "Perkerasan (0,1 σ_v)",
    "berat_geofoam": "Geofoam dan perkerasan di atas tumit",
}

Titik = tuple[float, float]


class GeometriTidakValid(ValueError):
    """Kombinasi sudut yang membuat rumus Coulomb tidak terdefinisi."""


def data_tanah() -> dict[str, Any]:
    """Blok ``tekanan_tanah`` data SNI (Tabel 6-9)."""
    return dict(sni_data.sni()["tekanan_tanah"])


def _rad(deg: float) -> float:
    return math.radians(deg)


# ---------------------------------------------------------------------------
# Koefisien
# ---------------------------------------------------------------------------
def k0(phi_deg: float, ocr: float = 1.0) -> float:
    """k0 = (1 - sin phi') OCR^(sin phi') (Pers.6; Pers.7 bila OCR > 1)."""
    s = math.sin(_rad(phi_deg))
    return (1.0 - s) * ocr**s


def ka_coulomb(phi_deg: float, delta_deg: float, beta_deg: float, theta_deg: float) -> float:
    """Koefisien aktif Coulomb (Pers.8-9, notasi Gambar 1).

    Untuk sudut dari isian halaman pakai :func:`ka_muka`.
    """
    phi, delta, beta, theta = (_rad(x) for x in (phi_deg, delta_deg, beta_deg, theta_deg))
    if beta_deg > phi_deg:
        raise GeometriTidakValid(
            f"Kemiringan urukan beta = {beta_deg:g} derajat melebihi sudut geser "
            f"phi' = {phi_deg:g} derajat: rumus Coulomb tidak terdefinisi."
        )
    penyebut_akar = math.sin(theta - delta) * math.sin(theta + beta)
    if penyebut_akar <= 0:
        raise GeometriTidakValid("Sudut theta, delta, dan beta tidak membentuk baji yang sah.")
    gam = (1.0 + math.sqrt(math.sin(phi + delta) * math.sin(phi - beta) / penyebut_akar)) ** 2
    return math.sin(theta + phi) ** 2 / (gam * math.sin(theta) ** 2 * math.sin(theta - delta))


def ka_muka(phi_deg: float, delta_deg: float, beta_deg: float, muka_deg: float) -> float:
    """ka Coulomb untuk muka miring ``muka_deg``, diukur dari horizontal di sisi tanah.

    Inilah sudut isian halaman (theta dinding, sudut galian geofoam): > 90 berarti
    puncak menjauhi tanah sehingga tanah menumpu pada muka itu. Gambar 1 mengukur theta
    dari sisi dinding, jadi theta Pers.8 = 180 - muka. Muka yang tidak lebih curam dari
    phi tidak ditekan, karena tanah di bawahnya stabil sendiri.
    """
    if beta_deg <= phi_deg and muka_deg <= phi_deg:
        return 0.0
    return ka_coulomb(phi_deg, delta_deg, beta_deg, 180.0 - muka_deg)


def kae_muka(
    phi_deg: float, delta_deg: float, beta_deg: float, muka_deg: float, theta_s_deg: float
) -> float:
    """K_AE Mononobe-Okabe untuk muka miring; ``muka_deg`` seperti pada :func:`ka_muka`."""
    if beta_deg <= phi_deg - theta_s_deg and muka_deg <= phi_deg - theta_s_deg:
        return 0.0
    return kae_mononobe_okabe(phi_deg, delta_deg, beta_deg, muka_deg - 90.0, theta_s_deg)


def ka_geofoam(phi_deg: float, sudut_deg: float) -> float:
    """K_A tanah asli pada bidang galian miring (NCHRP Report 529 Pers.51, delta = phi)."""
    return ka_muka(phi_deg, phi_deg, 0.0, sudut_deg)


def kae_mononobe_okabe(
    phi_deg: float, delta_deg: float, i_deg: float, beta_a_deg: float, theta_s_deg: float
) -> float:
    """Koefisien tekanan aktif seismik K_AE (SNI 2833:2016 Pers.76).

    ``beta_a_deg`` kemiringan dinding terhadap vertikal, positif bila
    puncaknya menjauhi tanah (= 90 - theta Gambar 1 SNI 1725),
    ``i_deg`` kemiringan timbunan, ``theta_s_deg`` = arctan(k_h / (1 - k_v)).
    Dengan theta_s = 0 hasilnya sama dengan ka Coulomb.
    """
    phi, delta, i, ba, th = (_rad(x) for x in (phi_deg, delta_deg, i_deg, beta_a_deg, theta_s_deg))
    if phi_deg - theta_s_deg - i_deg < 0:
        raise GeometriTidakValid(
            f"phi' - theta - i = {phi_deg:g} - {theta_s_deg:.2f} - {i_deg:g} < 0: percepatan "
            "gempa terlalu besar untuk kemiringan timbunan ini, rumus Mononobe-Okabe (SNI 2833 "
            "Pers.76) tidak terdefinisi."
        )
    c1 = math.cos(delta + th + ba)
    c2 = math.cos(i - ba)
    if c1 <= 0 or c2 <= 0:
        raise GeometriTidakValid("Sudut dinding, delta, dan theta tidak membentuk baji yang sah.")
    akar = math.sqrt(math.sin(delta + phi) * math.sin(phi - th - i) / (c1 * c2))
    return math.cos(phi - th - ba) ** 2 / (math.cos(th) * math.cos(ba) ** 2 * c1) / (1 + akar) ** 2


def kp_rankine(phi_deg: float) -> float:
    """kp = (1 + sin phi') / (1 - sin phi') untuk dinding vertikal, tanah datar, delta = 0."""
    s = math.sin(_rad(phi_deg))
    return (1.0 + s) / (1.0 - s)


def kp_coulomb(phi_deg: float, delta_deg: float, beta_deg: float, theta_deg: float) -> float:
    """Koefisien pasif Coulomb (baji bidang), notasi sama dengan Gambar 1."""
    phi, delta, beta, theta = (_rad(x) for x in (phi_deg, delta_deg, beta_deg, theta_deg))
    akar = math.sin(phi + delta) * math.sin(phi + beta)
    akar /= math.sin(theta + delta) * math.sin(theta + beta)
    if akar >= 1.0:
        raise GeometriTidakValid("Sudut geser dinding terlalu besar untuk rumus pasif Coulomb.")
    gam = (1.0 - math.sqrt(akar)) ** 2
    return math.sin(theta - phi) ** 2 / (gam * math.sin(theta) ** 2 * math.sin(theta + delta))


def delta_pasif_maks(phi_deg: float) -> float:
    """Batas sudut geser dinding untuk tekanan pasif: setengah phi' (Ps.7.4.4.8)."""
    return phi_deg / 2.0


def delta_pasif(t: TekananTanah) -> float:
    """Sudut geser dinding yang dipakai untuk tekanan pasif (derajat)."""
    return min(t.delta_deg, delta_pasif_maks(t.phi_deg))


def faktor_r(phi_deg: float, rasio: float) -> float:
    """Faktor reduksi R dari kp (tabel Gambar 2 / 3), interpolasi bilinear.

    ``rasio`` = delta/phi' (negatif untuk pasif, -0,7 ... 0); nilai di luar
    tabel dijepit ke tepi terdekat.
    """
    d = data_tanah()["faktor_reduksi_kp"]
    kolom = [float(x) for x in d["rasio_delta_phi"]]
    per_phi = [
        [float(p), _interp(list(zip(kolom, nilai, strict=True)), rasio)] for p, nilai in d["baris"]
    ]
    return _interp(per_phi, phi_deg)


def rentang_faktor_r() -> tuple[float, float]:
    """Rentang phi' tabel faktor reduksi R (derajat)."""
    baris = data_tanah()["faktor_reduksi_kp"]["baris"]
    return float(baris[0][0]), float(baris[-1][0])


# ---------------------------------------------------------------------------
# Tabel 7 - 9
# ---------------------------------------------------------------------------
def _interp(tabel: list[list[float]] | list[tuple[float, float]], x: float) -> float:
    """Interpolasi linier tabel [[x, y], ...]; dijepit di kedua ujung."""
    xs = [float(a) for a, _ in tabel]
    ys = [float(b) for _, b in tabel]
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for (x1, y1), (x2, y2) in itertools.pairwise(zip(xs, ys, strict=True)):
        if x1 <= x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return ys[-1]  # pragma: no cover - xs terurut


def heq(t: TekananTanah) -> float:
    """Tinggi tanah ekivalen beban lalu lintas (m); 0 bila tidak ditinjau."""
    d = data_tanah()
    if t.beban_hidup == "tidak":
        return 0.0
    if t.beban_hidup == "tebal_0_7":
        return float(d["tebal_setara_lalu_lintas_m"])
    if t.beban_hidup == "tabel_8":
        return _interp(d["tabel_8"], t.tinggi_m)
    kolom = "jarak_0_3" if t.jarak_tepi_lalu_lintas_m >= d["tabel_9_jarak_batas_m"] else "jarak_0"
    return _interp(d["tabel_9"][kolom], t.tinggi_m)


def gamma_eq(t: TekananTanah, varian: str) -> float:
    """Berat satuan fluida ekivalen Tabel 7 (kN/m3) untuk varian A atau D.

    Antara timbunan datar dan beta = 25 derajat diinterpolasi linier; di atas
    25 derajat dipakai kolom 25 derajat.
    """
    d = data_tanah()
    baris = d["tabel_7"][t.tanah_fluida]
    i = 0 if varian == "D" else 1
    datar, miring = float(baris["datar"][i]), float(baris["miring_25"][i])
    r = min(t.beta_deg / float(d["tabel_7_beta_miring_deg"]), 1.0)
    return max(datar + (miring - datar) * r, float(d["gamma_eq_min_kn_m3"]))


# ---------------------------------------------------------------------------
# Diagram dan resultan
# ---------------------------------------------------------------------------
def resultan(titik: list[Titik] | tuple[Titik, ...]) -> tuple[float, float]:
    """Luas dan kedalaman titik berat diagram linier sepotong-sepotong.

    ``titik`` = (z, p) terurut menurut z. Mengembalikan ``(gaya, z_berat)``.
    """
    gaya = 0.0
    momen = 0.0
    for (z1, p1), (z2, p2) in itertools.pairwise(titik):
        dz = z2 - z1
        if dz <= 0:
            continue
        luas = (p1 + p2) / 2.0 * dz
        if luas == 0:
            continue
        zc = z1 + dz * (p1 + 2.0 * p2) / (3.0 * (p1 + p2)) if (p1 + p2) else z1 + dz / 2
        gaya += luas
        momen += luas * zc
    return gaya, (momen / gaya if gaya else 0.0)


@dataclass(frozen=True)
class Komponen:
    """Satu komponen beban pada satu varian."""

    kode: str
    #: Diagram (z dari permukaan tanah sisi itu, p kPa); kosong untuk beban vertikal.
    titik: tuple[Titik, ...]
    gaya_kn_m: float
    gaya_h_kn_m: float
    gaya_v_kn_m: float
    #: Lateral: lengan dari dasar fondasi; vertikal: dari ujung kaki.
    lengan_m: float
    #: False untuk tekanan air: dilaporkan tetapi tidak dikalikan faktor Tabel 5.
    ta: bool = True
    #: (simbol, nilai) koefisien bila berbeda dari koefisien variannya.
    koefisien: tuple[str, float] | None = None

    @property
    def label(self) -> str:
        return LABEL_KOMPONEN[self.kode]

    @property
    def momen_kn_m_m(self) -> float:
        dasar = self.gaya_v_kn_m if not self.titik else self.gaya_h_kn_m
        return dasar * self.lengan_m


@dataclass(frozen=True)
class HasilVarian:
    varian: str
    label: str
    #: Simbol dan nilai koefisien yang dipakai (mis. "ka", 0,297).
    simbol_k: str
    k: float
    #: "belakang" (A, D), "depan" (P), "atas" (V).
    sisi: str
    komponen: tuple[Komponen, ...]
    faktor: dict[str, float]
    catatan: str = ""

    def faktor_keadaan(self, keadaan: str, komp: Komponen) -> float:
        if keadaan == "nominal" or not komp.ta:
            return 1.0
        return self.faktor[keadaan]

    def nilai(self, komp: Komponen, keadaan: str) -> float:
        """Gaya horizontal (lateral) atau vertikal satu komponen pada keadaan."""
        dasar = komp.gaya_v_kn_m if self.sisi == "atas" else komp.gaya_h_kn_m
        return dasar * self.faktor_keadaan(keadaan, komp)

    def total(self, keadaan: str = "nominal") -> float:
        return sum(self.nilai(k, keadaan) for k in self.komponen)

    def momen(self, keadaan: str = "nominal") -> float:
        return sum(k.momen_kn_m_m * self.faktor_keadaan(keadaan, k) for k in self.komponen)


@dataclass(frozen=True)
class Peringatan:
    """Peringatan perhitungan beserta field masukan penyebabnya."""

    field: str
    pesan: str


@dataclass
class HasilTanah:
    varian: list[HasilVarian]
    koefisien: dict[str, float]
    heq_m: float
    daftar_peringatan: list[Peringatan] = field(default_factory=list)

    @property
    def peringatan(self) -> list[str]:
        return [w.pesan for w in self.daftar_peringatan]

    @property
    def peringatan_field(self) -> dict[str, list[str]]:
        """Peringatan per field masukan, untuk ditampilkan di bawah isiannya."""
        hasil: dict[str, list[str]] = {}
        for w in self.daftar_peringatan:
            hasil.setdefault(w.field, []).append(w.pesan)
        return hasil

    def ambil(self, varian: str) -> HasilVarian | None:
        return next((h for h in self.varian if h.varian == varian), None)


def _faktor(varian: str) -> dict[str, float]:
    nilai = sni_data.sni()["tabel_5"]["nilai"][varian]
    return {k: float(nilai[k]) for k in ("layan", "ultimit_biasa", "ultimit_terkurangi")}


#: Nama singkat varian untuk tabel rekap.
NAMA_VARIAN = {"A": "Aktif", "D": "Diam", "P": "Pasif", "V": "Vertikal", "AE": "Gempa aktif"}
#: Varian AE tidak memakai Tabel 5: load case EAE hanya ikut Ekstrem I dengan faktor 1,0.
LABEL_AE = "Tekanan tanah aktif gempa (inkremen dinamis, SNI 2833 Ps.9.6)"


def _label_varian(varian: str) -> str:
    return str(sni_data.sni()["tabel_5"]["label"][varian])


def _z_air(t: TekananTanah) -> float | None:
    """Kedalaman muka air dari permukaan tanah, bila di dalam tinggi dinding."""
    if t.muka_air_m is None:
        return None
    return max(t.tinggi_m - t.muka_air_m, 0.0)


def _titik_z(t: TekananTanah) -> list[float]:
    zw = _z_air(t)
    zs = [0.0, t.tinggi_m]
    if zw is not None and 0.0 < zw < t.tinggi_m:
        zs.insert(1, zw)
    return zs


def _komponen_lateral(kode: str, titik: list[Titik], tinggi: float, sudut: float) -> Komponen:
    gaya, zc = resultan(titik)
    return Komponen(
        kode=kode,
        titik=tuple(titik),
        gaya_kn_m=gaya,
        gaya_h_kn_m=gaya * math.cos(_rad(sudut)),
        gaya_v_kn_m=gaya * math.sin(_rad(sudut)),
        lengan_m=tinggi - zc,
        ta=kode != "air",
    )


def sudut_resultan(t: TekananTanah) -> float:
    """Sudut resultan aktif Coulomb di bawah horizontal (derajat).

    Metode geofoam: 0, karena P_A diteruskan penuh sebagai gaya horizontal.

    Resultan membentuk sudut delta terhadap normal muka belakang (Gambar 1).
    Normal itu sendiri miring (theta - 90) ke atas horizontal ke arah urukan,
    sehingga gaya pada dinding mengarah ke bawah sebesar delta + theta - 90.
    """
    if t.metode_lateral == "geofoam":
        return 0.0
    return t.delta_deg + (t.theta_deg - 90.0)


def tanah_efektif(t: TekananTanah) -> TekananTanah:
    """Masukan yang benar-benar dipakai: metode geofoam mengabaikan beta dan theta.

    Pedoman NCHRP 529 berlaku untuk dinding tegak dan permukaan datar.
    """
    if t.metode_lateral != "geofoam":
        return t
    return t.model_copy(update={"beta_deg": 0.0, "theta_deg": 90.0})


def tegangan_geofoam(t: TekananTanah, h_eq: float) -> dict[str, float]:
    """Tegangan vertikal di puncak geofoam (kPa) per komponen."""
    return {
        "perkerasan": t.geofoam_gamma_perkerasan_kn_m3 * t.geofoam_perkerasan_m,
        "timbunan": t.qs_kpa,
        "beban_hidup": t.gamma_kn_m3 * h_eq,
    }


def _lateral_geofoam(t: TekananTanah, ka: float, h_eq: float) -> HasilVarian:
    """Varian A metode geofoam: 0,1 sigma_v merata dan P_A tanah asli."""
    h, zw = t.tinggi_m, _z_air(t)
    zs = _titik_z(t)

    def tegangan(z: float) -> float:
        if zw is None or z <= zw:
            return t.gamma_kn_m3 * z
        return t.gamma_kn_m3 * zw + (t.gamma_sat_kn_m3 - t.gamma_w_kn_m3) * (z - zw)

    komponen = []
    if ka > 0:
        komponen.append(
            _komponen_lateral("tanah_asli", [(z, ka * tegangan(z)) for z in zs], h, 0.0)
        )
    for kode, sigma in tegangan_geofoam(t, h_eq).items():
        if sigma > 0:
            p = RASIO_LATERAL_GEOFOAM * sigma
            komponen.append(
                replace(
                    _komponen_lateral(kode, [(0.0, p), (h, p)], h, 0.0),
                    koefisien=("p/σ_v", RASIO_LATERAL_GEOFOAM),
                )
            )
    if zw is not None and zw < h:
        air = [(z, t.gamma_w_kn_m3 * max(z - zw, 0.0)) for z in zs]
        komponen.append(_komponen_lateral("air", air, h, 0.0))
    return HasilVarian(
        varian="A",
        label=_label_varian("A"),
        simbol_k="ka",
        k=ka,
        sisi="belakang",
        komponen=tuple(komponen),
        faktor=_faktor("A"),
        catatan=(
            "Metode geofoam mengikuti NCHRP Report 529 Bab 6, bukan SNI 1725; faktor beban tetap "
            "Tabel 5 SNI."
        ),
    )


def _vertikal_geofoam(t: TekananTanah) -> HasilVarian:
    """Varian V metode geofoam: blok EPS dan perkerasan di atas tumit."""
    tebal_eps = t.tinggi_m - t.tebal_telapak_m - t.geofoam_perkerasan_m
    w = t.lebar_tumit_m * (
        t.geofoam_gamma_perkerasan_kn_m3 * t.geofoam_perkerasan_m
        + t.geofoam_gamma_kn_m3 * tebal_eps
    )
    x = t.lebar_kaki_m + t.tebal_dinding_m + t.lebar_tumit_m / 2.0
    return HasilVarian(
        varian="V",
        label=_label_varian("V"),
        simbol_k="γ_EPS",
        k=t.geofoam_gamma_kn_m3,
        sisi="atas",
        komponen=(Komponen("berat_geofoam", (), w, 0.0, w, x),),
        faktor=_faktor("V"),
    )


def _lateral(t: TekananTanah, varian: str, k: float, fluida: bool, h_eq: float) -> HasilVarian:
    """Varian A atau D: tekanan di belakang dinding setinggi H."""
    zw = _z_air(t)
    gamma_terendam = t.gamma_sat_kn_m3 - t.gamma_w_kn_m3
    sudut = 0.0
    if varian == "A" and not fluida:
        sudut = sudut_resultan(t)
    if fluida:
        g_eq = gamma_eq(t, varian)
        k_lat = g_eq / t.gamma_kn_m3

        def p_tanah(z: float) -> float:
            return g_eq * z
    else:
        k_lat = k

        def p_tanah(z: float) -> float:
            if zw is None or z <= zw:
                return k * t.gamma_kn_m3 * z
            return k * (t.gamma_kn_m3 * zw + gamma_terendam * (z - zw))

    zs = _titik_z(t)
    komponen = [_komponen_lateral("tanah", [(z, p_tanah(z)) for z in zs], t.tinggi_m, sudut)]
    if fluida and t.beta_deg > 0:
        # Pers.12: komponen vertikal timbunan miring p_v = p_h tan beta.
        k_t = komponen[0]
        komponen[0] = Komponen(
            kode=k_t.kode,
            titik=k_t.titik,
            gaya_kn_m=k_t.gaya_kn_m,
            gaya_h_kn_m=k_t.gaya_h_kn_m,
            gaya_v_kn_m=k_t.gaya_h_kn_m * math.tan(_rad(t.beta_deg)),
            lengan_m=k_t.lengan_m,
        )
    if t.qs_kpa > 0:
        p = k_lat * t.qs_kpa
        komponen.append(
            _komponen_lateral("timbunan", [(0.0, p), (t.tinggi_m, p)], t.tinggi_m, sudut)
        )
    if h_eq > 0:
        p = k_lat * t.gamma_kn_m3 * h_eq
        komponen.append(
            _komponen_lateral("beban_hidup", [(0.0, p), (t.tinggi_m, p)], t.tinggi_m, sudut)
        )
    if zw is not None and zw < t.tinggi_m:
        air = [(z, t.gamma_w_kn_m3 * max(z - zw, 0.0)) for z in zs]
        komponen.append(_komponen_lateral("air", air, t.tinggi_m, 0.0))
    catatan = ""
    if varian == "D":
        catatan = str(sni_data.sni()["tabel_5"]["catatan"]["D"])
    return HasilVarian(
        varian=varian,
        label=_label_varian(varian),
        simbol_k=("γ_eq/γ_s" if fluida else ("k0" if varian == "D" else "ka")),
        k=k_lat,
        sisi="belakang",
        komponen=tuple(komponen),
        faktor=_faktor(varian),
        catatan=catatan,
    )


def as_gempa(p: Proyek) -> tuple[float, str]:
    """Percepatan puncak di permukaan A_s = F_PGA x PGA dan keterangan sumbernya."""
    t = p.tekanan_tanah
    if t.sumber_as == "manual":
        return t.as_manual, "isian manual"
    from core.loads.spektrum import KelasSitusSpesifik, parameter_spektrum

    sp = p.gempa.spektrum
    if not sp.aktif:
        return 0.0, "spektrum SNI 2833 belum diaktifkan di halaman Gempa"
    try:
        ps = parameter_spektrum(sp)
    except KelasSitusSpesifik:
        return 0.0, f"kelas situs {sp.kelas_situs} memerlukan analisis spesifik situs"
    return ps.a_s, (
        f"spektrum: F_PGA {ps.f_pga:.3f} x PGA {sp.pga:g} (kelas situs {sp.kelas_situs})"
    ).replace(".", ",")


def _gempa(t: TekananTanah, ka: float, k_ae: float, kv: float) -> HasilVarian:
    """Varian AE: inkremen dinamis Delta E_AE, segitiga terbalik (resultan 2H/3)."""
    h = t.tinggi_m
    e_ae = 0.5 * t.gamma_kn_m3 * h**2 * (1.0 - kv) * k_ae
    e_a = 0.5 * t.gamma_kn_m3 * h**2 * ka
    delta_e = max(e_ae - e_a, 0.0)
    titik = [(0.0, 2.0 * delta_e / h), (h, 0.0)]
    komp = _komponen_lateral("gempa", titik, h, sudut_resultan(t))
    return HasilVarian(
        varian="AE",
        label=LABEL_AE,
        simbol_k="K_AE",
        k=k_ae,
        sisi="belakang",
        komponen=(komp,),
        faktor=dict.fromkeys(("layan", "ultimit_biasa", "ultimit_terkurangi"), 1.0),
        catatan=(
            "Load case EAE hanya ikut Ekstrem I dengan faktor 1,0 (tidak dibagi R); "
            "TA statik dihitung terpisah."
        ),
    )


def _pasif(t: TekananTanah, kp: float) -> HasilVarian:
    """Varian P: tanah di depan dinding setinggi ``tinggi_pasif_m`` (Pers.10)."""
    hp = t.tinggi_pasif_m
    kohesi = 2.0 * t.c_pasif_kpa * math.sqrt(kp)
    titik = [(0.0, kohesi), (hp, kp * t.gamma_kn_m3 * hp + kohesi)]
    gaya, zc = resultan(titik)
    komp = Komponen(
        kode="pasif",
        titik=tuple(titik),
        gaya_kn_m=gaya,
        gaya_h_kn_m=gaya,
        gaya_v_kn_m=0.0,
        lengan_m=hp - zc,
    )
    return HasilVarian(
        varian="P",
        label=_label_varian("P"),
        simbol_k="kp",
        k=kp,
        sisi="depan",
        komponen=(komp,),
        faktor=_faktor("P"),
    )


def poligon_tumit(t: TekananTanah) -> list[Titik]:
    """Tanah di atas tumit dan muka belakang, (x dari ujung kaki, y dari dasar).

    Sisi kiri mengikuti muka belakang yang miring (theta); permukaan dimulai
    dari puncak muka belakang dengan kemiringan beta.
    """
    x_bawah = t.lebar_kaki_m + t.tebal_dinding_m
    x_atas = x_bawah + t.geser_puncak_m
    x_ujung = x_bawah + t.lebar_tumit_m
    naik = (x_ujung - x_atas) * math.tan(_rad(t.beta_deg))
    return [
        (x_bawah, t.tebal_telapak_m),
        (x_ujung, t.tebal_telapak_m),
        (x_ujung, t.tinggi_m + naik),
        (x_atas, t.tinggi_m),
    ]


def _luas_berat(titik: list[Titik]) -> tuple[float, float]:
    """Luas dan x titik berat poligon sederhana (rumus shoelace)."""
    a = cx = 0.0
    for (x1, y1), (x2, y2) in itertools.pairwise([*titik, titik[0]]):
        silang = x1 * y2 - x2 * y1
        a += silang
        cx += (x1 + x2) * silang
    if abs(a) < 1e-12:
        return 0.0, 0.0
    return abs(a) / 2.0, cx / (3.0 * a)


def _potong_bawah(titik: list[Titik], y_batas: float) -> list[Titik]:
    """Bagian poligon di bawah garis y = y_batas (Sutherland-Hodgman)."""
    hasil: list[Titik] = []
    for (x1, y1), (x2, y2) in itertools.pairwise([*titik, titik[0]]):
        dalam1, dalam2 = y1 <= y_batas, y2 <= y_batas
        if dalam1:
            hasil.append((x1, y1))
        if dalam1 != dalam2:
            r = (y_batas - y1) / (y2 - y1)
            hasil.append((x1 + r * (x2 - x1), y_batas))
    return hasil


def berat_tumit(t: TekananTanah) -> tuple[float, float]:
    """Berat tanah di atas tumit (kN/m) dan lengannya dari ujung kaki (m).

    Di bawah muka air dipakai berat jenis jenuh. Untuk theta > 90 termasuk
    baji tanah di atas muka belakang; untuk theta < 90 tanah di bawah dinding
    yang menggantung tidak dihitung.
    """
    if t.lebar_tumit_m <= 0:
        return 0.0, 0.0
    poli = poligon_tumit(t)
    luas, x = _luas_berat(poli)
    w, momen = t.gamma_kn_m3 * luas, t.gamma_kn_m3 * luas * x
    if t.muka_air_m is not None and t.muka_air_m > t.tebal_telapak_m:
        bawah = _potong_bawah(poli, t.muka_air_m)
        if len(bawah) >= 3:
            luas_b, x_b = _luas_berat(bawah)
            tambah = (t.gamma_sat_kn_m3 - t.gamma_kn_m3) * luas_b
            w += tambah
            momen += tambah * x_b
    return w, (momen / w if w else 0.0)


def _vertikal(t: TekananTanah) -> HasilVarian:
    w, x = berat_tumit(t)
    komp = Komponen(
        kode="berat_tumit",
        titik=(),
        gaya_kn_m=w,
        gaya_h_kn_m=0.0,
        gaya_v_kn_m=w,
        lengan_m=x,
    )
    return HasilVarian(
        varian="V",
        label=_label_varian("V"),
        simbol_k="γ_s",
        k=t.gamma_kn_m3,
        sisi="atas",
        komponen=(komp,),
        faktor=_faktor("V"),
    )


#: Di bawah nilai ini (kN/m3) urukan dianggap timbunan ringan, bukan tanah.
GAMMA_TANAH_MIN = 10.0
#: Berat jenis tanah biasa untuk menyetarakan beban hidup di atas timbunan ringan.
GAMMA_TANAH_BIASA = 18.0


def _periksa_timbunan_ringan(
    t: TekananTanah, h_eq: float, peringatkan: Callable[[str, str], None]
) -> None:
    """Peringatan untuk geofoam atau mortar busa: rumus SNI disusun untuk tanah."""
    if t.gamma_kn_m3 >= GAMMA_TANAH_MIN:
        return
    if t.metode_lateral == "geofoam":
        peringatkan(
            "gamma_kn_m3",
            f"{t.gamma_kn_m3:g} kN/m3 terlalu ringan untuk tanah (16 - 20). Pada metode Geofoam "
            "isian ini milik tanah asli di belakangnya, bukan geofoam.",
        )
        return
    peringatkan(
        "gamma_kn_m3",
        f"{t.gamma_kn_m3:g} kN/m3 jauh lebih ringan dari tanah (16 - 20). Untuk geofoam pilih "
        "metode Geofoam; metode ini tidak menghitung tanah asli di belakangnya.",
    )
    if h_eq > 0:
        peringatkan(
            "beban_hidup",
            f"Beban hidup = gamma_s x h_eq ikut mengecil menjadi {t.gamma_kn_m3 * h_eq:.2f} kPa. "
            f"Untuk timbunan ringan pilih 'Tidak ditinjau' lalu isi q_s, mis. "
            f"{GAMMA_TANAH_BIASA:g} x {h_eq:.2f} = {GAMMA_TANAH_BIASA * h_eq:.1f} kPa.",
        )
    if t.metode_lateral == "fluida_ekivalen":
        peringatkan(
            "metode_lateral",
            "Tabel 7 hanya berlaku untuk tanah; untuk timbunan ringan gunakan metode koefisien.",
        )
    if t.muka_air_m:
        peringatkan(
            "muka_air_m",
            "Bagian di bawah muka air dihitung sebagai tanah jenuh gamma_sat; gaya angkat "
            "pada timbunan ringan tidak dihitung.",
        )


def _periksa_geofoam(
    t: TekananTanah, dipilih: list[str], peringatkan: Callable[[str, str], None]
) -> None:
    if t.geofoam_sudut_deg <= t.phi_deg:
        peringatkan(
            "geofoam_sudut_deg",
            f"Galian {t.geofoam_sudut_deg:g} derajat tidak lebih curam dari phi' = "
            f"{t.phi_deg:g}: tekanan tanah asli dianggap nol. Buktikan stabilitas lerengnya.",
        )
    if "D" in dipilih:
        peringatkan(
            "metode_lateral",
            "Varian Diam (D) tidak dihitung: NCHRP 529 hanya memakai tekanan aktif. Matikan "
            "varian D pada TA di halaman Load Case.",
        )
    if t.muka_air_m:
        peringatkan(
            "muka_air_m",
            "Gaya angkat pada geofoam tidak dihitung: periksa bahaya terapung secara terpisah.",
        )


def hitung(p: Proyek) -> HasilTanah:
    """Seluruh varian TA yang dipilih di load case TA."""
    t = tanah_efektif(p.tekanan_tanah)
    geofoam = t.metode_lateral == "geofoam"
    lc = p.load_cases.get("TA")
    dipilih = [v for v in URUTAN_VARIAN if lc is None or v in lc.varian]
    peringatan: list[Peringatan] = []

    def peringatkan(kolom: str, pesan: str) -> None:
        peringatan.append(Peringatan(kolom, pesan))

    fluida = t.metode_lateral == "fluida_ekivalen"
    d = data_tanah()

    koef: dict[str, float] = {} if geofoam else {"k0": k0(t.phi_deg, t.ocr)}
    try:
        koef["ka"] = (
            ka_geofoam(t.phi_deg, t.geofoam_sudut_deg)
            if geofoam
            else ka_muka(t.phi_deg, t.delta_deg, t.beta_deg, t.theta_deg)
        )
    except GeometriTidakValid as exc:
        peringatkan("beta_deg" if t.beta_deg > t.phi_deg else "theta_deg", str(exc))

    delta_p = delta_pasif(t)
    pasif_ada = t.tinggi_pasif_m > 0
    if t.kp_mode == "manual":
        koef["kp"] = t.kp_manual
    else:
        if pasif_ada and t.delta_deg > delta_p:
            peringatkan(
                "delta_deg",
                f"Sudut geser dinding untuk tekanan pasif dibatasi phi'/2 = {delta_p:g} derajat "
                "(Ps.7.4.4.8).",
            )
        if t.kp_mode == "grafik":
            koef["R"] = faktor_r(t.phi_deg, -delta_p / t.phi_deg)
            koef["kp"] = koef["R"] * t.kp_grafik
            lo, hi = rentang_faktor_r()
            if pasif_ada and not lo <= t.phi_deg <= hi:
                peringatkan(
                    "phi_deg",
                    f"Tabel faktor reduksi R hanya mencakup phi' {lo:g} - {hi:g} derajat; "
                    "dipakai baris terdekat.",
                )
        else:
            koef["kp"] = (
                kp_rankine(t.phi_deg) if delta_p == 0 else kp_coulomb(t.phi_deg, delta_p, 0.0, 90.0)
            )

    if fluida:
        if t.tinggi_m > float(d["fluida_tinggi_maks_m"]):
            peringatkan(
                "tinggi_m",
                f"Tabel 7 berlaku untuk dinding setinggi maks. {d['fluida_tinggi_maks_m']:g} m "
                f"(H = {t.tinggi_m:g} m).",
            )
        if t.beta_deg > float(d["tabel_7_beta_miring_deg"]):
            peringatkan(
                "beta_deg",
                "Kemiringan urukan melebihi 25 derajat; dipakai kolom 25 derajat Tabel 7.",
            )
        if t.muka_air_m is not None:
            peringatkan(
                "muka_air_m",
                "Metode fluida ekivalen mensyaratkan urukan free draining (Ps.7.4.4.9); "
                "dengan muka air gunakan metode koefisien.",
            )
    h_eq = heq(t)
    _periksa_timbunan_ringan(t, h_eq, peringatkan)
    if geofoam:
        _periksa_geofoam(t, dipilih, peringatkan)

    varian: list[HasilVarian] = []
    for v in dipilih:
        if geofoam and v in ("A", "D", "V"):
            if v == "A" and "ka" in koef:
                varian.append(_lateral_geofoam(t, koef["ka"], h_eq))
            elif v == "V" and t.lebar_tumit_m > 0:
                varian.append(_vertikal_geofoam(t))
        elif v == "A" and (fluida or "ka" in koef):
            varian.append(_lateral(t, "A", koef.get("ka", 0.0), fluida, h_eq))
        elif v == "D":
            varian.append(_lateral(t, "D", koef["k0"], fluida, h_eq))
        elif v == "P" and t.tinggi_pasif_m > 0:
            varian.append(_pasif(t, koef["kp"]))
        elif v == "V" and t.lebar_tumit_m > 0:
            varian.append(_vertikal(t))
    if p.aktif("EAE"):
        ae = _hitung_gempa(p, koef, peringatkan)
        if ae is not None:
            varian.append(ae)
    return HasilTanah(varian=varian, koefisien=koef, heq_m=h_eq, daftar_peringatan=peringatan)


def _hitung_gempa(p: Proyek, koef: dict[str, float], peringatkan: Any) -> HasilVarian | None:
    """Koefisien Mononobe-Okabe (dicatat di ``koef``) dan varian AE."""
    t = tanah_efektif(p.tekanan_tanah)
    geofoam = t.metode_lateral == "geofoam"
    if "ka" not in koef:
        return None  # ka Coulomb tidak terdefinisi: peringatannya sudah ada
    a_s, _ = as_gempa(p)
    kh = float(data_tanah()["gempa"]["faktor_kh"]) * a_s
    theta_s = math.degrees(math.atan(kh / (1.0 - t.kv)))
    koef.update({"As": a_s, "kh": kh, "kv": t.kv, "theta_s": theta_s})
    if a_s <= 0:
        peringatkan(
            "sumber_as",
            "A_s = 0: aktifkan spektrum SNI 2833 di halaman Gempa atau isi A_s manual; "
            "inkremen tekanan tanah gempa menjadi nol.",
        )
    try:
        if geofoam:
            k_ae = kae_muka(t.phi_deg, t.phi_deg, 0.0, t.geofoam_sudut_deg, theta_s)
        else:
            k_ae = kae_muka(t.phi_deg, t.delta_deg, t.beta_deg, t.theta_deg, theta_s)
    except GeometriTidakValid as exc:
        peringatkan("sumber_as", str(exc))
        return None
    hv = _gempa(t, koef["ka"], k_ae, t.kv)
    h2 = 0.5 * t.gamma_kn_m3 * t.tinggi_m**2
    koef.update({"K_AE": k_ae, "E_AE": h2 * (1.0 - t.kv) * k_ae, "E_A": h2 * koef["ka"]})
    if koef["E_AE"] < koef["E_A"]:
        peringatkan(
            "kv",
            "E_AE lebih kecil dari E_A statik (pengaruh k_v); inkremen dinamis diambil nol.",
        )
    if geofoam and kh > math.tan(_rad(DELTA_GEOFOAM_DEG)):
        peringatkan(
            "sumber_as",
            f"k_h = {kh:.2f} melebihi tahanan geser geofoam tan {DELTA_GEOFOAM_DEG:g} = 0.58: "
            "gaya inersia perkerasan harus ditambahkan (NCHRP 529 Bab 6.3).",
        )
    if t.muka_air_m is not None:
        peringatkan(
            "muka_air_m",
            "SNI 2833 Ps.9.6 mengasumsikan timbunan tidak jenuh (tanpa likuifaksi); tekanan "
            "tanah gempa dihitung dengan berat jenis kering.",
        )
    return hv


def varian_terpakai(p: Proyek, hasil: HasilTanah) -> list[HasilVarian]:
    """Varian yang load case-nya aktif: TA (A/D/P/V) bila TA aktif, AE bila EAE aktif."""
    return [hv for hv in hasil.varian if (hv.varian == "AE") or p.aktif("TA")]


def rekap_tanah(p: Proyek, hanya_aktif: bool = False) -> list[dict[str, Any]]:
    """Satu baris per varian x komponen, untuk tabel antarmuka, CSV, dan PDF.

    ``hanya_aktif``: hanya varian yang load case-nya aktif (CSV dan PDF).
    """
    hasil = hitung(p)
    lebar = p.tekanan_tanah.lebar_m
    baris: list[dict[str, Any]] = []
    for hv in varian_terpakai(p, hasil) if hanya_aktif else hasil.varian:
        for k in hv.komponen:
            vertikal = hv.sisi == "atas"
            nominal = hv.nilai(k, "nominal")
            p_atas = k.titik[0][1] if k.titik else None
            p_bawah = k.titik[-1][1] if k.titik else None
            baris.append(
                {
                    "varian": hv.varian,
                    "label_varian": hv.label,
                    "nama_varian": f"{NAMA_VARIAN.get(hv.varian, hv.varian)} ({hv.varian})",
                    "komponen": k.label,
                    "kode_komponen": k.kode,
                    "arah": "vertikal" if vertikal else "horizontal",
                    "simbol_k": k.koefisien[0] if k.koefisien else hv.simbol_k,
                    "k": k.koefisien[1] if k.koefisien else hv.k,
                    "p_atas_kpa": p_atas,
                    "p_bawah_kpa": p_bawah,
                    # Tekanan x lebar tinjau B: beban garis sepanjang tinggi dinding.
                    "p_atas_b_kn_m": None if p_atas is None else p_atas * lebar,
                    "p_bawah_b_kn_m": None if p_bawah is None else p_bawah * lebar,
                    "gaya_kn_m": nominal,
                    "gaya_v_kn_m": None if vertikal else k.gaya_v_kn_m,
                    "lengan_m": k.lengan_m,
                    "acuan_lengan": "ujung kaki" if vertikal else "dasar fondasi",
                    "momen_kn_m_m": nominal * k.lengan_m,
                    "gaya_total_kn": nominal * lebar,
                    "ta": k.ta,
                    "faktor_layan": hv.faktor["layan"] if k.ta else None,
                    "faktor_ultimit_biasa": hv.faktor["ultimit_biasa"] if k.ta else None,
                    "faktor_ultimit_terkurangi": hv.faktor["ultimit_terkurangi"] if k.ta else None,
                    "gaya_ultimit_biasa_kn_m": hv.nilai(k, "ultimit_biasa"),
                    "gaya_ultimit_terkurangi_kn_m": hv.nilai(k, "ultimit_terkurangi"),
                }
            )
    return baris


def _potong_diagram(titik: tuple[Titik, ...], za: float, zb: float) -> list[Titik]:
    """Bagian diagram (z, p) di antara kedalaman za dan zb, ujungnya diinterpolasi."""
    dalam = [(z, pp) for z, pp in titik if za < z < zb]
    return [(za, _p_di(titik, za)), *dalam, (zb, _p_di(titik, zb))]


def segmen_lateral(
    p: Proyek, keadaan: str = "nominal", hasil: HasilTanah | None = None
) -> list[dict[str, Any]]:
    """Beban lateral dipisah menjadi bagian dinding dan bagian telapak.

    Untuk model dengan dua elemen berbeda (batang dinding dan telapak): batasnya di
    puncak telapak (tebal_telapak_m dari dasar fondasi). Gaya adalah komponen
    horizontal pada ``keadaan``; lengan diukur dari dasar fondasi dan dari dasar
    bagian itu sendiri.
    """
    t = p.tekanan_tanah
    hasil = hasil or hitung(p)
    tf = t.tebal_telapak_m
    lebar = t.lebar_m
    baris: list[dict[str, Any]] = []
    for hv in hasil.varian:
        if hv.sisi == "atas":
            continue
        tinggi = t.tinggi_m if hv.sisi == "belakang" else t.tinggi_pasif_m
        z_batas = tinggi - tf
        bagian = [("Dinding", 0.0, z_batas), ("Telapak", z_batas, tinggi)]
        if z_batas <= 1e-9:
            bagian = [("Telapak", 0.0, tinggi)]
        for k in hv.komponen:
            f = hv.faktor_keadaan(keadaan, k)
            cos = k.gaya_h_kn_m / k.gaya_kn_m if k.gaya_kn_m else 1.0
            for nama, za, zb in bagian:
                potong = _potong_diagram(k.titik, za, zb)
                gaya, zc = resultan(potong)
                if gaya <= 1e-9:
                    continue
                p_atas, p_bawah = potong[0][1] * f, potong[-1][1] * f
                elev_bawah = tinggi - zb
                lengan = tinggi - zc
                baris.append(
                    {
                        "varian": hv.varian,
                        "nama_varian": f"{NAMA_VARIAN.get(hv.varian, hv.varian)} ({hv.varian})",
                        "kode_komponen": k.kode,
                        "komponen": k.label,
                        "bagian": nama,
                        "elevasi_bawah_m": elev_bawah,
                        "elevasi_atas_m": tinggi - za,
                        "p_atas_kpa": p_atas,
                        "p_bawah_kpa": p_bawah,
                        "p_atas_b_kn_m": p_atas * lebar,
                        "p_bawah_b_kn_m": p_bawah * lebar,
                        "gaya_kn_m": gaya * cos * f,
                        "gaya_total_kn": gaya * cos * f * lebar,
                        "lengan_dasar_m": lengan,
                        "lengan_lokal_m": lengan - elev_bawah,
                    }
                )
    return baris


def nilai_di_elevasi(
    p: Proyek,
    elevasi_m: float,
    varian: str = "A",
    keadaan: str = "nominal",
    hasil: HasilTanah | None = None,
) -> dict[str, Any]:
    """Tekanan pada satu elevasi (m dari dasar fondasi) beserta gaya di atas potongan.

    Untuk sisi belakang (varian lateral ``varian``) dan sisi depan (pasif). Gaya dan
    momen potongan dihitung dari bagian diagram di atas elevasi itu (komponen
    horizontal, momen terhadap potongan), yaitu gaya geser dan momen dinding di sana.
    """
    t = p.tekanan_tanah
    hasil = hasil or hitung(p)
    lebar = t.lebar_m
    sisi: list[dict[str, Any]] = []
    lateral = hasil.ambil(varian) or next((h for h in hasil.varian if h.sisi == "belakang"), None)
    for hv, tinggi in ((lateral, t.tinggi_m), (hasil.ambil("P"), t.tinggi_pasif_m)):
        if hv is None or not 0.0 <= elevasi_m <= tinggi:
            continue
        z = tinggi - elevasi_m
        komponen: list[dict[str, Any]] = []
        gaya = momen = 0.0
        for k in hv.komponen:
            f = hv.faktor_keadaan(keadaan, k)
            cos = k.gaya_h_kn_m / k.gaya_kn_m if k.gaya_kn_m else 1.0
            pz = _p_di(k.titik, z) * f
            g, zc = resultan(_potong_diagram(k.titik, 0.0, z)) if z > 0 else (0.0, 0.0)
            gaya += g * cos * f
            momen += g * cos * f * (z - zc)
            komponen.append(
                {"kode": k.kode, "komponen": k.label, "p_kpa": pz, "p_b_kn_m": pz * lebar}
            )
        total = sum(float(c["p_kpa"]) for c in komponen)
        sisi.append(
            {
                "varian": hv.varian,
                "nama_varian": f"{NAMA_VARIAN.get(hv.varian, hv.varian)} ({hv.varian})",
                "z_m": z,
                "komponen": komponen,
                "p_total_kpa": total,
                "p_total_b_kn_m": total * lebar,
                "gaya_kn_m": gaya,
                "gaya_total_kn": gaya * lebar,
                "momen_kn_m_m": momen,
                "momen_total_kn_m": momen * lebar,
            }
        )
    return {
        "elevasi_m": elevasi_m,
        "elemen": "Dinding" if elevasi_m > t.tebal_telapak_m else "Telapak",
        "sisi": sisi,
    }


def diagram_kedalaman(
    p: Proyek, langkah_m: float = 0.25, hanya_aktif: bool = False
) -> list[dict[str, Any]]:
    """Tekanan per kedalaman untuk varian lateral (CSV / grafik)."""
    hasil = hitung(p)
    baris: list[dict[str, Any]] = []
    for hv in varian_terpakai(p, hasil) if hanya_aktif else hasil.varian:
        if hv.sisi == "atas":
            continue
        tinggi = hv.komponen[0].titik[-1][0]
        n = max(round(tinggi / langkah_m), 1)
        zs = sorted({round(i * tinggi / n, 6) for i in range(n + 1)} | _patahan(hv))
        for z in zs:
            nilai = {k.kode: _p_di(k.titik, z) for k in hv.komponen}
            baris.append(
                {
                    "varian": hv.varian,
                    "z_m": z,
                    **{f"p_{kode}_kpa": v for kode, v in nilai.items()},
                    "p_total_kpa": sum(nilai.values()),
                }
            )
    return baris


def _patahan(hv: HasilVarian) -> set[float]:
    return {round(z, 6) for k in hv.komponen for z, _ in k.titik}


def _p_di(titik: tuple[Titik, ...], z: float) -> float:
    for (z1, p1), (z2, p2) in itertools.pairwise(titik):
        if z1 <= z <= z2 and z2 > z1:
            return p1 + (p2 - p1) * (z - z1) / (z2 - z1)
    return 0.0


def ringkasan(p: Proyek) -> str:
    """Satu baris status, mis. "ka 0,297, P_A 84,0 kN/m"."""
    hasil = hitung(p)
    a = hasil.ambil("A") or hasil.ambil("D")
    if a is None:
        return "tidak ada varian lateral"
    nama = "P_A" if a.varian == "A" else "P_0"
    teks = f"{a.simbol_k} {a.k:.3f}, {nama} {a.total():.1f} kN/m"
    ae = hasil.ambil("AE")
    if ae is not None:
        teks += f", ΔE_AE {ae.total():.1f} kN/m"
    return teks.replace(".", ",")
