"""Mode proyek: "Hitung beban + MIDAS" atau "Hitung beban saja".

Seluruh aturan mode hitung ada di :func:`proyek_hitung`: salinan proyek yang isian
khusus modelnya dinetralkan, sehingga hitungan, kombinasi, validasi, CSV, dan laporan
memakai kode yang sama untuk kedua mode. Proyek asli tidak pernah diubah, jadi
berganti mode tidak menghilangkan isian apa pun.
"""

from __future__ import annotations

from core.models import Proyek


def mode_hitung(proyek: Proyek) -> bool:
    """True bila proyek hanya menghitung beban, tanpa menulis MCT."""
    return proyek.mode == "hitung"


def proyek_hitung(proyek: Proyek) -> Proyek:
    """Salinan proyek tanpa ketergantungan pada model MIDAS.

    - tanpa tabel elemen, satu garis beban: hasil untuk seluruh lebar jembatan;
    - tinggi bidang angin dari isian manual;
    - load case dirujuk langsung, tanpa combo perantara, construction stage, maupun
      hasil response spectrum.

    Hash konfigurasinya tetap hash proyek asli agar semua keluaran dapat dipasangkan.
    """
    salinan = proyek.model_copy(
        update={
            "mode": "hitung",
            "beban_td": proyek.beban_td.model_copy(
                update={"elemen_model": [], "jumlah_garis_girder": 1}
            ),
            "beban_angin": proyek.beban_angin.model_copy(update={"sumber_tinggi": "manual"}),
            "opsi_kombinasi": proyek.opsi_kombinasi.model_copy(update={"mode_referensi": "flat"}),
            "gempa": proyek.gempa.model_copy(update={"mode_analisis": "static_equivalent"}),
            "load_cases": {
                kode: lc.model_copy(update={"sumber": "statik"}) if lc.dari_cs else lc
                for kode, lc in proyek.load_cases.items()
            },
        }
    )
    salinan._hash_asal = proyek.hash8
    return salinan


def proyek_efektif(proyek: Proyek) -> Proyek:
    """Proyek yang dipakai hitungan sesuai modenya."""
    return proyek_hitung(proyek) if mode_hitung(proyek) else proyek
