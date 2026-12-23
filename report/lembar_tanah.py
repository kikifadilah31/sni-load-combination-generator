"""Lembar hitung (calculation sheet) Tekanan Tanah: sumber Typst dan PDF.

Berbeda dari laporan utama yang menabelkan hasil, lembar ini menulis setiap langkah:
rumus, substitusi angka, lalu hasil dengan rujukan pasalnya. Tata letaknya mengikuti
templat kft-calc (``typst/lembar_hitung.typ``).

Nilai akhir selalu diambil dari :mod:`core.loads.tanah`; modul ini hanya menuliskan
jalannya hitungan. Setiap substitusi juga dicatat di :attr:`Lembar.langkah` sehingga uji
dapat menghitung ulang teks yang tercetak dan mencocokkannya dengan hasil tersebut.

Berkas ``.typ`` yang dihasilkan berdiri sendiri: templat dan gambar SVG tertanam.
"""

from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from core.label import LABEL_BEBAN_HIDUP_TANAH, LABEL_METODE_LATERAL
from core.loads.tanah import (
    DELTA_GEOFOAM_DEG,
    NAMA_VARIAN,
    RASIO_LATERAL_GEOFOAM,
    HasilTanah,
    HasilVarian,
    Komponen,
    as_gempa,
    berat_tumit,
    data_tanah,
    delta_pasif,
    gamma_eq,
    hitung,
    sudut_resultan,
    tanah_efektif,
    tegangan_geofoam,
)
from core.models import Proyek, TekananTanah
from report.data_laporan import DISCLAIMER
from report.tanah_svg import svg_beban, svg_geometri

TEMPLAT_LEMBAR = Path(__file__).parent / "typst" / "lembar_hitung.typ"

SNI_1725 = "SNI 1725:2016"
SNI_2833 = "SNI 2833:2016"
NCHRP = "NCHRP Report 529"

JUDUL_VARIAN = {
    "A": "Tekanan Tanah Aktif (A)",
    "D": "Tekanan Tanah Diam (D)",
    "P": "Tekanan Tanah Pasif (P)",
    "V": "Beban Vertikal di Atas Tumit (V)",
    "AE": "Tekanan Tanah Aktif Akibat Gempa (EAE)",
}
#: Indeks simbol tiap komponen, mis. p_"tanah".
INDEKS = {
    "tanah": "tanah",
    "timbunan": "qs",
    "beban_hidup": "LL",
    "air": "air",
    "tanah_asli": "asli",
    "perkerasan": "perk",
}


# ---------------------------------------------------------------------------
# Penulisan angka dan teks Typst
# ---------------------------------------------------------------------------
def teks_angka(x: float, desimal: int | None = None) -> str:
    """Angka berkoma desimal; ``desimal=None`` menulis masukan apa adanya."""
    s = f"{x:.6g}" if desimal is None else f"{x:.{desimal}f}"
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace(".", ",").replace("-", "\u2212")


def n(x: float, desimal: int | None = None) -> str:
    """Angka di dalam mode matematika; bilangan negatif diberi kurung."""
    s = f'"{teks_angka(x, desimal)}"'
    return f"({s})" if s.startswith('"\u2212') else s


def sudut(x: float, desimal: int | None = None) -> str:
    """Sudut (derajat) di dalam mode matematika."""
    s = f'"{teks_angka(x, desimal)}°"'
    return f"({s})" if s.startswith('"\u2212') else s


def kutip(teks: str) -> str:
    """Teks bebas sebagai string Typst, aman dari karakter markup."""
    aman = teks.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{aman}"'


def _label(k: Komponen) -> str:
    """Label komponen dengan simbol sebagai rumus, bukan "q_s" harfiah."""
    return (
        k.label.replace("q_s", "$q_s$")
        .replace("ΔE_AE", '$Delta E_"AE"$')
        .replace("σ_v", "$sigma_v$")
    )


def _teks(teks: str) -> str:
    """Teks bebas di dalam markup Typst."""
    return f"#{kutip(teks)}"


@dataclass(frozen=True)
class Langkah:
    """Satu substitusi yang tercetak beserta hasilnya."""

    simbol: str
    substitusi: str
    nilai: float
    desimal: int


@dataclass
class Lembar:
    """Penyusun badan lembar hitung."""

    baris: list[str] = field(default_factory=list)
    langkah: list[Langkah] = field(default_factory=list)

    def tulis(self, *baris: str) -> None:
        self.baris.extend(baris)

    def bab(self, judul: str) -> None:
        self.tulis("", f"== {judul}")

    def subjudul(self, judul: str) -> None:
        self.tulis("", f"#block(sticky: true)[*{judul}*]")

    def data(self, judul: str, isian: list[tuple[str, str, str, str]]) -> None:
        """Daftar masukan: (nama, simbol, nilai, satuan)."""
        self.subjudul(judul)
        baris = []
        for nama, simbol, nilai, satuan in isian:
            sama = f", ${simbol}$ = " if simbol else ": "
            baris.append(f"#tab {nama}{sama}{nilai}" + (f" #u({kutip(satuan)})" if satuan else ""))
        self.tulis(" \\\n".join(baris))

    def hitung(
        self,
        nama: str,
        simbol: str,
        rumus: str,
        substitusi: str,
        nilai: float,
        satuan: str = "",
        acuan: str = "",
        desimal: int = 2,
        baris_baru: bool = False,
    ) -> None:
        """Nama besaran, rumus dengan rujukannya, lalu substitusi dan hasil.

        ``baris_baru``: hasil ditulis di baris sendiri karena substitusinya selebar halaman.
        """
        # Argumen fungsi yang negatif tidak perlu kurung ganda: cos((-30°)) -> cos(-30°).
        substitusi = re.sub(r'\(\(("\u2212[^"]*")\)\)', r"(\1)", substitusi)
        self.langkah.append(Langkah(simbol, substitusi, nilai, desimal))
        persamaan = f"${simbol} = {rumus}$"
        if acuan:
            baris_rumus = f"#custom-eq({kutip(f'[{acuan}]')}, {persamaan})"
        else:
            baris_rumus = f"#tab {persamaan}"
        hasil = f'"{teks_angka(nilai, desimal)}' + ('°"' if satuan == "°" else '"')
        akhir = f" #u({kutip(satuan)})" if satuan and satuan != "°" else ""
        pisah = f"$ \\\n#tab ${simbol}" if baris_baru else ""
        self.tulis(
            "#langkah[",
            f"{nama}, ${simbol}$:\\",
            f"{baris_rumus} \\",
            f"#tab ${simbol} = {substitusi}{pisah} = {hasil}${akhir}",
            "]",
        )

    def syarat(self, isi: str, terpenuhi: bool) -> None:
        """Pemeriksaan batas berlaku; statusnya di kolom margin."""
        status = "ok" if terpenuhi else "not-ok"
        self.tulis("#langkah[", f"#tab {isi} #margin-note({status})", "]")

    def catatan(self, isi: str) -> None:
        self.tulis("", f"_{isi}_", "")

    def gambar(self, svg: str, keterangan: str, label: str = "") -> None:
        self.tulis(
            "",
            f'#figure(box(fill: white, image(bytes({kutip(svg)}), format: "svg", width: 100%)), '
            f"caption: [{keterangan}])" + (f" <{label}>" if label else ""),
            "",
        )

    def tabel(
        self,
        kepala: list[str],
        baris: list[list[str]],
        kolom: str,
        tebal: tuple[int, ...] = (),
        utuh: bool = False,
    ) -> None:
        """Tabel; kolom pertama dan kedua rata kiri, sisanya angka rata kanan.

        ``utuh``: tabel pendek yang tidak boleh terpotong antarhalaman.
        """
        isi = [f"[*{h}*]" for h in kepala]
        self.tulis(
            "",
            "#block(breakable: false)[" if utuh else "#[",
            "#set text(size: 8.5pt)",
            "#set par(justify: false, leading: 0.5em)",
            "#set table.cell(breakable: false)",
            "#table(",
            f"  columns: {kolom},",
            "  align: (x, y) => if x < 2 { left + horizon } else { right + horizon },",
            f"  table.header({', '.join(isi)}),",
        )
        for i, sel in enumerate(baris):
            tulis = [f"[*{s}*]" if i in tebal else f"[{s}]" for s in sel]
            self.tulis(f"  {', '.join(tulis)},")
        self.tulis(")", "]", "")


# ---------------------------------------------------------------------------
# Data masukan
# ---------------------------------------------------------------------------
def _data_input(lb: Lembar, p: Proyek, hasil: HasilTanah) -> None:
    t = p.tekanan_tanah
    geofoam = t.metode_lateral == "geofoam"
    a = teks_angka
    lb.bab("Data Input")
    geometri = [
        ("Tinggi dari dasar fondasi ke permukaan tanah", "H", a(t.tinggi_m), "m"),
        ("Lebar tinjau abutmen", "B", a(t.lebar_m), "m"),
        ("Tebal dinding di atas telapak", "t_w", a(t.tebal_dinding_m), "m"),
        ("Tebal telapak", "t_f", a(t.tebal_telapak_m), "m"),
        ("Lebar kaki", 'b_"kaki"', a(t.lebar_kaki_m), "m"),
        ("Lebar tumit", 'b_"tumit"', a(t.lebar_tumit_m), "m"),
    ]
    if not geofoam:
        geometri += [
            (
                "Sudut muka belakang dinding dari horizontal di sisi tanah",
                "theta_m",
                f"{a(t.theta_deg)}°",
                "",
            ),
            ("Kemiringan permukaan urukan", "beta", f"{a(t.beta_deg)}°", ""),
        ]
    lb.data("Geometri", geometri)

    tanah = [
        ("Metode tekanan lateral", "", _teks(LABEL_METODE_LATERAL[t.metode_lateral]), ""),
        ("Berat jenis tanah", "gamma_s", a(t.gamma_kn_m3), "kN/m³"),
        ("Sudut geser efektif", "phi'", f"{a(t.phi_deg)}°", ""),
    ]
    if not geofoam:
        tanah += [
            ("Sudut geser tanah-dinding", "delta", f"{a(t.delta_deg)}°", ""),
            ("Rasio overkonsolidasi", '"OCR"', a(t.ocr), ""),
        ]
    if t.metode_lateral == "fluida_ekivalen":
        tanah.append(
            ("Tipe tanah Tabel 7", "", _teks(data_tanah()["tabel_7"][t.tanah_fluida]["label"]), "")
        )
    lb.data("Tanah asli di belakang geofoam" if geofoam else "Tanah urukan", tanah)
    if geofoam:
        lb.data(
            "Geofoam dan perkerasan",
            [
                (
                    "Sudut galian tanah asli dari horizontal",
                    "theta_g",
                    f"{a(t.geofoam_sudut_deg)}°",
                    "",
                ),
                ("Tebal perkerasan di atas geofoam", "t_p", a(t.geofoam_perkerasan_m), "m"),
                (
                    "Berat jenis perkerasan",
                    "gamma_p",
                    a(t.geofoam_gamma_perkerasan_kn_m3),
                    "kN/m³",
                ),
                ("Berat jenis geofoam", 'gamma_"EPS"', a(t.geofoam_gamma_kn_m3), "kN/m³"),
            ],
        )
    if t.muka_air_m is not None:
        lb.data(
            "Muka air",
            [
                ("Tinggi muka air dari dasar fondasi", "h_w", a(t.muka_air_m), "m"),
                ("Berat jenis tanah jenuh", 'gamma_"sat"', a(t.gamma_sat_kn_m3), "kN/m³"),
                ("Berat jenis air", "gamma_w", a(t.gamma_w_kn_m3), "kN/m³"),
            ],
        )
    beban = [
        ("Beban tambahan merata di permukaan", "q_s", a(t.qs_kpa), "kPa"),
        ("Beban hidup tambahan", "", _teks(LABEL_BEBAN_HIDUP_TANAH[t.beban_hidup]), ""),
    ]
    if t.beban_hidup == "tabel_9":
        beban.append(("Jarak dinding ke tepi lalu lintas", "", a(t.jarak_tepi_lalu_lintas_m), "m"))
    lb.data("Beban tambahan", beban)
    if hasil.ambil("P") is not None:
        lb.data(
            "Tanah pasif di depan dinding",
            [
                ("Tinggi tanah dari dasar fondasi", "H_p", a(t.tinggi_pasif_m), "m"),
                ("Kohesi", "c", a(t.c_pasif_kpa), "kPa"),
            ],
        )
    if p.aktif("EAE"):
        a_s, sumber = as_gempa(p)
        lb.data(
            "Gempa",
            [
                (
                    "Percepatan puncak di permukaan",
                    "A_s",
                    f"{a(a_s, 3)} g ({_teks(sumber)})",
                    "",
                ),
                ("Koefisien percepatan vertikal", "k_v", a(t.kv), ""),
            ],
        )


# ---------------------------------------------------------------------------
# Koefisien
# ---------------------------------------------------------------------------
def _koef_diam(lb: Lembar, t: TekananTanah, nilai: float) -> None:
    lb.hitung(
        "Koefisien tekanan tanah diam",
        "k_0",
        "(1 - sin phi') dot \"OCR\"^(sin phi')",
        f"(1 - sin({sudut(t.phi_deg)})) dot {n(t.ocr)}^(sin({sudut(t.phi_deg)}))",
        nilai,
        acuan=f"{SNI_1725} Pers.6-7",
        desimal=4,
    )


def _koef_aktif(lb: Lembar, t: TekananTanah, nilai: float | None) -> None:
    phi, delta, beta = t.phi_deg, t.delta_deg, t.beta_deg
    lb.syarat(
        f"Rumus Coulomb terdefinisi: $beta = {sudut(beta)}$ "
        f"${'<=' if beta <= phi else '>'} phi' = {sudut(phi)}$",
        beta <= phi,
    )
    if nilai is None:
        lb.catatan("Koefisien aktif tidak terdefinisi untuk masukan ini.")
        return
    if t.theta_deg <= phi:
        lb.tulis(
            f"#tab $theta_m = {sudut(t.theta_deg)} <= phi' = {sudut(phi)}$, muka lebih landai "
            'dari sudut geser tanah: $k_a = "0"$',
            "",
        )
        return
    theta = 180.0 - t.theta_deg
    lb.hitung(
        "Sudut muka belakang menurut notasi Gambar 1",
        "theta",
        "180° - theta_m",
        f"{sudut(180)} - {sudut(t.theta_deg)}",
        theta,
        "°",
        f"{SNI_1725} Gambar 1",
    )
    f, d, b, th = sudut(phi), sudut(delta), sudut(beta), sudut(theta)
    r = math.radians
    gam = (
        1
        + math.sqrt(
            math.sin(r(phi + delta))
            * math.sin(r(phi - beta))
            / (math.sin(r(theta - delta)) * math.sin(r(theta + beta)))
        )
    ) ** 2
    lb.hitung(
        "Faktor",
        "Gamma",
        "(1 + sqrt((sin(phi' + delta) sin(phi' - beta)) / "
        "(sin(theta - delta) sin(theta + beta))))^2",
        f"(1 + sqrt((sin({f} + {d}) dot sin({f} - {b})) / "
        f"(sin({th} - {d}) dot sin({th} + {b}))))^2",
        gam,
        acuan=f"{SNI_1725} Pers.9",
        desimal=4,
    )
    lb.hitung(
        "Koefisien tekanan tanah aktif Coulomb",
        "k_a",
        "(sin^2(theta + phi')) / (Gamma sin^2(theta) sin(theta - delta))",
        f"(sin^2({th} + {f})) / ({n(gam, 4)} dot sin^2({th}) dot sin({th} - {d}))",
        nilai,
        acuan=f"{SNI_1725} Pers.8",
        desimal=4,
    )


def _koef_geofoam(lb: Lembar, t: TekananTanah, nilai: float) -> None:
    phi, g = t.phi_deg, t.geofoam_sudut_deg
    if g <= phi:
        lb.syarat(
            f"$theta_g = {sudut(g)} <= phi' = {sudut(phi)}$: tanah asli dianggap stabil sendiri, "
            '$K_A = "0"$. Stabilitas lereng galian harus dibuktikan',
            False,
        )
        return
    lb.tulis("Tanah asli ditinjau pada bidang galian dengan $delta = phi'$ dan $beta = 0$.", "")
    f, th = sudut(phi), sudut(g)
    lb.hitung(
        "Koefisien aktif tanah asli pada bidang galian",
        "K_A",
        "((sin(theta_g - phi') slash sin theta_g) / (sqrt(sin(theta_g + delta)) + "
        "sqrt(sin(phi' + delta) sin phi' slash sin theta_g)))^2",
        f"((sin({th} - {f}) slash sin({th})) / (sqrt(sin({th} + {f})) + "
        f"sqrt(sin({f} + {f}) dot sin({f}) slash sin({th}))))^2",
        nilai,
        acuan=f"{NCHRP} Pers.51",
        desimal=4,
    )


def _koef_fluida(lb: Lembar, t: TekananTanah, varian: str) -> None:
    d = data_tanah()
    baris = d["tabel_7"][t.tanah_fluida]
    i = 0 if varian == "D" else 1
    datar, miring = float(baris["datar"][i]), float(baris["miring_25"][i])
    batas = float(d["tabel_7_beta_miring_deg"])
    beta = min(t.beta_deg, batas)
    nama = "diam" if varian == "D" else "aktif"
    simbol = f'gamma_"eq,{nama}"'
    lb.hitung(
        f"Berat satuan fluida ekivalen {nama}",
        simbol,
        "gamma_0 + (gamma_25 - gamma_0) dot beta / 25",
        f"{n(datar)} + ({n(miring)} - {n(datar)}) dot {n(beta)} / {n(batas)}",
        gamma_eq(t, varian),
        "kN/m³",
        f"{SNI_1725} Tabel 7",
    )


def _koef_pasif(lb: Lembar, t: TekananTanah, koef: dict[str, float]) -> None:
    kp = koef["kp"]
    if t.kp_mode == "manual":
        lb.tulis(
            f'Koefisien tekanan tanah pasif, $k_p$:\\\n#tab $k_p = "{teks_angka(kp, 4)}"$ '
            "(input manual)",
            "",
        )
        return
    dp = delta_pasif(t)
    lb.hitung(
        "Sudut geser dinding untuk tekanan pasif",
        "delta_p",
        "min(delta, phi' / 2)",
        f"min({sudut(t.delta_deg)}, {sudut(t.phi_deg)} / 2)",
        dp,
        "°",
        f"{SNI_1725} Ps.7.4.4.8",
    )
    if t.kp_mode == "grafik":
        lb.tulis(
            f'Faktor reduksi, $R$:\\\n#tab $R = "{teks_angka(koef["R"], 4)}"$ (tabel Gambar 2 '
            f"untuk $phi' = {sudut(t.phi_deg)}$ dan $delta_p slash phi' = "
            f'"{teks_angka(-dp / t.phi_deg, 2)}"$)',
            "",
        )
        lb.hitung(
            "Koefisien tekanan tanah pasif",
            "k_p",
            'R dot k_"p,grafik"',
            f"{n(koef['R'], 4)} dot {n(t.kp_grafik)}",
            kp,
            acuan=f"{SNI_1725} Gambar 2",
            desimal=4,
        )
        return
    f, d = sudut(t.phi_deg), sudut(dp)
    if dp == 0:
        rumus = "(1 + sin phi') / (1 - sin phi')"
        subst = f"(1 + sin({f})) / (1 - sin({f}))"
        nama = "Koefisien tekanan tanah pasif Rankine"
    else:
        # Coulomb dengan theta = 90 dan beta = 0.
        rumus = (
            "(cos^2(phi')) / (cos(delta_p) (1 - sqrt((sin(phi' + delta_p) sin phi') / "
            "(cos delta_p)))^2)"
        )
        subst = (
            f"(cos^2({f})) / (cos({d}) dot (1 - sqrt((sin({f} + {d}) dot sin({f})) / "
            f"(cos({d}))))^2)"
        )
        nama = "Koefisien tekanan tanah pasif Coulomb (dinding tegak, tanah datar)"
    lb.hitung(nama, "k_p", rumus, subst, kp, acuan=f"{SNI_1725} Ps.7.4.4.8", desimal=4)


def _heq(lb: Lembar, t: TekananTanah, nilai: float) -> None:
    """Tinggi tanah ekivalen: baris tabel atau interpolasinya."""
    d = data_tanah()
    if t.beban_hidup == "tebal_0_7":
        tabel, acuan = [], f"{SNI_1725} Ps.7.4"
    elif t.beban_hidup == "tabel_8":
        tabel, acuan = d["tabel_8"], f"{SNI_1725} Tabel 8"
    else:
        jauh = t.jarak_tepi_lalu_lintas_m >= d["tabel_9_jarak_batas_m"]
        tabel, acuan = d["tabel_9"]["jarak_0_3" if jauh else "jarak_0"], f"{SNI_1725} Tabel 9"
    for (h1, y1), (h2, y2) in itertools.pairwise(tabel):
        if h1 < t.tinggi_m < h2:
            lb.hitung(
                "Tinggi tanah ekivalen beban lalu lintas (interpolasi)",
                'h_"eq"',
                "h_1 + (h_2 - h_1) dot (H - H_1) / (H_2 - H_1)",
                f"{n(y1)} + ({n(y2)} - {n(y1)}) dot ({n(t.tinggi_m)} - {n(h1)}) / "
                f"({n(h2)} - {n(h1)})",
                nilai,
                "m",
                acuan,
                3,
            )
            return
    lb.tulis(
        "#langkah[",
        'Tinggi tanah ekivalen beban lalu lintas, $h_"eq"$:\\',
        f'#custom-eq({kutip(f"[{acuan}]")}, [$h_"eq" = "{teks_angka(nilai, 2)}"$ #u("m")])',
        "]",
    )


def _koefisien(lb: Lembar, t: TekananTanah, hasil: HasilTanah) -> None:
    lb.bab("Koefisien dan Parameter")
    koef = hasil.koefisien
    fluida = t.metode_lateral == "fluida_ekivalen"
    ada = {hv.varian for hv in hasil.varian}
    if t.metode_lateral == "geofoam":
        if "ka" in koef:
            _koef_geofoam(lb, t, koef["ka"])
    else:
        if fluida:
            maks = float(data_tanah()["fluida_tinggi_maks_m"])
            lb.syarat(
                f"Batas metode fluida ekivalen: $H = {n(t.tinggi_m)}$ "
                f'${"<=" if t.tinggi_m <= maks else ">"} {n(maks)}$ #u("m")',
                t.tinggi_m <= maks,
            )
            for v in ("A", "D"):
                if v in ada:
                    _koef_fluida(lb, t, v)
        elif "D" in ada:
            _koef_diam(lb, t, koef["k0"])
        # ka Coulomb tetap diperlukan untuk E_A pada hitungan gempa.
        if ("A" in ada and not fluida) or "AE" in ada or "ka" not in koef:
            _koef_aktif(lb, t, koef.get("ka"))
    if "P" in ada:
        _koef_pasif(lb, t, koef)
    if hasil.heq_m > 0 and ada & {"A", "D"}:
        _heq(lb, t, hasil.heq_m)
    if t.muka_air_m is not None and ada & {"A", "D"}:
        lb.hitung(
            "Kedalaman muka air dari permukaan tanah",
            "z_w",
            "H - h_w",
            f"{n(t.tinggi_m)} - {n(t.muka_air_m)}",
            t.tinggi_m - t.muka_air_m,
            "m",
        )
        if not fluida:
            lb.hitung(
                "Berat jenis tanah terendam",
                "gamma'",
                'gamma_"sat" - gamma_w',
                f"{n(t.gamma_sat_kn_m3)} - {n(t.gamma_w_kn_m3)}",
                t.gamma_sat_kn_m3 - t.gamma_w_kn_m3,
                "kN/m³",
                f"{SNI_1725} Ps.7.4.2",
            )
    if "A" in ada and not fluida and sudut_resultan(t) != 0:
        lb.hitung(
            "Sudut resultan aktif di bawah horizontal",
            "alpha",
            "delta + theta_m - 90°",
            f"{sudut(t.delta_deg)} + {sudut(t.theta_deg)} - {sudut(90)}",
            sudut_resultan(t),
            "°",
            f"{SNI_1725} Gambar 1",
        )


# ---------------------------------------------------------------------------
# Tekanan lateral
# ---------------------------------------------------------------------------
def _gaya_segitiga(lb: Lembar, idx: str, p: float, h: float, simbol_h: str, k: Komponen) -> None:
    lb.hitung(
        "Gaya resultan",
        f'E_"{idx}"',
        f'1/2 p_"{idx}" {simbol_h}',
        f"1/2 dot {n(p, 3)} dot {n(h)}",
        k.gaya_kn_m,
        "kN/m",
    )
    lb.hitung(
        "Lengan dari dasar fondasi",
        f'y_"{idx}"',
        f"{simbol_h} / 3",
        f"{n(h)} / 3",
        k.lengan_m,
        "m",
        desimal=3,
    )


def _gaya_merata(lb: Lembar, idx: str, p: float, h: float, k: Komponen) -> None:
    lb.hitung(
        "Gaya resultan",
        f'E_"{idx}"',
        f'p_"{idx}" H',
        f"{n(p, 3)} dot {n(h)}",
        k.gaya_kn_m,
        "kN/m",
    )
    lb.hitung(
        "Lengan dari dasar fondasi", f'y_"{idx}"', "H / 2", f"{n(h)} / 2", k.lengan_m, "m",
        desimal=3,
    )  # fmt: skip


def _tanah_terendam(
    lb: Lembar, t: TekananTanah, idx: str, simbol: str, k: float, komp: Komponen
) -> None:
    """Tanah dengan muka air di dalam tinggi dinding: diagram dua ruas."""
    zw, p1 = komp.titik[1]
    p2 = komp.titik[2][1]
    h, h2 = t.tinggi_m, t.tinggi_m - zw
    gw = t.gamma_sat_kn_m3 - t.gamma_w_kn_m3
    acuan = f"{SNI_1725} Pers.5"
    lb.hitung(
        "Tekanan pada muka air",
        'p_"1"',
        f"{simbol} gamma_s z_w",
        f"{n(k, 4)} dot {n(t.gamma_kn_m3)} dot {n(zw)}",
        p1,
        "kPa",
        acuan,
    )
    lb.hitung(
        "Tekanan pada dasar fondasi",
        'p_"2"',
        'p_"1" + ' + f"{simbol} gamma' h_w",
        f"{n(p1, 3)} + {n(k, 4)} dot {n(gw)} dot {n(h2)}",
        p2,
        "kPa",
        acuan,
    )
    lb.hitung(
        "Gaya resultan",
        f'E_"{idx}"',
        '1/2 p_"1" z_w + 1/2 (p_"1" + p_"2") h_w',
        f"1/2 dot {n(p1, 3)} dot {n(zw)} + 1/2 dot ({n(p1, 3)} + {n(p2, 3)}) dot {n(h2)}",
        komp.gaya_kn_m,
        "kN/m",
    )
    lb.hitung(
        "Lengan dari dasar fondasi",
        f'y_"{idx}"',
        '(1/2 p_"1" z_w (H - 2/3 z_w) + 1/2 p_"1" h_w^2 + 1/6 (p_"2" - p_"1") h_w^2) / '
        f'(E_"{idx}")',
        f"(1/2 dot {n(p1, 3)} dot {n(zw)} dot ({n(h)} - 2/3 dot {n(zw)}) + "
        f"1/2 dot {n(p1, 3)} dot {n(h2)}^2 + 1/6 dot ({n(p2, 3)} - {n(p1, 3)}) dot {n(h2)}^2) / "
        f"({n(komp.gaya_kn_m, 3)})",
        komp.lengan_m,
        "m",
        desimal=3,
        baris_baru=True,
    )


def _momen(lb: Lembar, t: TekananTanah, hv: HasilVarian, k: Komponen, idx: str) -> None:
    """Komponen mendatar/tegak dan momen terhadap dasar fondasi."""
    alpha = sudut_resultan(t)
    lateral = f'E_"{idx}"'
    if k.gaya_v_kn_m and hv.simbol_k == "γ_eq/γ_s":
        lb.hitung(
            "Komponen vertikal timbunan miring",
            f'E_"{idx},v"',
            f'E_"{idx}" tan beta',
            f"{n(k.gaya_h_kn_m, 3)} dot tan({sudut(t.beta_deg)})",
            k.gaya_v_kn_m,
            "kN/m",
            f"{SNI_1725} Pers.12",
        )
    elif not math.isclose(k.gaya_h_kn_m, k.gaya_kn_m, abs_tol=1e-12):
        for arah, fungsi, nilai in (("h", "cos", k.gaya_h_kn_m), ("v", "sin", k.gaya_v_kn_m)):
            lb.hitung(
                "Komponen mendatar" if arah == "h" else "Komponen tegak",
                f'E_"{idx},{arah}"',
                f'E_"{idx}" {fungsi} alpha',
                f"{n(k.gaya_kn_m, 3)} dot {fungsi}({sudut(alpha)})",
                nilai,
                "kN/m",
            )
        lateral = f'E_"{idx},h"'
    lb.hitung(
        "Momen terhadap dasar fondasi",
        f'M_"{idx}"',
        f'{lateral} y_"{idx}"',
        f"{n(k.gaya_h_kn_m, 3)} dot {n(k.lengan_m, 4)}",
        k.momen_kn_m_m,
        "kNm/m",
    )


def _komponen_belakang(
    lb: Lembar, t: TekananTanah, hv: HasilVarian, k: Komponen, h_eq: float
) -> None:
    """Satu komponen tekanan di belakang dinding (varian A dan D)."""
    idx = INDEKS[k.kode]
    h = t.tinggi_m
    fluida = hv.simbol_k == "γ_eq/γ_s"
    geofoam = t.metode_lateral == "geofoam"
    p_bawah = k.titik[-1][1]
    simbol = "K_A" if geofoam else "k_0" if hv.varian == "D" else "k_a"
    lb.subjudul(_label(k))

    if k.kode in ("tanah", "tanah_asli"):
        zw = None if t.muka_air_m is None else h - t.muka_air_m
        if fluida:
            nama = "diam" if hv.varian == "D" else "aktif"
            lb.hitung(
                "Tekanan pada dasar fondasi",
                f'p_"{idx}"',
                f'gamma_"eq,{nama}" H',
                f"{n(gamma_eq(t, hv.varian))} dot {n(h)}",
                p_bawah,
                "kPa",
                f"{SNI_1725} Pers.11",
            )
        elif zw is not None and 0 < zw < h:
            _tanah_terendam(lb, t, idx, simbol, hv.k, k)
            _momen(lb, t, hv, k, idx)
            return
        else:
            penuh = zw == 0
            gam = t.gamma_sat_kn_m3 - t.gamma_w_kn_m3 if penuh else t.gamma_kn_m3
            lb.hitung(
                "Tekanan pada dasar fondasi",
                f'p_"{idx}"',
                f"{simbol} {'gamma' + chr(39) if penuh else 'gamma_s'} H",
                f"{n(hv.k, 4)} dot {n(gam)} dot {n(h)}",
                p_bawah,
                "kPa",
                f"{SNI_1725} Pers.5",
            )
        _gaya_segitiga(lb, idx, p_bawah, h, "H", k)
    elif k.kode == "air":
        hw = float(t.muka_air_m or 0.0)
        lb.hitung(
            "Tekanan hidrostatik pada dasar fondasi",
            f'p_"{idx}"',
            "gamma_w h_w",
            f"{n(t.gamma_w_kn_m3)} dot {n(hw)}",
            p_bawah,
            "kPa",
            f"{SNI_1725} Ps.7.4.2",
        )
        _gaya_segitiga(lb, idx, p_bawah, hw, "h_w", k)
    else:
        if geofoam:
            rumus, subst = {
                "perkerasan": (
                    "gamma_p t_p",
                    f"{n(t.geofoam_gamma_perkerasan_kn_m3)} dot {n(t.geofoam_perkerasan_m)}",
                ),
                "timbunan": ("q_s", n(t.qs_kpa)),
                "beban_hidup": ('gamma_s h_"eq"', f"{n(t.gamma_kn_m3)} dot {n(h_eq, 4)}"),
            }[k.kode]
            rasio = n(RASIO_LATERAL_GEOFOAM)
            lb.hitung(
                "Tekanan merata, 1/10 tegangan vertikal di puncak geofoam",
                f'p_"{idx}"',
                f'"0,1" dot {rumus}',
                f"{rasio} dot {subst}",
                RASIO_LATERAL_GEOFOAM * tegangan_geofoam(t, h_eq)[k.kode],
                "kPa",
                f"{NCHRP} Bab 6.2",
                3,
            )
        else:
            if fluida:
                nama = "diam" if hv.varian == "D" else "aktif"
                s_k = f'gamma_"eq,{nama}" / gamma_s'
                s_n = f"{n(gamma_eq(t, hv.varian))} / {n(t.gamma_kn_m3)}"
            else:
                s_k, s_n = simbol, n(hv.k, 4)
            if k.kode == "timbunan":
                rumus, subst, acuan = "q_s", n(t.qs_kpa), f"{SNI_1725} Pers.21"
            else:
                rumus = 'gamma_s h_"eq"'
                subst = f"{n(t.gamma_kn_m3)} dot {n(h_eq, 4)}"
                acuan = f"{SNI_1725} Pers.26"
            lb.hitung(
                "Tekanan merata",
                f'p_"{idx}"',
                f"{s_k} {rumus}",
                f"{s_n} dot {subst}",
                p_bawah,
                "kPa",
                acuan,
            )
        _gaya_merata(lb, idx, p_bawah, h, k)
    _momen(lb, t, hv, k, idx)


def _pasif(lb: Lembar, t: TekananTanah, hv: HasilVarian) -> None:
    k = hv.komponen[0]
    hp, c = t.tinggi_pasif_m, t.c_pasif_kpa
    p0, p1 = k.titik[0][1], k.titik[-1][1]
    acuan = f"{SNI_1725} Pers.10"
    lb.hitung(
        "Tekanan pada permukaan tanah depan",
        'p_"p,atas"',
        "2 c sqrt(k_p)",
        f"2 dot {n(c)} dot sqrt({n(hv.k, 4)})",
        p0,
        "kPa",
        acuan,
    )
    lb.hitung(
        "Tekanan pada dasar fondasi",
        'p_"p,bawah"',
        "k_p gamma_s H_p + 2 c sqrt(k_p)",
        f"{n(hv.k, 4)} dot {n(t.gamma_kn_m3)} dot {n(hp)} + 2 dot {n(c)} dot sqrt({n(hv.k, 4)})",
        p1,
        "kPa",
        acuan,
    )
    lb.hitung(
        "Gaya resultan",
        'E_"p"',
        '1/2 (p_"p,atas" + p_"p,bawah") H_p',
        f"1/2 dot ({n(p0, 3)} + {n(p1, 3)}) dot {n(hp)}",
        k.gaya_kn_m,
        "kN/m",
    )
    lb.hitung(
        "Lengan dari dasar fondasi",
        'y_"p"',
        'H_p / 3 dot (2 p_"p,atas" + p_"p,bawah") / (p_"p,atas" + p_"p,bawah")',
        f"{n(hp)} / 3 dot (2 dot {n(p0, 3)} + {n(p1, 3)}) / ({n(p0, 3)} + {n(p1, 3)})",
        k.lengan_m,
        "m",
        desimal=3,
    )
    lb.hitung(
        "Momen terhadap dasar fondasi",
        'M_"p"',
        'E_"p" y_"p"',
        f"{n(k.gaya_kn_m, 3)} dot {n(k.lengan_m, 4)}",
        k.momen_kn_m_m,
        "kNm/m",
    )


# ---------------------------------------------------------------------------
# Beban vertikal
# ---------------------------------------------------------------------------
def bagian_tumit(t: TekananTanah) -> list[tuple[str, float, float, float]]:
    """Uraian berat di atas tumit: (nama, luas, berat jenis, x dari ujung kaki).

    Luas bertanda: baji ditambah bila puncak dinding condong ke kaki, dikurangi
    bila condong ke urukan. Jumlahnya sama dengan :func:`core.loads.tanah.berat_tumit`.
    """
    xb = t.lebar_kaki_m + t.tebal_dinding_m
    b, h, s = t.lebar_tumit_m, t.tinggi_m - t.tebal_telapak_m, t.geser_puncak_m
    g = t.gamma_kn_m3
    hasil = [("Tanah persegi di atas tumit", b * h, g, xb + b / 2)]
    if s:
        hasil.append(("Baji pada muka belakang miring", -0.5 * s * h, g, xb + s / 3))
    if t.beta_deg > 0:
        lebar = b - s
        luas = 0.5 * lebar**2 * math.tan(math.radians(t.beta_deg))
        hasil.append(("Segitiga di bawah permukaan miring", luas, g, xb + s + 2 * lebar / 3))
    if t.muka_air_m is not None and t.muka_air_m > t.tebal_telapak_m:
        hb = t.muka_air_m - t.tebal_telapak_m
        sb, dg = s * hb / h, t.gamma_sat_kn_m3 - g
        hasil.append(("Tambahan jenuh di bawah muka air, persegi", b * hb, dg, xb + b / 2))
        if sb:
            hasil.append(("Tambahan jenuh, baji", -0.5 * sb * hb, dg, xb + sb / 3))
    return hasil


def _vertikal(lb: Lembar, t: TekananTanah, hv: HasilVarian) -> None:
    k = hv.komponen[0]
    if t.metode_lateral == "geofoam":
        eps = t.tinggi_m - t.tebal_telapak_m - t.geofoam_perkerasan_m
        lb.hitung(
            "Tebal geofoam di atas tumit",
            't_"EPS"',
            "H - t_f - t_p",
            f"{n(t.tinggi_m)} - {n(t.tebal_telapak_m)} - {n(t.geofoam_perkerasan_m)}",
            eps,
            "m",
            desimal=3,
        )
        lb.hitung(
            "Berat geofoam dan perkerasan",
            "W",
            'b_"tumit" (gamma_p t_p + gamma_"EPS" t_"EPS")',
            f"{n(t.lebar_tumit_m)} dot ({n(t.geofoam_gamma_perkerasan_kn_m3)} dot "
            f"{n(t.geofoam_perkerasan_m)} + {n(t.geofoam_gamma_kn_m3)} dot {n(eps, 4)})",
            k.gaya_v_kn_m,
            "kN/m",
        )
        lb.hitung(
            "Lengan dari ujung kaki",
            "x",
            'b_"kaki" + t_w + b_"tumit" / 2',
            f"{n(t.lebar_kaki_m)} + {n(t.tebal_dinding_m)} + {n(t.lebar_tumit_m)} / 2",
            k.lengan_m,
            "m",
            desimal=3,
        )
        lb.hitung(
            "Momen terhadap ujung kaki",
            "M",
            "W x",
            f"{n(k.gaya_v_kn_m, 3)} dot {n(k.lengan_m, 4)}",
            k.momen_kn_m_m,
            "kNm/m",
        )
        return
    if t.geser_puncak_m:
        lb.hitung(
            "Geser puncak muka belakang terhadap dasarnya",
            "s",
            "(H - t_f) / (tan theta_m)",
            f"({n(t.tinggi_m)} - {n(t.tebal_telapak_m)}) / (tan({sudut(t.theta_deg)}))",
            t.geser_puncak_m,
            "m",
            desimal=3,
        )
    bagian = bagian_tumit(t)
    a = teks_angka
    lb.tulis("Berat tanah diuraikan menjadi bagian sederhana; $x$ diukur dari ujung kaki.", "")
    lb.tabel(
        ["No", "Bagian", "$A$ (m²)", "$gamma$ (kN/m³)", "$W$ (kN/m)", "$x$ (m)", "$W x$ (kNm/m)"],
        [
            [str(i), nama, a(luas, 3), a(g), a(luas * g, 2), a(x, 3), a(luas * g * x, 2)]
            for i, (nama, luas, g, x) in enumerate(bagian, 1)
        ],
        "(auto, 1fr, auto, auto, auto, auto, auto)",
    )
    w, x = berat_tumit(t)
    lb.hitung(
        "Berat tanah di atas tumit",
        "W",
        "sum gamma A",
        " + ".join(n(luas * g, 3) for _, luas, g, _ in bagian),
        w,
        "kN/m",
    )
    lb.hitung(
        "Momen terhadap ujung kaki",
        "M",
        "sum W x",
        " + ".join(n(luas * g * xi, 3) for _, luas, g, xi in bagian),
        w * x,
        "kNm/m",
    )
    lb.hitung(
        "Lengan dari ujung kaki", "x", "M / W", f"{n(w * x, 3)} / {n(w, 3)}", x, "m", desimal=3
    )


# ---------------------------------------------------------------------------
# Gempa
# ---------------------------------------------------------------------------
def _gempa(lb: Lembar, p: Proyek, hasil: HasilTanah, hv: HasilVarian | None) -> None:
    t = tanah_efektif(p.tekanan_tanah)
    koef = hasil.koefisien
    if "kh" not in koef:
        lb.catatan("Tidak dihitung karena koefisien aktif statik tidak terdefinisi.")
        return
    geofoam = t.metode_lateral == "geofoam"
    phi, kv = t.phi_deg, t.kv
    delta = phi if geofoam else t.delta_deg
    muka = t.geofoam_sudut_deg if geofoam else t.theta_deg
    ths = koef["theta_s"]
    lb.hitung(
        "Koefisien percepatan horizontal",
        "k_h",
        '"0,5" dot A_s',
        f"{n(float(data_tanah()['gempa']['faktor_kh']))} dot {n(koef['As'], 4)}",
        koef["kh"],
        acuan=f"{SNI_2833} Pers.79",
        desimal=4,
    )
    lb.hitung(
        "Sudut inersia gempa",
        "theta_s",
        "arctan(k_h / (1 - k_v))",
        f"arctan({n(koef['kh'], 5)} / (1 - {n(kv)}))",
        ths,
        "°",
        f"{SNI_2833} Ps.9.6",
    )
    sisa = phi - ths - t.beta_deg
    lb.syarat(
        f"Rumus Mononobe-Okabe terdefinisi: $phi' - theta_s - i = {sudut(sisa, 2)} "
        f'{">=" if sisa >= 0 else "<"} "0"$',
        sisa >= 0,
    )
    if hv is None:
        lb.catatan("Inkremen dinamis tidak dapat dihitung untuk masukan ini.")
        return
    if geofoam:
        batas = math.tan(math.radians(DELTA_GEOFOAM_DEG))
        lb.syarat(
            f"Inersia perkerasan ditahan geser geofoam: $k_h = {n(koef['kh'], 3)} "
            f"{'<=' if koef['kh'] <= batas else '>'} tan {sudut(DELTA_GEOFOAM_DEG)} = "
            f"{n(batas, 3)}$",
            koef["kh"] <= batas,
        )
    simbol_ka = "K_A" if geofoam else "k_a"
    if hv.k == 0:
        lb.tulis(
            f"#tab Muka tanah {teks_angka(muka)}° tidak lebih curam dari $phi' - theta_s$: "
            '$K_"AE" = "0"$',
            "",
        )
    else:
        ba = muka - 90.0
        lb.hitung(
            "Kemiringan muka yang ditinjau terhadap vertikal",
            "beta_a",
            f"{'theta_g' if geofoam else 'theta_m'} - 90°",
            f"{sudut(muka)} - {sudut(90)}",
            ba,
            "°",
        )
        f, d, i, b, s = sudut(phi), sudut(delta), sudut(t.beta_deg), sudut(ba), sudut(ths, 3)
        r = math.radians
        psi = (
            1
            + math.sqrt(
                math.sin(r(delta + phi))
                * math.sin(r(phi - ths - t.beta_deg))
                / (math.cos(r(delta + ths + ba)) * math.cos(r(t.beta_deg - ba)))
            )
        ) ** 2
        keterangan = "$delta = phi'$ dan $i = 0$" if geofoam else "$i = beta$"
        lb.tulis(f"Dipakai {keterangan} ($i$ kemiringan permukaan tanah).", "")
        lb.hitung(
            "Faktor",
            "Psi",
            "(1 + sqrt((sin(delta + phi') sin(phi' - theta_s - i)) / "
            "(cos(delta + theta_s + beta_a) cos(i - beta_a))))^2",
            f"(1 + sqrt((sin({d} + {f}) dot sin({f} - {s} - {i})) / "
            f"(cos({d} + {s} + {b}) dot cos({i} - {b}))))^2",
            psi,
            acuan=f"{SNI_2833} Pers.76",
            desimal=4,
        )
        lb.hitung(
            "Koefisien tekanan aktif seismik Mononobe-Okabe",
            'K_"AE"',
            "(cos^2(phi' - theta_s - beta_a)) / "
            "(Psi cos theta_s cos^2(beta_a) cos(delta + theta_s + beta_a))",
            f"(cos^2({f} - {s} - {b})) / "
            f"({n(psi, 4)} dot cos({s}) dot cos^2({b}) dot cos({d} + {s} + {b}))",
            hv.k,
            acuan=f"{SNI_2833} Pers.76",
            desimal=4,
        )
    h, g = t.tinggi_m, t.gamma_kn_m3
    lb.hitung(
        "Gaya aktif total saat gempa",
        'E_"AE"',
        '1/2 gamma_s H^2 (1 - k_v) K_"AE"',
        f"1/2 dot {n(g)} dot {n(h)}^2 dot (1 - {n(kv)}) dot {n(hv.k, 5)}",
        koef["E_AE"],
        "kN/m",
        f"{SNI_2833} Pers.75",
    )
    lb.hitung(
        "Gaya aktif statik",
        'E_"A"',
        f"1/2 gamma_s H^2 {simbol_ka}",
        f"1/2 dot {n(g)} dot {n(h)}^2 dot {n(koef['ka'], 5)}",
        koef["E_A"],
        "kN/m",
    )
    k = hv.komponen[0]
    lb.hitung(
        "Inkremen dinamis",
        'Delta E_"AE"',
        'max(E_"AE" - E_"A", 0)',
        f"max({n(koef['E_AE'], 3)} - {n(koef['E_A'], 3)}, 0)",
        k.gaya_kn_m,
        "kN/m",
    )
    lb.tulis(
        "Inkremen dinamis disebar sebagai segitiga terbalik (terbesar di permukaan tanah, nol di "
        "dasar fondasi).",
        "",
    )
    lb.hitung(
        "Tekanan di permukaan tanah",
        'p_"AE,atas"',
        '(2 Delta E_"AE") / H',
        f"(2 dot {n(k.gaya_kn_m, 3)}) / {n(h)}",
        k.titik[0][1],
        "kPa",
    )
    if k.gaya_kn_m <= 0:
        lb.catatan("Inkremen dinamis nol: tidak ada beban EAE.")
        return
    lb.hitung(
        "Lengan dari dasar fondasi", 'y_"AE"', "(2 H) / 3", f"(2 dot {n(h)}) / 3", k.lengan_m, "m",
        desimal=3,
    )  # fmt: skip
    lateral = 'Delta E_"AE"'
    alpha = sudut_resultan(t)
    if alpha:
        lateral = 'Delta E_"AE,h"'
        lb.hitung(
            "Komponen mendatar",
            lateral,
            'Delta E_"AE" cos(delta + theta_m - 90°)',
            f"{n(k.gaya_kn_m, 3)} dot cos({sudut(alpha)})",
            k.gaya_h_kn_m,
            "kN/m",
        )
    lb.hitung(
        "Momen terhadap dasar fondasi",
        'M_"AE"',
        f'{lateral} dot y_"AE"',
        f"{n(k.gaya_h_kn_m, 3)} dot {n(k.lengan_m, 4)}",
        k.momen_kn_m_m,
        "kNm/m",
    )


# ---------------------------------------------------------------------------
# Jumlah tiap varian
# ---------------------------------------------------------------------------
def _tekanan_di(k: Komponen, z: float) -> float:
    for (z1, p1), (z2, p2) in itertools.pairwise(k.titik):
        if z1 <= z <= z2 and z2 > z1:
            return p1 + (p2 - p1) * (z - z1) / (z2 - z1)
    return 0.0


def tekanan_total(t: TekananTanah, hv: HasilVarian) -> list[tuple[float, list[float], float]]:
    """(kedalaman, tekanan tiap komponen, jumlah) di titik yang diberi nilai pada diagram."""
    zs = {z for k in hv.komponen for z, _ in k.titik}
    if hv.sisi == "belakang" and t.geser_puncak_m:
        zs.add(t.tinggi_m - t.tebal_telapak_m)
    hasil = []
    for z in sorted(zs):
        nilai = [_tekanan_di(k, z) for k in hv.komponen]
        hasil.append((z, nilai, sum(nilai)))
    return hasil


def _tabel_tekanan(lb: Lembar, t: TekananTanah, hv: HasilVarian) -> None:
    a = teks_angka
    banyak = len(hv.komponen) > 1
    kepala = ["$z$ (m)", "Letak"]
    if banyak:
        kepala += [f'$p_"{INDEKS[k.kode]}"$' for k in hv.komponen]
    kepala += ["$p$ total (kPa)" if banyak else "$p$ (kPa)", "$p B$ (kN/m)"]
    dasar = hv.komponen[0].titik[-1][0]
    baris = []
    for z, nilai, total in tekanan_total(t, hv):
        if z == 0:
            letak = "Permukaan tanah"
        elif math.isclose(z, dasar):
            letak = "Dasar fondasi"
        elif t.muka_air_m is not None and math.isclose(z, t.tinggi_m - t.muka_air_m):
            letak = "Muka air"
        else:
            letak = "Puncak telapak"
        baris.append(
            [
                a(z, 2),
                letak,
                *([a(x, 2) for x in nilai] if banyak else []),
                f"*{a(total, 2)}*",
                f"*{a(total * t.lebar_m, 1)}*",
            ]
        )
    lb.tabel(kepala, baris, "(auto, 1fr" + ", auto" * (len(kepala) - 2) + ")", utuh=True)


def _jumlah(
    lb: Lembar,
    t: TekananTanah,
    hv: HasilVarian,
    label_gambar: str,
    simbol: tuple[str, str] = ("", ""),
) -> None:
    """Jumlah satu varian dengan besaran yang sama seperti tertulis pada diagram beban.

    ``simbol``: gaya dan momen bila varian hanya punya satu komponen.
    """
    a = teks_angka
    komponen = hv.komponen
    vertikal = hv.sisi == "atas"
    rujuk = f" (bandingkan dengan @{label_gambar})" if label_gambar else ""
    lb.subjudul(f"Jumlah beban {NAMA_VARIAN[hv.varian].lower()} ({hv.varian}){rujuk}")
    if not vertikal:
        _tabel_tekanan(lb, t, hv)
    gaya, momen = simbol
    if len(komponen) > 1:
        baris = [
            [
                str(i),
                _label(k) + ("" if k.ta else " (bukan TA)"),
                a(hv.nilai(k, "nominal"), 2),
                a(hv.nilai(k, "nominal") * t.lebar_m, 1),
                a(k.lengan_m, 2),
                a(k.momen_kn_m_m, 2),
                a(k.momen_kn_m_m * t.lebar_m, 1),
            ]
            for i, k in enumerate(komponen, 1)
        ]
        total, m_total = hv.total(), hv.momen()
        baris.append(
            [
                "",
                "Jumlah",
                a(total, 2),
                a(total * t.lebar_m, 1),
                a(m_total / total, 2) if total else "\u2014",
                a(m_total, 2),
                a(m_total * t.lebar_m, 1),
            ]
        )
        lb.tabel(
            [
                "No",
                "Komponen",
                "$E_h$ \\ (kN/m)",
                "$E_h B$ \\ (kN)",
                "$y$ (m)",
                "$M$ \\ (kNm/m)",
                "$M B$ \\ (kNm)",
            ],
            baris,
            "(auto, 1fr, 17mm, 17mm, 13mm, 19mm, 19mm)",
            (len(komponen),),
            utuh=True,
        )
        gaya, momen = 'E_"total"', 'M_"total"'

        def nama(k: Komponen, arah: str) -> str:
            miring = arah == "v" or not math.isclose(k.gaya_h_kn_m, k.gaya_kn_m, abs_tol=1e-12)
            return f'E_"{INDEKS[k.kode]}' + (f',{arah}"' if miring else '"')

        lb.hitung(
            "Jumlah gaya mendatar",
            gaya,
            " + ".join(nama(k, "h") for k in komponen),
            " + ".join(n(k.gaya_h_kn_m, 3) for k in komponen),
            total,
            "kN/m",
        )
        tegak = [k for k in komponen if k.gaya_v_kn_m]
        if tegak:
            lb.hitung(
                "Jumlah gaya tegak",
                'E_"total,v"',
                " + ".join(nama(k, "v") for k in tegak),
                " + ".join(n(k.gaya_v_kn_m, 3) for k in tegak),
                sum(k.gaya_v_kn_m for k in tegak),
                "kN/m",
            )
        lb.hitung(
            "Jumlah momen terhadap dasar fondasi",
            momen,
            " + ".join(f'M_"{INDEKS[k.kode]}"' for k in komponen),
            " + ".join(n(k.momen_kn_m_m, 3) for k in komponen),
            m_total,
            "kNm/m",
        )
        if total:
            lb.hitung(
                "Lengan resultan dari dasar fondasi",
                'y_"total"',
                f"({momen}) / ({gaya})",
                f"{n(m_total, 3)} / {n(total, 3)}",
                m_total / total,
                "m",
                desimal=3,
            )
        if any(not k.ta for k in komponen):
            lb.tulis("Tekanan air ikut dijumlahkan, sama seperti pada diagram.", "")
    lb.hitung(
        "Gaya selebar abutmen",
        'F_"B"',
        f"{gaya} dot B",
        f"{n(hv.total(), 3)} dot {n(t.lebar_m)}",
        hv.total() * t.lebar_m,
        "kN",
        desimal=1,
    )
    lb.hitung(
        "Momen selebar abutmen",
        'M_"B"',
        f"{momen} dot B",
        f"{n(hv.momen(), 3)} dot {n(t.lebar_m)}",
        hv.momen() * t.lebar_m,
        "kNm",
        desimal=1,
    )


# ---------------------------------------------------------------------------
# Rekapitulasi
# ---------------------------------------------------------------------------
def _rekap(lb: Lembar, t: TekananTanah, hasil: HasilTanah) -> None:
    lb.bab("Rekapitulasi")
    if not hasil.varian:
        lb.catatan("Tidak ada varian tekanan tanah yang dapat dihitung.")
        return
    a = teks_angka
    nominal: list[list[str]] = []
    tebal_nominal: list[int] = []
    terfaktor: list[list[str]] = []
    for hv in hasil.varian:
        nama = f"{NAMA_VARIAN[hv.varian]} ({hv.varian})"
        for k in hv.komponen:
            label = _label(k) + ("" if k.ta else " (bukan TA)")
            gaya = hv.nilai(k, "nominal")
            nominal.append(
                [
                    nama,
                    label,
                    a(gaya, 2),
                    "\u2014" if hv.sisi == "atas" else a(k.gaya_v_kn_m, 2),
                    a(k.lengan_m, 3) + ("\\*" if hv.sisi == "atas" else ""),
                    a(k.momen_kn_m_m, 2),
                    a(gaya * t.lebar_m, 1),
                ]
            )
            faktor = [
                "\u2014" if not k.ta else a(hv.faktor[s])
                for s in ("layan", "ultimit_biasa", "ultimit_terkurangi")
            ]
            terfaktor.append(
                [
                    nama,
                    label,
                    *faktor,
                    *(a(hv.nilai(k, s), 2) for s in ("ultimit_biasa", "ultimit_terkurangi")),
                ]
            )
        if len(hv.komponen) > 1:
            tebal_nominal.append(len(nominal))
            nominal.append(
                [
                    nama,
                    "Jumlah",
                    a(hv.total(), 2),
                    a(sum(k.gaya_v_kn_m for k in hv.komponen), 2),
                    a(hv.momen() / hv.total(), 3) if hv.total() else "\u2014",
                    a(hv.momen(), 2),
                    a(hv.total() * t.lebar_m, 1),
                ]
            )
            terfaktor.append(
                [
                    nama,
                    "Jumlah",
                    "",
                    "",
                    "",
                    *(a(hv.total(s), 2) for s in ("ultimit_biasa", "ultimit_terkurangi")),
                ]
            )
    lb.subjudul("Beban nominal")
    lb.tabel(
        [
            "Varian",
            "Komponen",
            "Gaya (kN/m)",
            "Tegak (kN/m)",
            "Lengan (m)",
            "Momen (kNm/m)",
            f"Gaya × {a(t.lebar_m)} m (kN)",
        ],
        nominal,
        "(auto, 1fr, 15mm, 15mm, 14mm, 18mm, 18mm)",
        tuple(tebal_nominal),
    )
    lb.tulis(
        "Gaya varian lateral adalah komponen mendatar dengan lengan dari dasar fondasi; "
        "\\* gaya tegak dengan lengan dari ujung kaki. Varian Aktif dan Diam adalah alternatif, "
        "bukan untuk dijumlahkan.",
        "",
    )
    lb.subjudul(f"Beban terfaktor ({SNI_1725} Tabel 5)")
    lb.tabel(
        [
            "Varian",
            "Komponen",
            "$gamma_S$",
            "$gamma_U$ biasa",
            "$gamma_U$ terkurangi",
            "Ultimit biasa (kN/m)",
            "Ultimit terkurangi (kN/m)",
        ],
        terfaktor,
        "(auto, 1fr, auto, 13mm, 19mm, 21mm, 21mm)",
        tuple(tebal_nominal),
    )
    keterangan = []
    if any(not k.ta for hv in hasil.varian for k in hv.komponen):
        keterangan.append(
            "Tekanan air bukan beban TA sehingga tidak dikalikan faktor Tabel 5 dan masuk "
            "jumlah dengan nilai nominal."
        )
    if hasil.ambil("AE") is not None:
        keterangan.append(
            "EAE hanya ikut kombinasi Ekstrem I dengan faktor 1,0; tekanan statik dihitung "
            "terpisah pada TA."
        )
    if keterangan:
        lb.tulis(" ".join(keterangan), "")


# ---------------------------------------------------------------------------
# Lembar lengkap
# ---------------------------------------------------------------------------
def susun_lembar(p: Proyek) -> Lembar:
    """Badan lembar hitung Tekanan Tanah (tanpa templat)."""
    asli = p.tekanan_tanah
    t = tanah_efektif(asli)
    hasil = hitung(p)
    lb = Lembar()
    judul = p.meta.nama_proyek or "Proyek"
    lb.tulis(f"= Tekanan Tanah pada Kepala Jembatan \u2014 {_teks(judul)}", "")
    lb.tulis(
        "Perhitungan beban tekanan tanah pada kepala jembatan per meter lebar dinding dengan "
        f"*metode {_teks(LABEL_METODE_LATERAL[t.metode_lateral])}*, "
        f"mengacu pada {SNI_1725} Pasal 7.4"
        + (f", {SNI_2833} Pasal 9.6" if p.aktif("EAE") else "")
        + (f", dan {NCHRP} Bab 6" if t.metode_lateral == "geofoam" else "")
        + ". Nilai pada langkah hitungan adalah beban nominal, belum dikalikan faktor beban.",
        "",
    )
    lb.gambar(svg_geometri(asli), "Geometri kepala jembatan dan urukan (berskala dari input).")
    _data_input(lb, p, hasil)
    _koefisien(lb, t, hasil)

    # Gaya pasif dan berat tumit tergambar pada diagram varian lateral pertama.
    bersama = next((f"gbr-{v}" for v in ("A", "D") if hasil.ambil(v)), "")
    for hv in hasil.varian:
        if hv.varian == "AE":
            continue
        lb.bab(JUDUL_VARIAN[hv.varian])
        if hv.varian in ("A", "D"):
            lb.gambar(
                svg_beban(p, hv.varian, "nominal", hasil=hasil),
                f"Beban nominal varian {NAMA_VARIAN[hv.varian].lower()} pada kepala jembatan.",
                f"gbr-{hv.varian}",
            )
            for k in hv.komponen:
                _komponen_belakang(lb, t, hv, k, hasil.heq_m)
            satu = INDEKS[hv.komponen[0].kode]
            miring = 'h"' if hv.komponen[0].gaya_h_kn_m < hv.komponen[0].gaya_kn_m - 1e-9 else ""
            gaya = f'E_"{satu},{miring}' if miring else f'E_"{satu}"'
            _jumlah(lb, t, hv, f"gbr-{hv.varian}", (gaya, f'M_"{satu}"'))
        elif hv.varian == "P":
            _pasif(lb, t, hv)
            _jumlah(lb, t, hv, bersama, ('E_"p"', 'M_"p"'))
        else:
            _vertikal(lb, t, hv)
            _jumlah(lb, t, hv, bersama, ("W", "M"))
    if p.aktif("EAE"):
        ae = hasil.ambil("AE")
        lb.bab(JUDUL_VARIAN["AE"])
        if ae is not None:
            lb.gambar(
                svg_beban(p, "AE", "nominal", hasil=hasil),
                "Inkremen dinamis tekanan tanah aktif akibat gempa.",
                "gbr-AE",
            )
        _gempa(lb, p, hasil, ae)
        if ae is not None and ae.total() > 0:
            gaya = 'Delta E_"AE,h"' if sudut_resultan(t) else 'Delta E_"AE"'
            _jumlah(lb, t, ae, "gbr-AE", (gaya, 'M_"AE"'))

    _rekap(lb, t, hasil)
    if hasil.peringatan:
        lb.subjudul("Peringatan")
        for w in hasil.peringatan:
            lb.tulis(f"- {_teks(w)}")
    lb.tulis(
        "",
        f"#text(size: 8.5pt)[_Batasan:_ {_teks(DISCLAIMER.replace('**', ''))}]",
        "",
        f"#text(size: 8pt, fill: luma(90))[SNI-MCT Generator {p.tool_version}, "
        f"konfigurasi {p.hash8}]",
    )
    return lb


def _kop(p: Proyek) -> str:
    m = p.meta
    isian = {
        "client": m.klien,
        "project": m.nama_proyek,
        "project-number": m.no_dokumen,
        "job": m.pekerjaan,
        "date": m.tanggal.strftime("%d/%m/%Y"),
        "version": m.revisi,
        "engineer": m.penyusun,
        "checked-by": m.pemeriksa,
        "reviewer": m.peninjau,
    }
    baris = "\n".join(f"  {kunci}: {kutip(nilai or '-')}," for kunci, nilai in isian.items())
    return f"#show: calc-sheet.with(\n{baris}\n  logo: none,\n)"


def sumber_lembar_tanah(p: Proyek) -> str:
    """Berkas Typst lengkap yang dapat dikompilasi tanpa berkas lain."""
    return "\n".join(
        [
            TEMPLAT_LEMBAR.read_text(encoding="utf-8"),
            "// ============================================================",
            "// LEMBAR HITUNG: Tekanan Tanah pada Kepala Jembatan",
            "// ============================================================",
            _kop(p),
            "",
            *susun_lembar(p).baris,
            "",
        ]
    )
