"""Status setiap langkah alur kerja (PRD §11), tanpa ketergantungan UI.

Modul ini mengembalikan kode status netral; antarmuka memetakan kode ke ikon
dan warnanya sendiri.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from core.combos import daftar_pola_proyek, estimasi_jumlah
from core.mode import mode_hitung, proyek_efektif
from core.model_midas import status_model

if TYPE_CHECKING:
    from core.models import Proyek
    from core.pipeline import Paket

KodeStatus = Literal["lengkap", "perhatian", "kosong", "error"]

#: Urutan langkah alur kerja.
LANGKAH = (
    "Proyek",
    "Geometri & Material",
    "Model MIDAS",
    "Load Case",
    "Pola Pembebanan",
    "Faktor Beban",
    "Gempa",
    "Beban Lalu Lintas",
    "Tekanan Tanah",
    "Beban Angin",
    "Generate",
    "Output",
)


def paket_sesuai(proyek: Proyek, paket: Paket | None) -> bool:
    """True bila hasil generate masih cocok dengan input saat ini."""
    return paket is not None and paket.hash8 == proyek.hash8


def status_langkah(proyek: Proyek, paket: Paket | None = None) -> dict[str, tuple[KodeStatus, str]]:
    """Status tiap langkah: ``{langkah: (kode, keterangan singkat)}``."""
    p = proyek_efektif(proyek)
    s: dict[str, tuple[KodeStatus, str]] = {}

    bernama = p.meta.nama_proyek and p.meta.nama_proyek != "Proyek Tanpa Nama"
    s["Proyek"] = ("lengkap", p.meta.nama_proyek) if bernama else ("kosong", "belum diberi nama")

    n = p.geometri.n_bentang
    panjang = f"{n} bentang, {sum(p.geometri.bentang_m):g} m"
    s["Geometri & Material"] = (
        ("perhatian", f"{n} bentang - lebih dari 6") if n > 6 else ("lengkap", panjang)
    )

    aktif = [k for k in p.load_cases if p.aktif(k)]
    s["Load Case"] = (
        ("lengkap", f"{len(aktif)} tipe beban aktif") if aktif else ("kosong", "belum ada")
    )

    try:
        pola = daftar_pola_proyek(p)
        s["Pola Pembebanan"] = ("lengkap", f"{len(pola)} pola ({p.pola.mode})")
    except ValueError as exc:
        s["Pola Pembebanan"] = ("perhatian", str(exc)[:40])

    n_dev = sum(len(v) for v in p.matriks_faktor.values())
    s["Faktor Beban"] = (
        ("perhatian", f"{n_dev} sel di-override") if n_dev else ("lengkap", "default SNI")
    )

    if p.aktif("EQ"):
        s["Gempa"] = (
            "lengkap",
            f"{len(p.gempa.sudut_deg)} sudut, {len(p.gempa.target_aktif)} target",
        )
    else:
        s["Gempa"] = ("kosong", "gempa nonaktif")

    # Pada mode hitung halaman Model MIDAS tidak tampil, dan beban lalu lintas selalu dihitung.
    s["Model MIDAS"] = ("kosong", "tidak dipakai") if mode_hitung(p) else status_model(p)

    if mode_hitung(p) or p.aktif("TD"):
        pola_siap = s["Pola Pembebanan"][0] == "lengkap"
        s["Beban Lalu Lintas"] = (
            ("lengkap", s["Pola Pembebanan"][1]) if pola_siap else ("perhatian", "pola belum siap")
        )
    else:
        s["Beban Lalu Lintas"] = ("kosong", "beban lajur D nonaktif")

    if p.aktif("EWS") or p.aktif("EWL"):
        if (
            p.aktif("EWS")
            and not p.beban_angin.tinggi_m
            and p.beban_angin.sumber_tinggi == "manual"
        ):
            s["Beban Angin"] = ("perhatian", "tinggi bidang angin H belum diisi")
        else:
            n_sudut = len(p.beban_angin.sudut_dipakai)
            s["Beban Angin"] = ("lengkap", f"V_B {p.beban_angin.v_b_kmh:g} km/jam, {n_sudut} sudut")
    else:
        s["Beban Angin"] = ("kosong", "angin nonaktif")

    if p.aktif("TA") or p.aktif("EAE"):
        from core.loads.tanah import hitung, ringkasan

        hasil_tanah = hitung(p)
        if hasil_tanah.peringatan or not hasil_tanah.varian:
            s["Tekanan Tanah"] = ("perhatian", (hasil_tanah.peringatan or ["varian kosong"])[0])
        else:
            s["Tekanan Tanah"] = ("lengkap", ringkasan(p))
    else:
        s["Tekanan Tanah"] = ("kosong", "TA dan EAE nonaktif")

    try:
        total = estimasi_jumlah(p)["TOTAL"]
        lewat = total > p.opsi_kombinasi.ambang_peringatan
        s["Generate"] = ("perhatian" if lewat else "lengkap", f"perkiraan {total} kombinasi")
    except ValueError:
        s["Generate"] = ("perhatian", "input belum lengkap")

    if paket is None:
        s["Output"] = ("kosong", "belum digenerate")
    elif not paket_sesuai(p, paket):
        s["Output"] = ("perhatian", "input berubah - generate ulang")
    elif not paket.lolos:
        s["Output"] = ("error", f"{len(paket.laporan.error)} error")
    else:
        s["Output"] = ("lengkap", f"{len(paket.berkas)} berkas siap")
    return s
