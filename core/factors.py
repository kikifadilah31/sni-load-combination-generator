"""Resolusi faktor beban γ dari data SNI (PRD F-5).

Titik masuk utama: :func:`resolve`. Fungsi ini menjawab pertanyaan
"berapa faktor beban untuk tipe beban X pada kombinasi Y, dan dari mana
angkanya?" — jawabannya selalu membawa rujukan pasal/tabel SNI sehingga
dapat dicetak di laporan (F-5.11).

``None`` sebagai nilai kembali berarti **beban tidak ditinjau** pada
kombinasi tersebut (tanda "–" pada Tabel 1). Baris seperti itu tidak
ditulis ke MCT sama sekali — tidak ada penanda ``#N/A`` seperti Excel V0.5.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from core import sni_data
from core.models import GempaTarget, KeadaanBatas, Proyek, VarianEUN, VarianGammaP

#: Pemetaan kode beban -> kolom Tabel 1.
_KOLOM_KHUSUS = {
    "EU": "EU",
    "EF": "EU",  # hidrostatis/apung ikut kolom hidrolika (lihat catatan EF di YAML)
    "EWS": "EWS",
    "EWL": "EWL",
    "EWK": "EWK",
    "BF": "BF",
    "EUN": "EUN",
    "TG": "TG",
    "ES": "ES",
    "EQ": "EQ",
    "EQV": "EQV",
    "EAE": "EAE",
    "EQK": "EQK",
    "EQKZ": "EQKZ",
    # Beban masa konstruksi AASHTO 5.12.5.3.2
    "DIFF": "DIFF",
    "U": "U",
    "CLL": "CLL",
    "CEQ": "CEQ",
    "CLE": "CLE",
    "WUP": "WUP",
    "WE": "WE",
    "A": "A",
    "AI": "AI",
    "TC": "TC",
    "TV": "TV",
}

#: Kode beban permanen -> (nama tabel di YAML, kunci baris tabel).
#: Kunci ``None`` berarti baris ditentukan runtime (material / kondisi / varian).
_TABEL_GAMMA_P: dict[str, tuple[str, str | None]] = {
    "MS": ("tabel_3", None),
    "MA": ("tabel_4", None),
    "TA": ("tabel_5", None),
    "PL": ("tabel_10", "default"),
    "SH": ("tabel_21", None),
    "PR": ("tabel_22", "default"),
    "PR_SEC": ("tabel_22", "default"),
}


@dataclass(frozen=True)
class Faktor:
    """Satu faktor beban beserta jejaknya."""

    nilai: float
    sumber: str
    override: bool = False
    alasan: str = ""
    catatan: str = ""

    @property
    def deviasi(self) -> bool:
        """True bila sel menyimpang dari default SNI (dicetak sebagai DEVIASI)."""
        return self.override or bool(self.catatan)


@dataclass(frozen=True)
class Konteks:
    """Keadaan yang menentukan nilai satu sel matriks faktor."""

    kombinasi: str
    keadaan_batas: KeadaanBatas
    varian_gamma_p: VarianGammaP = "biasa"
    varian_eun: VarianEUN = "gaya"
    ada_beban_hidup: bool = True
    target_gempa: GempaTarget | None = None
    sub_varian: str | None = None


def kolom_tabel1(kode: str) -> str:
    """Kolom Tabel 1 tempat kode beban ini berada."""
    if kode in sni_data.grup_gamma_p():
        return "gamma_p"
    if kode in sni_data.grup_beban_hidup():
        return "LL"
    if kode in _KOLOM_KHUSUS:
        return _KOLOM_KHUSUS[kode]
    raise KeyError(f"Kode beban {kode!r} tidak punya kolom pada Tabel 1")


def _kolom_keadaan(keadaan: KeadaanBatas, varian: VarianGammaP) -> str:
    """Kolom tabel γ_p: layan / ultimit_biasa / ultimit_terkurangi."""
    if keadaan in ("ultimit", "ekstrem"):
        return "ultimit_biasa" if varian == "biasa" else "ultimit_terkurangi"
    return "layan"


def _baris_gamma_p(kode: str, proyek: Proyek, varian_beban: str | None) -> str:
    """Baris tabel γ_p yang dipakai, ditentukan material / kondisi / varian."""
    if kode == "MS":
        return proyek.material.bangunan_atas
    if kode == "MA":
        return proyek.material.kondisi_ma
    if kode == "TA":
        if not varian_beban:
            raise ValueError("Faktor TA membutuhkan varian (V / A / P / D)")
        return varian_beban
    if kode == "SH":
        return str(sni_data.sni()["tabel_21"]["opsi"][proyek.opsi_kombinasi.faktor_sh]["baris"])
    return "default"


def _gamma_p(kode: str, ctx: Konteks, proyek: Proyek, varian_beban: str | None) -> Faktor:
    if kode == "SH":
        opsi_sh = sni_data.sni()["tabel_21"]["opsi"][proyek.opsi_kombinasi.faktor_sh]
        if opsi_sh.get("ikut"):
            # Segmental: SH memakai gamma_p MS apa adanya (varian maks/min dan
            # opsi Kuat IV ikut), sumbernya menunjuk AASHTO 2020 Tabel 3.4.1-3.
            induk = _gamma_p(str(opsi_sh["ikut"]), ctx, proyek, None)
            return replace(induk, sumber=f"{opsi_sh['sumber']}: {induk.sumber}")
    nama_tabel, baris_tetap = _TABEL_GAMMA_P[kode]
    tabel = sni_data.sni()[nama_tabel]
    baris = baris_tetap or _baris_gamma_p(kode, proyek, varian_beban)
    kolom = _kolom_keadaan(ctx.keadaan_batas, ctx.varian_gamma_p)
    nilai = float(tabel["nilai"][baris][kolom])
    sumber = f"{tabel['sumber']} ({baris}, {kolom})"
    if kode == "SH" and proyek.opsi_kombinasi.faktor_sh != "sni":
        sumber = f"{tabel['opsi'][proyek.opsi_kombinasi.faktor_sh]['sumber']} ({kolom})"

    aashto = sni_data.sni()["opsi_kuat_iv_aashto"]
    if (
        ctx.kombinasi == "K4"
        and proyek.opsi_kombinasi.kuat_iv_aashto
        and kode in aashto["berlaku_untuk"]
        and ctx.varian_gamma_p == aashto["hanya_varian"]
    ):
        return Faktor(
            nilai=float(aashto["nilai"]),
            sumber=str(aashto["sumber"]),
            catatan="DEVIASI: opsi Kuat IV praktik AASHTO diaktifkan pengguna",
        )

    catatan = ""
    pesan = tabel.get("catatan", {}).get(baris) if isinstance(tabel.get("catatan"), dict) else None
    if pesan:
        catatan = str(pesan)
    return Faktor(nilai=nilai, sumber=sumber, catatan=catatan)


def ringkasan_faktor_sh(proyek: Proyek) -> str:
    """Nilai SH ultimit maks / min yang berlaku, untuk catatan di halaman Faktor Beban."""
    nilai = [
        _gamma_p("SH", Konteks("K1", "ultimit", varian_gamma_p=v), proyek, None).nilai
        for v in ("biasa", "terkurangi")
    ]
    teks = f"SH ultimit = {nilai[0]:g} (maks) / {nilai[1]:g} (min), layan 1"
    if proyek.opsi_kombinasi.faktor_sh == "segmental":
        teks += f", ikut MS {proyek.material.bangunan_atas.replace('_', ' ')}"
    return teks.replace(".", ",")


def _gamma_ll(ctx: Konteks, proyek: Proyek) -> Faktor:
    """γ_TD / γ_TT: 2,00 boks girder baja, 1,80 beton (Tabel 12 & 13)."""
    tabel = sni_data.sni()["tabel_12_13"]
    baris = proyek.material.kunci_gamma_ll
    kolom = _kolom_keadaan(ctx.keadaan_batas, ctx.varian_gamma_p)
    return Faktor(
        nilai=float(tabel["nilai"][baris][kolom]),
        sumber=f"{tabel['sumber']} ({baris}, {kolom})",
    )


def _gamma_tg(ctx: Konteks) -> Faktor:
    """γ_TG: 0,00 kekuatan & ekstrem; layan 1,00 tanpa LL / 0,50 dengan LL."""
    c = sni_data.sni()["gamma_TG"]
    if ctx.keadaan_batas == "layan":
        kunci = "layan_dengan_beban_hidup" if ctx.ada_beban_hidup else "layan_tanpa_beban_hidup"
    else:
        kunci = ctx.keadaan_batas
    return Faktor(nilai=float(c[kunci]), sumber=f"{c['sumber']} ({kunci})")


def _gamma_eun(ctx: Konteks) -> Faktor:
    """γ_EUn: 0,50 gaya / 1,20 deformasi (ultimit); 1,00 / 1,20 (layan)."""
    c = sni_data.sni()["gamma_EUN"]
    blok = c[ctx.keadaan_batas]
    return Faktor(
        nilai=float(blok[ctx.varian_eun]),
        sumber=f"{c['sumber']} ({ctx.keadaan_batas}, {ctx.varian_eun})",
    )


def _eta(ctx: Konteks, proyek: Proyek) -> float:
    """Pengali η (Pasal 5.5–5.7). Di luar keadaan ultimit seluruh η = 1."""
    if not proyek.eta.terapkan or ctx.keadaan_batas != "ultimit":
        return 1.0
    total = proyek.eta.total
    if total <= 0:
        return 1.0
    return total if ctx.varian_gamma_p == "biasa" else 1.0 / total


def _tidak_ditinjau(kode: str, ctx: Konteks) -> bool:
    """Pembatasan khusus per kombinasi dasar di luar Tabel 1."""
    info = sni_data.kombinasi_dasar()[ctx.kombinasi]

    if kode in (info.get("kecualikan") or []):
        return True  # mis. MA belum terpasang saat konstruksi

    hanya_ll = info.get("hanya_beban_hidup")
    if hanya_ll and kode in sni_data.grup_beban_hidup() and kode not in hanya_ll:
        return True  # Fatik hanya meninjau TD dan TR

    sub = info.get("sub_varian")
    if sub and ctx.sub_varian:
        eksklusif = {b for blok in sub.values() for b in blok["beban"]}
        if kode in eksklusif and kode not in sub[ctx.sub_varian]["beban"]:
            return True  # V-13: banjir tidak pernah bersamaan dengan tumbukan
    return False


def resolve(
    kode: str,
    ctx: Konteks,
    proyek: Proyek,
    varian_beban: str | None = None,
) -> Faktor | None:
    """Faktor beban untuk satu tipe beban pada satu kombinasi.

    ``None`` berarti beban tidak ditinjau pada kombinasi tersebut.
    Override manual pengguna (F-5.9) selalu menang atas nilai default SNI.
    """
    ov = proyek.override(ctx.kombinasi, kode)
    if ov is not None:
        return Faktor(nilai=ov.nilai, sumber="Override pengguna", override=True, alasan=ov.alasan)

    if _tidak_ditinjau(kode, ctx):
        return None

    kolom = kolom_tabel1(kode)
    info = sni_data.kombinasi_dasar()[ctx.kombinasi]
    edisi = proyek.opsi_kombinasi.edisi_aashto
    per_beban = (info.get("faktor_beban") or {}).get(kode)
    if per_beban is not None:
        # Faktor khusus satu tipe beban di dalam kolom bersama, mis. AASHTO
        # 5.12.5.3.4a: 1,1 hanya untuk DC, beban permanen lain tetap 1,0.
        return Faktor(nilai=float(per_beban), sumber=f"{info['sumber']} ({kode})")
    faktor = {**info["faktor"], **((info.get("faktor_edisi") or {}).get(edisi) or {})}
    mentah = faktor.get(kolom)
    if mentah is None:
        return None
    # Kombinasi turunan (mis. ASD_EQ dari Ekstrem I) mencantumkan induknya
    # supaya jejak tetap menunjuk baris Tabel 1 yang sebenarnya dipakai.
    asal = str(info.get("induk") or ctx.kombinasi)
    diganti = (info.get("kolom_pengganti") or {}).get(kolom)
    tabel_sumber = info.get("sumber_tabel")
    if isinstance(tabel_sumber, dict):
        tabel_sumber = tabel_sumber.get(edisi)

    if isinstance(mentah, int | float):
        sumber_sel = diganti or f"{tabel_sumber or 'Tabel 1'} ({asal}, {kolom})"
        hasil = Faktor(nilai=float(mentah), sumber=sumber_sel)
    elif mentah == "gamma_p":
        hasil = _gamma_p(kode, ctx, proyek, varian_beban)
    elif mentah == "gamma_MS":
        # AASHTO 5.12.5.3.4b: DIFF dan CEQ difaktorkan dengan gamma_DC.
        ms = _gamma_p("MS", ctx, proyek, None)
        hasil = replace(ms, sumber=f"ikut gamma MS: {ms.sumber}; {diganti or info['sumber']}")
    elif mentah == "gamma_TD":
        hasil = _gamma_ll(ctx, proyek)
    elif mentah == "gamma_BF":
        tabel = sni_data.sni()["tabel_32"]
        kolom_k = _kolom_keadaan(ctx.keadaan_batas, ctx.varian_gamma_p)
        hasil = Faktor(
            nilai=float(tabel["nilai"]["default"][kolom_k]),
            sumber=f"{tabel['sumber']} ({kolom_k})",
        )
    elif mentah == "gamma_EUN":
        hasil = _gamma_eun(ctx)
    elif mentah == "gamma_TG":
        hasil = _gamma_tg(ctx)
    elif mentah == "gamma_ES":
        c = sni_data.sni()["gamma_ES"]
        nilai_es = c.get(ctx.keadaan_batas)
        if nilai_es is None:
            return None  # Tabel 17: N/A pada keadaan batas ultimit
        hasil = Faktor(nilai=float(nilai_es), sumber=f"{c['sumber']} ({ctx.keadaan_batas})")
    elif mentah == "gamma_EQ":
        c = sni_data.sni()["gamma_EQ"]
        hasil = Faktor(
            nilai=proyek.klasifikasi.gamma_eq,
            sumber=f"{c['sumber']} ({proyek.klasifikasi.kepentingan})",
        )
    else:
        raise ValueError(f"Simbol faktor {mentah!r} tidak dikenal pada {ctx.kombinasi}.{kolom}")

    faktor_turunan = float((info.get("pengali_beban") or {}).get(kolom, 1.0))
    if faktor_turunan != 1.0:
        hasil = replace(
            hasil,
            nilai=hasil.nilai * faktor_turunan,
            sumber=f"{hasil.sumber} x {faktor_turunan:g} {info['sumber']}",
        )

    # Gaya sentrifugal: tools menghitung TR_n dengan f selain fatik (4/3),
    # sedangkan Ps.8.8 memakai f = 1,0 pada keadaan batas fatik. Kombinasi
    # fatik mengoreksinya di sini - hanya bila tools yang menghitung TR-nya,
    # supaya proyek yang memodelkan TR sendiri tidak berubah.
    if kode == "TR" and ctx.keadaan_batas == "fatik" and proyek.alinemen.segmen:
        c = sni_data.sni()["gaya_sentrifugal"]
        koreksi = float(c["f_fatik"]) / float(c["f_selain_fatik"])
        hasil = replace(
            hasil,
            nilai=hasil.nilai * koreksi,
            sumber=f"{hasil.sumber} x f_fatik/f = {koreksi:g} ({c['sumber']})",
        )

    pengali = _eta(ctx, proyek)
    if pengali != 1.0:
        hasil = replace(
            hasil,
            nilai=hasil.nilai * pengali,
            sumber=f"{hasil.sumber} x eta={pengali:.4f} (Ps.5.5-5.7)",
        )
    return hasil
