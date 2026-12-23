"""Lembar hitung (calculation sheet) Beban Gempa: spektrum, faktor R, dan arah gempa.

Nilai akhir selalu diambil dari :mod:`core.loads.spektrum`, :mod:`core.seismic`, dan
:mod:`core.factors`; modul ini hanya menuliskan jalannya hitungan dengan penyusun bersama
:mod:`report.lembar`.

Tools tidak menerima periode getar T dan berat W_t (keduanya hasil analisis struktur),
sehingga lembar ini berhenti pada koefisien gaya ``C_sm / R`` terhadap W_t.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from core import sni_data
from core.combos import dimensi_aktif, kombinasi_dipakai, target_konstruksi
from core.factors import Konteks, resolve
from core.loads.spektrum import (
    KelasSitusSpesifik,
    ParameterSpektrum,
    data_spektrum,
    parameter_spektrum,
    pembagi_konstruksi,
    rasio_vertikal_konstruksi,
)
from core.models import GempaTarget, Proyek, SpektrumSNI2833
from core.seismic import rasio_ortogonal, varian_gempa
from report.gempa_svg import svg_arah_gempa, svg_spektrum
from report.lembar import (
    PBM_2025,
    SNI_2833,
    Lembar,
    kutip,
    n,
    sumber_lembar,
    teks_angka,
    teks_bebas,
)

KOSONG = "\u2014"
SEBUTAN = {
    "EQ": "gempa rencana (EQ)",
    "EQV": "gempa vertikal ekivalen (EQV)",
    "EQK": "gempa saat konstruksi (EQK)",
    "EQKZ": "gempa vertikal saat konstruksi (EQK_Z)",
}
KODE_GEMPA = tuple(SEBUTAN)
#: Pengali R saat konstruksi terbesar yang diizinkan, untuk pilar.
PENGALI_R_MAKS = 1.5
#: Kolom target per tabel agar tetap muat selebar halaman.
TARGET_PER_TABEL = 3
PERIODE_TABEL = (0.0, 0.2, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0)


def _indeks(simbol: str, i: int) -> str:
    """Simbol bernomor target, mis. ``gamma_"dom,2"``."""
    return f'{simbol},{i}"'


def daftar_target(p: Proyek) -> list[GempaTarget]:
    """Target aktif; tanpa target kombinasi memakai R = 1 seperti di :mod:`core.combos`."""
    return p.gempa.target_aktif or [GempaTarget(nama="STR", R=1.0)]


def _parameter(sp: SpektrumSNI2833) -> tuple[ParameterSpektrum | None, str]:
    """Parameter spektrum, atau alasan spektrumnya tidak dapat dihitung."""
    if not sp.aktif:
        return None, (
            "Respons spektra nonaktif di halaman Gempa, sehingga koefisien respons gempa tidak "
            "dihitung di lembar ini."
        )
    try:
        par = parameter_spektrum(sp)
    except KelasSitusSpesifik as exc:
        return None, str(exc)
    if not (sp.pga and sp.ss and sp.s1):
        return None, "PGA, Ss, atau S1 masih 0, sehingga respons spektra tidak dihitung."
    return par, ""


# ---------------------------------------------------------------------------
# Data masukan
# ---------------------------------------------------------------------------
def _data_input(lb: Lembar, p: Proyek) -> None:
    a = teks_angka
    g = p.gempa
    sp = g.spektrum
    lb.bab("Data Input")
    if sp.aktif:
        kelas = f"{sp.kelas_situs} - {data_spektrum()['kelas_situs'][sp.kelas_situs]}"
        lb.data(
            "Bahaya gempa (peta gempa 7 % dalam 75 tahun)",
            [
                ("Percepatan puncak batuan dasar", '"PGA"', a(sp.pga), "g"),
                ("Respons spektra percepatan 0,2 detik", "S_s", a(sp.ss), "g"),
                ("Respons spektra percepatan 1 detik", "S_1", a(sp.s1), "g"),
                ("Kelas situs (Tabel 2)", "", teks_bebas(kelas), ""),
            ],
        )
    if p.aktif("EQ") or p.aktif("EQK"):
        lb.data(
            "Arah gempa",
            [
                ("Sudut serang", "theta", ", ".join(f"{a(s)}°" for s in g.sudut_deg), ""),
                ("Rasio ortogonal", "r", a(g.rasio_ortogonal), ""),
                (
                    "Tanda tiap sumbu dominan",
                    "",
                    "4 kombinasi (+ dan \u2212)" if g.ekspansi_tanda else "positif saja",
                    "",
                ),
            ],
        )
        target = daftar_target(p)
        ewk = p.aktif("EQK")
        lb.subjudul("Target desain")
        lb.tabel(
            [
                "Target",
                "Deskripsi",
                "$R$",
                "Rasio $r$",
                *(["$alpha_K$"] if ewk else []),
                "Beban permanen",
            ],
            [
                [
                    teks_bebas(t.nama),
                    teks_bebas(t.deskripsi or KOSONG),
                    a(t.R),
                    a(rasio_ortogonal(g, t)),
                    *([a(t.pengali_r_konstruksi)] if ewk else []),
                    teks_bebas(", ".join(sorted(p.permanen_target(t))) or KOSONG),
                ]
                for t in target
            ],
            "(auto, 1fr" + ", auto" * (3 + ewk) + ")",
            utuh=True,
        )


# ---------------------------------------------------------------------------
# Spektrum
# ---------------------------------------------------------------------------
def _faktor_situs(lb: Lembar, sp: SpektrumSNI2833, par: ParameterSpektrum) -> None:
    a = teks_angka
    d = data_spektrum()
    t3, t4 = d["tabel_3"], d["tabel_4"]
    baris3 = [float(x) for x in t3["nilai"][sp.kelas_situs]]
    baris4 = [float(x) for x in t4["nilai"][sp.kelas_situs]]
    lb.bab("Faktor Situs")
    lb.tulis(
        f"Faktor amplifikasi kelas situs {sp.kelas_situs} diinterpolasi linier dari Tabel 3 dan 4. "
        "Di luar rentang tabel dipakai nilai tepi.",
        "",
    )
    daftar = [
        ("periode nol", 'F_"PGA"', '"PGA"', sp.pga, t3["pga"], baris3, par.f_pga, "Tabel 3"),
        ("periode pendek", "F_a", "S_s", sp.ss, t3["ss"], baris3, par.f_a, "Tabel 3"),
        ("periode 1 detik", "F_v", "S_1", sp.s1, t4["s1"], baris4, par.f_v, "Tabel 4"),
    ]
    for nama, simbol, simbol_x, x, kolom, nilai, hasil, tabel in daftar:
        xs = [float(v) for v in kolom]
        judul = f"Faktor amplifikasi {nama}"
        acuan = f"{SNI_2833} {tabel}"
        if x <= xs[0] or x >= xs[-1]:
            tanda, tepi = ("<=", xs[0]) if x <= xs[0] else (">=", xs[-1])
            lb.tulis(
                "#langkah[",
                f"{judul}, ${simbol}$:\\",
                f"#custom-eq({kutip(f'[{acuan}]')}, [${simbol_x} = {n(x)} {tanda} {n(tepi)}$ "
                f'#u("g"), dipakai nilai tepi ${simbol} = {n(hasil)}$])',
                "]",
            )
            continue
        i = next(j for j in range(1, len(xs)) if x < xs[j])
        lb.hitung(
            f"{judul}, di antara ${simbol_x}$ {a(xs[i - 1])} g dan {a(xs[i])} g",
            simbol,
            f"F_1 + ({simbol_x} - x_1) / (x_2 - x_1) dot (F_2 - F_1)",
            f"{n(nilai[i - 1])} + ({n(x)} - {n(xs[i - 1])}) / ({n(xs[i])} - {n(xs[i - 1])}) "
            f"dot ({n(nilai[i])} - {n(nilai[i - 1])})",
            hasil,
            acuan=acuan,
            desimal=4,
        )


def _parameter_spektrum(lb: Lembar, sp: SpektrumSNI2833, par: ParameterSpektrum) -> None:
    lb.bab("Respons Spektra Rencana")
    acuan = f"{SNI_2833} Ps.5.4.1"
    for nama, simbol, rumus, f, s, hasil, pers in (
        (
            "Percepatan puncak di permukaan",
            "A_s",
            'F_"PGA" dot "PGA"',
            par.f_pga,
            sp.pga,
            par.a_s,
            8,
        ),
        ("Respons percepatan periode pendek", 'S_"DS"', "F_a dot S_s", par.f_a, sp.ss, par.s_ds, 9),
        (
            "Respons percepatan periode 1 detik",
            'S_"D1"',
            "F_v dot S_1",
            par.f_v,
            sp.s1,
            par.s_d1,
            10,
        ),
    ):
        lb.hitung(
            nama,
            simbol,
            rumus,
            f"{n(f, 4)} dot {n(s)}",
            hasil,
            "g",
            acuan=f"{acuan} Pers.{pers}",
            desimal=4,
        )
    lb.hitung(
        "Batas atas periode bagian datar",
        "T_s",
        'S_"D1" / S_"DS"',
        f"{n(par.s_d1, 4)} / {n(par.s_ds, 4)}",
        par.t_s,
        "detik",
        acuan=f"{SNI_2833} Ps.5.4.2",
        desimal=4,
    )
    rasio = float(data_spektrum()["rasio_t0"])
    lb.hitung(
        "Batas bawah periode bagian datar",
        "T_0",
        f"{n(rasio)} dot T_s",
        f"{n(rasio)} dot {n(par.t_s, 4)}",
        par.t_0,
        "detik",
        acuan=f"{SNI_2833} Ps.5.4.2",
        desimal=4,
    )
    lb.tulis(
        "#langkah[",
        f"#custom-eq({kutip(f'[{SNI_2833} Tabel 5]')}, "
        f'[Zona gempa dari $S_"D1" = {n(par.s_d1, 4)}$ #u("g"): *zona {par.zona}*])',
        "]",
    )


def _csm(lb: Lembar, p: Proyek, par: ParameterSpektrum) -> None:
    sp = p.gempa.spektrum
    eqk = p.aktif("EQK")
    lb.bab("Koefisien Respons Gempa Elastik")
    lb.gambar(
        svg_spektrum(sp, konstruksi=eqk, vertikal=eqk and p.aktif("EQKZ")),
        f"Respons spektra rencana kelas situs {sp.kelas_situs}.",
        "gbr-spektrum",
    )
    lb.tulis(
        '$C_"sm"$ bergantung pada periode getar $T$ dari analisis struktur. Ketiga cabang rumusnya '
        "dihitung pada periode contoh berikut.",
        "",
    )
    t_naik = par.t_0 / 2
    # Periode contoh bulat di cabang menurun: 1 detik, atau kelipatan 0,5 detik sesudah T_s.
    t_turun = max(1.0, (int(par.t_s / 0.5) + 1) * 0.5)
    lb.hitung(
        f'Cabang naik, $T < T_0$, pada $T = T_0 \\/ 2 = {n(t_naik, 4)}$ #u("detik")',
        'C_"sm,naik"',
        '(S_"DS" - A_s) dot T / T_0 + A_s',
        f"({n(par.s_ds, 4)} - {n(par.a_s, 4)}) dot {n(t_naik, 4)} / {n(par.t_0, 4)} "
        f"+ {n(par.a_s, 4)}",
        par.csm(t_naik),
        "g",
        acuan=f"{SNI_2833} Ps.5.4.2 Pers.11",
        desimal=4,
    )
    lb.tulis(
        "#langkah[",
        "Cabang datar, $T_0 <= T <= T_s$:\\",
        f"#custom-eq({kutip(f'[{SNI_2833} Ps.5.4.2]')}, "
        f'[$C_"sm,datar" = S_"DS" = {n(par.s_ds, 4)}$ #u("g")])',
        "]",
    )
    lb.hitung(
        f'Cabang turun, $T > T_s$, pada $T = {n(t_turun)}$ #u("detik")',
        'C_"sm,turun"',
        'S_"D1" / T',
        f"{n(par.s_d1, 4)} / {n(t_turun)}",
        par.csm(t_turun),
        "g",
        acuan=f"{SNI_2833} Ps.5.4.2 Pers.12",
        desimal=4,
    )


# ---------------------------------------------------------------------------
# Koefisien gaya dan arah
# ---------------------------------------------------------------------------
def _potong(target: Sequence[GempaTarget], banyak: int = TARGET_PER_TABEL) -> list[list[int]]:
    """Nomor target per tabel."""
    nomor = list(range(len(target)))
    return [nomor[i : i + banyak] for i in range(0, len(nomor), banyak)]


def _tabel_koefisien(
    lb: Lembar,
    sp: SpektrumSNI2833,
    par: ParameterSpektrum,
    target: Sequence[GempaTarget],
    judul: str,
    simbol: str,
    skala: float = 1.0,
) -> None:
    """Koefisien C_sm dan C_sm / R pada beberapa periode; T_0 dan T_s selalu ikut."""
    a = teks_angka
    patah = [t for t in (par.t_0, par.t_s) if t <= sp.t_maks]
    # Periode bulat yang tercetak sama dengan titik patah tidak ditulis dua kali.
    bulat = [t for t in PERIODE_TABEL if t <= sp.t_maks and all(abs(t - x) >= 0.001 for x in patah)]
    periode = sorted([*bulat, *patah])
    khusus = {par.t_0: " ($T_0$)", par.t_s: " ($T_s$)"}
    lb.subjudul(judul)
    for nomor in _potong(target, 5):
        kepala = ["$T$ (detik)", simbol, *(f"{teks_bebas(target[i].nama)} " for i in nomor)]
        lb.tabel(
            kepala,
            [
                [
                    a(t, 3) + khusus.get(t, ""),
                    a(par.csm(t) * skala, 4),
                    *(a(par.csm(t) * skala / target[i].R, 4) for i in nomor),
                ]
                for t in periode
            ],
            "(1.3fr" + ", 1fr" * (len(kepala) - 1) + ")",
            utuh=True,
            kiri=1,
        )


def _tabel_varian(lb: Lembar, p: Proyek, kode: str, target: Sequence[GempaTarget]) -> None:
    """Faktor E_X dan E_Y tiap varian arah, termasuk tandanya."""
    a = teks_angka
    g = p.gempa
    lc = p.load_cases[kode]
    semua = [varian_gempa(g, t, lc) for t in target]
    lb.subjudul("Faktor tiap varian arah gempa")
    for nomor in _potong(target):
        kepala = ["Varian", "Dominan"]
        for i in nomor:
            kepala += [f"{teks_bebas(target[i].nama)} $E_X$", f"{teks_bebas(target[i].nama)} $E_Y$"]
        baris = []
        for j, v in enumerate(semua[0]):
            sel = [v.token, f"{v.sumbu_dominan}, {a(v.sudut)}°"]
            for i in nomor:
                sel += [a(komp.faktor, 4) for komp in semua[i][j].komponen]
            baris.append(sel)
        lb.tabel(
            kepala,
            baris,
            "(auto, 1fr" + ", 1fr" * (2 * len(nomor)) + ")",
            utuh=len(baris) <= 24,
        )
    lb.tulis(
        "$E_X$ dan $E_Y$ adalah gaya gempa elastik pada arah $theta$ dan $theta + 90°$. Nama "
        "varian memuat sumbu dominan dan sudutnya"
        + (
            ", lalu tanda komponen dominan dan ortogonal (P positif, N negatif)."
            if g.ekspansi_tanda
            else "."
        ),
        "",
    )


def _arah(lb: Lembar, p: Proyek) -> None:
    """Denah dan aturan ortogonal, ditulis sekali sebelum faktor arah yang pertama."""
    lb.bab("Kombinasi Arah Gempa")
    lb.gambar(svg_arah_gempa(p.gempa.sudut_deg), "Arah gempa yang ditinjau pada denah jembatan.")
    lb.tulis(
        "Gaya penuh pada satu arah digabung dengan sebagian gaya pada arah tegak lurusnya, "
        f"bergantian untuk kedua sumbu ({SNI_2833} Ps.5.8 dan {PBM_2025} Ps.5.1.5(f)).",
        "",
    )


def _eq(lb: Lembar, p: Proyek, par: ParameterSpektrum | None) -> None:
    g = p.gempa
    target = daftar_target(p)
    lb.bab("Gaya Gempa Rencana (EQ)")
    lb.tulis(
        "#langkah[",
        "Gaya gempa horizontal adalah gaya elastik dibagi faktor modifikasi respons:\\",
        f'#custom-eq({kutip(f"[{SNI_2833} Ps.5.1 Pers.4]")}, $E_Q = C_"sm" / R dot W_t$)',
        "]",
        "$W_t$ adalah berat total struktur. Bila gaya gempa diambil dari analisis respons spektra, "
        '$C_"sm" W_t$ sudah termasuk di hasil analisisnya dan hanya perlu dikali $1\\/R$.',
        "",
    )
    if par is not None:
        _tabel_koefisien(
            lb,
            g.spektrum,
            par,
            target,
            'Koefisien gaya gempa $C_"sm" \\/ R$ tiap target (dikali $W_t$)',
            '$C_"sm"$ (g)',
        )
    _arah(lb, p)
    for i, t in enumerate(target, start=1):
        r = rasio_ortogonal(g, t)
        lb.subjudul(f"Target {teks_bebas(t.nama)}")
        lb.hitung(
            "Faktor arah dominan",
            _indeks('f_"dom', i),
            "1 / R",
            f"{n(1)} / {n(t.R)}",
            t.faktor_gempa,
            desimal=4,
        )
        khusus = " (rasio khusus target)" if t.rasio_ortogonal_khusus is not None else ""
        lb.hitung(
            f"Faktor arah ortogonal{khusus}",
            _indeks('f_"ort', i),
            "r / R",
            f"{n(r)} / {n(t.R)}",
            r * t.faktor_gempa,
            desimal=4,
        )
    _tabel_varian(lb, p, "EQ", target)


def _eqv(lb: Lembar, p: Proyek) -> None:
    varian = sni_data.info_beban("EQV")["varian"] or {}
    lb.bab("Gempa Vertikal Ekivalen (EQV)")
    lb.tulis(
        "#langkah[",
        "Beban statik pada bentang struktur atas yang ditinjau, ke bawah dan ke atas:\\",
        f"#custom-eq({kutip(f'[{PBM_2025} Ps.5.1.7.1(e)]')}, "
        '$E_v = plus.minus "0,25" dot ("MS" + "MA")$)',
        "]",
        "Faktor bebannya tidak dibagi $R$. Besarannya bergantung pada berat sendiri dan beban mati "
        "tambahan, jadi dihitung di luar tools ini.",
        "",
    )
    lc = p.load_cases["EQV"]
    for v in lc.varian:
        nama = teks_bebas(f"{lc.nama}_{v}")
        lb.tulis(f"- {nama}: {teks_bebas(str(varian.get(v, v)))}")


def _konstruksi(lb: Lembar, p: Proyek, par: ParameterSpektrum | None) -> None:
    g = p.gempa
    asli = daftar_target(p)
    target = [target_konstruksi(t) for t in asli]
    pembagi = pembagi_konstruksi()
    lb.bab("Gempa saat Konstruksi (EQK)")
    lb.tulis(
        f"Spektrum saat konstruksi adalah spektrum rencana dibagi {teks_angka(pembagi)}, untuk "
        "masa pelaksanaan kurang dari 5 tahun.",
        "",
    )
    if par is not None:
        lb.hitung(
            "Koefisien bagian datar saat konstruksi",
            'C_"sm,K"',
            f'C_"sm,datar" / {n(pembagi)}',
            f"{n(par.s_ds, 4)} / {n(pembagi)}",
            par.s_ds / pembagi,
            "g",
            acuan=f"{SNI_2833} Ps.5.12; {PBM_2025} Ps.5.1.7.2",
            desimal=4,
        )
    if not p.aktif("EQ"):
        _arah(lb, p)
    for i, (a_, t) in enumerate(zip(asli, target, strict=True), start=1):
        r = rasio_ortogonal(g, t)
        lb.subjudul(f"Target {teks_bebas(t.nama)}")
        lb.hitung(
            "Faktor arah dominan",
            _indeks('f_"K,dom', i),
            "1 / (R dot alpha_K)",
            f"{n(1)} / ({n(a_.R)} dot {n(a_.pengali_r_konstruksi)})",
            t.faktor_gempa,
            acuan=f"{PBM_2025} Ps.5.1.7.2",
            desimal=4,
        )
        lb.syarat(
            f"$alpha_K = {n(a_.pengali_r_konstruksi)} <= {n(PENGALI_R_MAKS)}$ "
            "(batas untuk pilar; sambungan dan box 1,0)",
            a_.pengali_r_konstruksi <= PENGALI_R_MAKS,
        )
        lb.hitung(
            "Faktor arah ortogonal",
            _indeks('f_"K,ort', i),
            "r / (R dot alpha_K)",
            f"{n(r)} / ({n(a_.R)} dot {n(a_.pengali_r_konstruksi)})",
            r * t.faktor_gempa,
            desimal=4,
        )
    if par is not None:
        _tabel_koefisien(
            lb,
            g.spektrum,
            par,
            target,
            'Koefisien gaya gempa $C_"sm,K" \\/ (R alpha_K)$ tiap target (dikali $W_t$)',
            '$C_"sm,K"$ (g)',
            1.0 / pembagi,
        )
    _tabel_varian(lb, p, "EQK", target)
    if p.aktif("EQKZ"):
        lb.subjudul("Gempa vertikal saat konstruksi (EQK_Z)")
        lb.tulis(
            "Spektrum vertikal adalah 2/3 spektrum horizontal saat konstruksi, tanpa dibagi $R$.",
            "",
        )
        if par is not None:
            rasio = rasio_vertikal_konstruksi()
            lb.hitung(
                "Koefisien vertikal bagian datar",
                'C_"sm,KV"',
                '2 / 3 dot C_"sm,K"',
                f"{n(2)} / {n(3)} dot {n(par.s_ds / pembagi, 4)}",
                rasio * par.s_ds / pembagi,
                "g",
                acuan=f"{PBM_2025} Ps.5.1.7.2",
                desimal=4,
            )


# ---------------------------------------------------------------------------
# Rekapitulasi
# ---------------------------------------------------------------------------
def faktor_kombinasi(
    p: Proyek,
) -> list[tuple[str, str, GempaTarget, float, float, float | None]]:
    """(kombinasi, kode, target, dominan, ortogonal, vertikal) yang dipakai kombinasi aktif."""
    hasil = []
    for kombinasi in kombinasi_dipakai(p):
        ctx = Konteks(
            kombinasi=kombinasi,
            keadaan_batas=sni_data.kombinasi_dasar()[kombinasi]["keadaan_batas"],
        )

        def faktor(kode: str, ctx: Konteks = ctx) -> float:
            f = resolve(kode, ctx, p) if p.aktif(kode) else None
            return f.nilai if f is not None else 0.0

        kode = next((k for k in ("EQ", "EQK") if faktor(k)), None)
        if kode is None:
            continue
        gamma = faktor(kode)
        vertikal = next((v for k in ("EQV", "EQKZ") if (v := faktor(k))), None)
        for t in dimensi_aktif(kombinasi, p, None).get("target", []):
            assert isinstance(t, GempaTarget)
            dom = gamma * t.faktor_gempa
            hasil.append((kombinasi, kode, t, dom, dom * rasio_ortogonal(p.gempa, t), vertikal))
    return hasil


def _rekap(lb: Lembar, p: Proyek, par: ParameterSpektrum | None) -> None:
    a = teks_angka
    lb.bab("Rekapitulasi")
    if par is not None:
        lb.subjudul("Parameter respons spektra")
        lb.tabel(
            ["Kelas situs", "$A_s$ (g)", '$S_"DS"$ (g)', '$S_"D1"$ (g)', "$T_0$", "$T_s$", "Zona"],
            [
                [
                    p.gempa.spektrum.kelas_situs,
                    *(a(x, 4) for x in (par.a_s, par.s_ds, par.s_d1, par.t_0, par.t_s)),
                    str(par.zona),
                ]
            ],
            "(" + ", ".join(["1fr"] * 7) + ")",
            utuh=True,
            kiri=1,
        )
    baris = faktor_kombinasi(p)
    if not baris:
        lb.tulis("Tidak ada kombinasi aktif yang memakai beban gempa horizontal.", "")
        return
    ada_vertikal = any(b[5] is not None for b in baris)
    lb.subjudul("Faktor beban gempa pada kombinasi yang aktif")
    lb.tabel(
        [
            "Kombinasi",
            "Target",
            "Beban",
            "$R$ dipakai",
            "Dominan",
            "Ortogonal",
            *(["Vertikal"] if ada_vertikal else []),
        ],
        [
            [
                kombinasi,
                teks_bebas(t.nama),
                kode,
                a(t.R),
                a(dom, 4),
                a(ort, 4),
                *([KOSONG if v is None else f"± {a(v)}"] if ada_vertikal else []),
            ]
            for kombinasi, kode, t, dom, ort, v in baris
        ],
        "(auto, 1fr" + ", auto" * (4 + ada_vertikal) + ")",
        utuh=len(baris) <= 20,
    )
    nama = {b[0]: str(sni_data.kombinasi_dasar()[b[0]]["nama"]) for b in baris}
    lb.tulis(
        ", ".join(f"{k} = {teks_bebas(v)}" for k, v in nama.items())
        + ". Faktor sudah termasuk $gamma$ kombinasi dan $1\\/R$, dan berlaku dengan tanda + dan "
        "\u2212 sesuai varian arahnya.",
        "",
    )


# ---------------------------------------------------------------------------
# Lembar lengkap
# ---------------------------------------------------------------------------
def susun_lembar(p: Proyek) -> Lembar:
    """Badan lembar hitung Beban Gempa; ``p`` adalah proyek efektif sesuai modenya."""
    kode = [k for k in KODE_GEMPA if p.aktif(k)]
    par, alasan = _parameter(p.gempa.spektrum)
    lb = Lembar()
    lb.tulis(f"= Beban Gempa \u2014 {teks_bebas(p.meta.nama_proyek or 'Proyek')}", "")
    lb.tulis(
        "Perhitungan beban gempa jembatan"
        + (f" untuk {', '.join(SEBUTAN[k] for k in kode)}" if kode else "")
        + f", mengacu pada {SNI_2833}"
        + (f" dan {PBM_2025}" if len(kode) > ("EQ" in kode) else "")
        + ". Hasilnya berupa koefisien dan faktor gaya gempa. Gaya dalam kN diperoleh dengan berat "
        "$W_t$ dan periode $T$ dari analisis struktur.",
        "",
    )
    _data_input(lb, p)
    if par is None:
        lb.bab("Respons Spektra Rencana")
        lb.tulis(teks_bebas(alasan), "")
    else:
        _faktor_situs(lb, p.gempa.spektrum, par)
        _parameter_spektrum(lb, p.gempa.spektrum, par)
        _csm(lb, p, par)
    bagian: list[tuple[str, Callable[[], None]]] = [
        ("EQ", lambda: _eq(lb, p, par)),
        ("EQV", lambda: _eqv(lb, p)),
        ("EQK", lambda: _konstruksi(lb, p, par)),
    ]
    for k, tulis in bagian:
        if k in kode:
            tulis()
    if "EQKZ" in kode and "EQK" not in kode:
        lb.catatan(
            "Gempa vertikal saat konstruksi tidak dipakai karena gempa horizontal saat konstruksi "
            "nonaktif."
        )
    if kode:
        _rekap(lb, p, par)
    else:
        lb.catatan("Tidak ada beban gempa yang aktif.")
    lb.penutup(p)
    return lb


def sumber_lembar_gempa(p: Proyek) -> str:
    """Berkas Typst lembar hitung Beban Gempa."""
    return sumber_lembar(p, "Beban Gempa", susun_lembar(p))
