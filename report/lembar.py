"""Penyusun lembar hitung (calculation sheet) Typst, dipakai semua jenis beban.

Setiap langkah ditulis sebagai rumus, substitusi angka, lalu hasil dengan rujukan
pasalnya. Tata letaknya mengikuti templat kft-calc (``typst/lembar_hitung.typ``).
Substitusi juga dicatat di :attr:`Lembar.langkah` sehingga uji dapat menghitung ulang
teks yang tercetak dan mencocokkannya dengan hasil perhitungan.

Berkas ``.typ`` yang dihasilkan berdiri sendiri: templat dan gambar SVG tertanam.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from core import sni_data
from core.combos import estimasi_jumlah, kombinasi_dipakai
from core.factors import Faktor, Konteks, resolve
from core.models import Proyek
from report.data_laporan import DISCLAIMER

TEMPLAT_LEMBAR = Path(__file__).parent / "typst" / "lembar_hitung.typ"

SNI_1725 = "SNI 1725:2016"
SNI_2833 = "SNI 2833:2016"
PBM_2025 = "PBM 13/P/BM/2025"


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


def teks_bebas(teks: str) -> str:
    """Teks bebas di dalam markup Typst."""
    return f"#{kutip(teks)}"


def faktor_kombinasi(p: Proyek, kode: list[str]) -> dict[str, dict[str, Faktor]]:
    """Faktor beban ``kode`` pada tiap kombinasi aktif; faktor nol dilewati.

    Kombinasi yang menyala tetapi tidak menghasilkan apa pun (mis. Ekstrem II tanpa beban
    tumbukan dan banjir) juga dilewati, sehingga daftarnya sama dengan hasil Generate.
    """
    hasil: dict[str, dict[str, Faktor]] = {}
    jumlah = estimasi_jumlah(p)
    for kombinasi in kombinasi_dipakai(p):
        if not jumlah[kombinasi]:
            continue
        ctx = Konteks(
            kombinasi=kombinasi,
            keadaan_batas=sni_data.kombinasi_dasar()[kombinasi]["keadaan_batas"],
        )
        ada = {k: x for k in kode if (x := resolve(k, ctx, p)) is not None and x.nilai}
        if ada:
            hasil[kombinasi] = ada
    return hasil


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
        kiri: int = 2,
    ) -> None:
        """Tabel; ``kiri`` kolom pertama rata kiri, sisanya angka rata kanan.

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
            f"  align: (x, y) => if x < {kiri} {{ left + horizon }} else {{ right + horizon }},",
            f"  table.header({', '.join(isi)}),",
        )
        for i, sel in enumerate(baris):
            tulis = [f"[*{s}*]" if i in tebal else f"[{s}]" for s in sel]
            self.tulis(f"  {', '.join(tulis)},")
        self.tulis(")", "]", "")

    def penutup(self, p: Proyek) -> None:
        """Batasan pemakaian dan identitas konfigurasi di akhir lembar."""
        self.tulis(
            "",
            f"#text(size: 8.5pt)[_Batasan:_ {teks_bebas(DISCLAIMER.replace('**', ''))}]",
            "",
            f"#text(size: 8pt, fill: luma(90))[SNI-MCT Generator {p.tool_version}, "
            f"konfigurasi {p.hash8}]",
        )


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


def sumber_lembar(p: Proyek, judul: str, lb: Lembar) -> str:
    """Berkas Typst lengkap yang dapat dikompilasi tanpa berkas lain."""
    return "\n".join(
        [
            TEMPLAT_LEMBAR.read_text(encoding="utf-8"),
            "// ============================================================",
            f"// LEMBAR HITUNG: {judul}",
            "// ============================================================",
            _kop(p),
            "",
            *lb.baris,
            "",
        ]
    )
