"""Migrasi skema berkas proyek (PRD F-1.4).

Setiap perubahan struktur ``*.sniproj.json`` menaikkan ``SCHEMA_VERSION`` di
``core/models.py`` dan menambah satu fungsi di :data:`MIGRASI`. Fungsi
menerima dict mentah dan mengembalikan dict untuk versi berikutnya.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from core import sni_data
from core.models import SCHEMA_VERSION, TOOL_VERSION


def _1_0_ke_1_1(data: dict[str, Any]) -> dict[str, Any]:
    """v1.1: temperatur gradien berarah, gempa vertikal, ASD sesuai pedoman.

    Tiga hal yang berubah dan perlu diselaraskan pada berkas lama:

    1. ``TG`` kini punya varian P/N. Berkas v1.0 menyimpan ``varian: []``
       sehingga tanpa migrasi tidak ada load case TG yang terbentuk.
    2. Tipe beban ``EQV`` baru. Halaman Load Case mengiterasi seluruh tipe
       beban dari YAML lalu mengakses ``proyek.load_cases[kode]``, jadi entri
       yang hilang akan melempar ``KeyError``.
    3. Kombinasi ``ASD`` lama diganti ``ASD_NG`` (Layan I) dan ``ASD_EQ``
       (Ekstrem I x 0,70 gempa) sesuai Pedoman No. 13/P/BM/2025 Ps.5.1.5.
    """
    from core.models import LoadCaseConfig, default_load_cases

    load_cases = data.setdefault("load_cases", {})
    if isinstance(load_cases, dict):
        tg = load_cases.get("TG")
        if isinstance(tg, dict) and not tg.get("varian"):
            tg["varian"] = ["P", "N"]
        bawaan = default_load_cases()
        for kode, lc in bawaan.items():
            if kode not in load_cases:
                load_cases[kode] = lc.model_dump(mode="json")
            elif isinstance(load_cases[kode], LoadCaseConfig):  # pragma: no cover
                load_cases[kode] = load_cases[kode].model_dump(mode="json")

    opsi = data.setdefault("opsi_kombinasi", {})
    if isinstance(opsi, dict):
        aktif = opsi.setdefault("kombinasi_aktif", {})
        tab = opsi.setdefault("tab_desain", {})
        if isinstance(aktif, dict):
            asd_lama = bool(aktif.pop("ASD", False))
            aktif.setdefault("ASD_EQ", asd_lama)
            aktif.setdefault("ASD_NG", False)
            aktif.setdefault("FT_INF", False)
        if isinstance(tab, dict):
            tab_lama = tab.pop("ASD", None)
            tab.setdefault("ASD_EQ", tab_lama or ["GEN"])
            tab.setdefault("ASD_NG", ["GEN"])
            tab.setdefault("FT_INF", tab.get("FT") or ["CONC"])

    matriks = data.get("matriks_faktor")
    if isinstance(matriks, dict) and "ASD" in matriks:
        matriks["ASD_EQ"] = matriks.pop("ASD")

    return data


def _1_1_ke_1_2(data: dict[str, Any]) -> dict[str, Any]:
    """v1.2: kode MIDAS untuk beban penurunan.

    LCTYPE penurunan adalah ``STL`` (settlement); ``SM`` ditolak MIDAS dan
    membuat load case tidak dapat diimpor. Karena ``SE_n`` ditulis ke
    ``*STLDCASE``, baris kombinasi juga harus merujuknya sebagai ``ST``, bukan
    ``SM`` yang menunjuk load case Support Settlement Analysis di section lain.

    Nilai hanya diperbarui bila masih sama dengan default lama, sehingga
    penyesuaian yang sudah dilakukan pengguna tidak tertimpa.
    """
    lc = (data.get("load_cases") or {}).get("ES")
    if isinstance(lc, dict):
        if lc.get("lctype") == "SM":
            lc["lctype"] = "STL"
        if lc.get("anal") == "SM":
            lc["anal"] = "ST"
    return data


def _1_2_ke_1_3(data: dict[str, Any]) -> dict[str, Any]:
    """v1.3: susut & rangkak tidak lagi bertipe Construction Stage.

    ``LCTYPE = CS`` membuat load case tidak dapat dipanggil di load
    combination sama sekali. Untuk sumber statik, tipe yang benar adalah
    ``USER``; bila susut & rangkak diambil dari hasil construction stage,
    beban ini tidak ditulis ke ``*STLDCASE`` sehingga LCTYPE tidak dipakai.

    Field ``sumber`` dan ``nama_cs`` punya nilai default sehingga berkas
    lama termuat tanpa perlakuan khusus.
    """
    load_cases = data.get("load_cases") or {}
    lc = load_cases.get("SH")
    if isinstance(lc, dict) and lc.get("lctype") == "CS":
        lc["lctype"] = "USER"

    # Isi nama hasil CS bawaan agar pengguna punya titik awal untuk diedit,
    # bukan daftar kosong yang langsung memicu V-17 saat sumber diubah ke CS.
    for kode in sni_data.grup_sumber_cs():
        entri = load_cases.get(kode)
        if isinstance(entri, dict) and not entri.get("nama_cs"):
            entri["nama_cs"] = sni_data.nama_cs_default(kode)
    return data


def _1_3_ke_1_4(data: dict[str, Any]) -> dict[str, Any]:
    """v1.4: opsi lampiran matriks faktor pada laporan PDF.

    Hanya penambahan field opsional bernilai default, jadi tidak ada yang
    perlu diubah. Versinya tetap dinaikkan supaya tools lama menolak berkas
    baru dengan pesan jelas alih-alih gagal karena field tak dikenal.
    """
    return data


def _1_4_ke_1_5(data: dict[str, Any]) -> dict[str, Any]:
    """v1.5: nama load case response spectrum dapat diatur pengguna.

    Field ``gempa.nama_rs`` bersifat aditif dan bernilai default, jadi tidak
    ada yang perlu diubah. Versinya tetap dinaikkan supaya tools lama menolak
    berkas baru dengan pesan jelas.
    """
    return data


def _1_5_ke_1_6(data: dict[str, Any]) -> dict[str, Any]:
    """v1.6: ekspansi tanda gempa kini berlaku juga untuk response spectrum.

    Sebelumnya ``ekspansi_tanda = true`` pada mode response spectrum diabaikan
    diam-diam. Nilai itu dimatikan agar jumlah kombinasi Ekstrem I berkas lama
    tidak melonjak empat kali tanpa pemberitahuan; pengguna tinggal
    mencentangnya bila memang menginginkannya.
    """
    gempa = data.get("gempa")
    if not isinstance(gempa, dict):
        return data
    # Default model kini True; berkas lama tanpa field ini dulu berarti False.
    gempa.setdefault("ekspansi_tanda", False)
    if gempa.get("mode_analisis", "response_spectrum") == "response_spectrum":
        gempa["ekspansi_tanda"] = False
    return data


def _1_6_ke_1_7(data: dict[str, Any]) -> dict[str, Any]:
    """v1.7: kombinasi ASD dengan gempa hanya untuk target fondasi.

    Sebelumnya ASD_EQ diekspansi ke seluruh target desain gempa. Target
    bernama ``PDS`` (bawaan tools untuk pondasi) ditandai ``untuk_asd``;
    target lain tidak. Bila tidak ada yang cocok, validator V-20 meminta
    pengguna menandainya sendiri.
    """
    gempa = data.get("gempa")
    if not isinstance(gempa, dict):
        return data
    for t in gempa.get("target") or []:
        if isinstance(t, dict) and "untuk_asd" not in t:
            t["untuk_asd"] = str(t.get("nama", "")).strip().upper() == "PDS"
    return data


def _1_7_ke_1_8(data: dict[str, Any]) -> dict[str, Any]:
    """v1.8: prefix load case penurunan ``SE`` menjadi ``ES`` sesuai SNI.

    ``SE`` berasal dari salah ketik PRD. Hanya nama bawaan yang diganti;
    nama yang sudah diubah pengguna dibiarkan karena bisa jadi sudah
    dipakai di model.
    """
    lc = (data.get("load_cases") or {}).get("ES")
    if isinstance(lc, dict) and lc.get("nama") == "SE":
        lc["nama"] = "ES"
    return data


def _1_8_ke_1_9(data: dict[str, Any]) -> dict[str, Any]:
    """v1.9: LCTYPE temperatur gradien ``T`` menjadi ``TPG``.

    ``T`` adalah tipe temperatur seragam. Hanya nilai bawaan lama yang
    diganti; kode yang sudah diubah pengguna dibiarkan.
    """
    lc = (data.get("load_cases") or {}).get("TG")
    if isinstance(lc, dict) and lc.get("lctype") == "T":
        lc["lctype"] = "TPG"
    return data


def _1_9_ke_1_10(data: dict[str, Any]) -> dict[str, Any]:
    """v1.10: LCTYPE angin pada kendaraan ``W`` menjadi ``WL``.

    ``W`` adalah tipe angin pada struktur. Hanya nilai bawaan lama yang
    diganti; kode yang sudah diubah pengguna dibiarkan.
    """
    lc = (data.get("load_cases") or {}).get("EWL")
    if isinstance(lc, dict) and lc.get("lctype") == "W":
        lc["lctype"] = "WL"
    return data


def _1_10_ke_1_11(data: dict[str, Any]) -> dict[str, Any]:
    """v1.11: tabel panjang elemen model dan pilihan sumber panjang bentang.

    Kedua field bersifat aditif dan bernilai default, jadi tidak ada yang
    perlu diubah. Versinya tetap dinaikkan supaya tools lama menolak berkas
    baru dengan pesan jelas.
    """
    return data


def _1_11_ke_1_12(data: dict[str, Any]) -> dict[str, Any]:
    """v1.12: pengaturan penerapan gaya rem (``beban_tb``).

    Sub-model baru bernilai default, jadi tidak ada yang perlu diubah.
    Versinya tetap dinaikkan supaya tools lama menolak berkas baru dengan
    pesan jelas.
    """
    return data


def _1_12_ke_1_13(data: dict[str, Any]) -> dict[str, Any]:
    """v1.13: alinemen horizontal dan penerapan gaya sentrifugal (``beban_tr``).

    Kedua sub-model baru bernilai default, jadi tidak ada yang perlu diubah.
    Alinemen kosong berarti lurus, dan tools tidak menulis TR - perilaku
    proyek lama tidak berubah.
    """
    return data


def _1_13_ke_1_14(data: dict[str, Any]) -> dict[str, Any]:
    """v1.14: perhitungan beban angin (``beban_angin``).

    Sub-model baru bernilai default. Tinggi bidang angin kosong berarti EWS
    tidak ditulis, dan mode transversal mempertahankan varian ``P`` / ``N``,
    jadi kombinasi proyek lama tidak berubah.
    """
    return data


def _1_14_ke_1_15(data: dict[str, Any]) -> dict[str, Any]:
    """v1.15: impor MCT model dan beban angin dari tinggi penampang.

    Field baru bernilai default: elemen tanpa penampang dan sumber tinggi
    angin manual, jadi keluaran proyek lama tidak berubah.
    """
    return data


def _1_15_ke_1_16(data: dict[str, Any]) -> dict[str, Any]:
    """v1.16: respons spektra SNI 2833 dan beban masa konstruksi.

    Seluruh sub-model baru bernilai default dan nonaktif, jadi keluaran
    proyek lama tidak berubah. Mode prategang bawaan proyek baru adalah
    ``total``; proyek lama selalu memakai PR + PR_SEC terpisah.
    """
    data.setdefault("mode_prategang", "terpisah")
    return data


def _1_16_ke_1_17(data: dict[str, Any]) -> dict[str, Any]:
    """v1.17: masukan tekanan tanah (``tekanan_tanah``) bernilai default.

    Hanya menambah perhitungan dan laporan; MCT proyek lama tidak berubah.
    """
    return data


def _1_17_ke_1_18(data: dict[str, Any]) -> dict[str, Any]:
    """v1.18: mode kp "grafik" (``kp_grafik``, Gambar 2 / 3 x faktor reduksi R).

    Field baru bernilai default; tebal dinding kini diartikan tebal di dasar
    dinding, yang sama dengan sebelumnya karena theta bawaan 90 derajat.
    """
    return data


def _1_18_ke_1_19(data: dict[str, Any]) -> dict[str, Any]:
    """v1.19: lebar bersih dan lebar trotoar dalam meter (sebelumnya mm)."""
    geo = data.get("geometri")
    if isinstance(geo, dict):
        for lama, baru in (
            ("lebar_bersih_mm", "lebar_bersih_m"),
            ("lebar_trotoar_mm", "lebar_trotoar_m"),
        ):
            if lama in geo:
                nilai = geo.pop(lama)
                geo[baru] = None if nilai is None else float(nilai) / 1000.0
    return data


def _1_19_ke_1_20(data: dict[str, Any]) -> dict[str, Any]:
    """v1.20: tekanan tanah aktif gempa (SNI 2833 Ps.9.6, load case EAE).

    Field baru ``tekanan_tanah.sumber_as``, ``as_manual``, dan ``kv`` punya
    nilai bawaan, dan load case EAE dilengkapi validator ``load_cases``
    (nonaktif). Berkas lama tidak perlu diubah.
    """
    return data


def _1_20_ke_1_21(data: dict[str, Any]) -> dict[str, Any]:
    """v1.21: mode "Hitung beban saja" di halaman Beban Lalu Lintas.

    Field baru ``beban_td.mode`` bernilai bawaan "midas", yaitu perilaku lama.
    Berkas lama tidak perlu diubah.
    """
    return data


def _1_21_ke_1_22(data: dict[str, Any]) -> dict[str, Any]:
    """v1.22: metode Geofoam di Tekanan Tanah; field barunya memakai nilai bawaan."""
    return data


def _1_22_ke_1_23(data: dict[str, Any]) -> dict[str, Any]:
    """v1.23: klien, pekerjaan, dan peninjau untuk kop lembar hitung; bawaannya kosong."""
    return data


def _1_23_ke_1_24(data: dict[str, Any]) -> dict[str, Any]:
    """v1.24: mode "Hitung beban saja" berlaku untuk seluruh proyek.

    ``beban_td.mode`` (hanya lalu lintas) pindah menjadi ``mode`` proyek.
    """
    td = data.get("beban_td")
    lama = td.pop("mode", "midas") if isinstance(td, dict) else "midas"
    data.setdefault("mode", lama)
    return data


def _1_24_ke_1_25(data: dict[str, Any]) -> dict[str, Any]:
    """v1.25: beban hidup selalu ikut pola pembebanan; ``ikut_pola`` dihapus.

    Mematikannya membuat beban itu hilang dari semua kombinasi, dan pada TA
    sakelarnya tidak pernah berpengaruh (OQ-8).

    Kombinasi ASD hanya untuk fondasi, jadi tabnya ``GEN`` (OQ-6). Bawaan lama
    keliru menulisnya ke tab Concrete; hanya bawaan itu yang diganti, pilihan
    lain dari pengguna dibiarkan.
    """
    for lc in (data.get("load_cases") or {}).values():
        if isinstance(lc, dict):
            lc.pop("ikut_pola", None)
    tab = (data.get("opsi_kombinasi") or {}).get("tab_desain")
    if isinstance(tab, dict):
        tab.pop("ASD", None)
        for kode, bawaan_lama in (("ASD_EQ", ["CONC"]), ("ASD_NG", ["GEN", "CONC"])):
            if tab.get(kode) == bawaan_lama:
                tab[kode] = ["GEN"]
    return data


#: {versi_asal: (versi_tujuan, fungsi)}
MIGRASI: dict[str, tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = {
    "1.0": ("1.1", _1_0_ke_1_1),
    "1.1": ("1.2", _1_1_ke_1_2),
    "1.2": ("1.3", _1_2_ke_1_3),
    "1.3": ("1.4", _1_3_ke_1_4),
    "1.4": ("1.5", _1_4_ke_1_5),
    "1.5": ("1.6", _1_5_ke_1_6),
    "1.6": ("1.7", _1_6_ke_1_7),
    "1.7": ("1.8", _1_7_ke_1_8),
    "1.8": ("1.9", _1_8_ke_1_9),
    "1.9": ("1.10", _1_9_ke_1_10),
    "1.10": ("1.11", _1_10_ke_1_11),
    "1.11": ("1.12", _1_11_ke_1_12),
    "1.12": ("1.13", _1_12_ke_1_13),
    "1.13": ("1.14", _1_13_ke_1_14),
    "1.14": ("1.15", _1_14_ke_1_15),
    "1.15": ("1.16", _1_15_ke_1_16),
    "1.16": ("1.17", _1_16_ke_1_17),
    "1.17": ("1.18", _1_17_ke_1_18),
    "1.18": ("1.19", _1_18_ke_1_19),
    "1.19": ("1.20", _1_19_ke_1_20),
    "1.20": ("1.21", _1_20_ke_1_21),
    "1.21": ("1.22", _1_21_ke_1_22),
    "1.22": ("1.23", _1_22_ke_1_23),
    "1.23": ("1.24", _1_23_ke_1_24),
    "1.24": ("1.25", _1_24_ke_1_25),
}


def migrasi(data: dict[str, Any]) -> dict[str, Any]:
    """Naikkan ``data`` berturut-turut sampai versi skema saat ini."""
    versi = str(data.get("schema_version", SCHEMA_VERSION))
    dilalui: set[str] = set()
    while versi != SCHEMA_VERSION:
        if versi in dilalui:
            raise ValueError(f"Migrasi berputar pada schema_version {versi!r}")
        dilalui.add(versi)
        langkah = MIGRASI.get(versi)
        if langkah is None:
            raise ValueError(
                f"Berkas proyek memakai schema_version {versi!r} yang tidak dikenal "
                f"(tools mendukung {SCHEMA_VERSION!r}). Perbarui tools atau berkas."
            )
        versi_tujuan, fungsi = langkah
        data = fungsi(data)
        data["schema_version"] = versi_tujuan
        versi = versi_tujuan
    # Berkas tanpa ``schema_version`` diperlakukan sebagai versi saat ini dan
    # distempel di sini agar hasil migrasi selalu membawa versinya.
    data["schema_version"] = SCHEMA_VERSION
    # Versi tools mencatat siapa yang MENGHASILKAN keluaran, bukan siapa yang
    # dulu menulis berkas proyeknya.
    data["tool_version"] = TOOL_VERSION
    return data


def kombinasi_dikenal() -> set[str]:
    """Kode kombinasi dasar yang sah pada skema saat ini."""
    return set(sni_data.kombinasi_dasar())
