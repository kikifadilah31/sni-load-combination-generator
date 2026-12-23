"""Lembar hitung (calculation sheet) Beban Lalu Lintas: D, T, rem, sentrifugal, pejalan kaki.

Nilai akhir selalu diambil dari :mod:`core.loads.lane_d` dan :mod:`core.loads.lalu_lintas`;
modul ini hanya menuliskan jalannya hitungan dengan penyusun bersama :mod:`report.lembar`.

Mode hitung menulis kelima beban, seperti halamannya. Mode MIDAS hanya menulis beban yang
load case-nya aktif. Langkah lengkap ditulis untuk pola dengan panjang terbeban terbesar dan
terkecil; seluruh pola ada di tabel.
"""

from __future__ import annotations

from core import sni_data
from core.combos import daftar_pola_proyek
from core.label import LABEL_RADIUS_PENENTU, LABEL_SUMBER_PANJANG
from core.loads import lalu_lintas as ll
from core.loads.alinemen import format_sta, kelengkungan
from core.loads.lane_d import (
    GayaSentrifugalBentang,
    HasilPola,
    baris_tabel_11,
    faktor_kepadatan_lajur,
    fbd,
    fbd_truk,
    gaya_sentrifugal_per_bentang,
    hitung_proyek,
    jumlah_lajur_proyek,
    jumlah_lajur_rem,
    jumlah_lajur_tr,
    keterangan_lajur,
    lebar_lajur_m,
    p_bgt_dasar,
    panjang_bentang_dipakai,
    panjang_ekuivalen,
)
from core.mode import mode_hitung
from core.models import Proyek, SegmenAlinemen
from report.geometri_svg import svg_potongan_melintang
from report.lalu_lintas_svg import svg_pola, svg_truk
from report.lembar import (
    SNI_1725,
    Lembar,
    faktor_kombinasi,
    kutip,
    n,
    sumber_lembar,
    teks_angka,
    teks_bebas,
)

KOSONG = "\u2014"
#: Simbol gaya yang namanya sama dengan kode bebannya.
S_TT, S_TB, S_TR = '"TT"', '"TB"', '"TR"'
KODE_LALU_LINTAS = ("TD", "TT", "TB", "TR", "TP")
SEBUTAN = {
    "TD": 'beban lajur "D" (TD)',
    "TT": 'beban truk "T" (TT)',
    "TB": "gaya rem (TB)",
    "TR": "gaya sentrifugal (TR)",
    "TP": "beban pejalan kaki (TP)",
}


def kode_ditulis(p: Proyek) -> list[str]:
    """Mode hitung: semua beban, seperti halamannya. Mode MIDAS: load case yang aktif."""
    return [k for k in KODE_LALU_LINTAS if mode_hitung(p) or p.aktif(k)]


def pola_tinjau(hasil: list[HasilPola]) -> list[HasilPola]:
    """Pola dengan panjang terbeban terbesar dan terkecil; satu pola bila sama panjang."""
    besar = max(hasil, key=lambda h: h.l_terbeban_m)
    kecil = min(hasil, key=lambda h: h.l_terbeban_m)
    return [besar] if besar.l_terbeban_m - kecil.l_terbeban_m < 1e-9 else [besar, kecil]


def _s(simbol: str, *indeks: object) -> str:
    """Simbol berindeks teks, mis. ``w_"BTR,101"``."""
    return f'{simbol}_"{",".join(str(i) for i in indeks)}"'


def _judul_pola(lb: Lembar, h: HasilPola, tinjau: list[HasilPola]) -> None:
    sebab = ""
    if len(tinjau) > 1:
        sebab = f", $L$ {'terbesar' if h is tinjau[0] else 'terkecil'}"
    bentang = " + ".join(str(b) for b in h.bentang_terbeban)
    lb.subjudul(f"Pola {h.pola} (bentang {bentang}{sebab})")


def _lebar_b(p: Proyek) -> float:
    return p.beban_td.lebar_terbeban_m or p.geometri.lebar_terbeban_m


def _bentang(h: HasilPola) -> str:
    return " ".join(str(b) for b in h.bentang_terbeban)


# ---------------------------------------------------------------------------
# Data masukan, lajur rencana, dan FBD
# ---------------------------------------------------------------------------
def _data_input(lb: Lembar, p: Proyek, kode: list[str]) -> None:
    a = teks_angka
    g = p.geometri
    lb.bab("Data Input")
    isian = [
        (
            "Panjang bentang",
            "",
            " + ".join(a(x) for x in g.bentang_m)
            + (f" = {a(sum(g.bentang_m))}" if g.n_bentang > 1 else ""),
            "m",
        ),
        ("Tipe struktur", "", teks_bebas(g.tipe), ""),
        ("Lebar bersih jalur lalu lintas", "w", a(g.lebar_bersih_m), "m"),
        ("Median", "", "ada" if g.median else "tidak ada", ""),
    ]
    if "TD" in kode:
        isian.append(("Lebar terbeban", "B", a(_lebar_b(p)), "m"))
    if "TP" in kode:
        isian.append(("Lebar trotoar per sisi", 'b_"tr"', a(g.lebar_trotoar_m), "m"))
    lb.data("Geometri", isian)
    dipakai = panjang_bentang_dipakai(p)
    if p.beban_td.elemen_model:
        sumber = LABEL_SUMBER_PANJANG[p.beban_td.sumber_panjang_bentang]
        lb.data(
            "Panjang bentang untuk $L$",
            [
                ("Sumber", "", teks_bebas(sumber), ""),
                ("Panjang", "", " + ".join(a(x) for x in dipakai), "m"),
            ],
        )
    if "TR" in kode and p.alinemen.segmen:
        lb.data(
            "Gaya sentrifugal",
            [
                ("Kecepatan rencana", "v", a(p.beban_tr.kecepatan_kmh), "km/jam"),
                (
                    "STA awal jembatan",
                    "",
                    teks_bebas(format_sta(p.alinemen.sta_awal_jembatan_m)),
                    "",
                ),
                (
                    "Jari-jari penentu",
                    "",
                    teks_bebas(LABEL_RADIUS_PENENTU[p.beban_tr.radius_penentu]),
                    "",
                ),
            ],
        )
        lb.subjudul("Alinemen horizontal")

        def jari(r: float | None) -> str:
            return "lurus" if r is None else a(r)

        lb.tabel(
            ["Segmen", "Tipe", "STA awal", "STA akhir", "R awal (m)", "R akhir (m)", "Arah"],
            [
                [
                    str(i),
                    s.tipe,
                    teks_bebas(format_sta(s.sta_awal_m)),
                    teks_bebas(format_sta(s.sta_akhir_m)),
                    jari(s.r_awal_m),
                    jari(s.r_akhir_m),
                    s.arah if s.r_awal_m or s.r_akhir_m else KOSONG,
                ]
                for i, s in enumerate(p.alinemen.segmen, start=1)
            ],
            "(auto, 1fr, 1fr, 1fr, 1fr, 1fr, 1fr)",
        )


def _lajur_rencana(lb: Lembar, p: Proyek) -> None:
    g = p.geometri
    jumlah = jumlah_lajur_proyek(p)
    lb.bab("Lajur Lalu Lintas Rencana")
    baris = baris_tabel_11(g.lebar_bersih_m, g.median)
    if baris is None:
        batas = f'$w = {n(g.lebar_bersih_m)}$ #u("m") di bawah rentang tabel, dipakai'
    else:
        bawah = f"{n(float(baris['min']) / 1000)} <= "
        # Tabel dengan median memiliki celah antarbaris; batas atas hanya ditulis bila berlaku.
        maks = baris["maks"]
        atas = ""
        if maks is not None and g.lebar_bersih_m * 1000 < float(maks):
            atas = f" < {n(float(maks) / 1000)}"
        batas = f'${bawah}w = {n(g.lebar_bersih_m)}{atas}$ #u("m"),'
    dari_tabel = 1 if baris is None else int(baris["n"])
    lb.tulis(
        "#langkah[",
        f"Jumlah lajur dari lebar bersih, tipe {keterangan_lajur(g.lebar_bersih_m, g.median)}:\\",
        f"#custom-eq({kutip(f'[{SNI_1725} Tabel 11]')}, [{batas} $n_L = {n(dari_tabel)}$])",
        "]",
    )
    if g.jumlah_lajur_override:
        lb.tulis(f"Jumlah lajur ditetapkan sendiri di halaman Geometri: $n_L = {n(jumlah)}$.", "")
    lb.tulis(
        f"Faktor kepadatan lajur $m$ (Tabel 14) adalah {teks_angka(faktor_kepadatan_lajur(1))} "
        f"untuk satu lajur terbeban dan {teks_angka(faktor_kepadatan_lajur(2))} untuk dua lajur "
        "atau lebih.",
        "",
    )


def _fbd(lb: Lembar, p: Proyek) -> None:
    g = p.geometri
    c = sni_data.sni()["fbd"]
    bawah, atas = float(c["le_bawah_m"]), float(c["le_atas_m"])
    v_bawah, v_atas = (float(c[k]) / 100 for k in ("nilai_bawah_persen", "nilai_atas_persen"))
    le = panjang_ekuivalen(g.bentang_m, g.tipe)
    acuan = f"{SNI_1725} Ps.8.6"
    lb.bab("Faktor Beban Dinamis")
    if g.tipe == "sederhana" or g.n_bentang == 1:
        lb.hitung(
            "Panjang bentang ekuivalen, bentang sederhana",
            "L_E",
            'L_"maks"',
            n(max(g.bentang_m)),
            le,
            "m",
            acuan=acuan,
            desimal=3,
        )
    else:
        rata = sum(g.bentang_m) / g.n_bentang
        lb.hitung(
            "Panjang bentang rata-rata",
            'L_"av"',
            "(sum L_i) / n_b",
            f"{n(sum(g.bentang_m))} / {n(g.n_bentang)}",
            rata,
            "m",
            desimal=3,
        )
        lb.hitung(
            "Panjang bentang ekuivalen, bentang menerus",
            "L_E",
            'sqrt(L_"av" dot L_"maks")',
            f"sqrt({n(rata, 3)} dot {n(max(g.bentang_m))})",
            le,
            "m",
            acuan=acuan,
            desimal=3,
        )
    if bawah < le < atas:
        lb.hitung(
            f'Faktor beban dinamis untuk BGT, ${n(bawah)} < L_E < {n(atas)}$ #u("m")',
            '"FBD"',
            f"{n(v_bawah)} - {n(v_bawah - v_atas)} dot (L_E - {n(bawah)}) / {n(atas - bawah)}",
            f"{n(v_bawah)} - {n(v_bawah - v_atas)} dot ({n(le, 3)} - {n(bawah)}) "
            f"/ {n(atas - bawah)}",
            fbd(le),
            acuan=acuan,
            desimal=4,
        )
    else:
        syarat = f"L_E <= {n(bawah)}" if le <= bawah else f"L_E >= {n(atas)}"
        lb.tulis(
            "#langkah[",
            "Faktor beban dinamis untuk BGT:\\",
            f'#custom-eq({kutip(f"[{acuan}]")}, [${syarat}$ #u("m"), $"FBD" = {n(fbd(le))}$])',
            "]",
        )


# ---------------------------------------------------------------------------
# Beban lajur "D"
# ---------------------------------------------------------------------------
def _intensitas(lb: Lembar, h: HasilPola) -> None:
    """Intensitas BTR satu pola; dipakai beban lajur dan gaya rem."""
    c = sni_data.sni()["beban_lajur_d"]["btr"]
    q0, batas = float(c["q_kpa_dasar"]), float(c["l_batas_m"])
    acuan = f"{SNI_1725} Ps.8.3.1"
    if h.l_terbeban_m <= batas:
        lb.hitung(
            f'Intensitas BTR, $L = {n(h.l_terbeban_m)} <= {n(batas)}$ #u("m")',
            _s("q", h.pola),
            "q_0",
            n(q0),
            h.q_kpa,
            "kPa",
            acuan=acuan,
            desimal=4,
        )
        return
    ka, kb = float(c["koef_a"]), float(c["koef_b"])
    lb.hitung(
        f'Intensitas BTR, $L = {n(h.l_terbeban_m)} > {n(batas)}$ #u("m")',
        _s("q", h.pola),
        f"{n(q0)} dot ({n(ka)} + {n(kb)} / L)",
        f"{n(q0)} dot ({n(ka)} + {n(kb)} / {n(h.l_terbeban_m)})",
        h.q_kpa,
        "kPa",
        acuan=acuan,
        desimal=4,
    )


def _lajur_d(lb: Lembar, p: Proyek, hasil: list[HasilPola]) -> None:
    a = teks_angka
    b = _lebar_b(p)
    h0 = hasil[0]
    lb.bab('Beban Lajur "D" (TD)')
    lb.tulis(
        "BTR dan BGT bekerja bersamaan pada bentang terbeban, dan nilainya untuk seluruh lebar "
        "terbeban $B$. $L$ adalah total panjang bentang yang terbeban pada pola itu, bukan "
        "panjang total jembatan. Tools menempatkan satu BGT di tiap bentang terbeban.",
        "",
    )
    lb.gambar(
        svg_pola(p.geometri.bentang_m, hasil, p.beban_td.posisi_bgt_rasio),
        "Pola pembebanan yang ditinjau.",
    )
    lb.hitung(
        "Beban garis terpusat (BGT), sama untuk semua pola",
        'P_"BGT"',
        'p dot B dot (1 + "FBD")',
        f"{n(p_bgt_dasar())} dot {n(b)} dot (1 + {n(h0.fbd, 4)})",
        h0.p_bgt_kn,
        "kN",
        acuan=f"{SNI_1725} Ps.8.3.1 dan 8.6",
        desimal=2,
    )
    tinjau = pola_tinjau(hasil)
    for h in tinjau:
        _judul_pola(lb, h, tinjau)
        _intensitas(lb, h)
        lb.hitung(
            "Beban garis BTR",
            _s("w", "BTR", h.pola),
            f"{_s('q', h.pola)} dot B",
            f"{n(h.q_kpa, 4)} dot {n(b)}",
            h.w_btr_kn_per_m,
            "kN/m",
            desimal=3,
        )
        lb.hitung(
            "Jumlah BTR pada bentang terbeban",
            _s("W", "BTR", h.pola),
            f"{_s('w', 'BTR', h.pola)} dot L",
            f"{n(h.w_btr_kn_per_m, 3)} dot {n(h.l_terbeban_m)}",
            h.w_btr_kn_per_m * h.l_terbeban_m,
            "kN",
            desimal=1,
        )
    lb.subjudul("Seluruh pola pembebanan")
    lb.tabel(
        [
            "Pola",
            "Bentang",
            "$L$ (m)",
            "$q$ (kPa)",
            '$w_"BTR"$ (kN/m)',
            '$W_"BTR"$ (kN)',
            '$P_"BGT"$ (kN)',
            '$sum P_"BGT"$ (kN)',
        ],
        [
            [
                h.pola,
                _bentang(h),
                a(h.l_terbeban_m),
                a(h.q_kpa, 4),
                a(h.w_btr_kn_per_m, 3),
                a(h.w_btr_kn_per_m * h.l_terbeban_m, 1),
                a(h.p_bgt_kn, 2),
                a(h.p_bgt_kn * len(h.bentang_terbeban), 1),
            ]
            for h in hasil
        ],
        "(auto, auto, 0.7fr, 0.9fr, 1.3fr, 1fr, 1fr, 1fr)",
        utuh=len(hasil) <= 20,
    )


# ---------------------------------------------------------------------------
# Truk "T"
# ---------------------------------------------------------------------------
def _truk(lb: Lembar, p: Proyek) -> None:
    a = teks_angka
    d = sni_data.sni()["beban_truk_t"]
    gandar = ll.gandar_truk()
    k = 1.0 + fbd_truk()
    berat = ll.berat_truk_kn()
    lb.bab('Beban Truk "T" (TT)')
    jarak = d["jarak_tengah_belakang_m"]
    lb.gambar(
        svg_truk(
            gandar,
            float(d["jarak_depan_tengah_m"]),
            (float(jarak[0]), float(jarak[1])),
            float(d["jarak_roda_melintang_m"]),
        ),
        'Beban gandar truk "T".',
    )
    lb.tulis(teks_bebas(ll.CATATAN_TRUK), "")
    lb.tulis(f'$"FBD" = {n(fbd_truk())}$ untuk truk "T" ({SNI_1725} Ps.8.6).', "")
    kelompok: dict[tuple[float, tuple[float, float]], list[str]] = {}
    for g in gandar:
        kelompok.setdefault((g.berat_kn, g.kontak_mm), []).append(g.nama.lower())
    for g in gandar:
        nama = kelompok.pop((g.berat_kn, g.kontak_mm), None)
        if nama is None:
            continue
        indeks = nama[0]
        lb.hitung(
            f"Beban satu roda, gandar {' dan '.join(nama)}",
            _s("P", "roda", indeks),
            'P_"gandar" / 2 dot (1 + "FBD")',
            f"{n(g.berat_kn)} / 2 dot (1 + {n(fbd_truk())})",
            g.roda_kn * k,
            "kN",
            acuan=f"{SNI_1725} Ps.8.4.1",
            desimal=3,
        )
        melintang, memanjang = (x / 1000 for x in g.kontak_mm)
        lb.hitung(
            f"Tekanan pada bidang kontak {a(g.kontak_mm[0])} × {a(g.kontak_mm[1])} mm",
            _s("p", "kontak", indeks),
            f"{_s('P', 'roda', indeks)} / (b dot l)",
            f"{n(g.roda_kn * k, 3)} / ({n(melintang)} dot {n(memanjang)})",
            g.tekanan_kpa * k,
            "kPa",
            desimal=1,
        )
    jumlah = jumlah_lajur_proyek(p)
    for banyak in sorted({1, jumlah}):
        m = faktor_kepadatan_lajur(banyak)
        lb.hitung(
            f"Jumlah beban truk, {banyak} lajur terbeban",
            _s(S_TT, banyak),
            'n dot m dot W_"truk" dot (1 + "FBD")',
            f"{n(banyak)} dot {n(m)} dot {n(berat)} dot (1 + {n(fbd_truk())})",
            banyak * m * berat * k,
            "kN",
            acuan=f"{SNI_1725} Ps.8.4.3",
            desimal=1,
        )
    lb.subjudul("Satu truk di tiap lajur terbeban")
    lb.tabel(
        [
            "Lajur terbeban $n$",
            "$m$",
            "$n$ × $m$",
            "Truk (kN)",
            "Truk + FBD (kN)",
            "Gandar belakang + FBD (kN)",
        ],
        [
            [
                str(r["Lajur terbeban"]),
                *(
                    a(float(str(r[x])))
                    for x in (
                        "m",
                        "n x m",
                        "Truk (kN)",
                        "Truk + FBD (kN)",
                        "Gandar belakang + FBD (kN)",
                    )
                ),
            ]
            for r in ll.rekap_truk_lajur(p)
        ],
        "(1fr, 1fr, 1fr, 1fr, 1fr, 1.4fr)",
        utuh=True,
        kiri=1,
    )


# ---------------------------------------------------------------------------
# Gaya rem
# ---------------------------------------------------------------------------
def _sumber_lajur(isian: int | None, jumlah: int, otomatis: str) -> str:
    asal = "isian manual" if isian is not None else otomatis
    return f"$n = {n(jumlah)}$ lajur ({asal}), $m = {n(faktor_kepadatan_lajur(jumlah))}$."


def _rem(lb: Lembar, p: Proyek, hasil: list[HasilPola], q_tertulis: bool) -> None:
    a = teks_angka
    c = sni_data.sni()["gaya_rem"]
    truk = float(c["berat_truk_kn"])
    f_truk, f_btr = float(c["persen_gandar_truk"]) / 100, float(c["persen_truk_btr"]) / 100
    bl = lebar_lajur_m()
    lajur = jumlah_lajur_rem(p)
    lb.bab("Gaya Rem (TB)")
    lb.tulis(
        f"Per lajur diambil yang terbesar dari {a(f_truk * 100)} % berat gandar truk dan "
        f"{a(f_btr * 100)} % berat truk ditambah BTR satu lajur selebar {a(bl)} m. Gaya bekerja "
        f"horizontal memanjang jembatan, {a(float(c['tinggi_di_atas_jalan_m']))} m di atas "
        "permukaan jalan.",
        "",
    )
    lb.tulis(
        "Lajur berisi lalu lintas searah: "
        + _sumber_lajur(
            p.beban_tb.jumlah_lajur_searah, lajur, "setengah $n_L$, dibulatkan ke atas"
        ),
        "",
    )
    lb.hitung(
        "Kriteria berat truk",
        _s(S_TB, "truk"),
        f'{n(f_truk)} dot W_"truk"',
        f"{n(f_truk)} dot {n(truk)}",
        f_truk * truk,
        "kN",
        acuan=f"{SNI_1725} Ps.8.7",
        desimal=2,
    )
    tinjau = pola_tinjau(hasil)
    for h in tinjau:
        _judul_pola(lb, h, tinjau)
        if not q_tertulis:
            _intensitas(lb, h)
        q = _s("q", h.pola)
        dari_btr = f_btr * (truk + h.q_kpa * bl * h.l_terbeban_m)
        lb.hitung(
            "Kriteria truk ditambah BTR satu lajur",
            _s(S_TB, "BTR", h.pola),
            f'{n(f_btr)} dot (W_"truk" + {q} dot b_L dot L)',
            f"{n(f_btr)} dot ({n(truk)} + {n(h.q_kpa, 4)} dot {n(bl)} dot {n(h.l_terbeban_m)})",
            dari_btr,
            "kN",
            acuan=f"{SNI_1725} Ps.8.7",
            desimal=2,
        )
        lb.hitung(
            f"Gaya rem per lajur, ditentukan {h.tb_kriteria}",
            _s(S_TB, "lajur", h.pola),
            f"max({_s(S_TB, 'truk')}, {_s(S_TB, 'BTR', h.pola)})",
            f"max({n(f_truk * truk, 2)}, {n(dari_btr, 2)})",
            h.tb_lajur_kn,
            "kN",
            desimal=2,
        )
        lb.hitung(
            "Gaya rem seluruh lajur searah",
            _s(S_TB, h.pola),
            f"n dot m dot {_s(S_TB, 'lajur', h.pola)}",
            f"{n(h.n_lajur_rem)} dot {n(h.faktor_lajur_rem)} dot {n(h.tb_lajur_kn, 2)}",
            h.tb_total_kn,
            "kN",
            desimal=2,
        )
        lb.hitung(
            "Bila disebar merata sepanjang bentang terbeban",
            _s("w", "TB", h.pola),
            f"{_s(S_TB, h.pola)} / L",
            f"{n(h.tb_total_kn, 2)} / {n(h.l_pembagi_tb_m)}",
            h.tb_total_kn / h.l_pembagi_tb_m,
            "kN/m",
            desimal=4,
        )
    lb.subjudul("Seluruh pola pembebanan")
    lb.tabel(
        [
            "Pola",
            "Bentang",
            "$L$ (m)",
            "Per lajur (kN)",
            "Kriteria",
            "TB (kN)",
            '$w_"TB"$ (kN/m)',
            "TB tiap bentang (kN)",
        ],
        [
            [
                h.pola,
                _bentang(h),
                a(h.l_terbeban_m),
                a(h.tb_lajur_kn, 2),
                teks_bebas(h.tb_kriteria),
                a(h.tb_total_kn, 2),
                a(h.tb_total_kn / h.l_pembagi_tb_m, 4),
                " / ".join(a(x, 1) for _b, x in ll.rem_per_bentang(h)),
            ]
            for h in hasil
        ],
        "(auto, auto, auto, auto, auto, auto, auto, 1fr)",
        utuh=len(hasil) <= 20,
    )


# ---------------------------------------------------------------------------
# Gaya sentrifugal
# ---------------------------------------------------------------------------
def _segmen_di(p: Proyek, g: GayaSentrifugalBentang) -> tuple[int, SegmenAlinemen] | None:
    """Segmen alinemen yang memberi jari-jari penentu ``g``."""
    assert g.r_m is not None and g.sta_r_m is not None
    for i, s in enumerate(p.alinemen.segmen, start=1):
        if (
            s.sta_awal_m - 1e-6 <= g.sta_r_m <= s.sta_akhir_m + 1e-6
            and abs(kelengkungan(s, g.sta_r_m) * g.r_m - 1) < 1e-6
        ):
            return i, s
    return None


def _jari_jari(lb: Lembar, p: Proyek, g: GayaSentrifugalBentang, simbol: str) -> None:
    """Asal jari-jari penentu: langsung dari segmen, atau interpolasi di dalam spiral."""
    assert g.r_m is not None and g.sta_r_m is not None
    asal = _segmen_di(p, g)
    sta = teks_bebas(format_sta(g.sta_r_m))
    nama = f"Jari-jari penentu di STA {sta}"
    if asal is not None:
        i, s = asal
        nama += f", segmen {i} ({s.tipe})"
        tepi = [r for r in (s.r_awal_m, s.r_akhir_m) if r is not None]
        if not any(abs(r / g.r_m - 1) < 1e-9 for r in tepi):

            def kappa(r: float | None) -> str:
                return n(0) if r is None else f"1 / {n(r)}"

            awal, akhir = kappa(s.r_awal_m), kappa(s.r_akhir_m)
            panjang = s.sta_akhir_m - s.sta_awal_m
            lb.hitung(
                f"{nama}, kelengkungan berubah linier sepanjang spiral",
                simbol,
                "1 / (kappa_1 + (kappa_2 - kappa_1) dot x / L_s)",
                f"1 / ({awal} + ({akhir} - {awal}) dot {n(g.sta_r_m - s.sta_awal_m, 3)} "
                f"/ {n(panjang, 3)})",
                g.r_m,
                "m",
                desimal=2,
            )
            return
    lb.tulis("#langkah[", f'{nama}: ${simbol} = {n(g.r_m, 2)}$ #u("m")', "]")


def _sentrifugal(lb: Lembar, p: Proyek, hasil: list[HasilPola]) -> None:
    a = teks_angka
    c = sni_data.sni()["gaya_sentrifugal"]
    berat, grav = float(c["berat_truk_kn"]), float(c["g_mps2"])
    f = float(c["f_selain_fatik"])
    lb.bab("Gaya Sentrifugal (TR)")
    if not p.alinemen.segmen:
        lb.tulis("Alinemen belum diisi: jembatan dianggap lurus dan gaya sentrifugal nol.", "")
        return
    gaya = {b: g for b, g in gaya_sentrifugal_per_bentang(p).items() if g.c > 0}
    if not gaya:
        lb.tulis("Tidak ada bentang yang melengkung, sehingga gaya sentrifugal nol.", "")
        return
    tr = p.beban_tr
    lajur = jumlah_lajur_tr(p)
    m = faktor_kepadatan_lajur(lajur)
    lb.tulis(
        "Satu truk per lajur untuk tiap lengkung, disebar merata sepanjang lengkung yang ada di "
        "jembatan. Gaya bekerja horizontal menjauhi pusat lengkung, "
        f"{a(float(c['tinggi_di_atas_jalan_m']))} m di atas permukaan jalan.",
        "",
    )
    lb.tulis(
        "Lajur terbeban: "
        + _sumber_lajur(tr.jumlah_lajur, lajur, "semua lajur rencana, kedua arah lalu lintas"),
        "",
    )
    lb.hitung(
        "Kecepatan rencana dalam m/detik",
        "v",
        'v_"km/jam" / "3,6"',
        f"{n(tr.kecepatan_kmh)} / {n(3.6)}",
        tr.kecepatan_kmh / 3.6,
        "m/detik",
        desimal=4,
    )
    kelompok: dict[tuple[float, float, float], list[GayaSentrifugalBentang]] = {}
    for g in gaya.values():
        kunci = (round(g.r_m or 0, 6), round(g.sta_r_m or 0, 6), round(g.l_lengkung_m, 6))
        kelompok.setdefault(kunci, []).append(g)
    for i, milik in enumerate(kelompok.values(), start=1):
        g = milik[0]
        assert g.r_m is not None
        daftar = ", ".join(str(x.bentang) for x in milik)
        lb.subjudul(f"Lengkung pada bentang {daftar}")
        _jari_jari(lb, p, g, _s("R", "l", i))
        lb.hitung(
            "Koefisien gaya sentrifugal, $f = 4\\/3$ untuk keadaan batas selain fatik",
            _s("C", i),
            f"f dot v^2 / (g dot {_s('R', 'l', i)})",
            f"4 / 3 dot {n(tr.kecepatan_kmh / 3.6, 4)}^2 / ({n(grav)} dot {n(g.r_m, 2)})",
            g.c,
            acuan=f"{SNI_1725} Ps.8.8",
            desimal=5,
        )
        total = lajur * m * g.tr_lajur_kn
        lb.hitung(
            "Gaya sentrifugal seluruh lajur",
            _s(S_TR, i),
            f'n dot m dot {_s("C", i)} dot W_"truk"',
            f"{n(lajur)} dot {n(m)} dot {n(g.c, 5)} dot {n(berat)}",
            total,
            "kN",
            desimal=2,
        )
        lb.hitung(
            f'Beban merata sepanjang lengkung, $L_l = {n(g.l_lengkung_m)}$ #u("m")',
            _s("w", "TR", i),
            f"{_s(S_TR, i)} / L_l",
            f"{n(total, 2)} / {n(g.l_lengkung_m)}",
            total / g.l_lengkung_m if g.l_lengkung_m else 0.0,
            "kN/m",
            desimal=4,
        )
    assert abs(f - 4 / 3) < 1e-9
    h0 = hasil[0]
    lb.subjudul("Bagian tiap bentang")
    lb.tabel(
        [
            "Bentang",
            "$R_l$ (m)",
            "$C$",
            "Panjang lengkung di bentang (m)",
            "TR di bentang (kN)",
            "Arah gaya",
        ],
        [
            [
                str(b),
                a(g.r_m or 0, 2),
                a(g.c, 5),
                a(g.l_lengkung_bentang_m, 2),
                a(h0.tr_bekerja_kn(g), 2),
                "kanan" if g.arah == "kiri" else "kiri",
            ]
            for b, g in gaya.items()
        ],
        "(1fr, 1fr, 1fr, 1.6fr, 1.2fr, 1fr)",
        utuh=len(gaya) <= 20,
        kiri=1,
    )
    lb.subjudul("Seluruh pola pembebanan")
    lb.tabel(
        ["Pola", "Bentang melengkung yang terbeban", "TR (kN)"],
        [
            [
                h.pola,
                " ".join(str(g.bentang) for g in h.tr_bentang) or KOSONG,
                a(h.tr_total_kn, 2),
            ]
            for h in hasil
        ],
        "(auto, 1fr, auto)",
        utuh=len(hasil) <= 20,
    )


# ---------------------------------------------------------------------------
# Pejalan kaki
# ---------------------------------------------------------------------------
def _pejalan(lb: Lembar, p: Proyek, hasil: list[HasilPola]) -> None:
    c = sni_data.sni()["beban_pejalan_kaki"]
    b = p.geometri.lebar_trotoar_m
    q = ll.q_pejalan(b)
    lb.bab("Beban Pejalan Kaki (TP)")
    if q <= 0:
        lb.tulis(teks_bebas(ll.keterangan_pejalan(p)), "")
        return
    batas = float(c["lebar_batas_mm"]) / 1000
    lb.tulis(
        f'$b_"tr" = {n(b)}$ #u("m") $> {n(batas)}$ #u("m"), sehingga beban pejalan kaki '
        f'ditinjau dengan $q_"TP" = {n(q)}$ #u("kPa"). {ll.CATATAN_PEJALAN}',
        "",
    )
    lb.hitung(
        "Beban garis per sisi trotoar",
        'w_"TP"',
        'q_"TP" dot b_"tr"',
        f"{n(q)} dot {n(b)}",
        q * b,
        "kN/m",
        acuan=f"{SNI_1725} Ps.8.9",
        desimal=3,
    )
    h = pola_tinjau(hasil)[0]
    lb.hitung(
        f"Jumlah kedua sisi pada pola {h.pola}",
        _s("W", "TP", h.pola),
        '2 dot w_"TP" dot L',
        f"2 dot {n(q * b, 3)} dot {n(h.l_terbeban_m)}",
        2 * q * b * h.l_terbeban_m,
        "kN",
        desimal=1,
    )


# ---------------------------------------------------------------------------
# Rekapitulasi
# ---------------------------------------------------------------------------
Kolom = tuple[str, str, list[float]]


def _kolom(p: Proyek, kode: list[str], hasil: list[HasilPola]) -> list[Kolom]:
    """(kode beban, judul, nilai nominal tiap pola) untuk seluruh lebar jembatan."""
    kolom: list[Kolom] = []
    if "TD" in kode:
        kolom.append(("TD", '$w_"BTR"$ (kN/m)', [h.w_btr_kn_per_m for h in hasil]))
        kolom.append(("TD", '$P_"BGT"$ (kN)', [h.p_bgt_kn for h in hasil]))
    if "TB" in kode:
        kolom.append(("TB", "TB (kN)", [h.tb_total_kn for h in hasil]))
    if "TR" in kode and any(h.tr_bentang for h in hasil):
        kolom.append(("TR", "TR (kN)", [h.tr_total_kn for h in hasil]))
    q = ll.q_pejalan(p.geometri.lebar_trotoar_m)
    if "TP" in kode and q > 0:
        w = 2 * q * p.geometri.lebar_trotoar_m
        kolom.append(("TP", '$w_"TP"$ dua sisi (kN/m)', [w for _ in hasil]))
    return kolom


def _rekap(lb: Lembar, p: Proyek, kode: list[str], hasil: list[HasilPola]) -> None:
    a = teks_angka
    kolom = _kolom(p, kode, hasil)
    lb.bab("Rekapitulasi")
    if kolom:
        lb.subjudul("Beban nominal seluruh lebar jembatan")
        lb.tabel(
            ["Pola", "Bentang", "$L$ (m)", *(judul for _k, judul, _v in kolom)],
            [
                [h.pola, _bentang(h), a(h.l_terbeban_m), *(a(v[i], 2) for _k, _j, v in kolom)]
                for i, h in enumerate(hasil)
            ],
            "(auto, auto, 0.6fr"
            + "".join(", 1.2fr" if "kN/m" in judul else ", 1fr" for _k, judul, _v in kolom)
            + ")",
            utuh=len(hasil) <= 20,
        )
        garis = p.beban_td.jumlah_garis_girder
        if garis > 1:
            lb.tulis(
                f"Di model MIDAS, nilai tersebut dibagi rata ke {garis} garis girder.",
                "",
            )
    dipakai = [k for k in kode if p.aktif(k)]
    faktor = faktor_kombinasi(p, dipakai)
    ada = [k for k in dipakai if any(k in f for f in faktor.values())]
    if not ada:
        lb.tulis("Tidak ada kombinasi aktif yang memakai beban lalu lintas.", "")
        return
    override = any(x.override for f in faktor.values() for x in f.values())
    lb.subjudul("Faktor beban pada kombinasi yang aktif")
    lb.tabel(
        ["Kode", "Kombinasi", *(f'$gamma_"{k}"$' for k in ada)],
        [
            [
                kombinasi,
                teks_bebas(sni_data.kombinasi_dasar()[kombinasi]["nama"])
                + (" \\*" if any(x.override for x in f.values()) else ""),
                *(a(f[k].nilai) if k in f else KOSONG for k in ada),
            ]
            for kombinasi, f in faktor.items()
        ],
        "(auto, 1fr" + ", auto" * len(ada) + ")",
        utuh=len(faktor) <= 20,
    )
    if override:
        lb.tulis("\\* memakai faktor yang diubah di halaman Faktor Beban.", "")
    if "TR" in ada and p.alinemen.segmen and any(k.startswith("FT") for k in faktor):
        lb.tulis(
            f'$gamma_"TR"$ fatik sudah dikoreksi untuk $f = {n(1)}$ ({SNI_1725} Ps.8.8), karena TR '
            "nominal dihitung dengan $f = 4\\/3$.",
            "",
        )
    kolom = [x for x in kolom if x[0] in ada]
    if not kolom:
        return
    h = pola_tinjau(hasil)[0]
    i = hasil.index(h)
    lb.subjudul(f"Beban terfaktor pola {h.pola}, seluruh lebar jembatan")
    lb.tabel(
        ["Kode", *(judul for _k, judul, _v in kolom)],
        [
            [kombinasi, *(a(f[k].nilai * v[i], 2) if k in f else KOSONG for k, _j, v in kolom)]
            for kombinasi, f in faktor.items()
            if any(k in f for k, _j, _v in kolom)
        ],
        "(" + ", ".join(["1fr"] * (1 + len(kolom))) + ")",
        utuh=len(faktor) <= 20,
        kiri=1,
    )


# ---------------------------------------------------------------------------
# Lembar lengkap
# ---------------------------------------------------------------------------
def susun_lembar(p: Proyek) -> Lembar:
    """Badan lembar hitung Beban Lalu Lintas; ``p`` adalah proyek efektif sesuai modenya."""
    kode = kode_ditulis(p)
    g = p.geometri
    hasil = hitung_proyek(p, daftar_pola_proyek(p))
    lb = Lembar()
    lb.tulis(f"= Beban Lalu Lintas \u2014 {teks_bebas(p.meta.nama_proyek or 'Proyek')}", "")
    lb.tulis(
        "Perhitungan beban lalu lintas jembatan"
        + (f" untuk {', '.join(teks_bebas(SEBUTAN[k]) for k in kode)}" if kode else "")
        + f", mengacu pada {SNI_1725} Pasal 8. Nilai pada langkah hitungan adalah beban nominal "
        "untuk seluruh lebar jembatan, belum dikalikan faktor beban. Momen, geser, dan reaksi "
        "tidak dihitung.",
        "",
    )
    lb.gambar(
        svg_potongan_melintang(
            g.model_copy(update={"lebar_terbeban_m": _lebar_b(p)}),
            jumlah_lajur_proyek(p),
            keterangan_lajur(g.lebar_bersih_m, g.median),
            override=bool(g.jumlah_lajur_override),
        ),
        "Potongan melintang lantai jembatan.",
    )
    _data_input(lb, p, kode)
    if not kode:
        lb.catatan("Tidak ada beban lalu lintas yang aktif.")
        lb.penutup(p)
        return lb
    _lajur_rencana(lb, p)
    if "TD" in kode:
        _fbd(lb, p)
        _lajur_d(lb, p, hasil)
    if "TT" in kode:
        _truk(lb, p)
    if "TB" in kode:
        _rem(lb, p, hasil, q_tertulis="TD" in kode)
    if "TR" in kode:
        _sentrifugal(lb, p, hasil)
    if "TP" in kode:
        _pejalan(lb, p, hasil)
    _rekap(lb, p, kode, hasil)
    lb.penutup(p)
    return lb


def sumber_lembar_lalu_lintas(p: Proyek) -> str:
    """Berkas Typst lembar hitung Beban Lalu Lintas."""
    return sumber_lembar(p, "Beban Lalu Lintas", susun_lembar(p))
