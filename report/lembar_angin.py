"""Lembar hitung (calculation sheet) Beban Angin: EWS, EWL, dan EWK.

Nilai akhir selalu diambil dari :mod:`core.loads.angin`; modul ini hanya menuliskan
jalannya hitungan dengan penyusun bersama :mod:`report.lembar`.

Tekanan ditulis dalam kPa (1 MPa = 1000 kPa) agar substitusi ``w = k P_D H`` langsung
menghasilkan kN/m. Bila tinggi bidang angin diambil dari penampang model, langkah
lengkap ditulis untuk titik dengan H terbesar dan terkecil, lalu seluruh elemen ditabelkan.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from core import sni_data
from core.combos import kombinasi_dipakai
from core.factors import Faktor, Konteks, resolve
from core.label import LABEL_KONDISI_HULU
from core.loads.angin import (
    KODE_ANGIN,
    beban_ews_elemen,
    data_angin,
    faktor_konstruksi,
    gaya_per_bentang,
    hitung_angin,
    info_komponen,
    kecepatan_rencana,
    minimum_kn_m,
    pb_sudut,
    profil_angin,
    rekap_angin,
    rekap_angin_elemen,
    tekanan_rencana,
    tinggi_elemen,
    varian_angin,
)
from core.loads.lane_d import elemen_proyek
from core.models import BebanAngin, ElemenModel, Proyek
from report.angin_svg import svg_angin, svg_profil_angin
from report.lembar import SNI_1725, Lembar, n, sumber_lembar, teks_angka, teks_bebas

PBM = "PBM 13/P/BM/2025"
KOSONG = "\u2014"
NAMA = {
    "EWS": "Angin pada Struktur (EWS)",
    "EWL": "Angin pada Kendaraan (EWL)",
    "EWK": "Angin saat Konstruksi (EWK)",
}
SEBUTAN = {
    "EWS": "angin pada struktur (EWS)",
    "EWL": "angin pada kendaraan (EWL)",
    "EWK": "angin saat konstruksi (EWK)",
}
#: Penanda kolom margin bila gaya minimum SNI yang menentukan.
MINIMUM = '#margin-note(text(fill: rgb("b35900"))[*MINIMUM*])'


@dataclass(frozen=True)
class Titik:
    """Satu titik tinjau: ujung elemen, atau seluruh jembatan bila H konstan."""

    elemen: ElemenModel
    #: 0 = ujung I, 1 = ujung J.
    ujung: int
    h: float
    #: Akhiran simbol (``maks`` / ``min``); kosong bila H konstan.
    indeks: str = ""
    dari_penampang: bool = False


def titik_tinjau(p: Proyek, konstruksi: bool = False) -> list[Titik]:
    """Titik dengan H terbesar dan terkecil; satu titik bila H konstan; kosong tanpa H."""
    ba = p.beban_angin
    seragam = ElemenModel(id=0, panjang_m=1.0)
    elemen = elemen_proyek(p) if ba.sumber_tinggi == "penampang" else []
    semua = [
        Titik(e, u, h[u], dari_penampang=e.tinggi_i_m is not None and ba.sumber_tinggi != "manual")
        for e in elemen or [seragam]
        if (h := tinggi_elemen(ba, e, konstruksi)) is not None
        for u in (0, 1)
    ]
    if not semua:
        return []
    besar, kecil = max(semua, key=lambda t: t.h), min(semua, key=lambda t: t.h)
    if besar.h - kecil.h < 1e-9:
        return [besar]
    return [
        Titik(t.elemen, t.ujung, t.h, i, t.dari_penampang)
        for t, i in ((besar, "maks"), (kecil, "min"))
    ]


def _simbol(dasar: str, sudut: int, arah: int = 0, akhiran: str = "") -> str:
    """Mis. ``P_"D,15,long"``; pada sudut 0 hanya ada komponen melintang."""
    bagian = [dasar, str(sudut)]
    if sudut:
        bagian.append(("lat", "long")[arah])
    if akhiran:
        bagian.append(akhiran)
    huruf, _, indeks = ",".join(bagian).partition("_")
    return f'{huruf}_"{indeks}"'


ARAH = ("melintang", "memanjang")


# ---------------------------------------------------------------------------
# Data masukan
# ---------------------------------------------------------------------------
def _data_input(lb: Lembar, p: Proyek) -> None:
    ba = p.beban_angin
    d = data_angin()
    a = teks_angka
    hulu = d["tabel_28"][ba.kondisi_hulu]
    info = info_komponen(ba)
    lb.bab("Data Input")
    lb.data(
        "Kecepatan angin",
        [
            ("Kondisi permukaan hulu", "", LABEL_KONDISI_HULU[ba.kondisi_hulu], ""),
            ("Kecepatan gesekan angin (Tabel 28)", "V_0", a(float(hulu["v0_kmh"])), "km/jam"),
            (
                "Panjang gesekan di hulu (Tabel 28)",
                "Z_0",
                f"{a(float(hulu['z0_mm']))} mm = {a(float(hulu['z0_mm']) / 1000)}",
                "m",
            ),
            ("Kecepatan angin rencana dasar", "V_B", a(ba.v_b_kmh), "km/jam"),
            ("Kecepatan angin pada elevasi 10 m", "V_10", a(ba.v_10), "km/jam"),
            ("Elevasi struktur dari muka tanah atau air", "Z", a(ba.z_m), "m"),
        ],
    )
    lb.syarat(
        f'$"{a(float(d["vb_min_kmh"]))}" <= V_B = {n(ba.v_b_kmh)} <= '
        f'"{a(float(d["vb_maks_kmh"]))}"$ #u("km/jam")',
        float(d["vb_min_kmh"]) <= ba.v_b_kmh <= float(d["vb_maks_kmh"]),
    )

    struktur = [("Komponen bangunan atas (Tabel 29)", "", teks_bebas(info["nama"]), "")]
    if p.aktif("EWS") or p.aktif("EWK"):
        struktur.append(("Gaya total minimum (Ps.9.6.1.1)", 'w_"min"', a(minimum_kn_m(ba)), "kN/m"))
        if ba.sumber_tinggi == "penampang":
            struktur += [
                ("Tinggi penampang $h$", "", "dari model, per ujung elemen", ""),
                ("Tinggi barrier dan railing di atas lantai", "h_t", a(ba.tinggi_tambahan_m), "m"),
            ]
        if ba.tinggi_m and p.aktif("EWS"):
            nama_h = (
                "Tinggi bidang angin elemen tanpa penampang"
                if ba.sumber_tinggi == "penampang"
                else "Tinggi bidang angin, termasuk lantai dan railing"
            )
            struktur.append((nama_h, "H", a(ba.tinggi_m), "m"))
    daftar_sudut = ", ".join(f"{s}°" for s in ba.sudut_dipakai) or "belum dipilih"
    struktur.append(("Sudut serang yang ditinjau", "", daftar_sudut, ""))
    lb.data("Struktur atas", struktur)

    if p.aktif("EWK"):
        konstruksi = [
            ("Periode ulang rencana", "R", a(ba.periode_ulang_rencana_tahun), "tahun"),
            ("Periode ulang konstruksi", "R_K", a(ba.periode_ulang_konstruksi_tahun), "tahun"),
        ]
        if ba.sumber_tinggi == "penampang":
            konstruksi.append(
                ("Tinggi di atas lantai", 'h_"t,K"', a(ba.tinggi_tambahan_konstruksi_m), "m")
            )
        if h_k := ba.tinggi_konstruksi_m or ba.tinggi_m:
            konstruksi.append(("Tinggi bidang angin (isian manual)", "H_K", a(h_k), "m"))
        lb.data("Tahap konstruksi", konstruksi)


# ---------------------------------------------------------------------------
# Kecepatan dan tekanan
# ---------------------------------------------------------------------------
def _kecepatan(lb: Lembar, ba: BebanAngin) -> None:
    d = data_angin()
    lb.bab("Kecepatan Angin Rencana")
    v_dz = kecepatan_rencana(ba)
    batas = teks_angka(float(d["z_batas_m"]))
    acuan = f"{SNI_1725} Ps.9.6.1"
    if ba.z_m <= float(d["z_batas_m"]):
        lb.tulis(
            f'$Z = {n(ba.z_m)}$ #u("m") $<= "{batas}"$ #u("m"), sehingga kecepatan angin tidak '
            "dikoreksi terhadap elevasi.",
            "",
        )
        lb.hitung(
            "Kecepatan angin rencana",
            'V_"DZ"',
            "V_10",
            n(ba.v_10),
            v_dz,
            "km/jam",
            acuan=acuan,
            desimal=3,
        )
        return
    hulu = d["tabel_28"][ba.kondisi_hulu]
    lb.tulis(
        f'$Z = {n(ba.z_m)}$ #u("m") $> "{batas}"$ #u("m"), sehingga kecepatan angin dikoreksi '
        "terhadap elevasi dan kekasaran permukaan hulu.",
        "",
    )
    lb.hitung(
        "Kecepatan angin rencana",
        'V_"DZ"',
        '"2,5" dot V_0 dot (V_10 / V_B) dot ln(Z / Z_0)',
        f"{n(2.5)} dot {n(float(hulu['v0_kmh']))} dot ({n(ba.v_10)} / {n(ba.v_b_kmh)}) "
        f"dot ln({n(ba.z_m)} / {n(float(hulu['z0_mm']) / 1000)})",
        v_dz,
        "km/jam",
        acuan=f"{SNI_1725} Ps.9.6.1 Pers.37",
        desimal=3,
    )


def _sudut_hitung(ba: BebanAngin) -> list[int]:
    """Sudut yang tekanannya ditulis; sudut 0 selalu ada karena menentukan minimum."""
    return sorted({0, *ba.sudut_dipakai})


def _tekanan(lb: Lembar, ba: BebanAngin) -> None:
    a = teks_angka
    info = info_komponen(ba)
    lb.bab("Tekanan Angin Rencana")
    if info.get("skala_dari_tekan"):
        lb.tulis(
            "Tabel 30 tidak memuat permukaan datar. Rasio tiap sudut diambil dari kolom gelagar "
            f"dikali {a(float(info['tekan_mpa']))} / "
            f"{a(float(data_angin()[info['tabel_30']][0][0]))}.",
            "",
        )
    elif info.get("hisap_mpa"):
        lb.tulis(
            f"Tekanan sudut serang 0° adalah tekan {a(float(info['tekan_mpa']))} MPa ditambah "
            f"hisap {a(float(info['hisap_mpa']))} MPa.",
            "",
        )
    lb.subjudul(f"Tekanan angin dasar $P_B$ ({SNI_1725} Tabel 29 dan 30)")
    baris = []
    for s in _sudut_hitung(ba):
        lat, long = pb_sudut(ba, s)
        baris.append([f"{s}°", a(lat), a(long), a(lat * 1000, 4), a(long * 1000, 4)])
    lb.tabel(
        [
            "Sudut serang",
            "Melintang (MPa)",
            "Memanjang (MPa)",
            "Melintang (kPa)",
            "Memanjang (kPa)",
        ],
        baris,
        "(1fr, 1fr, 1fr, 1fr, 1fr)",
        utuh=True,
        kiri=1,
    )
    v_dz = kecepatan_rencana(ba)
    for s in _sudut_hitung(ba):
        for i, pb in enumerate(pb_sudut(ba, s)):
            if i and not s:
                continue
            nama = f"Tekanan angin rencana sudut {s}°" + (f", {ARAH[i]}" if s else "")
            lb.hitung(
                nama,
                _simbol("P_D", s, i),
                f'{_simbol("P_B", s, i)} dot (V_"DZ" / V_B)^2',
                f"{n(pb * 1000, 4)} dot ({n(v_dz, 3)} / {n(ba.v_b_kmh)})^2",
                tekanan_rencana(pb, v_dz, ba.v_b_kmh) * 1000,
                "kPa",
                acuan=f"{SNI_1725} Ps.9.6.1.1 Pers.38",
                desimal=4,
            )


# ---------------------------------------------------------------------------
# Beban garis pada struktur (EWS dan EWK)
# ---------------------------------------------------------------------------
def _nama_titik(t: Titik) -> str:
    besar = "terbesar" if t.indeks == "maks" else "terkecil"
    return f"H {besar}: elemen {t.elemen.id} ujung {'IJ'[t.ujung]}"


def _tinggi(lb: Lembar, ba: BebanAngin, t: Titik, kode: str) -> str:
    """Tulis asal H dan kembalikan simbolnya."""
    akhiran = ",".join(x for x in ("K" if kode == "EWK" else "", t.indeks) if x)
    simbol = f'H_"{akhiran}"' if akhiran else "H"
    tambahan = ba.tinggi_tambahan_konstruksi_m if kode == "EWK" else ba.tinggi_tambahan_m
    if t.dari_penampang:
        simbol_t = 'h_"t,K"' if kode == "EWK" else "h_t"
        lb.hitung(
            "Tinggi bidang yang terkena angin",
            simbol,
            f"h + {simbol_t}",
            f"{n(t.h - tambahan, 4)} + {n(tambahan)}",
            t.h,
            "m",
            desimal=4,
        )
    else:
        lb.tulis(
            "#langkah[",
            f'Tinggi bidang yang terkena angin: ${simbol} = {n(t.h)}$ #u("m") (isian manual)',
            "]",
        )
    return simbol


def _beban_struktur(lb: Lembar, p: Proyek, kode: str) -> None:
    """Minimum dan beban garis tiap sudut pada setiap titik tinjau."""
    ba = p.beban_angin
    konstruksi = kode == "EWK"
    daftar = titik_tinjau(p, konstruksi)
    if not daftar:
        lb.catatan(
            "Tinggi bidang yang terkena angin belum tersedia, sehingga beban garisnya tidak "
            "dihitung."
        )
        return
    f = faktor_konstruksi(ba) if konstruksi else 1.0
    pd = "P_DK" if konstruksi else "P_D"
    hasil = hitung_angin(p)
    pd0 = tekanan_rencana(pb_sudut(ba, 0)[0], kecepatan_rencana(ba), ba.v_b_kmh) * 1000 * f
    w_min = minimum_kn_m(ba)
    for t in daftar:
        if t.indeks:
            lb.subjudul(f"Titik dengan {_nama_titik(t)}")
        simbol_h = _tinggi(lb, ba, t, kode)
        w0 = pd0 * t.h
        k = max(1.0, w_min / w0)
        akhiran = ",".join(x for x in ("K" if konstruksi else "", t.indeks) if x)
        simbol_k = f'k_"{akhiran}"' if akhiran else "k"
        dasar = f"{_simbol(pd, 0)} dot {simbol_h}"
        lb.hitung(
            "Faktor pembesar terhadap gaya minimum, ditentukan pada sudut 0° dan dipakai untuk "
            "semua sudut",
            simbol_k,
            f'max(1, w_"min" / ({dasar}))',
            f"max({n(1)}, {n(w_min)} / ({n(pd0, 4)} dot {n(t.h, 4)}))",
            k,
            acuan=f"{SNI_1725} Ps.9.6.1.1",
            desimal=4,
        )
        if k > 1:
            lb.tulis(
                "#langkah[",
                f'#tab ${dasar} = {n(w0, 3)} < w_"min" = {n(w_min)}$ #u("kN/m"), gaya minimum '
                f"menentukan {MINIMUM}",
                "]",
            )
        else:
            lb.syarat(f'${dasar} = {n(w0, 3)} >= w_"min" = {n(w_min)}$ #u("kN/m")', True)
        for s, h in hasil.items():
            beban = beban_ews_elemen(p, t.elemen, h, konstruksi)
            assert beban is not None
            for i, tekanan in enumerate((h.pd_lat, h.pd_long)):
                if i and not s:
                    continue
                lb.hitung(
                    f"Beban garis sudut {s}°" + (f", {ARAH[i]}" if s else ""),
                    _simbol(f"w_{kode}", s, i, t.indeks),
                    f"{simbol_k} dot {_simbol(pd, s, i)} dot {simbol_h}",
                    f"{n(k, 4)} dot {n(tekanan * 1000 * f, 4)} dot {n(t.h, 4)}",
                    beban[2 * i + t.ujung],
                    "kN/m",
                    desimal=3,
                )


def _ews(lb: Lembar, p: Proyek) -> None:
    lb.bab(NAMA["EWS"])
    lb.tulis(
        "Tekanan bekerja tegak lurus bidang struktur atas setinggi $H$, dengan resultan di titik "
        "berat bidang tersebut. Beban garis berlaku untuk seluruh lebar jembatan.",
        "",
    )
    _beban_struktur(lb, p, "EWS")


def _ewk(lb: Lembar, p: Proyek) -> None:
    ba = p.beban_angin
    f = faktor_konstruksi(ba)
    lb.bab(NAMA["EWK"])
    lb.tulis(
        "Besaran aksi sebanding dengan ln periode ulang. Karena tekanan sebanding dengan kuadrat "
        "kecepatan, tekanan rencana dikali kuadrat rasionya.",
        "",
    )
    lb.hitung(
        "Pengali tekanan tahap konstruksi",
        "f_K",
        "((ln R_K) / (ln R))^2",
        f"((ln({n(ba.periode_ulang_konstruksi_tahun)})) / "
        f"(ln({n(ba.periode_ulang_rencana_tahun)})))^2",
        f,
        acuan=f"{PBM} Ps.5.1.9",
        desimal=4,
    )
    v_dz = kecepatan_rencana(ba)
    for s in _sudut_hitung(ba):
        for i, pb in enumerate(pb_sudut(ba, s)):
            if i and not s:
                continue
            tekanan = tekanan_rencana(pb, v_dz, ba.v_b_kmh) * 1000
            lb.hitung(
                f"Tekanan tahap konstruksi sudut {s}°" + (f", {ARAH[i]}" if s else ""),
                _simbol("P_DK", s, i),
                f"f_K dot {_simbol('P_D', s, i)}",
                f"{n(f, 4)} dot {n(tekanan, 4)}",
                f * tekanan,
                "kPa",
                desimal=4,
            )
    _beban_struktur(lb, p, "EWK")


def _ewl(lb: Lembar, p: Proyek) -> None:
    a = teks_angka
    lb.bab(NAMA["EWL"])
    lb.tulis(
        f"Beban garis menerus menurut {SNI_1725} Ps.9.6.1.2 dan Tabel 31, bekerja "
        f"{a(p.beban_angin.ewl_eksentrisitas_m)} m di atas permukaan jalan. Besarnya tidak "
        "bergantung pada kecepatan angin dan tinggi struktur.",
        "",
    )
    lb.tabel(
        [
            "Sudut serang",
            '$w_"EWL"$ melintang (kN/m)',
            '$w_"EWL"$ memanjang (kN/m)',
        ],
        [[f"{s}°", a(h.ewl_lat, 2), a(h.ewl_long, 2)] for s, h in hitung_angin(p).items()],
        "(1fr, 1fr, 1fr)",
        utuh=True,
        kiri=1,
    )


# ---------------------------------------------------------------------------
# Tabel elemen dan gaya total
# ---------------------------------------------------------------------------
def _elemen(lb: Lembar, p: Proyek) -> None:
    """Tinggi dan beban di tiap ujung elemen, hanya bila H berasal dari penampang."""
    kode = [k for k in ("EWS", "EWK") if p.aktif(k)]
    if p.beban_angin.sumber_tinggi != "penampang" or not kode or not elemen_proyek(p):
        return
    lb.bab("Beban per Elemen")
    profil = profil_angin(p)
    if profil is not None:
        lb.gambar(
            svg_profil_angin(profil, ews="EWS" in kode),
            "Tinggi bidang angin dan beban garis melintang sudut serang 0° sepanjang jembatan.",
        )
    kolom = {
        "EWS": (("H_I (m)", 3), ("H_J (m)", 3), ("w_I (kN/m)", 3), ("w_J (kN/m)", 3)),
        "EWK": (
            ("H konstruksi I (m)", 3),
            ("H konstruksi J (m)", 3),
            ("EWK_I (kN/m)", 3),
            ("EWK_J (kN/m)", 3),
        ),
    }
    judul = {
        "EWS": ["$H_I$ (m)", "$H_J$ (m)", '$w_"EWS,I"$', '$w_"EWS,J"$'],
        "EWK": ['$H_"K,I"$ (m)', '$H_"K,J"$ (m)', '$w_"EWK,I"$', '$w_"EWK,J"$'],
    }
    baris = []
    for r in rekap_angin_elemen(p):
        sel = [str(r["No"]), str(r["Bentang"] or KOSONG)]
        for k in kode:
            for nama, desimal in kolom[k]:
                nilai = r.get(nama)
                sel.append(teks_angka(nilai, desimal) if isinstance(nilai, float) else KOSONG)
        baris.append(sel)
    lb.tulis(
        "Beban garis melintang sudut serang 0° (kN/m) di ujung I dan J, berubah linear di "
        "sepanjang elemen.",
    )
    kepala = ["Elemen", "Bentang", *(x for k in kode for x in judul[k])]
    lb.tabel(kepala, baris, "(" + ", ".join(["1fr"] * len(kepala)) + ")")


def _aktif(p: Proyek) -> list[str]:
    return [k for k in KODE_ANGIN if p.aktif(k)]


def _gaya_total(lb: Lembar, p: Proyek) -> None:
    ba = p.beban_angin
    a = teks_angka
    kode = _aktif(p)
    acuan = ba.sudut_dipakai[0]
    bentang = gaya_per_bentang(p, acuan)
    ada = [k for k in kode if any(k in g.gaya_kn for g in bentang)]
    if not ada:
        return
    lb.bab("Gaya Total")
    panjang = sum(g.panjang_m for g in bentang)

    def jumlah(sudut: int, k: str) -> tuple[float, float]:
        semua = [g.gaya_kn.get(k, (0.0, 0.0)) for g in gaya_per_bentang(p, sudut)]
        return sum(x[0] for x in semua), sum(x[1] for x in semua)

    sumber = "model" if elemen_proyek(p) else "Geometri"
    lb.tulis(
        f'Beban garis dijumlahkan sepanjang jembatan, $L = {n(panjang, 2)}$ #u("m") dari '
        f"{sumber}, untuk seluruh lebar jembatan. Nilai ini dapat dibandingkan dengan jumlah "
        "reaksi tumpuan pada arah yang sama.",
        "",
    )
    hasil = hitung_angin(p)[acuan]
    for k in ada:
        titik = titik_tinjau(p, k == "EWK") if k != "EWL" else []
        if k != "EWL" and len(titik) != 1:
            continue
        if k == "EWL":
            w = hasil.ewl_lat
            simbol_w = _simbol("w_EWL", acuan)
        else:
            beban = beban_ews_elemen(p, titik[0].elemen, hasil, k == "EWK")
            assert beban is not None
            w = beban[0]
            simbol_w = _simbol(f"w_{k}", acuan)
        total = jumlah(acuan, k)[0]
        # Elemen tanpa tinggi bidang angin tidak dibebani, jadi w L tidak berlaku.
        if abs(total - w * panjang) > 1e-6 * max(1.0, total):
            continue
        lb.hitung(
            f"Gaya melintang {k} sudut {acuan}°",
            _simbol(f"F_{k}", acuan),
            f"{simbol_w} dot L",
            f"{n(w, 3)} dot {n(panjang, 2)}",
            total,
            "kN",
            desimal=1,
        )
    lb.subjudul(f"Gaya melintang per bentang, sudut serang {acuan}° (kN)")
    baris = [
        [
            f"Bentang {g.bentang}" if g.bentang else "Belum dipetakan",
            a(g.panjang_m, 2),
            *(a(g.gaya_kn[k][0], 1) if k in g.gaya_kn else KOSONG for k in ada),
        ]
        for g in bentang
    ]
    baris.append(["Jumlah", a(panjang, 2), *(a(jumlah(acuan, k)[0], 1) for k in ada)])
    lb.tabel(
        ["Bentang", "Panjang (m)", *ada],
        baris,
        "(" + ", ".join(["1fr"] * (2 + len(ada))) + ")",
        (len(baris) - 1,),
        utuh=len(baris) <= 20,
        kiri=1,
    )
    if len(ba.sudut_dipakai) < 2 and not acuan:
        return
    lb.subjudul("Gaya total seluruh jembatan per sudut serang (kN)")
    lb.tabel(
        ["Sudut serang", *(f"{k} {arah}" for k in ada for arah in ARAH)],
        [[f"{s}°", *(a(x, 1) for k in ada for x in jumlah(s, k))] for s in ba.sudut_dipakai],
        "(" + ", ".join(["1fr"] * (1 + 2 * len(ada))) + ")",
        utuh=True,
        kiri=1,
    )


# ---------------------------------------------------------------------------
# Rekapitulasi
# ---------------------------------------------------------------------------
def _rekap(lb: Lembar, p: Proyek) -> None:
    ba = p.beban_angin
    a = teks_angka
    kode = _aktif(p)
    lb.bab("Rekapitulasi")
    per_sudut = {int(str(r["Sudut (deg)"])): r for r in rekap_angin(p)}
    tersedia = {
        "EWL": True,
        "EWS": bool(titik_tinjau(p)),
        "EWK": bool(titik_tinjau(p, konstruksi=True)),
    }

    def nilai(sudut: int, k: str, arah: int) -> float | None:
        x = per_sudut[sudut].get(f"{k} {('lateral', 'longitudinal')[arah]} (kN/m)")
        return x if tersedia[k] and isinstance(x, float) else None

    def sel(x: float | None) -> str:
        return KOSONG if x is None else a(x, 3)

    terbesar = any(len(titik_tinjau(p, k == "EWK")) > 1 for k in kode if k != "EWL")
    lb.subjudul("Beban garis nominal (kN/m)" + (", nilai terbesar" if terbesar else ""))
    kepala = ["Sudut serang", *(f"{k} {arah}" for k in kode for arah in ARAH)]
    lb.tabel(
        kepala,
        [[f"{s}°", *(sel(nilai(s, k, i)) for k in kode for i in (0, 1))] for s in ba.sudut_dipakai],
        "(" + ", ".join(["1fr"] * len(kepala)) + ")",
        utuh=True,
        kiri=1,
    )

    varian = {k: {v.kunci: v for v in varian_angin(p, k)} for k in kode}
    semua = {kunci: v for k in kode for kunci, v in varian[k].items()}
    urut = sorted(semua.values(), key=lambda v: (v.sudut, v.sisi != "P", v.memanjang != "P"))
    if urut:
        lb.subjudul("Varian load case (kN/m), bertanda sesuai arah angin")
        baris = []
        for v in urut:
            isi = []
            for k in kode:
                for i, tanda in enumerate((v.tanda_lateral, v.tanda_memanjang)):
                    x = nilai(v.sudut, k, i) if v.kunci in varian[k] else None
                    isi.append(sel(None if x is None else x * tanda))
            baris.append([v.kunci, *isi])
        lb.tabel(
            ["Varian", *kepala[1:]],
            baris,
            "(" + ", ".join(["1fr"] * len(kepala)) + ")",
            kiri=1,
        )
        lb.tulis(
            "Huruf pertama menunjukkan sisi melintang (P positif, N negatif), diikuti sudut "
            "serang dan arah memanjang. Varian yang sama pada tiap beban bekerja bersamaan.",
            "",
        )
    _terfaktor(lb, p, kode, nilai)


def _terfaktor(
    lb: Lembar,
    p: Proyek,
    kode: list[str],
    nilai: Callable[[int, str, int], float | None],
) -> None:
    """Faktor beban dan beban melintang terfaktor pada kombinasi yang aktif."""
    a = teks_angka
    acuan = p.beban_angin.sudut_dipakai[0]
    faktor: dict[str, dict[str, Faktor]] = {}
    for kombinasi in kombinasi_dipakai(p):
        ctx = Konteks(
            kombinasi=kombinasi,
            keadaan_batas=sni_data.kombinasi_dasar()[kombinasi]["keadaan_batas"],
        )
        ada = {k: x for k in kode if (x := resolve(k, ctx, p)) is not None and x.nilai}
        if ada:
            faktor[kombinasi] = ada
    dipakai = [k for k in kode if any(k in f for f in faktor.values())]
    if dipakai:
        baris = []
        for kombinasi, f in faktor.items():
            nama = teks_bebas(sni_data.kombinasi_dasar()[kombinasi]["nama"])
            if any(x.override for x in f.values()):
                nama += " \\*"
            isi = []
            for k in dipakai:
                w = nilai(acuan, k, 0)
                isi.append(a(f[k].nilai) if k in f else KOSONG)
                isi.append(a(f[k].nilai * w, 3) if k in f and w is not None else KOSONG)
            baris.append([kombinasi, nama, *isi])
        lb.subjudul(f"Beban melintang terfaktor, sudut serang {acuan}° (kN/m)")
        kolom = [x for k in dipakai for x in (f'$gamma_"{k}"$', f"$gamma$ × {k}")]
        lb.tabel(["Kode", "Kombinasi", *kolom], baris, "(auto, 1fr" + ", auto" * len(kolom) + ")")
        if any(x.override for f in faktor.values() for x in f.values()):
            lb.tulis("\\* memakai faktor yang diubah di halaman Faktor Beban.", "")
    if "EWK" in kode and "EWK" not in dipakai:
        lb.tulis(
            "EWK hanya dipakai kombinasi masa konstruksi, yang belum ditinjau di halaman Faktor "
            "Beban.",
            "",
        )


# ---------------------------------------------------------------------------
# Lembar lengkap
# ---------------------------------------------------------------------------
def susun_lembar(p: Proyek) -> Lembar:
    """Badan lembar hitung Beban Angin; ``p`` adalah proyek efektif sesuai modenya."""
    ba = p.beban_angin
    kode = _aktif(p)
    lb = Lembar()
    lb.tulis(
        f"= Beban Angin pada Struktur Atas \u2014 {teks_bebas(p.meta.nama_proyek or 'Proyek')}", ""
    )
    lb.tulis(
        "Perhitungan beban angin per meter panjang jembatan"
        + (f" untuk {', '.join(SEBUTAN[k] for k in kode)}" if kode else "")
        + f", mengacu pada {SNI_1725} Pasal 9.6"
        + (f" dan {PBM} Pasal 5.1.9" if "EWK" in kode else "")
        + ". Nilai pada langkah hitungan adalah beban nominal, belum dikalikan faktor beban.",
        "",
    )
    daftar = titik_tinjau(p)
    g = p.geometri
    v_dz = kecepatan_rencana(ba)
    lb.gambar(
        svg_angin(
            g.lebar_bersih_m + 2 * max(0.0, g.lebar_trotoar_m),
            daftar[0].h if daftar else None,
            ba.tinggi_tambahan_m if daftar and daftar[0].dari_penampang else None,
            ba.z_m,
            tekanan_rencana(pb_sudut(ba, 0)[0], v_dz, ba.v_b_kmh) * 1000 if "EWS" in kode else None,
            float(data_angin()["tabel_31_kendaraan"][0][0]) if "EWL" in kode else None,
            ba.ewl_eksentrisitas_m,
        ),
        "Beban angin pada struktur atas dan kendaraan"
        + (" (digambar pada H terbesar)." if len(daftar) > 1 else "."),
    )
    _data_input(lb, p)
    _kecepatan(lb, ba)
    _tekanan(lb, ba)
    if not kode:
        lb.catatan("Tidak ada beban angin yang aktif.")
    elif not ba.sudut_dipakai:
        lb.catatan("Belum ada sudut serang yang dipilih, sehingga beban garis tidak dihitung.")
    else:
        for k, tulis in (("EWS", _ews), ("EWL", _ewl), ("EWK", _ewk)):
            if k in kode:
                tulis(lb, p)
        _elemen(lb, p)
        _gaya_total(lb, p)
        _rekap(lb, p)
    lb.penutup(p)
    return lb


def sumber_lembar_angin(p: Proyek) -> str:
    """Berkas Typst lembar hitung Beban Angin."""
    return sumber_lembar(p, "Beban Angin pada Struktur Atas", susun_lembar(p))
