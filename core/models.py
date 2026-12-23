"""Skema data proyek (Pydantic v2) — PRD §10.

Satu berkas ``*.sniproj.json`` menampung seluruh state aplikasi. Skema ini
adalah satu-satunya sumber kebenaran untuk apa yang boleh disimpan; antarmuka
hanya mengedit objek :class:`Proyek`.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    field_validator,
    model_validator,
)

from core import sni_data

SCHEMA_VERSION = "1.24"
TOOL_VERSION = "2.12.0"

MaterialAtas = Literal["baja", "aluminium", "beton_pracetak", "beton_cor_di_tempat", "kayu"]
KondisiMA = Literal["umum", "umum_utilitas", "khusus_terawasi"]
Kepentingan = Literal["sangat_penting", "penting", "standar"]
TipeStruktur = Literal["sederhana", "menerus"]
ModePola = Literal["auto", "penuh", "tereduksi", "kustom"]
ModeReferensi = Literal["dua_tingkat", "dua_tingkat_penuh", "flat"]
TabDesain = Literal["GEN", "CONC", "STEEL"]
ModeGempa = Literal["response_spectrum", "static_equivalent"]
TargetBebanTD = Literal["beamload", "pressure", "conload"]
ModeProyek = Literal["midas", "hitung"]
SumberPanjang = Literal["model", "geometri"]
BentukTB = Literal["merata", "terpusat"]
TipeSegmen = Literal["lurus", "spiral", "busur"]
ArahTikungan = Literal["kiri", "kanan"]
RadiusPenentu = Literal["terkecil", "titik_bgt"]
KondisiHulu = Literal["lahan_terbuka", "sub_urban", "kota"]
#: Komponen bangunan atas pada SNI 1725 Tabel 29 (tekanan angin dasar P_B).
KomponenAngin = Literal["balok", "rangka", "permukaan_datar"]
KelasSitus = Literal["SA", "SB", "SC", "SD", "SE", "SF"]
ModeSudutAngin = Literal["transversal", "transversal_longitudinal"]
SumberTinggi = Literal["manual", "penampang"]
ModeLayanII = Literal["auto", "aktif", "nonaktif"]
VarianEUN = Literal["gaya", "deformasi"]
VarianGammaP = Literal["biasa", "terkurangi"]
KeadaanBatas = Literal["ultimit", "ekstrem", "layan", "fatik"]
SumberBeban = Literal["statik", "construction_stage"]
MetodeLateral = Literal["koefisien", "fluida_ekivalen", "geofoam"]
TanahFluida = Literal["lepas", "medium", "padat"]
ModeKp = Literal["rumus", "grafik", "manual"]
BebanHidupTanah = Literal["tabel_8", "tabel_9", "tebal_0_7", "tidak"]
SumberAs = Literal["spektrum", "manual"]


class Basis(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


# ---------------------------------------------------------------------------
# Metadata & geometri
# ---------------------------------------------------------------------------
class Meta(Basis):
    nama_proyek: str = "Proyek Tanpa Nama"
    lokasi: str = ""
    no_dokumen: str = ""
    revisi: str = "A"
    penyusun: str = ""
    pemeriksa: str = ""
    #: Isian kop lembar hitung (Client, Job, Reviewer).
    klien: str = ""
    pekerjaan: str = ""
    peninjau: str = ""
    tanggal: date = Field(default_factory=date.today)
    catatan: str = ""


class Geometri(Basis):
    tipe: TipeStruktur = "menerus"
    bentang_m: list[float] = Field(default_factory=lambda: [90.0, 150.0, 90.0])
    #: Lebar jalur lalu lintas di antara kerb (m), dasar Tabel 11.
    lebar_bersih_m: float = 12.0
    #: Lebar trotoar per sisi (m); trotoar ada di kedua sisi lantai.
    lebar_trotoar_m: float = 0.0
    median: bool = False
    jumlah_lajur_override: int | None = None
    lebar_terbeban_m: float = 12.0

    @field_validator("bentang_m")
    @classmethod
    def _bentang_valid(cls, v: list[float]) -> list[float]:
        if not v:
            raise ValueError("Minimal satu bentang harus didefinisikan")
        if any(L <= 0 for L in v):
            raise ValueError("Panjang bentang harus lebih besar dari 0 m (V-06)")
        return v

    @field_validator("lebar_bersih_m", "lebar_terbeban_m")
    @classmethod
    def _positif(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Lebar harus lebih besar dari 0")
        return v

    @property
    def n_bentang(self) -> int:
        return len(self.bentang_m)


class Material(Basis):
    bangunan_atas: MaterialAtas = "beton_cor_di_tempat"
    boks_girder_baja: bool = False
    kondisi_ma: KondisiMA = "umum"

    @property
    def is_baja(self) -> bool:
        """Struktur baja untuk keperluan Layan II (PRD F-5.10) dan γ_TD."""
        return self.bangunan_atas == "baja" or self.boks_girder_baja

    @property
    def kunci_gamma_ll(self) -> str:
        """Kunci Tabel 12/13: boks girder baja = 2,00; selainnya beton = 1,80."""
        return "boks_girder_baja" if self.boks_girder_baja else "beton"


class Klasifikasi(Basis):
    kepentingan: Kepentingan = "penting"

    @property
    def gamma_eq(self) -> float:
        """γ_EQ untuk beban hidup pada kombinasi gempa (Pasal 6.1)."""
        return float(sni_data.sni()["gamma_EQ"]["nilai"][self.kepentingan])


class Eta(Basis):
    """Faktor pengubah respons η_D, η_R, η_I (Pasal 5.5–5.7)."""

    d: float = 1.0
    r: float = 1.0
    i: float = 1.0
    terapkan: bool = False

    @property
    def total(self) -> float:
        return self.d * self.r * self.i


# ---------------------------------------------------------------------------
# Load case
# ---------------------------------------------------------------------------
class LoadCaseConfig(Basis):
    """Konfigurasi satu tipe beban (PRD F-3)."""

    kode: str
    aktif: bool = False
    nama: str = ""
    deskripsi: str = ""
    lctype: str = "USER"
    anal: str = "ST"
    varian: list[str] = Field(default_factory=list)
    jumlah_skenario: int = Field(default=1, ge=1)
    ikut_pola: bool = False
    #: Hanya berlaku untuk beban dalam ``grup_sumber_cs``. Bila
    #: ``construction_stage``, beban tidak ditulis ke ``*STLDCASE`` dan combo
    #: perantaranya merujuk hasil CS pada :attr:`nama_cs`.
    sumber: SumberBeban = "statik"
    #: Nama load case hasil construction stage di MIDAS. Ditulis apa adanya
    #: karena harus cocok persis dengan model.
    nama_cs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _nama_default(self) -> LoadCaseConfig:
        if not self.nama:
            object.__setattr__(self, "nama", self.kode)
        return self

    @property
    def dari_cs(self) -> bool:
        """True bila beban ini diambil dari hasil construction stage."""
        return self.sumber == "construction_stage"


#: Prefix nama load case yang berbeda dari kode bebannya. PRD 5.2 menulis
#: penurunan sebagai ``SE_n``, salah ketik dari simbol SNI ``ES``; kini kosong.
_NAMA_PREFIX: dict[str, str] = {}


def _acuan_pasal(pasal: str) -> str:
    """Pasal SNI 1725 ditulis bernomor saja; acuan lain (PBM, AASHTO) apa adanya."""
    return f"SNI 1725:2016 Ps.{pasal}" if pasal[:1].isdigit() else pasal


def default_load_cases() -> dict[str, LoadCaseConfig]:
    """Bangun konfigurasi load case awal dari ``data/sni1725_2016.yaml``."""
    hasil: dict[str, LoadCaseConfig] = {}
    for kode, info in sni_data.tipe_beban().items():
        hasil[kode] = LoadCaseConfig(
            kode=kode,
            aktif=bool(info["aktif_default"]),
            nama=_NAMA_PREFIX.get(kode, kode),
            deskripsi=f"{info['nama']} ({_acuan_pasal(str(info['pasal']))})",
            lctype=str(info["lctype"]),
            anal=str(info["anal"]),
            varian=list(info.get("varian", {}).keys()),
            jumlah_skenario=4 if kode == "ES" else 1,
            ikut_pola=info.get("dimensi") == "pola",
            nama_cs=list(info.get("nama_cs_default") or []),
        )
    return hasil


# ---------------------------------------------------------------------------
# Pola pembebanan
# ---------------------------------------------------------------------------
class Pola(Basis):
    mode: ModePola = "auto"
    daftar: list[str] = Field(default_factory=list)

    @field_validator("daftar")
    @classmethod
    def _biner(cls, v: list[str]) -> list[str]:
        for p in v:
            if not p or set(p) - {"0", "1"}:
                raise ValueError(f"Pola {p!r} harus berupa string biner, mis. '101'")
        return v


# ---------------------------------------------------------------------------
# Gempa
# ---------------------------------------------------------------------------
class GempaTarget(Basis):
    """Target desain Ekstrem I dengan faktor modifikasi respons sendiri."""

    nama: str
    R: float = Field(default=1.0, gt=0)
    deskripsi: str = ""
    load_case_permanen: list[str] = Field(default_factory=list)
    rasio_ortogonal_khusus: float | None = None
    aktif: bool = True
    #: Ikut kombinasi ASD dengan gempa (Pedoman 13/P/BM/2025 Ps.5.1.5(e)),
    #: yang hanya dipakai untuk daya dukung fondasi.
    untuk_asd: bool = False
    #: Pengali R saat konstruksi (PBM 13/P/BM/2025 Ps.5.1.7.2 b.2): pier boleh
    #: paling besar 1,5; sambungan dan box tidak diperbesar (1,0).
    pengali_r_konstruksi: float = Field(default=1.0, gt=0)

    @property
    def faktor_gempa(self) -> float:
        """Faktor beban gempa = 1 / R_d (PRD F-6.4.2)."""
        return 1.0 / self.R


def default_gempa_target() -> list[GempaTarget]:
    return [GempaTarget(**t) for t in sni_data.sni()["gempa"]["target_desain_default"]]


class SpektrumSNI2833(Basis):
    """Masukan respons spektra rencana SNI 2833:2016 Ps.5.3 - 5.4.

    PGA, S_s, dan S_1 dibaca dari peta gempa 7 % dalam 75 tahun (Gambar 1 - 3);
    kelas situs dari Tabel 2. Bila aktif, tools menulis fungsi spektrum,
    load case response spectrum, dan kontrol analisis eigenvalue ke MCT.
    """

    aktif: bool = False
    pga: float = Field(default=0.0, ge=0)
    ss: float = Field(default=0.0, ge=0)
    s1: float = Field(default=0.0, ge=0)
    kelas_situs: KelasSitus = "SD"
    #: Periode terakhir dan langkah titik fungsi spektrum (detik).
    t_maks: float = Field(default=6.0, gt=0)
    langkah_t: float = Field(default=0.06, gt=0)
    #: Nama fungsi spektrum di MIDAS (FUNC=); fungsi konstruksi diberi akhiran _K.
    nama_fungsi: str = "SNI2833"
    redaman: float = Field(default=0.05, gt=0, lt=1)
    #: Jumlah ragam: iFREQ pada *EIGEN-CTRL dan panjang daftar ragam *SPLDCASE.
    jumlah_ragam: int = Field(default=20, ge=1, le=500)
    #: Tulis *EIGEN-CTRL (analisis eigenvalue Lanczos) bersama fungsi spektrum.
    tulis_eigen: bool = True


class Gempa(Basis):
    sudut_deg: list[float] = Field(default_factory=lambda: [0.0])
    rasio_ortogonal: float = 0.30
    mode_analisis: ModeGempa = "response_spectrum"
    #: 4 tanda per sumbu dominan -> 8 kombinasi per sudut (PRD F-6.3.4),
    #: berlaku untuk static equivalent maupun response spectrum.
    ekspansi_tanda: bool = True
    target: list[GempaTarget] = Field(default_factory=default_gempa_target)
    #: Nama load case response spectrum di model MIDAS, dikunci
    #: ``"<sumbu>_<sudut>"`` (mis. ``"X_000"``). Kosong berarti memakai
    #: konvensi penamaan tools. Hanya berlaku pada mode response spectrum:
    #: pada static equivalent load case-nya dibuat tools sendiri.
    nama_rs: dict[str, str] = Field(default_factory=dict)
    spektrum: SpektrumSNI2833 = Field(default_factory=SpektrumSNI2833)

    @field_validator("sudut_deg")
    @classmethod
    def _sudut(cls, v: list[float]) -> list[float]:
        if not v:
            raise ValueError("Minimal satu sudut serang gempa harus didefinisikan")
        if any(not (0 <= s < 360) for s in v):
            raise ValueError("Sudut serang gempa harus dalam rentang [0, 360)")
        return v

    @staticmethod
    def kunci_rs(sumbu: str, sudut: float) -> str:
        """Kunci pemetaan nama load case RS, mis. ``"X_000"``."""
        return f"{sumbu}_{round(sudut):03d}"

    def nama_rs_untuk(self, sumbu: str, sudut: float, bawaan: str) -> str:
        """Nama load case RS yang dirujuk MCT; ``bawaan`` bila belum diatur."""
        return self.nama_rs.get(self.kunci_rs(sumbu, sudut), "").strip() or bawaan

    @property
    def target_aktif(self) -> list[GempaTarget]:
        return [t for t in self.target if t.aktif]


# ---------------------------------------------------------------------------
# Matriks faktor & opsi kombinasi
# ---------------------------------------------------------------------------
class OverrideSel(Basis):
    """Override manual satu sel matriks faktor. Alasan wajib (PRD F-5.9)."""

    nilai: float
    alasan: str = Field(min_length=3)


def default_tab_desain() -> dict[str, list[str]]:
    """Tab MIDAS tujuan per kombinasi dasar (PRD F-7.2)."""
    peta: dict[str, list[str]] = {}
    for kode, info in sni_data.kombinasi_dasar().items():
        if info["keadaan_batas"] in ("ultimit", "ekstrem") or info["keadaan_batas"] == "fatik":
            peta[kode] = ["CONC"]
        else:
            peta[kode] = ["GEN", "CONC"]
    peta["ASD"] = ["GEN"]  # OQ-6
    return peta


def default_kombinasi_aktif() -> dict[str, bool]:
    """ASD adalah kombinasi non-SNI, karenanya nonaktif secara default.

    ``aktif_bawaan`` menimpa aturan itu: kombinasi masa konstruksi aktif
    secara default, tetapi baru menghasilkan kombinasi bila beban wajibnya
    (``wajib_beban``) dinyalakan.
    """
    return {
        kode: bool(info.get("aktif_bawaan", not info.get("non_sni", False)))
        for kode, info in sni_data.kombinasi_dasar().items()
    }


EdisiAASHTO = Literal["2007", "2020"]
#: ``terpisah``: PR = primer dan PR_SEC = sekunder (hasil construction stage).
#: ``total``: satu load case PR berisi primer + sekunder (model tanpa CS);
#: PR_SEC tidak dipakai dan combo perantaranya bernama ``C_<PR>_TOTAL``.
ModePrategang = Literal["terpisah", "total"]
#: Faktor beban SH: SNI Tabel 21 (0,50), inersia efektif / pilar baja (1,00),
#: atau segmental ikut gamma_p MS (AASHTO 2020 Tabel 3.4.1-3).
FaktorSH = Literal["sni", "inersia_efektif", "segmental"]


class OpsiKombinasi(Basis):
    kombinasi_aktif: dict[str, bool] = Field(default_factory=default_kombinasi_aktif)
    tab_desain: dict[str, list[str]] = Field(default_factory=default_tab_desain)
    gamma_p_min_max: bool = True
    gamma_eun_gaya_deformasi: bool = False
    kuat_iv_aashto: bool = False
    faktor_sh: FaktorSH = "sni"
    layan_ii: ModeLayanII = "auto"
    mode_referensi: ModeReferensi = "dua_tingkat"
    combo_perantara_aktif: bool = True
    tipe_kombinasi_midas: int = Field(default=0, ge=0, le=3)
    ambang_peringatan: int = Field(default=1000, ge=1)
    terapkan_faktor_kepadatan_lajur: bool = False
    tulis_version_unit: bool = False
    sertakan_timestamp: bool = True
    #: Lampiran matriks faktor beban yang benar-benar ditulis ke MCT.
    #: Menambah puluhan halaman, jadi dapat dimatikan untuk laporan ringkas.
    sertakan_matriks_pdf: bool = True
    #: Kombinasi masa konstruksi AASHTO (kelompok ``konstruksi_aashto``).
    tinjau_konstruksi: bool = False
    #: Edisi AASHTO LRFD acuan kombinasi konstruksi: 4th SI (2007) atau 9th (2020).
    edisi_aashto: EdisiAASHTO = "2020"

    def menyala(self, kode: str) -> bool:
        """Status centang kombinasi; kunci yang belum ada memakai ``aktif_bawaan``."""
        bawaan = bool(sni_data.kombinasi_dasar()[kode].get("aktif_bawaan", False))
        return bool(self.kombinasi_aktif.get(kode, bawaan))


# ---------------------------------------------------------------------------
# Beban lajur "D"
# ---------------------------------------------------------------------------
class ElemenTarget(Basis):
    mode: Literal["id", "group"] = "group"
    nilai: list[str] = Field(default_factory=list)


class ElemenModel(Basis):
    """Satu elemen model MIDAS, hasil impor tabel panjang elemen.

    Dipakai untuk mengetahui elemen mana yang dibebani pada tiap pola papan
    catur, dan di mana beban terpusat BGT dijatuhkan.
    """

    id: int
    tipe: str = "BEAM"
    panjang_m: float = Field(gt=0)
    #: Bentang pemilik. None berarti belum dipetakan; pemetaan otomatis
    #: mengisinya dari panjang kumulatif, dan pengguna boleh mengoreksi.
    bentang: int | None = Field(default=None, ge=1)
    #: Nomor penampang (iPRO) dan tinggi penampang di ujung I / J. Hanya terisi
    #: bila tabel diimpor dari MCT model; CSV tidak memuat penampang.
    penampang: int | None = None
    tinggi_i_m: float | None = Field(default=None, gt=0)
    tinggi_j_m: float | None = Field(default=None, gt=0)


class BebanTD(Basis):
    target: TargetBebanTD = "beamload"
    elemen: ElemenTarget = Field(default_factory=ElemenTarget)
    #: Tabel panjang elemen hasil impor CSV dari model MIDAS.
    elemen_model: list[ElemenModel] = Field(default_factory=list)
    #: Asal panjang bentang untuk L pada rumus BTR. "model" memakai jumlah
    #: panjang elemen hasil impor; "geometri" memakai angka halaman Geometri & Material.
    #: Keduanya bisa berbeda, dan mana yang benar bergantung keadaan - karena
    #: itu tools tidak memutuskan sendiri.
    sumber_panjang_bentang: SumberPanjang = "model"
    #: Daftar elemen lantai jembatan saat impor MCT model (sintaks MIDAS,
    #: mis. ``1001to1083``); kosong = semua elemen BEAM.
    daftar_elemen_mct: str = ""
    arah: str = "GZ"
    bgt_kedua_untuk_momen_negatif: bool = False
    jumlah_garis_girder: int = Field(default=1, ge=1)
    lebar_terbeban_m: float | None = None
    posisi_bgt_rasio: float = Field(default=0.5, ge=0.0, le=1.0)


class BebanTB(Basis):
    """Penerapan gaya rem (Pasal 8.7) pada elemen model.

    Besarannya dihitung tools per pola papan catur; sub-model ini hanya
    mengatur cara gaya itu diletakkan, karena setiap perencana punya
    kebiasaan sendiri - beban merata sepanjang bentang atau terpusat.
    """

    bentuk: BentukTB = "merata"
    #: Arah gaya pada field DIR *BEAMLOAD - x lokal elemen (longitudinal).
    arah: str = "LX"
    #: Lengan gaya di atas sumbu elemen. Pasal 8.7 menyebut 1,8 m di atas
    #: permukaan jalan; jarak permukaan jalan ke sumbu elemen dapat ditambahkan.
    eksentrisitas_m: float = Field(default=1.8, ge=0)
    #: Arah lengan eksentrisitas; LZ = sumbu z lokal (vertikal pada balok datar).
    arah_eksentrisitas: str = "LZ"
    #: Lajur berisi lalu lintas searah. None = otomatis setengah lajur rencana,
    #: dibulatkan ke atas.
    jumlah_lajur_searah: int | None = Field(default=None, ge=1)


class SegmenAlinemen(Basis):
    """Satu segmen alinemen horizontal: lurus, spiral (peralihan), atau busur.

    Kelengkungan ``1/R`` berubah linier terhadap STA dari ``r_awal_m`` ke
    ``r_akhir_m``. ``None`` berarti jari-jari tak hingga (lurus), sehingga
    spiral masuk dari lurus ke busur adalah ``r_awal_m=None, r_akhir_m=R``.
    """

    tipe: TipeSegmen
    sta_awal_m: float
    sta_akhir_m: float
    r_awal_m: float | None = Field(default=None, gt=0)
    r_akhir_m: float | None = Field(default=None, gt=0)
    #: Sisi pusat lengkung terhadap arah STA bertambah. Gaya sentrifugal
    #: bekerja ke arah sebaliknya, menjauhi pusat.
    arah: ArahTikungan = "kanan"


class Alinemen(Basis):
    """Alinemen horizontal di lokasi jembatan, dipakai gaya sentrifugal (TR)."""

    #: STA ujung awal jembatan, dalam meter (mis. 12+000 = 12000).
    sta_awal_jembatan_m: float = 0.0
    segmen: list[SegmenAlinemen] = Field(default_factory=list)


class BebanTR(Basis):
    """Penerapan gaya sentrifugal (Pasal 8.8) pada elemen model.

    Besarannya dihitung tools per pola papan catur dari alinemen horizontal;
    sub-model ini mengatur kecepatan dan cara gaya itu diletakkan.
    """

    #: Kecepatan rencana jalan raya (km/jam), Perencanaan Geometrik Jalan Bina Marga.
    kecepatan_kmh: float = Field(default=80.0, gt=0)
    bentuk: BentukTB = "merata"
    #: Arah gaya pada field DIR *BEAMLOAD - y lokal elemen (radial, tegak lurus sumbu jembatan).
    arah: str = "LY"
    eksentrisitas_m: float = Field(default=1.8, ge=0)
    arah_eksentrisitas: str = "LZ"
    #: Sisi sumbu y lokal elemen terhadap arah STA bertambah. Menentukan tanda
    #: gaya: gaya menjauhi pusat lengkung.
    sumbu_y_lokal: ArahTikungan = "kiri"
    #: Gaya sentrifugal bekerja ke semua lajur, apa pun arah lalu lintasnya.
    #: None = seluruh lajur rencana.
    jumlah_lajur: int | None = Field(default=None, ge=1)
    #: Satu truk menempati satu titik; jari-jari yang menentukan dipilih
    #: pengguna. "terkecil" = jari-jari terkecil di seluruh lengkung (konservatif),
    #: "titik_bgt" = jari-jari di titik BGT.
    radius_penentu: RadiusPenentu = "terkecil"


class BebanAngin(Basis):
    """Beban angin pada struktur atas (Ps.9.6.1.1) dan kendaraan (Ps.9.6.1.2).

    Besarannya dihitung tools dari kecepatan angin dan tinggi bidang yang
    terkena angin; sub-model ini menyimpan masukan dan cara penerapannya.
    Angin tidak ikut pola papan catur: bekerja di seluruh elemen tabel.
    """

    kondisi_hulu: KondisiHulu = "lahan_terbuka"
    #: Tabel 29: menentukan P_B, kolom Tabel 30, dan beban minimum.
    komponen: KomponenAngin = "balok"
    #: Kecepatan angin rencana dasar V_B, 90 - 126 km/jam (Ps.9.6.1).
    v_b_kmh: float = Field(default=126.0, gt=0)
    #: Kecepatan angin pada elevasi 10 m. None = sama dengan V_B.
    v_10_kmh: float | None = Field(default=None, gt=0)
    #: Elevasi struktur dari muka tanah / air (m), satu nilai seluruh jembatan.
    z_m: float = Field(default=10.0, gt=0)
    #: Tinggi bidang struktur atas yang terkena angin, termasuk sistem lantai
    #: dan railing (m). None = EWS tidak ditulis.
    tinggi_m: float | None = Field(default=None, gt=0)
    #: "transversal" = sudut serang 0 saja; "transversal_longitudinal" =
    #: sudut pilihan Tabel 30, masing-masing dengan komponen memanjang +/-.
    mode_sudut: ModeSudutAngin = "transversal"
    sudut_deg: list[int] = Field(default_factory=lambda: [0])
    #: Field DIR *BEAMLOAD untuk komponen melintang dan memanjang.
    arah_lateral: str = "GY"
    arah_longitudinal: str = "GX"
    #: Lengan angin pada kendaraan di atas sumbu elemen (Ps.9.6.1.2: 1,8 m di
    #: atas permukaan jalan), format eksentrisitas sama dengan gaya rem.
    ewl_eksentrisitas_m: float = Field(default=1.8, ge=0)
    ewl_arah_eksentrisitas: str = "LZ"
    #: "manual" = H konstan di atas; "penampang" = tinggi penampang tiap ujung
    #: elemen (dari MCT model) ditambah ``tinggi_tambahan_m``.
    sumber_tinggi: SumberTinggi = "manual"
    #: Tinggi di atas lantai yang ikut terkena angin: barrier, parapet, railing.
    tinggi_tambahan_m: float = Field(default=0.0, ge=0)
    #: Angin saat konstruksi (EWK): periode ulang rencana dan konstruksi (tahun).
    periode_ulang_rencana_tahun: float = Field(default=50.0, gt=1)
    periode_ulang_konstruksi_tahun: float = Field(default=30.0, gt=1)
    #: Tinggi di atas lantai saat konstruksi - umumnya 0 karena barrier belum ada.
    tinggi_tambahan_konstruksi_m: float = Field(default=0.0, ge=0)
    #: H manual saat konstruksi (tanpa barrier). None = sama dengan H manual.
    tinggi_konstruksi_m: float | None = Field(default=None, gt=0)

    @field_validator("sudut_deg")
    @classmethod
    def _sudut_tabel_30(cls, v: list[int]) -> list[int]:
        tersedia = {int(s) for s in sni_data.sni()["beban_angin"]["tabel_30_gelagar"]}
        asing = sorted(set(v) - tersedia)
        if asing:
            raise ValueError(
                f"Sudut serang {asing} tidak ada di Tabel 30 (tersedia {sorted(tersedia)})"
            )
        return v

    @property
    def v_10(self) -> float:
        return self.v_10_kmh or self.v_b_kmh

    @property
    def sudut_dipakai(self) -> list[int]:
        """Sudut serang yang ditinjau, terurut; mode transversal hanya 0."""
        if self.mode_sudut == "transversal":
            return [0]
        return sorted(set(self.sudut_deg))


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
class AuditEntry(Basis):
    waktu: datetime = Field(default_factory=datetime.now)
    aksi: str
    target: str
    dari: Any = None
    ke: Any = None
    alasan: str = ""


# ---------------------------------------------------------------------------
# Akar
# ---------------------------------------------------------------------------
class TekananTanah(Basis):
    """Masukan tekanan tanah pada kepala jembatan (SNI 1725:2016 Ps.7.4).

    Satu penampang dinding per meter lebar; gaya total dikalikan ``lebar_m``.
    Kedalaman z diukur dari permukaan tanah di belakang dinding, tinggi dari
    dasar fondasi. Besarannya dihitung :mod:`core.loads.tanah`; MCT tidak
    berubah.
    """

    #: H: dari permukaan tanah di belakang dinding ke dasar fondasi (Ps.7.4.4.5).
    tinggi_m: float = Field(default=6.0, gt=0)
    #: Lebar tinjau abutmen tegak lurus bidang gambar (m), untuk gaya total.
    lebar_m: float = Field(default=10.0, gt=0)
    #: Bentuk abutmen: dipakai gambar dan berat tanah di atas tumit. Tebal
    #: dinding diukur di dasar dinding (di atas telapak); muka belakang
    #: membentuk sudut theta, muka depan tegak.
    tebal_dinding_m: float = Field(default=1.0, gt=0)
    tebal_telapak_m: float = Field(default=1.0, gt=0)
    lebar_kaki_m: float = Field(default=1.5, ge=0)
    lebar_tumit_m: float = Field(default=2.5, ge=0)

    #: Tanah urukan.
    gamma_kn_m3: float = Field(default=18.0, gt=0)
    gamma_sat_kn_m3: float = Field(default=20.0, gt=0)
    phi_deg: float = Field(default=30.0, gt=0, lt=90)
    ocr: float = Field(default=1.0, ge=1)
    #: Sudut geser dinding delta, kemiringan urukan beta, sudut dinding
    #: belakang theta dari horizontal di sisi urukan (theta Gambar 1 = 180 - theta ini).
    delta_deg: float = Field(default=0.0, ge=0, lt=90)
    beta_deg: float = Field(default=0.0, ge=0, lt=90)
    theta_deg: float = Field(default=90.0, gt=0, le=180)
    #: Kunci Tabel 6 yang dipakai mengisi delta (catatan saja).
    material_geser: str = ""

    metode_lateral: MetodeLateral = "koefisien"
    tanah_fluida: TanahFluida = "medium"

    #: Metode geofoam (NCHRP Report 529 Bab 6): blok EPS di belakang dinding tegak.
    #: gamma_s dan phi' menjadi milik tanah asli di belakang geofoam. Sudut galian
    #: tanah asli diukur dari horizontal, mulai dari ujung tumit (90 = tegak).
    geofoam_sudut_deg: float = Field(default=45.0, gt=0, le=90)
    geofoam_perkerasan_m: float = Field(default=0.61, gt=0)
    geofoam_gamma_perkerasan_kn_m3: float = Field(default=20.0, gt=0)
    geofoam_gamma_kn_m3: float = Field(default=1.0, gt=0)

    #: Tekanan pasif di depan dinding (tanah di atas kaki).
    kp_mode: ModeKp = "rumus"
    kp_manual: float = Field(default=3.0, gt=0)
    #: kp untuk delta/phi' = -1 dibaca dari Gambar 2 / 3; dikali faktor reduksi R.
    kp_grafik: float = Field(default=3.0, gt=0)
    tinggi_pasif_m: float = Field(default=0.0, ge=0)
    c_pasif_kpa: float = Field(default=0.0, ge=0)

    #: Tinggi muka air dari dasar fondasi (m). None = kering.
    muka_air_m: float | None = Field(default=None, ge=0)
    gamma_w_kn_m3: float = Field(default=9.81, gt=0)

    #: Beban tambahan (timbunan) merata q_s pada permukaan urukan (kPa), Ps.7.4.5.1.
    qs_kpa: float = Field(default=0.0, ge=0)
    beban_hidup: BebanHidupTanah = "tabel_8"
    jarak_tepi_lalu_lintas_m: float = Field(default=0.0, ge=0)

    #: Tekanan tanah aktif gempa (SNI 2833:2016 Ps.9.6, load case EAE).
    #: A_s dari spektrum rencana (F_PGA x PGA) atau isian manual.
    sumber_as: SumberAs = "spektrum"
    as_manual: float = Field(default=0.0, ge=0)
    #: Koefisien percepatan vertikal k_v (SNI: umumnya 0).
    kv: float = Field(default=0.0, ge=0, lt=1)

    @model_validator(mode="after")
    def _cek(self) -> TekananTanah:
        if self.gamma_sat_kn_m3 <= self.gamma_w_kn_m3:
            raise ValueError("Berat jenis jenuh harus lebih besar dari berat jenis air.")
        if self.tebal_telapak_m >= self.tinggi_m:
            raise ValueError("Tebal telapak harus lebih kecil dari tinggi dinding H.")
        if (
            self.metode_lateral == "geofoam"
            and self.geofoam_perkerasan_m >= self.tinggi_m - self.tebal_telapak_m
        ):
            raise ValueError("Perkerasan harus lebih tipis dari tinggi dinding di atas telapak.")
        if self.muka_air_m is not None and self.muka_air_m > self.tinggi_m:
            raise ValueError("Muka air tidak boleh di atas permukaan tanah (lebih dari H).")
        geser = self.geser_puncak_m
        if self.tebal_dinding_m + geser < 0.05:
            raise ValueError(
                f"Dengan theta = {self.theta_deg:g} derajat puncak dinding menjadi "
                f"{self.tebal_dinding_m + geser:.2f} m (minimal 0,05 m): perkecil theta atau "
                "pertebal dinding."
            )
        if geser > self.lebar_tumit_m:
            raise ValueError(
                f"Dengan theta = {self.theta_deg:g} derajat puncak dinding menjorok "
                f"{geser:.2f} m melewati ujung tumit ({self.lebar_tumit_m:g} m): perbesar "
                "theta atau perlebar tumit."
            )
        return self

    @property
    def geser_puncak_m(self) -> float:
        """Geser horizontal puncak muka belakang terhadap dasarnya (m).

        h cot theta, h = H - tebal telapak. Negatif bila theta > 90 (puncak
        condong ke arah kaki), positif bila theta < 90.
        """
        if self.theta_deg == 90:
            return 0.0
        h = self.tinggi_m - self.tebal_telapak_m
        return h / math.tan(math.radians(self.theta_deg))


class Proyek(Basis):
    schema_version: str = SCHEMA_VERSION
    tool_version: str = TOOL_VERSION
    #: "midas" menghitung beban dan menulis MCT; "hitung" hanya menghitung beban, dan
    #: isian yang menyangkut model MIDAS diabaikan (lihat :mod:`core.mode`).
    mode: ModeProyek = "midas"
    meta: Meta = Field(default_factory=Meta)
    geometri: Geometri = Field(default_factory=Geometri)
    material: Material = Field(default_factory=Material)
    klasifikasi: Klasifikasi = Field(default_factory=Klasifikasi)
    eta: Eta = Field(default_factory=Eta)
    load_cases: dict[str, LoadCaseConfig] = Field(default_factory=default_load_cases)

    @field_validator("load_cases")
    @classmethod
    def _lengkapi_load_cases(cls, v: dict[str, LoadCaseConfig]) -> dict[str, LoadCaseConfig]:
        """Tambahkan tipe beban YAML yang belum ada di berkas proyek lama.

        Tipe baru selalu nonaktif secara bawaan, jadi keluaran proyek lama tidak
        berubah, sedangkan halaman yang mengakses ``load_cases[kode]`` tidak gagal.
        """
        hilang = [k for k in sni_data.tipe_beban() if k not in v]
        if hilang:
            bawaan = default_load_cases()
            v = {**v, **{k: bawaan[k] for k in hilang}}
        return v

    pola: Pola = Field(default_factory=Pola)
    gempa: Gempa = Field(default_factory=Gempa)
    #: Hanya sel yang di-override yang disimpan; nilai default selalu dari YAML.
    matriks_faktor: dict[str, dict[str, OverrideSel]] = Field(default_factory=dict)
    opsi_kombinasi: OpsiKombinasi = Field(default_factory=OpsiKombinasi)
    beban_td: BebanTD = Field(default_factory=BebanTD)
    beban_tb: BebanTB = Field(default_factory=BebanTB)
    beban_tr: BebanTR = Field(default_factory=BebanTR)
    alinemen: Alinemen = Field(default_factory=Alinemen)
    beban_angin: BebanAngin = Field(default_factory=BebanAngin)
    tekanan_tanah: TekananTanah = Field(default_factory=TekananTanah)
    #: Bawaan proyek baru: total (model tanpa CS). Proyek sebelum v1.16
    #: dimigrasikan ke ``terpisah`` agar keluarannya tidak berubah.
    mode_prategang: ModePrategang = "total"
    audit: list[AuditEntry] = Field(default_factory=list)
    #: Hash proyek asal; hanya terisi pada salinan :func:`core.mode.proyek_hitung`.
    _hash_asal: str | None = PrivateAttr(default=None)

    # -- turunan -----------------------------------------------------------
    def aktif(self, kode: str) -> bool:
        """True bila tipe beban ``kode`` diaktifkan pengguna.

        Pada mode prategang total, PR_SEC selalu dianggap nonaktif karena
        sekundernya sudah ada di dalam PR.
        """
        if kode == "PR_SEC" and self.mode_prategang == "total":
            return False
        lc = self.load_cases.get(kode)
        return bool(lc and lc.aktif)

    def permanen_target(self, target: GempaTarget) -> set[str]:
        """Beban permanen satu target gempa; mode total memetakan PR_SEC ke PR."""
        hasil = set(target.load_case_permanen)
        if self.mode_prategang == "total" and "PR_SEC" in hasil:
            hasil = (hasil - {"PR_SEC"}) | {"PR"}
        return hasil

    def ganti_mode_prategang(self, mode: ModePrategang) -> None:
        """Setel mode prategang; hasil CS PR bawaan dilengkapi Tendon Secondary pada mode total."""
        self.mode_prategang = mode
        pr = self.load_cases["PR"]
        primer = sni_data.nama_cs_default("PR")
        sekunder = sni_data.nama_cs_default("PR_SEC")
        if mode == "total" and pr.nama_cs == primer:
            pr.nama_cs = primer + sekunder
        elif mode == "terpisah" and pr.nama_cs == primer + sekunder:
            pr.nama_cs = list(primer)

    def nama_perantara(self, kode: str) -> str:
        """Nama combo perantara beban permanen, mis. ``C_MS`` atau ``C_PR_TOTAL``."""
        nama = f"C_{self.load_cases[kode].nama}"
        if kode == "PR" and self.mode_prategang == "total":
            nama += "_TOTAL"
        return nama

    def override(self, kombinasi: str, kode: str) -> OverrideSel | None:
        return self.matriks_faktor.get(kombinasi, {}).get(kode)

    def set_override(self, kombinasi: str, kode: str, nilai: float, alasan: str) -> None:
        """Pasang override sel matriks dan catat di log audit (PRD F-5.9)."""
        lama = self.matriks_faktor.get(kombinasi, {}).get(kode)
        self.matriks_faktor.setdefault(kombinasi, {})[kode] = OverrideSel(
            nilai=nilai, alasan=alasan
        )
        self.audit.append(
            AuditEntry(
                aksi="override",
                target=f"matriks_faktor.{kombinasi}.{kode}",
                dari=lama.nilai if lama else None,
                ke=nilai,
                alasan=alasan,
            )
        )

    def hapus_override(self, kombinasi: str, kode: str) -> None:
        sel = self.matriks_faktor.get(kombinasi, {}).pop(kode, None)
        if not self.matriks_faktor.get(kombinasi):
            self.matriks_faktor.pop(kombinasi, None)
        if sel is not None:
            self.audit.append(
                AuditEntry(
                    aksi="hapus_override",
                    target=f"matriks_faktor.{kombinasi}.{kode}",
                    dari=sel.nilai,
                    ke=None,
                    alasan="dikembalikan ke nilai default SNI",
                )
            )

    def konfigurasi_kanonik(self) -> str:
        """JSON kanonik untuk hashing: log audit dikecualikan agar hash stabil."""
        data = self.model_dump(mode="json", exclude={"audit"})
        return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    @property
    def hash8(self) -> str:
        """8 karakter pertama SHA-256 konfigurasi (PRD F-1.5)."""
        if self._hash_asal is not None:
            return self._hash_asal
        return hashlib.sha256(self.konfigurasi_kanonik().encode("utf-8")).hexdigest()[:8]

    # -- serialisasi -------------------------------------------------------
    def to_json(self) -> str:
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, teks: str) -> Proyek:
        """Muat proyek dari JSON, menjalankan migrasi skema bila perlu."""
        from core.migrations import migrasi

        data = json.loads(teks)
        return cls.model_validate(migrasi(data))
