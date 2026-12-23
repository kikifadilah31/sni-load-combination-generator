"""Validator V-01 … V-44 (PRD F-10).

Tiga tingkat: **error** memblokir pembuatan output, **warning** boleh lanjut
tetapi wajib tercetak di laporan, **info** sekadar catatan.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from core import sni_data
from core.combos import Hasil
from core.loads.alinemen import (
    bagian_tak_tercakup,
    format_sta,
    periksa_segmen,
    periksa_urutan,
)
from core.loads.angin import (
    data_angin,
    ews_dapat_ditulis,
    faktor_minimum,
    minimum_kn_m,
    rekap_angin_elemen,
    varian_angin,
)
from core.loads.elemen import TOLERANSI_PANJANG, id_duplikat, selisih_panjang
from core.loads.lane_d import elemen_proyek, jumlah_lajur, rentang_sta_bentang
from core.mct.formatting import bersihkan_deskripsi
from core.mode import mode_hitung
from core.model_midas import nomor_manual
from core.models import Proyek
from core.naming import sanitasi_nama

Tingkat = Literal["error", "warning", "info"]

_NAMA_LEGAL = re.compile(r"^[A-Za-z0-9_\-]+$")

#: Karakter yang merusak struktur baris MCT bila muncul di nama elemen atau
#: structure group: koma memisah field, titik koma mengawali komentar, dan
#: bintang mengawali nama section.
_KARAKTER_MERUSAK_MCT = frozenset({",", ";", "*", '"', "\n", "\r"})


@dataclass(frozen=True)
class Temuan:
    kode: str
    tingkat: Tingkat
    pesan: str
    lokasi: str = ""


@dataclass
class LaporanValidasi:
    temuan: list[Temuan]

    @property
    def error(self) -> list[Temuan]:
        return [t for t in self.temuan if t.tingkat == "error"]

    @property
    def warning(self) -> list[Temuan]:
        return [t for t in self.temuan if t.tingkat == "warning"]

    @property
    def info(self) -> list[Temuan]:
        return [t for t in self.temuan if t.tingkat == "info"]

    @property
    def lolos(self) -> bool:
        """False bila ada error — output tidak boleh dibuat."""
        return not self.error

    def ringkas(self) -> str:
        return f"{len(self.error)} error, {len(self.warning)} peringatan, {len(self.info)} info"


def validasi(hasil: Hasil) -> LaporanValidasi:
    """Jalankan seluruh aturan validasi terhadap hasil generate."""
    proyek = hasil.proyek
    reg = hasil.registry
    t: list[Temuan] = []
    maks = sni_data.panjang_nama_maks()
    # Aturan yang hanya menyangkut MCT dan model MIDAS tidak berlaku pada mode hitung.
    hitung_saja = mode_hitung(proyek)

    # -- V-01: nama load case ------------------------------------------------
    terlihat: set[str] = set()
    for lc in reg.load_cases:
        if lc.nama in terlihat:
            t.append(Temuan("V-01", "error", f"Nama load case duplikat: {lc.nama}", lc.nama))
        terlihat.add(lc.nama)
        if hitung_saja:
            continue
        if not _NAMA_LEGAL.match(lc.nama):
            t.append(
                Temuan(
                    "V-01",
                    "error",
                    f"Nama load case {lc.nama!r} memuat karakter ilegal untuk MCT; "
                    f"saran: {sanitasi_nama(lc.nama)!r}",
                    lc.nama,
                )
            )
        if len(lc.nama) > maks:
            t.append(
                Temuan(
                    "V-01",
                    "error",
                    f"Nama load case {lc.nama!r} ({len(lc.nama)} karakter) melebihi "
                    f"batas {maks} karakter",
                    lc.nama,
                )
            )

    nama_perantara = {c.nama for c in reg.perantara}
    tersedia = terlihat | nama_perantara

    # -- V-02 & V-03: referensi dan nama kombinasi ---------------------------
    nama_kombinasi: set[str] = set()
    for k in hasil.kombinasi:
        if k.nama in nama_kombinasi:
            t.append(Temuan("V-03", "error", f"Nama kombinasi duplikat: {k.nama}", k.nama))
        nama_kombinasi.add(k.nama)
        for b in k.baris:
            # Baris non-ST/non-CB menunjuk hasil analisis lain (RS, MV, SM, CS)
            # yang lahir di model, bukan di berkas tulisan tools ini.
            if b.anal not in ("ST", "CB") or b.load_case in tersedia:
                continue
            t.append(
                Temuan(
                    "V-02",
                    "error",
                    f"Kombinasi {k.nama} merujuk load case {b.load_case!r} yang tidak terdefinisi",
                    k.nama,
                )
            )

    for c in reg.perantara:
        for anal_anggota, nama, _f in c.anggota:
            # Hanya anggota bertipe ST yang menunjuk *STLDCASE tulisan tools.
            # Selebihnya (CS dari construction stage, RS dari response spectrum)
            # dibuat MIDAS dari analisisnya sendiri sehingga tidak dapat dicek
            # di sini - keberadaannya tanggung jawab model, bukan berkas ini.
            if anal_anggota != "ST":
                continue
            if nama not in tersedia:
                t.append(
                    Temuan(
                        "V-02",
                        "error",
                        f"Combo perantara {c.nama} merujuk load case {nama!r} "
                        f"yang tidak terdefinisi",
                        c.nama,
                    )
                )

    # -- V-04 & V-05: isi kombinasi ------------------------------------------
    for k in hasil.kombinasi:
        info = sni_data.kombinasi_dasar()[k.dasar]
        if not info.get("tanpa_beban_permanen") and not any(b.kode_beban == "MS" for b in k.baris):
            t.append(
                Temuan(
                    "V-04",
                    "error",
                    f"Kombinasi {k.nama} tidak memuat beban permanen MS",
                    k.nama,
                )
            )
        if not k.baris or all(b.faktor == 0 for b in k.baris):
            t.append(
                Temuan(
                    "V-05", "error", f"Seluruh faktor pada kombinasi {k.nama} bernilai 0", k.nama
                )
            )

    # -- V-06: geometri ------------------------------------------------------
    if not proyek.geometri.bentang_m or any(L <= 0 for L in proyek.geometri.bentang_m):
        t.append(Temuan("V-06", "error", "Panjang bentang kosong atau ≤ 0 m", "geometri"))

    # -- V-13: banjir bersama tumbukan ---------------------------------------
    eksklusif = sni_data.kombinasi_dasar()["E2"].get("sub_varian", {})
    grup_banjir = set(eksklusif.get("EU", {}).get("beban", []))
    grup_tumbuk = set(eksklusif.get("TC", {}).get("beban", [])) | set(
        eksklusif.get("TV", {}).get("beban", [])
    )
    for k in hasil.kombinasi:
        kode_dipakai = {b.kode_beban for b in k.baris}
        if kode_dipakai & grup_banjir and kode_dipakai & grup_tumbuk:
            t.append(
                Temuan(
                    "V-13",
                    "error",
                    f"Kombinasi {k.nama} memuat banjir bersama tumbukan — dilarang SNI",
                    k.nama,
                )
            )

    # -- V-07: ledakan jumlah kombinasi --------------------------------------
    ambang = proyek.opsi_kombinasi.ambang_peringatan
    if hasil.jumlah > ambang:
        t.append(
            Temuan(
                "V-07",
                "warning",
                f"Jumlah kombinasi {hasil.jumlah} melebihi ambang {ambang}. "
                f"Pertimbangkan mode pola tereduksi atau matikan dimensi yang tidak perlu.",
                "kombinasi",
            )
        )

    # -- V-08: deviasi dari default SNI --------------------------------------
    for kombinasi, sel in proyek.matriks_faktor.items():
        for kode_ov, ov in sel.items():
            t.append(
                Temuan(
                    "V-08",
                    "warning",
                    f"DEVIASI: {kombinasi}.{kode_ov} di-override menjadi "
                    f"{ov.nilai:g} — {ov.alasan}",
                    f"{kombinasi}.{kode_ov}",
                )
            )
    if proyek.opsi_kombinasi.kuat_iv_aashto:
        t.append(
            Temuan(
                "V-08",
                "warning",
                "DEVIASI: opsi γ_p Kuat IV = 1,50 (praktik AASHTO) aktif — "
                "nilai ini di luar SNI 1725:2016",
                "K4",
            )
        )

    # -- V-09: beban aktif yang tidak terpakai -------------------------------
    dipakai_kode = {b.kode_beban for k in hasil.kombinasi for b in k.baris}
    for kode_lc in proyek.load_cases:
        if proyek.aktif(kode_lc) and kode_lc not in dipakai_kode:
            t.append(
                Temuan(
                    "V-09",
                    "warning",
                    f"Tipe beban {kode_lc} aktif tetapi tidak muncul di kombinasi mana pun "
                    f"(faktor 0 pada seluruh kombinasi yang dipilih)",
                    kode_lc,
                )
            )

    # -- V-10: beban relevan yang dimatikan ----------------------------------
    for kode_tipe, info in sni_data.tipe_beban().items():
        tipe_cfg = proyek.load_cases.get(kode_tipe)
        if tipe_cfg and not tipe_cfg.aktif and info.get("aktif_default"):
            t.append(
                Temuan(
                    "V-10",
                    "info",
                    f"Tipe beban {kode_tipe} ({info['nama']}) aktif secara default menurut "
                    f"SNI tetapi dimatikan pengguna",
                    kode_tipe,
                )
            )

    # -- V-11: Layan II pada struktur non-baja -------------------------------
    ada_s2 = any(k.dasar == "S2" for k in hasil.kombinasi)
    if ada_s2 and not proyek.material.is_baja:
        t.append(
            Temuan(
                "V-11",
                "warning",
                "Layan II aktif padahal material bangunan atas bukan baja; "
                "Layan II adalah kontrol leleh struktur baja (Pasal 6.1)",
                "S2",
            )
        )

    # -- V-12: faktor pengubah respons ---------------------------------------
    if proyek.eta.terapkan and proyek.eta.total < 0.95:
        t.append(
            Temuan(
                "V-12",
                "warning",
                f"η_D·η_R·η_I = {proyek.eta.total:.4f} < 0,95 pada keadaan batas ultimit "
                f"(Pasal 5.5–5.7 mensyaratkan ≥ 0,95)",
                "eta",
            )
        )

    # -- V-14: jumlah lajur vs lebar bersih ----------------------------------
    g = proyek.geometri
    n_tabel = jumlah_lajur(g.lebar_bersih_m, g.median)
    if g.jumlah_lajur_override is not None and g.jumlah_lajur_override != n_tabel:
        t.append(
            Temuan(
                "V-14",
                "warning",
                f"Jumlah lajur di-override menjadi {g.jumlah_lajur_override} sedangkan "
                f"Tabel 11 memberikan {n_tabel} untuk lebar bersih {g.lebar_bersih_m:g} m",
                "geometri",
            )
        )

    # -- V-15: faktor beban hidup vs material --------------------------------
    diharapkan = float(
        sni_data.sni()["tabel_12_13"]["nilai"][proyek.material.kunci_gamma_ll]["ultimit_biasa"]
    )
    # η mengalikan faktor akhir (Ps.5.5–5.7); nilai ber-η tetap dianggap sah.
    boleh = {diharapkan}
    if proyek.eta.terapkan and proyek.eta.total > 0:
        boleh |= {diharapkan * proyek.eta.total, diharapkan / proyek.eta.total}
    for k in hasil.kombinasi:
        if k.dasar != "K1":
            continue
        for b in k.baris:
            if b.kode_beban in sni_data.grup_beban_hidup() and not any(
                abs(abs(b.faktor) - nilai) < 1e-9 for nilai in boleh
            ):
                t.append(
                    Temuan(
                        "V-15",
                        "warning",
                        f"Faktor beban hidup {b.faktor:g} pada {k.nama} tidak sesuai material "
                        f"({proyek.material.kunci_gamma_ll} → {diharapkan:g}, Tabel 12/13)",
                        k.nama,
                    )
                )
                break

    # -- V-16: nama elemen / structure group ---------------------------------
    # Berbeda dari deskripsi, nama elemen dan group ditulis apa adanya ke MCT
    # karena harus cocok persis dengan model MIDAS. Tools tidak boleh
    # membersihkannya diam-diam; yang bermasalah hanya diperingatkan.
    for nilai in [] if hitung_saja else proyek.beban_td.elemen.nilai:
        salah = sorted({c for c in nilai if c in _KARAKTER_MERUSAK_MCT})
        if salah:
            t.append(
                Temuan(
                    "V-16",
                    "warning",
                    f"Nama {'group' if proyek.beban_td.elemen.mode == 'group' else 'elemen'} "
                    f"{nilai!r} memuat karakter yang merusak struktur MCT: "
                    f"{' '.join(salah)}. Nama ini ditulis apa adanya karena harus cocok "
                    f"dengan model MIDAS - ganti namanya di model bila impor gagal.",
                    "beban_td.elemen",
                )
            )

    # -- V-17 & V-18: beban bersumber construction stage ---------------------
    for kode_cs in sni_data.grup_sumber_cs():
        cfg_cs = proyek.load_cases.get(kode_cs)
        if not cfg_cs or not cfg_cs.aktif or not cfg_cs.dari_cs:
            continue
        if not cfg_cs.nama_cs:
            t.append(
                Temuan(
                    "V-17",
                    "error",
                    f"Beban {kode_cs} bersumber construction stage tetapi tidak ada nama "
                    f"load case CS yang diisi. Combo perantara C_{cfg_cs.nama} akan kosong "
                    f"dan seluruh kombinasi yang merujuknya rusak.",
                    kode_cs,
                )
            )
        # Nama hasil CS ditulis apa adanya karena harus cocok persis dengan
        # model MIDAS; yang bermasalah hanya diperingatkan, tidak diubah.
        for nama_cs in cfg_cs.nama_cs:
            salah = sorted({c for c in nama_cs if c in _KARAKTER_MERUSAK_MCT})
            if salah:
                t.append(
                    Temuan(
                        "V-18",
                        "warning",
                        f"Nama load case construction stage {nama_cs!r} pada {kode_cs} "
                        f"memuat karakter yang merusak struktur MCT: {' '.join(salah)}. "
                        f"Nama ditulis apa adanya karena harus cocok dengan model MIDAS.",
                        kode_cs,
                    )
                )

    # -- V-19: nama load case response spectrum ------------------------------
    # Sama seperti V-16 dan V-18: nama ditulis apa adanya karena harus cocok
    # persis dengan Response Spectrum Analysis Data di model MIDAS.
    if proyek.aktif("EQ") and proyek.gempa.mode_analisis == "response_spectrum":
        for c in reg.perantara:
            for anal_anggota, nama_rs, _f in c.anggota:
                if anal_anggota != "RS":
                    continue
                salah = sorted({ch for ch in nama_rs if ch in _KARAKTER_MERUSAK_MCT})
                if salah:
                    t.append(
                        Temuan(
                            "V-19",
                            "warning",
                            f"Nama load case response spectrum {nama_rs!r} memuat karakter "
                            f"yang merusak struktur MCT: {' '.join(salah)}. Nama ditulis apa "
                            f"adanya karena harus cocok dengan model MIDAS.",
                            c.nama,
                        )
                    )

    # -- V-20: ASD dengan gempa tanpa target fondasi --------------------------
    if (
        proyek.aktif("EQ")
        and proyek.opsi_kombinasi.kombinasi_aktif.get("ASD_EQ")
        and not any(tg.untuk_asd for tg in proyek.gempa.target_aktif)
    ):
        t.append(
            Temuan(
                "V-20",
                "warning",
                "Kombinasi ASD dengan gempa aktif, tetapi tidak ada target desain gempa "
                "yang ditandai untuk ASD (fondasi), sehingga tidak satu pun kombinasi "
                "ASD_EQ dibuat. Tandai target fondasi di halaman Gempa.",
                "ASD_EQ",
            )
        )

    # -- V-21: deskripsi melebihi batas panjang DESC MIDAS --------------------
    maks = sni_data.panjang_deskripsi_maks()
    deskripsi_semua = (
        []
        if hitung_saja
        else (
            [(lc.nama, lc.deskripsi) for lc in reg.load_cases]
            + [(c.nama, c.deskripsi) for c in reg.perantara]
            + [(k.nama, k.deskripsi) for k in hasil.kombinasi]
        )
    )
    terlalu_panjang: dict[str, str] = {}
    for nama_elemen, teks in deskripsi_semua:
        bersih = bersihkan_deskripsi(teks)
        if len(bersih) > maks:
            terlalu_panjang.setdefault(bersih, nama_elemen)
    for bersih, nama_elemen in terlalu_panjang.items():
        t.append(
            Temuan(
                "V-21",
                "warning",
                f"Deskripsi {len(bersih)} karakter melebihi batas {maks} karakter MIDAS "
                f"dan dipotong di MCT: {bersih!r}",
                nama_elemen,
            )
        )

    # -- V-22 … V-24: tabel panjang elemen model ----------------------------
    # Tabel elemen juga dipakai beban angin, jadi nomor ganda diperiksa selama ada
    # beban yang ditulis per elemen.
    td = proyek.beban_td
    if any(proyek.aktif(kode) for kode in ("TD", "EWS", "EWL", "EWK")):
        duplikat = id_duplikat(td.elemen_model)
        if duplikat:
            t.append(
                Temuan(
                    "V-22",
                    "error",
                    f"Nomor elemen muncul lebih dari sekali pada tabel panjang elemen: "
                    f"{', '.join(str(i) for i in duplikat[:10])}"
                    + (" ..." if len(duplikat) > 10 else "")
                    + ". Beban akan ditulis berulang pada elemen yang sama.",
                    "beban_td.elemen_model",
                )
            )

    if proyek.aktif("TD") and not hitung_saja:
        if td.elemen_model:
            beda = selisih_panjang(td.elemen_model, proyek.geometri.bentang_m)
            if abs(beda) > TOLERANSI_PANJANG:
                total_el = sum(e.panjang_m for e in td.elemen_model)
                t.append(
                    Temuan(
                        "V-23",
                        "warning",
                        f"Jumlah panjang elemen {total_el:g} m menyimpang {beda:+.1%} dari "
                        f"jumlah bentang {sum(proyek.geometri.bentang_m):g} m. Periksa apakah "
                        f"CSV berasal dari model yang sama, dan apakah pembagian elemen ke "
                        f"bentang sudah benar.",
                        "beban_td.elemen_model",
                    )
                )
            kosong = [
                i
                for i, panjang in enumerate(
                    [
                        sum(e.panjang_m for e in elemen_proyek(proyek) if e.bentang == b)
                        for b in range(1, proyek.geometri.n_bentang + 1)
                    ],
                    start=1,
                )
                if panjang <= 0
            ]
            if kosong:
                t.append(
                    Temuan(
                        "V-23",
                        "warning",
                        f"Bentang {', '.join(str(i) for i in kosong)} tidak kebagian satu pun "
                        f"elemen, sehingga polanya tidak membebani apa pun.",
                        "beban_td.elemen_model",
                    )
                )
        elif td.target == "beamload" and not nomor_manual(proyek):
            t.append(
                Temuan(
                    "V-24",
                    "warning",
                    "Tabel panjang elemen belum diimpor dan daftar nomor elemen manual kosong "
                    "(halaman Model MIDAS). "
                    "Berkas beban memuat penanda <ISI_DAFTAR_ELEMEN> yang harus diganti "
                    "manual sebelum impor.",
                    "beban_td.elemen_model",
                )
            )
        elif td.elemen.mode == "id" and td.elemen.nilai:
            t.append(
                Temuan(
                    "V-24",
                    "info",
                    "Tabel panjang elemen belum diimpor, sehingga seluruh pola memakai "
                    "daftar elemen yang sama dan BGT jatuh di setiap elemen. Impor tabel "
                    "elemen di halaman Model MIDAS agar tiap pola membebani bentangnya sendiri.",
                    "beban_td.elemen_model",
                )
            )

    # -- V-25 & V-26: gaya rem -----------------------------------------------
    if proyek.aktif("TB") and not hitung_saja:
        if td.target != "beamload":
            t.append(
                Temuan(
                    "V-25",
                    "warning",
                    "Gaya rem hanya dapat ditulis sebagai beban balok (*BEAMLOAD). Target "
                    f"beban D saat ini '{td.target}', sehingga load case TB tidak berisi "
                    "beban; besarannya dicetak sebagai komentar di 02_beban_TD.mct.",
                    "beban_td.target",
                )
            )
        if proyek.beban_tb.eksentrisitas_m <= 0:
            t.append(
                Temuan(
                    "V-26",
                    "info",
                    "Eksentrisitas gaya rem 0 m: gaya bekerja di sumbu elemen, sehingga momen "
                    "akibat lengan 1,8 m di atas permukaan jalan (Pasal 8.7) tidak terbentuk.",
                    "beban_tb.eksentrisitas_m",
                )
            )

    # -- V-27 … V-29: alinemen horizontal untuk gaya sentrifugal --------------
    alin = proyek.alinemen
    if alin.segmen:
        for pesan in periksa_segmen(alin.segmen):
            t.append(Temuan("V-27", "error", pesan, "alinemen.segmen"))
        for pesan in periksa_urutan(alin.segmen):
            t.append(Temuan("V-28", "warning", pesan, "alinemen.segmen"))
        rentang = rentang_sta_bentang(proyek)
        if rentang:
            for sta_a, sta_b in bagian_tak_tercakup(alin, rentang[0][0], rentang[-1][1]):
                t.append(
                    Temuan(
                        "V-28",
                        "warning",
                        f"Alinemen tidak mencakup STA {format_sta(sta_a)} - {format_sta(sta_b)} "
                        f"pada jembatan; bagian itu dianggap lurus. Periksa STA awal "
                        f"jembatan ({format_sta(alin.sta_awal_jembatan_m)}).",
                        "alinemen.sta_awal_jembatan_m",
                    )
                )
        tr_ditulis = proyek.aktif("TR") and not hitung_saja
        if tr_ditulis and proyek.beban_td.target != "beamload":
            t.append(
                Temuan(
                    "V-29",
                    "warning",
                    "Gaya sentrifugal hanya dapat ditulis sebagai beban balok (*BEAMLOAD). "
                    f"Target beban D saat ini '{proyek.beban_td.target}', sehingga load case "
                    "TR tidak berisi beban; besarannya dicetak sebagai komentar.",
                    "beban_td.target",
                )
            )
        elif tr_ditulis and not proyek.beban_td.elemen_model:
            t.append(
                Temuan(
                    "V-29",
                    "warning",
                    "Tabel panjang elemen belum diimpor, sehingga gaya sentrifugal tidak dapat "
                    "ditempatkan pada elemen per bentang; besarannya dicetak sebagai komentar.",
                    "beban_td.elemen_model",
                )
            )

    # -- V-49: proyek hanya menghitung beban ----------------------------------
    if hitung_saja:
        t.append(
            Temuan(
                "V-49",
                "info",
                "Proyek memakai mode hitung beban saja: besaran beban dan kombinasi ditulis ke "
                "CSV dan PDF, tanpa berkas MCT. Ganti modenya di halaman Proyek bila perlu MCT.",
                "mode",
            )
        )

    t += _periksa_angin(proyek)
    t += _periksa_spektrum(proyek)
    t += _periksa_gempa_konstruksi(proyek)
    t += _periksa_kombinasi_konstruksi(proyek)
    t += _periksa_prategang(proyek)
    t += _periksa_tanah(proyek)

    return LaporanValidasi(temuan=t)


def _periksa_spektrum(proyek: Proyek) -> list[Temuan]:
    """V-37 … V-39: respons spektra SNI 2833 dan fungsi spektrum MIDAS."""
    from core.mct.writer import kasus_rs

    sp = proyek.gempa.spektrum
    if not sp.aktif:
        return []
    t: list[Temuan] = []
    if sp.kelas_situs in sni_data.sni2833()["kelas_spesifik"]:
        t.append(
            Temuan(
                "V-37",
                "error",
                f"Kelas situs {sp.kelas_situs} memerlukan penyelidikan geoteknik dan analisis "
                "respons dinamik spesifik situs (SNI 2833 Tabel 2); spektrum umum tidak "
                "berlaku. Pilih kelas SA - SE atau matikan respons spektra.",
                "gempa.spektrum.kelas_situs",
            )
        )
        return t
    if not (sp.pga and sp.ss and sp.s1):
        t.append(
            Temuan(
                "V-38",
                "warning",
                "PGA, Ss, atau S1 masih 0: spektrum desain tidak memberi gaya "
                "gempa. Isi dari peta gempa SNI 2833 Gambar 1 - 3.",
                "gempa.spektrum",
            )
        )
    if not mode_hitung(proyek) and not kasus_rs(proyek):
        t.append(
            Temuan(
                "V-39",
                "info",
                "Load case response spectrum tidak ditulis karena tipe beban EQ nonaktif atau "
                "mode analisis gempa bukan response spectrum; 05_spektrum.mct hanya memuat "
                "fungsi spektrum.",
                "gempa.mode_analisis",
            )
        )
    return t


def _periksa_gempa_konstruksi(proyek: Proyek) -> list[Temuan]:
    """V-41: gempa saat konstruksi (EQK, EQKZ)."""
    eqk, eqkz = proyek.aktif("EQK"), proyek.aktif("EQKZ")
    if not (eqk or eqkz):
        return []
    t: list[Temuan] = []
    if eqkz and not eqk:
        t.append(
            Temuan(
                "V-41",
                "warning",
                "Gempa vertikal saat konstruksi (EQKZ) aktif tanpa gempa horizontal saat "
                "konstruksi (EQK). Kombinasi Ekstrem I saat konstruksi baru dibuat bila EQK "
                "aktif, jadi EQKZ tidak dipakai.",
                "load_cases.EQK",
            )
        )
    rs = proyek.gempa.mode_analisis == "response_spectrum"
    if rs and not proyek.gempa.spektrum.aktif:
        t.append(
            Temuan(
                "V-41",
                "warning",
                "Gempa saat konstruksi memakai load case response spectrum EQK_X/EQK_Y"
                + ("/EQK_Z" if eqkz else "")
                + ", tetapi respons spektra SNI 2833 nonaktif sehingga fungsi spektrum "
                "konstruksi (rencana / 2) dan load case RS-nya tidak ditulis. Aktifkan "
                "respons spektra di halaman Gempa atau definisikan sendiri di MIDAS.",
                "gempa.spektrum.aktif",
            )
        )
    return t


def _periksa_prategang(proyek: Proyek) -> list[Temuan]:
    """V-43: mode prategang total dari CS harus memuat primer dan sekunder."""
    if not proyek.aktif("PR"):
        return []
    pr = proyek.load_cases["PR"]
    t: list[Temuan] = []
    if proyek.mode_prategang == "total" and pr.dari_cs and len(pr.nama_cs) < 2:
        t.append(
            Temuan(
                "V-43",
                "warning",
                "Mode prategang total memakai hasil construction stage, tetapi PR hanya "
                f"merujuk {', '.join(pr.nama_cs) or 'kosong'}. Total = Tendon Primary + "
                "Tendon Secondary; tambahkan keduanya di halaman Load Case.",
                "load_cases.PR.nama_cs",
            )
        )
    return t


def _periksa_kombinasi_konstruksi(proyek: Proyek) -> list[Temuan]:
    """V-42: kombinasi masa konstruksi AASHTO tanpa beban masa konstruksi."""
    if not proyek.opsi_kombinasi.tinjau_konstruksi:
        return []
    t: list[Temuan] = []
    pelaksanaan = [k for k, i in sni_data.tipe_beban().items() if i["kategori"] == "pelaksanaan"]
    if not any(proyek.aktif(k) for k in pelaksanaan):
        t.append(
            Temuan(
                "V-42",
                "warning",
                "Masa konstruksi ditinjau, tetapi tidak satu pun beban masa konstruksi ("
                + ", ".join(pelaksanaan)
                + ") aktif: kombinasi a - f dan KK1/KK2 hanya berisi beban permanen. "
                "Aktifkan beban yang dimodelkan di halaman Load Case.",
                "load_cases",
            )
        )
    if not proyek.aktif("EWK"):
        t.append(
            Temuan(
                "V-42",
                "info",
                "Angin saat konstruksi (EWK) nonaktif: beban WS pada kombinasi konstruksi "
                "c - f dan Kuat III/V konstruksi tidak ditinjau. Aktifkan di halaman Beban Angin.",
                "load_cases.EWK",
            )
        )
    return t


def _periksa_angin(proyek: Proyek) -> list[Temuan]:
    """V-30 … V-36: beban angin pada struktur atas dan kendaraan."""
    t: list[Temuan] = []
    ba = proyek.beban_angin
    ews, ewl = proyek.aktif("EWS"), proyek.aktif("EWL")
    elemen = elemen_proyek(proyek)
    hitung_saja = mode_hitung(proyek)
    if proyek.aktif("EWK") and not ews_dapat_ditulis(proyek, elemen, konstruksi=True):
        t.append(
            Temuan(
                "V-40",
                "warning",
                "Angin saat konstruksi (EWK) aktif tetapi tinggi bidang angin belum diisi, "
                "sehingga bebannya tidak dihitung. Isi H di halaman Beban Angin."
                if hitung_saja
                else "Angin saat konstruksi (EWK) aktif tetapi tinggi bidang angin tidak "
                "tersedia: impor MCT model (halaman Model MIDAS) dengan sumber tinggi dari "
                "penampang, atau isi H manual. Load case EWK tidak berisi beban.",
                "beban_angin.tinggi_konstruksi_m",
            )
        )
    elif (
        proyek.aktif("EWK")
        and ba.tinggi_konstruksi_m is None
        and ba.tinggi_m
        and (ba.sumber_tinggi == "manual" or not any(e.tinggi_i_m for e in elemen))
    ):
        t.append(
            Temuan(
                "V-44",
                "warning",
                f"Angin saat konstruksi (EWK) memakai H manual {ba.tinggi_m:g} m yang sama dengan "
                "EWS. H itu umumnya sudah termasuk barrier, padahal saat konstruksi yang terkena "
                "angin hanya box. Isi H saat konstruksi (tinggi box) di halaman Beban Angin"
                + ("." if hitung_saja else ", atau pakai tinggi dari penampang MCT model."),
                "beban_angin.tinggi_konstruksi_m",
            )
        )
    if not (ews or ewl):
        return t
    d = data_angin()
    penampang = ba.sumber_tinggi == "penampang"
    if ews and not ews_dapat_ditulis(proyek, elemen):
        t.append(
            Temuan(
                "V-30",
                "warning",
                (
                    "Tinggi bidang angin tidak tersedia: tabel elemen tidak memuat tinggi "
                    "penampang (impor MCT model di halaman Model MIDAS) dan H manual "
                    "kosong, sehingga "
                    "load case EWS tidak berisi beban."
                    if penampang
                    else "Tinggi bidang struktur atas yang terkena angin (H) belum diisi, "
                    "sehingga load case EWS tidak berisi beban. Isi H di halaman Beban Angin."
                ),
                "beban_angin.tinggi_m",
            )
        )
    if ews and penampang and elemen:
        tanpa = [e.id for e in elemen if e.tinggi_i_m is None]
        if tanpa and (len(tanpa) < len(elemen) or ba.tinggi_m):
            cadangan = (
                f"memakai H manual {ba.tinggi_m:g} m" if ba.tinggi_m else "tidak dibebani EWS"
            )
            t.append(
                Temuan(
                    "V-35",
                    "warning",
                    f"{len(tanpa)} dari {len(elemen)} elemen tidak punya tinggi penampang "
                    f"(mis. {tanpa[0]}), sehingga {cadangan}.",
                    "beban_td.elemen_model",
                )
            )
        n_min = sum(1 for r in rekap_angin_elemen(proyek, elemen) if r.get("Minimum"))
        if n_min:
            t.append(
                Temuan(
                    "V-36",
                    "info",
                    f"Minimum {minimum_kn_m(ba):g} kN/m menentukan pada "
                    f"{n_min} elemen (per titik ujung, OQ-17).",
                    "beban_angin.tinggi_tambahan_m",
                )
            )
    vb_min, vb_maks = float(d["vb_min_kmh"]), float(d["vb_maks_kmh"])
    if not vb_min <= ba.v_b_kmh <= vb_maks:
        t.append(
            Temuan(
                "V-31",
                "warning",
                f"V_B = {ba.v_b_kmh:g} km/jam di luar rentang {vb_min:g} - {vb_maks:g} km/jam "
                "yang menjadi dasar tekanan angin Ps.9.6.1.",
                "beban_angin.v_b_kmh",
            )
        )
    k = faktor_minimum(ba)
    if ews and k > 1.0 and not penampang:
        t.append(
            Temuan(
                "V-32",
                "info",
                f"Beban angin lateral pada sudut 0 di bawah minimum "
                f"{minimum_kn_m(ba):g} kN/m; seluruh komponen EWS dikali "
                f"k = {k:.4f} (OQ-17).",
                "beban_angin.tinggi_m",
            )
        )
    if ews and ewl and proyek.load_cases["EWS"].varian != proyek.load_cases["EWL"].varian:
        t.append(
            Temuan(
                "V-33",
                "warning",
                "Varian sisi angin EWS dan EWL berbeda. Kombinasi menyusun angin pada "
                "struktur dan kendaraan searah dengan kunci varian yang sama, sehingga "
                "varian yang hanya ada di salah satunya tidak dapat dirujuk.",
                "load_cases.EWL.varian",
            )
        )
    if ba.mode_sudut == "transversal_longitudinal" and not varian_angin(
        proyek, "EWS" if ews else "EWL"
    ):
        t.append(
            Temuan(
                "V-34",
                "error",
                "Mode transversal + longitudinal dipilih tetapi belum ada sudut serang yang "
                "dipilih, sehingga load case angin tidak terbentuk.",
                "beban_angin.sudut_deg",
            )
        )
    return t


def _periksa_tanah(proyek: Proyek) -> list[Temuan]:
    """V-45 - V-48: tekanan tanah statik (Ps.7.4) dan gempa (SNI 2833 Ps.9.6)."""
    ta, eae = proyek.aktif("TA"), proyek.aktif("EAE")
    if not (ta or eae):
        return []
    from core.loads.tanah import hitung

    hasil = hitung(proyek)
    t = [Temuan("V-45", "warning", pesan, "tekanan_tanah") for pesan in hasil.peringatan]
    if eae and hasil.ambil("AE") is None:
        t.append(
            Temuan(
                "V-47",
                "warning",
                "Load case EAE aktif tetapi tekanan tanah gempa tidak dapat dihitung: periksa "
                "sudut urukan, sudut dinding, dan A_s di halaman Tekanan Tanah.",
                "tekanan_tanah",
            )
        )
    if eae and not ta:
        t.append(
            Temuan(
                "V-48",
                "info",
                "Load case EAE aktif tanpa TA: kombinasi Ekstrem I hanya memuat inkremen dinamis; "
                "tekanan tanah statik tidak ikut.",
                "tekanan_tanah",
            )
        )
    if not ta:
        return t
    if not [h for h in hasil.varian if h.varian != "AE"]:
        t.append(
            Temuan(
                "V-46",
                "warning",
                "TA aktif tetapi tidak ada varian tekanan tanah yang dapat dihitung: periksa "
                "varian load case TA, sudut urukan, tinggi tanah pasif, dan lebar tumit.",
                "tekanan_tanah",
            )
        )
    return t
