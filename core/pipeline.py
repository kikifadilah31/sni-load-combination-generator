"""Orkestrasi satu kali generate — dipakai CLI, antarmuka, dan uji golden.

Urutannya tetap: hitung pola → bangun kombinasi → hitung beban D → validasi →
(bila lolos) tulis seluruh keluaran. Validator dengan tingkat **error**
memblokir pembuatan berkas (PRD F-10).
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from datetime import datetime

from core.combos import Hasil, generate
from core.loads.lane_d import HasilPola, hitung_proyek
from core.mct.writer import tulis_semua
from core.mode import mode_hitung, proyek_efektif
from core.models import Proyek
from core.validate import LaporanValidasi, validasi
from report import csv as csv_report


@dataclass
class Paket:
    """Seluruh keluaran satu kali generate."""

    #: Proyek yang dihitung; pada mode hitung isian modelnya sudah dinetralkan.
    proyek: Proyek
    hasil: Hasil
    hasil_pola: list[HasilPola]
    laporan: LaporanValidasi
    berkas: dict[str, str | bytes] = field(default_factory=dict)

    @property
    def lolos(self) -> bool:
        return self.laporan.lolos

    @property
    def hash8(self) -> str:
        return self.proyek.hash8

    def teks(self, nama: str) -> str:
        """Isi berkas teks (bukan PDF) sebagai string."""
        isi = self.berkas[nama]
        return isi if isinstance(isi, str) else isi.decode("utf-8", "replace")

    def zip_bytes(self) -> bytes:
        """Seluruh berkas sebagai satu arsip ZIP (F-8.6)."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for nama, isi in self.berkas.items():
                data = isi.encode("utf-8") if isinstance(isi, str) else isi
                z.writestr(nama, data)
        return buf.getvalue()


def jalankan(
    proyek: Proyek,
    waktu: datetime | None = None,
    sertakan_pdf: bool = True,
) -> Paket:
    """Jalankan pipeline lengkap dan kembalikan seluruh keluaran.

    Pada mode "Hitung beban saja" tidak ada MCT; sebagai gantinya beban lalu lintas
    lengkap (termasuk truk "T" dan pejalan kaki) ikut ditulis.
    """
    asli, proyek = proyek, proyek_efektif(proyek)
    hanya_hitung = mode_hitung(proyek)
    hasil = generate(proyek)
    hasil_pola = hitung_proyek(proyek, hasil.daftar_pola)
    laporan = validasi(hasil)

    paket = Paket(proyek=proyek, hasil=hasil, hasil_pola=hasil_pola, laporan=laporan)
    if not laporan.lolos:
        # Validasi tetap diekspor agar pengguna tahu apa yang harus diperbaiki.
        paket.berkas["validasi.csv"] = csv_report.validasi_csv(laporan, proyek)
        return paket

    if not hanya_hitung:
        for b in tulis_semua(proyek, hasil, hasil_pola, waktu):
            paket.berkas[b.nama] = b.isi

    paket.berkas["rekap_kombinasi.csv"] = csv_report.rekap_kombinasi(hasil)
    paket.berkas["matriks_kombinasi.csv"] = csv_report.matriks_kombinasi(hasil)
    paket.berkas["daftar_load_case.csv"] = csv_report.daftar_load_case(hasil, hasil_pola)
    if hanya_hitung:
        paket.berkas["beban_lalu_lintas.csv"] = csv_report.beban_lalu_lintas(
            proyek, hasil.daftar_pola
        )
    else:
        paket.berkas["beban_D.csv"] = csv_report.beban_d(hasil_pola, proyek)
    if proyek.aktif("EWS") or proyek.aktif("EWL"):
        paket.berkas["beban_angin.csv"] = csv_report.beban_angin(proyek)
        if proyek.beban_angin.sumber_tinggi == "penampang":
            paket.berkas["beban_angin_elemen.csv"] = csv_report.beban_angin_elemen(proyek)
    if proyek.aktif("TA") or proyek.aktif("EAE"):
        paket.berkas["tekanan_tanah.csv"] = csv_report.tekanan_tanah(proyek)
        paket.berkas["tekanan_tanah_diagram.csv"] = csv_report.tekanan_tanah_diagram(proyek)
    if proyek.gempa.spektrum.aktif:
        paket.berkas["spektrum.csv"] = csv_report.spektrum(proyek)
    paket.berkas["validasi.csv"] = csv_report.validasi_csv(laporan, proyek)
    paket.berkas["audit.csv"] = csv_report.audit_csv(proyek)
    paket.berkas["audit.json"] = csv_report.audit_json(proyek, laporan)
    paket.berkas[f"{_slug(proyek)}.sniproj.json"] = asli.to_json()

    if sertakan_pdf:
        from report.pdf import buat_pdf, buat_pdf_lalu_lintas

        paket.berkas["laporan.pdf"] = buat_pdf(paket)
        if hanya_hitung:
            paket.berkas["beban_lalu_lintas.pdf"] = buat_pdf_lalu_lintas(proyek, hasil.daftar_pola)
    return paket


def _slug(proyek: Proyek) -> str:
    from core.naming import sanitasi_nama

    return sanitasi_nama(proyek.meta.nama_proyek) or "proyek"
