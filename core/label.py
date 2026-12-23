"""Label dan teks tetap yang tampil di layar.

Dikumpulkan di satu tempat supaya antarmuka (``ui_nicegui``), laporan, dan
pesan validasi memakai istilah yang sama untuk nilai yang sama. Modul ini
sengaja tidak meng-import apa pun, persis seperti :mod:`core.rumus`.

Penerjemahan ke bahasa Inggris pada fase publik cukup menyentuh berkas ini.
"""

from __future__ import annotations

TEKS = {
    "judul_app": "SNI-MCT Generator",
    "sub_app": "Beban dan kombinasi jembatan SNI 1725:2016, dengan MCT MIDAS Civil NX",
    "disclaimer_judul": "Disclaimer",
    "belum_generate": "Belum ada hasil generate. Buka halaman **8. Generate** lebih dulu.",
    "input_berubah": (
        "Input berubah setelah generate terakhir. Buka **8. Generate** dan jalankan ulang "
        "agar keluaran cocok dengan konfigurasi saat ini."
    ),
    "generate_eksplisit": (
        "Generate bersifat eksplisit: hasil dan validasi tidak berubah diam-diam saat "
        "Anda mengubah input."
    ),
}

LABEL_MATERIAL = {
    "baja": "Baja",
    "aluminium": "Aluminium",
    "beton_pracetak": "Beton pracetak",
    "beton_cor_di_tempat": "Beton dicor di tempat",
    "kayu": "Kayu",
}
LABEL_KONDISI_MA = {
    "umum": "Umum",
    "umum_utilitas": "Umum - termasuk utilitas (layan 1,30)",
    "khusus_terawasi": "Khusus (terawasi)",
}
LABEL_KEPENTINGAN = {
    "sangat_penting": "Sangat penting (gamma_EQ = 0,50)",
    "penting": "Penting (gamma_EQ = 0,30)",
    "standar": "Standar (gamma_EQ = 0)",
}
LABEL_TIPE = {"sederhana": "Bentang sederhana", "menerus": "Bentang menerus"}
LABEL_MODE_POLA = {
    "auto": "Otomatis (penuh untuk n <= 3, tereduksi untuk n > 3)",
    "penuh": "Penuh - 2^n - 1 pola",
    "tereduksi": "Tereduksi",
    "kustom": "Kustom",
}
LABEL_MODE_REFERENSI = {
    "dua_tingkat": "Dua tingkat - TD dipecah BTR+BGT lalu dibungkus combo TD_n (default)",
    "dua_tingkat_penuh": "Dua tingkat penuh - setiap load case dibungkus combo (gaya Excel V0.5)",
    "flat": "Flat - seluruh baris merujuk load case statik langsung",
}
LABEL_MODE_GEMPA = {
    "response_spectrum": "Response spectrum",
    "static_equivalent": "Static equivalent",
}
LABEL_LAYAN_II = {
    "auto": "Otomatis - aktif hanya bila material baja",
    "aktif": "Selalu aktif",
    "nonaktif": "Selalu nonaktif",
}
#: Penjelasan pilihan komponen bangunan atas (SNI 1725 Tabel 29), kedua antarmuka.
CATATAN_KOMPONEN_ANGIN = (
    "Tabel 29 menentukan tekanan angin dasar P_B, kolom Tabel 30 untuk sudut serang, dan "
    "gaya minimum Ps.9.6.1.1: rangka/pelengkung 4,4 tekan + 2,2 hisap kN/m (total 6,6), "
    "balok 4,4 kN/m. Permukaan datar: kolom gelagar diskalakan 0,0019/0,0024, minimum 4,4."
)
LABEL_FAKTOR_SH = {
    "sni": "SNI Tabel 21: 0,50 (non-segmental, inersia bruto)",
    "inersia_efektif": "1,00: inersia efektif / retak atau pilar baja (SNI Ps.6.1)",
    "segmental": "Segmental: ikut faktor MS (AASHTO 2020 Tabel 3.4.1-3)",
}
LABEL_MODE_PRATEGANG = {
    "terpisah": "Terpisah - PR primer + PR_SEC sekunder (model dengan construction stage)",
    "total": "Total - satu load case PR berisi primer + sekunder (model tanpa CS)",
}
CATATAN_PRATEGANG = (
    "Model tanpa construction stage: load case tendon statik di MIDAS sudah memberi efek "
    "total, jadi pilih <b>Total</b>; combo perantaranya <code>C_PR_TOTAL</code> dan PR_SEC "
    "tidak dipakai (target gempa yang memakai PR_SEC otomatis memakai PR total). Model "
    "dengan construction stage: hasil Tendon Primary dan Tendon Secondary terpisah, pilih "
    "<b>Terpisah</b>; kombinasi menjumlahkan <code>C_PR</code> + <code>C_PR_SEC</code>."
)
LABEL_EDISI_AASHTO = {
    "2020": "AASHTO LRFD 9th Ed. 2020 (Tabel 5.12.5.3.3-1, Ps.5.12.5.3.4)",
    "2007": "AASHTO LRFD 4th Ed. SI 2007 (Tabel 5.14.2.3.3-1, Ps.5.14.2.3.4)",
}
#: Catatan kombinasi masa konstruksi, dipakai kedua antarmuka.
CATATAN_KONSTRUKSI = (
    "Kombinasi masa konstruksi AASHTO LRFD: layan a - f (Tabel 5.12.5.3.3-1; WS = EWK), "
    "kekuatan kondisi kecelakaan KK1/KK2 (Ps.5.12.5.3.4a), dan khusus edisi 2020 Kuat I/III/V "
    "bangunan bawah (Ps.5.12.5.3.4b; SNI 1725 Ps.6.2.1). MA belum terpasang, lalu lintas tidak "
    "ditinjau. Beban DIFF, U, CLL, CEQ, CLE, WUP, WE, A, AI diaktifkan di halaman Load Case dan "
    "besarannya dimodelkan sendiri di MIDAS."
)
KETERANGAN_EDISI = {
    "2007": (
        "Kuat I/III/V konstruksi (K1_K, K3_K, K5_K) hanya ada di edisi 2020; edisi 2007 hanya "
        "punya kombinasi kekuatan Ps.5.14.2.3.4 (KK1/KK2). WS baris c, d = 0,7; e, f = 0,3."
    ),
    "2020": (
        "Edisi 2020: WS (EWK) = 1,0 pada baris c - f; Kuat I/III/V konstruksi berlaku untuk "
        "bangunan bawah dengan DIFF/CEQ ikut faktor MS."
    ),
}
LABEL_SUMBER_BEBAN = {
    "statik": "Load case statik - dimodelkan langsung di MIDAS",
    "construction_stage": "Construction stage - diambil dari hasil tahapan pelaksanaan",
}
LABEL_MODE_PROYEK = {
    "hitung": "Hitung beban saja",
    "midas": "Hitung beban + MIDAS",
}
KETERANGAN_MODE_PROYEK = {
    "hitung": (
        "Besaran beban dan kombinasi sebagai CSV dan PDF. Isian khusus MIDAS disembunyikan, "
        "nilainya tetap tersimpan."
    ),
    "midas": "Besaran beban, kombinasi, dan berkas MCT untuk diimpor ke MIDAS Civil NX.",
}
LABEL_TARGET_TD = {
    "beamload": "*BEAMLOAD - beban garis / terpusat pada balok",
    "pressure": "*PRESSURE - tekanan pada pelat",
    "conload": "*CONLOAD - beban terpusat pada node",
}
LABEL_ITYPE = {0: "Add", 1: "Envelope", 2: "ABS", 3: "SRSS"}
LABEL_MODE_ELEMEN = {"group": "Nama Structure Group", "id": "Daftar ID elemen / node"}
LABEL_BENTUK_TB = {
    "merata": "Merata - beban garis pada seluruh elemen bentang terbeban",
    "terpusat": "Terpusat - satu gaya per bentang terbeban, di titik BGT",
}
LABEL_RADIUS_PENENTU = {
    "terkecil": "Jari-jari terkecil di seluruh lengkung (konservatif)",
    "titik_bgt": "Jari-jari di titik BGT",
}
LABEL_SISI = {"kiri": "Kiri arah STA bertambah", "kanan": "Kanan arah STA bertambah"}
LABEL_KONDISI_HULU = {
    "lahan_terbuka": "Lahan terbuka",
    "sub_urban": "Sub urban",
    "kota": "Kota",
}
LABEL_MODE_SUDUT_ANGIN = {
    "transversal": "Transversal saja - sudut serang 0, varian P / N",
    "transversal_longitudinal": (
        "Transversal + longitudinal - sudut serang Tabel 30, memanjang + dan -"
    ),
}
LABEL_SUMBER_TINGGI = {
    "manual": "Manual - satu H konstan untuk seluruh jembatan",
    "penampang": "Dari penampang MCT model + tinggi tambahan - beban trapezoidal per elemen",
}


LABEL_METODE_LATERAL = {
    "koefisien": "Koefisien k0 / ka (Pers.5-9)",
    "fluida_ekivalen": "Fluida ekivalen Tabel 7 (urukan free draining, H <= 6 m)",
    "geofoam": "Geofoam EPS (NCHRP Report 529)",
}
LABEL_TANAH_FLUIDA = {
    "lepas": "Pasir atau kerikil lepas/gembur",
    "medium": "Pasir atau kerikil padat medium",
    "padat": "Pasir atau kerikil padat",
}
#: Tips memilih varian tekanan tanah aktif (A) atau diam (D).
TIPS_AKTIF_DIAM = {
    "judul": "Kapan memakai aktif (A) atau diam (D)?",
    "aktif": (
        "Pakai aktif (A) bila kepala jembatan bisa berdefleksi, misalnya kantilever biasa "
        "dengan perletakan bergerak atau elastomer, sehingga dindingnya bebas berotasi sedikit "
        "menjauhi tanah (orde 0,001H pasir padat sampai 0,004H pasir lepas)."
    ),
    "diam": "Pakai diam (D) bila dindingnya tertahan, misalnya:",
    "contoh_diam": (
        "abutmen integral atau dinding yang terkekang oleh lantai jembatan",
        "box culvert",
        "dinding yang dijepit di atas dan di bawah",
        "fondasi sangat kaku di atas batuan",
    ),
    "ragu": (
        "Ragu? Varian D lebih konservatif (k0 > ka); periksa keduanya dan pakai yang menentukan."
    ),
}
LABEL_BEBAN_HIDUP_TANAH = {
    "tabel_8": "h_eq Tabel 8 - kepala jembatan tegak lurus lalu lintas",
    "tabel_9": "h_eq Tabel 9 - dinding penahan paralel lalu lintas",
    "tebal_0_7": "Tanah setebal 0,7 m (Ps.7.4)",
    "tidak": "Tidak ditinjau",
}
LABEL_SUMBER_AS = {
    "spektrum": "Spektrum SNI 2833: A_s = F_PGA x PGA (halaman Gempa)",
    "manual": "Isian manual",
}
LABEL_KP_MODE = {
    "rumus": "Rumus: Rankine (delta = 0) atau Coulomb (delta <= phi'/2)",
    "grafik": "Dari Gambar 2 / 3: kp (delta/phi' = -1) x faktor reduksi R",
    "manual": "Isian manual (kp akhir)",
}


def pengantar_angin(penampang: bool) -> str:
    """Kalimat pembuka halaman Beban Angin, mengikuti sumber tinggi bidang angin."""
    bentuk = (
        "beban trapezoidal per elemen yang mengikuti tinggi penampang model di ujung I dan J"
        if penampang
        else "beban merata dengan satu tinggi bidang angin H"
    )
    return (
        f"Beban angin ditulis ke 04_beban_angin.mct sebagai {bentuk}, pada seluruh elemen "
        "tabel panjang elemen (halaman Model MIDAS) dan tidak ikut pola papan catur. "
        "EWS bekerja di "
        "titik berat elemen (eksentrisitas Centroid); EWL bekerja 1,8 m di atas permukaan jalan."
    )


def label_h_manual(penampang: bool) -> str:
    return "H manual / cadangan" if penampang else "Tinggi bidang angin H (manual)"


LABEL_SUMBER_PANJANG = {
    "model": "Dari tabel panjang elemen (jumlah L per bentang)",
    "geometri": "Dari angka bentang di halaman Geometri & Material",
}

#: Bagian format MCT yang sudah terbukti diterima MIDAS Civil NX lewat impor
#: penuh pada model produksi. Dipakai halaman Referensi kedua antarmuka.
FORMAT_TERBUKTI = [
    (
        "*STLDCASE",
        "Urutan field LCNAME, LCTYPE, DESC; kode LCTYPE D L W WL E T TPG PS STL USER",
    ),
    (
        "*LOADCOMB",
        "Urutan field NAME=..., KIND, ACTIVE, bES, iTYPE, DESC, ...; KIND GEN/CONC/STEEL "
        "memisahkan tab desain, dan rujukan antar-combo memakai CB/CBC/CBS sesuai tabnya "
        "(OQ-2 terjawab)",
    ),
    (
        "*BEAMLOAD",
        "Urutan field lengkap termasuk blok [ECCEN] dan [ADDITIONAL]; ELEM_LIST berisi "
        "bilangan bulat, satu baris per elemen",
    ),
    ("*USE-STLD", "Penunjuk load case tujuan di berkas beban - bukan LCNAME="),
    ("ANAL", "ST, CB/CBC/CBS, RS, dan CS seluruhnya diterima"),
    (
        "*BEAMLOAD eksentris",
        "Blok [ECCEN] aktif YES, 1, LZ, e, e, NO dengan arah LX, untuk UNILOAD maupun "
        "CONLOAD. Diimpor tanpa error, dan rujukan lengan eksentrisitas di dialog Element "
        "Beam Loads sesuai maksud (OQ-10 terjawab)",
    ),
    (
        "*BEAMLOAD eksentris Centroid",
        "Blok [ECCEN] YES, 0, LZ, 0, 0, NO untuk beban angin EWS arah GY / GX: gaya bekerja "
        "di titik berat elemen. Diimpor tanpa error dan terbaca sebagai Centroid di dialog "
        "Element Beam Loads (OQ-18 terjawab)",
    ),
    (
        "*BEAMLOAD trapezoidal",
        "UNILOAD dengan D1 = 0, P1 = w_I, D2 = 1, P2 = w_J per elemen untuk beban angin EWS "
        "dari tinggi penampang: D1 = 0 adalah ujung I elemen. Diimpor tanpa error dan beban "
        "terbaca naik / turun sesuai tinggi penampang (OQ-21 terjawab)",
    ),
    (
        "*EIGEN-CTRL, *SFUNCTION, *SPLDCASE",
        "Kontrol eigen Lanczos, fungsi spektrum USER (2 pasang T, C_sm per baris), dan load "
        "case RS arah XY maupun Z (EQK_Z) diimpor tanpa error dan terbaca di dialog Response "
        "Spectrum Load Cases (OQ-22 terjawab)",
    ),
]

#: Asumsi yang masih wajib diverifikasi terhadap MIDAS yang dipakai.
ASUMSI_TERBUKA = [
    (
        "OQ-1",
        "Batas nama kombinasi 20 karakter terbukti (pesan error MIDAS); batas nama load case "
        "belum diketahui sehingga ikut 20. Batas deskripsi DESC (80): deskripsi 79 karakter "
        "diterima dan 108 ditolak; titik batasnya ada di antaranya",
        "data/sni1725_2016.yaml > batas_mct",
    ),
    (
        "OQ-1/2",
        "Nilai tetap bES, iSERV-TYPE, nLCOMTYPE, nSEISTYPE, LcomFactor diterima parser, "
        "tetapi artinya belum dicocokkan dengan dialog Load Combination MIDAS",
        "konstanta LOADCOMB_* di core/mct/writer.py",
    ),
    (
        "OQ-16",
        "Format *PRESSURE dan *CONLOAD belum pernah diimpor - tools baru diuji dengan "
        "target *BEAMLOAD",
        "konstanta FIELD_* di core/mct/writer.py",
    ),
    (
        "OQ-2",
        "Kode LCTYPE dan ANAL per tipe beban terbukti pada NX yang diuji, tetapi berbeda "
        "antar versi MIDAS",
        "halaman Load Case > Kode MIDAS (lanjutan)",
    ),
    ("OQ-3", "Ambang peringatan 1.000 kombinasi", "halaman Faktor Beban"),
    ("OQ-4", "Analisis gempa response spectrum dengan ekspansi tanda", "halaman Gempa"),
    ("OQ-5", "Skenario penurunan diekspansi silang penuh", "halaman Load Case"),
    (
        "OQ-6",
        "Kombinasi ASD gempa masuk tab GEN, hanya target fondasi",
        "halaman Faktor Beban & Gempa",
    ),
    (
        "OQ-7",
        "Posisi kritis BGT kedua ditentukan manual per proyek",
        "halaman Beban Lalu Lintas",
    ),
    ("OQ-8", "TA tidak ikut pola papan catur", "halaman Load Case"),
    (
        "OQ-9",
        "Elemen pada CSV panjang elemen terurut sepanjang sumbu jembatan",
        "halaman Model MIDAS, kolom Bentang",
    ),
    (
        "OQ-11",
        "BTR pada kriteria rem 5 % memakai lebar satu lajur nominal 2,75 m, bukan lebar terbeban B",
        "core/loads/lane_d.py (tb_lajur)",
    ),
    (
        "OQ-12",
        "Gaya sentrifugal = C x berat truk 500 kN per lajur (Ps.8.8 harfiah), satu truk per "
        "bentang terbeban. Ps.8.5.1 menyebut TR dihitung dari BTR dan BGT, yang memberi angka "
        "hingga beberapa kali lebih besar pada bentang panjang; pilihan ini atas keputusan "
        "pengguna",
        "core/loads/lane_d.py (gaya_sentrifugal_per_bentang)",
    ),
    (
        "OQ-13",
        "Gaya sentrifugal bekerja pada semua lajur rencana, apa pun arah lalu lintasnya, "
        "tidak setengahnya seperti gaya rem. Satu TR per lengkung dengan jari-jari terkecil "
        "lengkung, disebar merata sepanjang lengkung yang dipotong di ujung jembatan",
        "halaman Beban Lalu Lintas, lajur dan jari-jari penentu",
    ),
    (
        "OQ-14",
        "Tanda gaya sentrifugal belum terbukti: arah LY dengan eksentrisitas sudah diterima "
        "MIDAS, tetapi nilai positif maupun negatif sama-sama diterima. Tanda mengikuti sisi "
        "tikungan dan setelan sumbu y lokal elemen (bawaan kiri arah STA)",
        "halaman Beban Lalu Lintas, sumbu y lokal elemen",
    ),
    (
        "OQ-15",
        "Load case TR ditulis dengan f = 4/3; kombinasi fatik dikoreksi dengan faktor 3/4 "
        "(f = 1,0) hanya bila alinemen terisi, yakni bila tools yang menghitung TR-nya",
        "core/factors.py (resolve)",
    ),
    (
        "OQ-17",
        "Minimum beban angin gelagar dibaca 4,4 kN/m (SNI menulis kN/mm) dan diterapkan "
        "sebagai faktor pembesar seragam k dari sudut 0 ke semua sudut serang. Rangka/"
        "pelengkung memakai total 6,6 kN/m (4,4 tekan + 2,2 hisap); permukaan datar memakai "
        "kolom gelagar x 0,0019/0,0024 dan minimum 4,4 kN/m",
        "data/sni1725_2016.yaml (beban_angin > tabel_29), core/loads/angin.py",
    ),
    (
        "OQ-19",
        "EWS / EWL membebani seluruh elemen tabel (tidak ikut pola), arah global GY / GX, "
        "dan tinggi bidang angin H serta elevasi Z konstan sepanjang jembatan",
        "halaman Beban Angin",
    ),
    (
        "OQ-20",
        "Tinggi penampang dari MCT = Y maks - Y min poligon luar *SECT-PSCVALUE (sumbu y "
        "penampang vertikal, sudut beta 0); tipe penampang lain tidak memberi tinggi",
        "_tinggi_penampang() di core/loads/model_mct.py",
    ),
    (
        "OQ-23",
        "Edisi AASHTO kombinasi masa konstruksi bawaan 2020; Kuat I/III/V konstruksi hanya ada "
        "di edisi 2020",
        "halaman Faktor Beban > Kombinasi masa konstruksi",
    ),
    (
        "OQ-24",
        "Spektrum konstruksi = rencana / 2, R pier x 1,5, vertikal 2/3 tanpa R, angin "
        "konstruksi (ln 30 / ln 50)^2 = 0,756 P_D",
        "data/sni2833_2016.yaml, halaman Gempa dan Beban Angin",
    ),
    ("OQ-25", "Faktor CLL Kuat I konstruksi 1,5 (SNI 6.2.1), bukan gamma_LL", "K1_K di YAML"),
    (
        "OQ-26",
        "Kombinasi masa konstruksi merujuk load case yang sama dengan kondisi akhir; MA "
        "dikecualikan, pemodelan tahap menjadi tanggung jawab perencana",
        "kecualikan pada kombinasi konstruksi di YAML",
    ),
    (
        "OQ-27",
        "Beban hidup tambahan pada urukan memakai h_eq Tabel 8 / 9 (Ps.7.4.5.4), bukan tanah "
        "setebal 0,7 m (Ps.7.4)",
        "halaman Tekanan Tanah > Beban tambahan",
    ),
    (
        "OQ-28",
        "Tekanan air di belakang abutmen dihitung terpisah, bukan TA, tanpa faktor Tabel 5",
        "halaman Tekanan Tanah > Air dan tanah pasif",
    ),
    (
        "OQ-29",
        "kp dari rumus Rankine (delta = 0) / Coulomb (delta <= phi'/2), bukan grafik Gambar 2 / 3",
        "halaman Tekanan Tanah > kp manual",
    ),
    (
        "OQ-30",
        "Tekanan pasif gempa E_PE (SNI 2833 Pers.77-78) tidak dihitung; Pers.78 diduga salah "
        "cetak tanda",
        "halaman Tekanan Tanah > Tekanan tanah akibat gempa",
    ),
]

#: Tempat diskusi dan pelacakan tiap asumsi terbuka. Nomor OQ adalah ID tetap;
#: issue ditutup bila asumsinya terbukti, lalu baris OQ-nya dipindah ke
#: :data:`FORMAT_TERBUKTI` atau dihapus.
URL_ISSUE = "https://github.com/kikifadilah31/sni-load-combination-generator/issues"
ISSUE_OQ: dict[str, int] = {
    "OQ-1": 1,
    "OQ-1/2": 2,
    "OQ-16": 3,
    "OQ-2": 4,
    "OQ-3": 5,
    "OQ-4": 6,
    "OQ-5": 7,
    "OQ-6": 8,
    "OQ-7": 9,
    "OQ-8": 10,
    "OQ-9": 11,
    "OQ-11": 12,
    "OQ-12": 13,
    "OQ-13": 14,
    "OQ-14": 15,
    "OQ-15": 16,
    "OQ-17": 17,
    "OQ-19": 19,
    "OQ-20": 20,
    "OQ-23": 23,
    "OQ-24": 24,
    "OQ-25": 25,
    "OQ-26": 26,
    "OQ-27": 28,
    "OQ-28": 29,
    "OQ-29": 30,
    "OQ-30": 31,
}


def url_issue_oq(nomor: str) -> str:
    """Tautan issue GitHub untuk satu nomor OQ."""
    return f"{URL_ISSUE}/{ISSUE_OQ[nomor]}"


#: Arti token pada nama kombinasi (PRD §5.3 + token tambahan tools).
GLOSARIUM_TOKEN = {
    "K1..K5": "Kuat I sampai Kuat V",
    "E1 / E2": "Ekstrem I (gempa) / Ekstrem II (tumbukan atau banjir)",
    "S1..S4": "Daya layan I sampai IV",
    "FT": "Fatik",
    "ASD_NG / ASD_EQ": (
        "Kombinasi tegangan izin cek daya dukung fondasi: tanpa gempa (= Layan I) "
        "dan dengan gempa (= Ekstrem I dengan gempa x 0,70)"
    ),
    "FT_INF": "Fatik infinit (faktor beban hidup 1,50)",
    "EK": "Ekstrem I saat konstruksi (kombinasi E1_K)",
    "KA..KF / KK1, KK2": "Kombinasi masa konstruksi AASHTO baris a - f / kekuatan kecelakaan",
    "K1_K / K3_K / K5_K": "Kuat I / III / V saat konstruksi (bangunan bawah, AASHTO 2020)",
    "_TC / _TV / _EU": "Sub-varian Ekstrem II: tumbukan kendaraan / kapal / banjir",
    "_STR / _PIER / _PDS": "Target desain gempa (nilai R berbeda)",
    "_L<n>": "Indeks pola papan catur ke-n",
    "_MX / _MN": "Varian gamma_p maksimum / minimum (Pasal 6.1)",
    "_TP / _TN": "Temperatur naik / turun - seragam (EUN) dan gradien (TG) sekaligus",
    "_UG / _UD": "gamma_EUn untuk gaya / deformasi",
    "_WP / _WN": "Angin arah positif / negatif - pada struktur (EWS) dan kendaraan (EWL)",
    "_S<n>": "Skenario penurunan ke-n",
    "_VP / _VN": "Gempa vertikal ekivalen ke bawah / ke atas (+/-25 % DL)",
    "_X000 / _Y015": "Sumbu gempa dominan + sudut serang 3 digit derajat",
    "_X000PP": "Idem, ditambah tanda komponen dominan & ortogonal (static equivalent)",
}
