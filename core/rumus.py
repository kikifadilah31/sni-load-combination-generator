r"""Rumus perhitungan sebagai satu sumber kebenaran.

Rumus disimpan sekali dengan beberapa penyajian:

``typst``
    Matematika Typst untuk laporan PDF dan antarmuka (SVG). Typst menata
    rumus bercabang (``cases``), pecahan, dan indeks secara native, jadi tidak
    perlu dipecah per baris seperti mathtext matplotlib dahulu. Bilangan desimal
    ditulis ``9","0`` agar koma tidak diberi spasi tanda baca.
``teks``
    ASCII murni untuk komentar berkas MCT, yang tidak boleh memuat karakter
    di luar teks biasa.
``pasal``
    Rujukan normatif, selalu ikut ditampilkan bersama rumusnya.

Modul ini sengaja tidak meng-import apa pun selain pustaka standar: ia dipakai
baik oleh antarmuka maupun oleh ``core`` dan ``report``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rumus:
    """Satu rumus beserta rujukan dan penyajiannya."""

    kunci: str
    judul: str
    typst: str
    teks: str
    pasal: str
    keterangan: str = ""
    #: Tambahan yang hanya berlaku bila beban ditulis ke elemen model MIDAS.
    keterangan_model: str = ""

    def keterangan_untuk(self, hanya_hitung: bool) -> str:
        if hanya_hitung or not self.keterangan_model:
            return self.keterangan
        return f"{self.keterangan} {self.keterangan_model}"

    @property
    def judul_lengkap(self) -> str:
        return f"{self.judul} ({self.pasal})"


# ---------------------------------------------------------------------------
# Kombinasi dan faktor beban
# ---------------------------------------------------------------------------
KOMBINASI = Rumus(
    kunci="kombinasi",
    judul="Kombinasi beban terfaktor",
    typst="Q = sum_i eta_i gamma_i Q_i",
    teks="Q = jumlah eta_i x gamma_i x Q_i",
    pasal="SNI 1725:2016 Ps.6.1 Pers.1",
    keterangan=(
        "Q_i adalah pengaruh gaya (beban), gamma_i faktor beban (Tabel 1 dan tabel faktor "
        "beban permanen), eta_i faktor pengubah respons. Setiap kombinasi diperiksa pada "
        "kondisi ekstrem maksimum dan minimum."
    ),
)

ETA = Rumus(
    kunci="eta",
    judul="Faktor pengubah respons",
    typst=(
        'eta_i = eta_D eta_R eta_I >= 0","95 quad "(maks)" #h(2em) eta_i = 1 / (eta_D '
        'eta_R eta_I) <= 1 quad "(min)"'
    ),
    teks=("eta = eta_D x eta_R x eta_I >= 0,95 (maksimum); eta = 1/(eta_D x eta_R x eta_I) <= 1"),
    pasal="SNI 1725:2016 Ps.5.5-5.7",
    keterangan=(
        "eta_D daktilitas, eta_R redundansi, eta_I kepentingan operasional. Bentuk kiri "
        "berlaku untuk beban dengan faktor maksimum, bentuk kanan untuk faktor minimum. "
        "Untuk keadaan batas selain ultimit, seluruh eta = 1."
    ),
)

GAMMA_P = Rumus(
    kunci="gamma_p",
    judul="Faktor beban permanen maksimum dan minimum",
    typst=(
        'gamma_p in {gamma_(p,"maks"), gamma_(p,"min")} #h(2em) gamma_(p,"min") "bila '
        'beban permanen menambah stabilitas"'
    ),
    teks=(
        "gamma_p = maksimum atau minimum (Tabel 3 - 5, 10, 21, 22); minimum bila menambah "
        "stabilitas"
    ),
    pasal="SNI 1725:2016 Ps.6.1",
    keterangan=(
        "Faktor beban permanen dipilih yang menghasilkan kombinasi kritis. Bila beban "
        "permanen menambah stabilitas atau kekuatan, faktor terkurangi (minimum) harus "
        "ikut ditinjau. Tools membuat varian _MX dan _MN untuk keadaan ultimit dan ekstrem."
    ),
)

SH_SEGMENTAL = Rumus(
    kunci="sh_segmental",
    judul="Faktor beban susut dan rangkak",
    typst=(
        'gamma_"SH" = cases(0","5 & quad "non-segmental, inersia bruto (Tabel 21)", '
        '1","0 & quad "inersia efektif / pilar baja (Ps.6.1)", gamma_(p,"MS") & quad '
        '"segmental (AASHTO 2020 Tabel 3.4.1-3)")'
    ),
    teks="gamma_SH ultimit = 0,5 (Tabel 21); 1,0 (I efektif / pilar baja); gamma_p MS (segmental)",
    pasal="SNI 1725:2016 Tabel 21, Ps.6.1; AASHTO 2020 Tabel 3.4.1-3",
    keterangan=(
        "Pada keadaan batas layan gamma_SH = 1,0. Pada jembatan segmental CR dan SH "
        "difaktorkan gamma_p DC karena analisis efek jangka panjangnya nonlinier."
    ),
)

# ---------------------------------------------------------------------------
# Beban lalu lintas
# ---------------------------------------------------------------------------
Q_BTR = Rumus(
    kunci="q_btr",
    judul="Intensitas BTR",
    typst=(
        'q = cases(9","0 thin "kPa" & quad L <= 30 thin "m", 9","0 (0","5 + 15/L) thin '
        '"kPa" & quad L > 30 thin "m")'
    ),
    teks="q = 9,0 kPa (L <= 30 m) atau 9,0 (0,5 + 15/L) kPa (L > 30 m)",
    pasal="SNI 1725:2016 Ps.8.3.1",
    keterangan=(
        "L adalah total panjang bentang yang terbeban pada pola papan catur "
        "tersebut, bukan panjang total jembatan."
    ),
)

W_BTR = Rumus(
    kunci="w_btr",
    judul="BTR sebagai beban garis",
    typst='w_"BTR" = q times B',
    teks="w_BTR = q x B",
    pasal="SNI 1725:2016 Ps.8.3.3",
    keterangan="B adalah lebar terbeban efektif.",
)

P_BGT = Rumus(
    kunci="p_bgt",
    judul="BGT sebagai beban terpusat",
    typst='P_"BGT" = 49","0 times B times (1 + "FBD")',
    teks="P_BGT = 49,0 x B x (1 + FBD)",
    pasal="SNI 1725:2016 Ps.8.3.1 & 8.6",
    keterangan="Intensitas dasar BGT p = 49,0 kN/m tegak lurus arah lalu lintas.",
)

FBD = Rumus(
    kunci="fbd",
    judul="Faktor beban dinamis",
    typst=(
        '"FBD" = cases(40 % & quad L_E <= 50 thin "m", 40 - 10 (L_E - 50) / 40 % & '
        'quad 50 < L_E < 90 thin "m", 30 % & quad L_E >= 90 thin "m")'
    ),
    teks=(
        "FBD = 40 % (L_E <= 50 m); 40 - 10 (L_E - 50)/40 % (50 < L_E < 90 m); 30 % (L_E >= 90 m)"
    ),
    pasal="SNI 1725:2016 Ps.8.6",
    keterangan="FBD hanya dikenakan pada BGT, tidak pada BTR.",
)

LE = Rumus(
    kunci="le",
    judul="Panjang bentang ekuivalen",
    typst=(
        'L_E = cases(L_"max" & quad "bentang sederhana", sqrt(L_"av" dot L_"max") & '
        'quad "bentang menerus")'
    ),
    teks="L_E = L_max (bentang sederhana) atau akar(L_av x L_max) (bentang menerus)",
    pasal="SNI 1725:2016 Ps.8.6",
    keterangan="L_av adalah rata-rata panjang bentang, L_max panjang bentang terbesar.",
)

JUMLAH_LAJUR = Rumus(
    kunci="jumlah_lajur",
    judul="Jumlah lajur lalu lintas rencana",
    typst='n_L = floor(w / (2750 thin "mm"))',
    teks="n_L = bagian bulat dari (lebar bersih w / 2750 mm)",
    pasal="SNI 1725:2016 Tabel 11",
    keterangan="Hasilnya dibatasi rentang lebar pada Tabel 11 dan maksimum 6 lajur.",
)

TB = Rumus(
    kunci="tb",
    judul="Gaya rem",
    typst=(
        '"TB"_"lajur" = max(0","25 W_"truk", 0","05 (W_"truk" + q dot b_"lajur" dot '
        'L)) #h(2em) "TB" = n_"searah" dot m dot "TB"_"lajur"'
    ),
    teks=(
        "TB_lajur = maks(0,25 W_truk ; 0,05 (W_truk + q x b_lajur x L)); "
        "TB = n_searah x m x TB_lajur"
    ),
    pasal="SNI 1725:2016 Ps.8.7",
    keterangan=(
        "W_truk = 500 kN, b_lajur = 2,75 m, L = panjang terbeban pola yang sama dengan BTR. "
        "n_searah = lajur berisi lalu lintas searah, m = faktor jumlah lajur (Tabel 14). "
        "Bekerja horizontal 1,8 m di atas permukaan jalan."
    ),
)

TT = Rumus(
    kunci="tt",
    judul='Beban truk "T"',
    typst=(
        'P_"roda" = P_"gandar" / 2 (1 + "FBD") #h(2em) p_"kontak" = P_"roda" / (b dot l) '
        '#h(2em) "TT" = n dot m dot W_"truk" (1 + "FBD")'
    ),
    teks=(
        "P_roda = P_gandar / 2 x (1 + FBD); p_kontak = P_roda / (b x l); "
        "TT = n x m x W_truk x (1 + FBD)"
    ),
    pasal="SNI 1725:2016 Ps.8.4, 8.6",
    keterangan=(
        "Gandar 50, 225, dan 225 kN (W_truk = 500 kN), FBD = 30 %. b x l = bidang kontak roda: "
        "750 x 250 mm, roda depan 150 x 250 mm (Gambar 26). n = lajur terbeban, m = faktor "
        "kepadatan lajur (Tabel 14)."
    ),
)

TP = Rumus(
    kunci="tp",
    judul="Beban pejalan kaki",
    typst='w_"TP" = q_"TP" dot b_"trotoar" #h(2em) q_"TP" = 5 thin "kPa"',
    teks="w_TP = q_TP x b_trotoar; q_TP = 5 kPa",
    pasal="SNI 1725:2016 Ps.8.9",
    keterangan="Hanya untuk trotoar yang lebih lebar dari 600 mm; tanpa faktor beban dinamis.",
)

TR = Rumus(
    kunci="tr",
    judul="Gaya sentrifugal",
    typst=(
        'C = f dot v^2 / (g R_l) #h(2em) "TR"_"lajur" = C dot W_"truk" #h(2em) "TR" = '
        'n dot m dot "TR"_"lajur"'
    ),
    teks=(
        "C = f v^2 / (g R); TR_lajur = C x W_truk; TR = n x m x TR_lajur; "
        "f = 4/3 (selain fatik) atau 1,0 (fatik)"
    ),
    pasal="SNI 1725:2016 Ps.8.8",
    keterangan=(
        "f = 4/3 untuk kombinasi selain fatik dan 1,0 untuk fatik. v dalam m/detik, "
        "g = 9,8 m/detik2, R_l = jari-jari lajur (m), W_truk = 500 kN. n = jumlah lajur, "
        "m = faktor jumlah lajur (Tabel 14). Satu TR per lengkung, disebar merata: "
        "w = TR / panjang lengkung di jembatan. Bekerja horizontal 1,8 m di atas "
        "permukaan jalan, menjauhi pusat lengkung."
    ),
)

# ---------------------------------------------------------------------------
# Beban angin
# ---------------------------------------------------------------------------
V_DZ = Rumus(
    kunci="v_dz",
    judul="Kecepatan angin rencana",
    typst=(
        'V_(D Z) = cases(2","5 V_0 (V_10 / V_B) ln(Z / Z_0) & quad Z > 10 thin "m", '
        'V_10 & quad Z <= 10 thin "m")'
    ),
    teks=("V_DZ = 2,5 V0 (V10 / VB) ln(Z / Z0) untuk Z > 10 m; V_DZ = V10 untuk Z <= 10 m"),
    pasal="SNI 1725:2016 Ps.9.6.1",
    keterangan=(
        "V0 dan Z0 dari Tabel 28 sesuai kondisi permukaan hulu, VB = 90 - 126 km/jam, "
        "V10 = VB bila tidak ada data yang lebih baik, Z = elevasi struktur dari "
        "permukaan tanah atau air."
    ),
)

P_D = Rumus(
    kunci="p_d",
    judul="Tekanan angin rencana",
    typst="P_D = P_B (V_(D Z) / V_B)^2",
    teks="P_D = P_B (V_DZ / VB)^2",
    pasal="SNI 1725:2016 Ps.9.6.1.1 Pers.38",
    keterangan=(
        "P_B = tekanan angin dasar komponen bangunan atas yang dipilih (Tabel 29) per "
        "sudut serang Tabel 30 (lateral dan longitudinal); lateral pada sudut 0: balok "
        "0,0024 MPa, rangka 0,0036 MPa (tekan + hisap), permukaan datar 0,0019 MPa."
    ),
)

W_EWS = Rumus(
    kunci="w_ews",
    judul="Beban angin pada struktur atas",
    typst='w_"EWs" = k P_D H #h(2em) k = max(1, w_"min" / (P_(D,0) H))',
    teks="w_EWs = k x P_D x H; k = maks(1 ; w_min / (P_D,0 x H))",
    pasal="SNI 1725:2016 Ps.9.6.1.1",
    keterangan=(
        "H = tinggi bidang struktur atas yang terkena angin, termasuk sistem lantai dan "
        "railing. Gaya total tidak kurang dari w_min: 4,4 kN/m pada balok/gelagar dan "
        "permukaan datar, 4,4 tekan + 2,2 hisap = 6,6 kN/m pada rangka dan pelengkung; k "
        "dihitung dari sudut 0 dan dipakai untuk semua sudut (OQ-17). Bekerja di titik berat "
        "bidang struktur atas."
    ),
    keterangan_model=(
        "Bila tinggi diambil dari penampang model, H = tinggi penampang + tinggi tambahan di "
        "tiap ujung elemen, dan k dihitung per titik ujung elemen."
    ),
)

W_EWL = Rumus(
    kunci="w_ewl",
    judul="Beban angin pada kendaraan",
    typst='w_"EWl" = 1","46 thin "kN/m"',
    teks="w_EWl = 1,46 kN/m (sudut 0; komponen sudut lain dari Tabel 31)",
    pasal="SNI 1725:2016 Ps.9.6.1.2",
    keterangan=(
        "Tekanan menerus tegak lurus, bekerja 1,8 m di atas permukaan jalan. Untuk sudut "
        "serang lain, komponen tegak lurus dan sejajar diambil dari Tabel 31."
    ),
)

ANGIN_KONSTRUKSI = Rumus(
    kunci="angin_konstruksi",
    judul="Tekanan angin saat konstruksi",
    typst='P_(D,K) = P_D ((ln R_K) / (ln R))^2 = 0","756 P_D',
    teks="P_D,konstruksi = P_D (ln R_K / ln R)^2 = 0,756 P_D (R_K = 30, R = 50 tahun)",
    pasal="PBM 13/P/BM/2025 Ps.5.1.9, 5.1.9.3 l",
    keterangan=(
        "Besaran aksi sebanding ln periode ulang; pada kecepatan angin, tekanan sebanding "
        "kuadratnya. R_K = 30 tahun (tahap konstruksi), R = 50 tahun. Barrier belum ada, "
        "jadi bidang terpapar hanya box."
    ),
)

# ---------------------------------------------------------------------------
# Gempa (SNI 2833:2016)
# ---------------------------------------------------------------------------
GAYA_GEMPA = Rumus(
    kunci="gaya_gempa",
    judul="Gaya gempa horizontal",
    typst='E_"Q" = C_"sm" / R W_t',
    teks="E_Q = C_sm / R x W_t",
    pasal="SNI 2833:2016 Ps.5.1 Pers.4",
    keterangan=(
        "C_sm koefisien respons elastik, R faktor modifikasi respons (Tabel 6 dan 7), W_t "
        "berat total struktur (beban mati dan beban hidup yang sesuai). 1/R menjadi "
        "faktor beban gempa di kombinasi."
    ),
)

SPEKTRUM_PARAMETER = Rumus(
    kunci="spektrum_parameter",
    judul="Parameter respons spektra di permukaan",
    typst=(
        'A_s = F_"PGA" dot "PGA" #h(1.5em) S_(D S) = F_a S_s #h(1.5em) S_(D 1) = F_v '
        'S_1 #h(1.5em) T_s = S_(D 1) / S_(D S) #h(1.5em) T_0 = 0","2 T_s'
    ),
    teks="As = F_PGA x PGA; SDS = Fa x Ss; SD1 = Fv x S1; Ts = SD1/SDS; T0 = 0,2 Ts",
    pasal="SNI 2833:2016 Ps.5.4.1 Pers.8-10",
    keterangan=(
        "PGA, S_s, S_1 dari peta gempa 7 % dalam 75 tahun (Gambar 1 - 3). F_PGA dan F_a "
        "dari Tabel 3, F_v dari Tabel 4 sesuai kelas situs (Tabel 2), interpolasi linier."
    ),
)

CSM = Rumus(
    kunci="csm",
    judul="Koefisien respons gempa elastik",
    typst=(
        'C_"sm" = cases((S_(D S) - A_s) T / T_0 + A_s & quad T < T_0, S_(D S) & quad '
        "T_0 <= T <= T_s, S_(D 1) / T & quad T > T_s)"
    ),
    teks="Csm = (SDS - As) T/T0 + As (T < T0); SDS (T0 <= T <= Ts); SD1/T (T > Ts)",
    pasal="SNI 2833:2016 Ps.5.4.2 Pers.11-12",
    keterangan_model="Fungsi spektrum ditulis ke MIDAS sebagai pasangan (T, C_sm).",
)

GEMPA_ORTOGONAL = Rumus(
    kunci="gempa_ortogonal",
    judul="Kombinasi arah gempa ortogonal",
    typst='E_"dom" = 1/R E_theta #h(2em) E_"ort" = r/R E_(theta + 90 degree)',
    teks="E_dominan = (1/R) E_theta; E_ortogonal = (r/R) E_(theta+90)",
    pasal="SNI 2833:2016 Ps.5.8 / Pedoman 13/P/BM/2025 Ps.5.1.5(f)",
    keterangan=(
        "100 % gaya gempa pada satu arah dikombinasikan dengan 30 % pada arah tegak "
        "lurusnya (r = 0,30 default), bergantian untuk kedua arah; R adalah faktor "
        "modifikasi respons target desain."
    ),
)

GEMPA_VERTIKAL = Rumus(
    kunci="gempa_vertikal",
    judul="Gempa vertikal ekivalen",
    typst='E_v = plus.minus 0","25 times "DL" #h(2em) "DL" = "MS" + "MA"',
    teks="E_v = +/- 0,25 x DL, dengan DL = MS + MA",
    pasal="Pedoman 13/P/BM/2025 Ps.5.1.7.1(e)",
    keterangan=(
        "Diterapkan ke arah bawah (+) atau ke arah atas (-) pada bentang struktur "
        "atas yang ditinjau. Faktor beban gempa vertikal tidak dibagi faktor R."
    ),
)

ASD_GEMPA = Rumus(
    kunci="asd_gempa",
    judul="Kombinasi ASD dengan gempa",
    typst=('"ASD"_"EQ" = "Ekstrem I" quad "dengan" quad gamma_"EQ" arrow.r 0","70 gamma_"EQ"'),
    teks="ASD dengan gempa = kombinasi Ekstrem I, faktor 0,70 pada setiap beban gempa",
    pasal="Pedoman 13/P/BM/2025 Ps.5.1.5(e)",
    keterangan=(
        "ASD tanpa gempa memakai kombinasi Layan I apa adanya (Ps.5.1.5(d)). "
        "Faktor 0,70 berlaku untuk gempa horizontal maupun vertikal."
    ),
)

GEMPA_KONSTRUKSI = Rumus(
    kunci="gempa_konstruksi",
    judul="Gempa saat konstruksi",
    typst=(
        'C_("sm,K") = C_"sm" / 2 #h(1.5em) gamma_"EQK" = 1 / (R alpha_K) #h(1.5em) '
        'C_("sm,KV") = 2/3 C_("sm,K")'
    ),
    teks="Csm,K = Csm / 2; gamma_EQK = 1 / (R x alpha_K); Csm,KV = 2/3 Csm,K (tanpa R)",
    pasal="PBM 13/P/BM/2025 Ps.5.1.7.2; SNI 2833:2016 Ps.5.12; AASHTO 3.10.10",
    keterangan=(
        "Spektrum saat konstruksi = spektrum rencana dibagi 2 untuk masa pelaksanaan "
        "kurang dari 5 tahun. alpha_K = pengali R saat konstruksi: pier boleh 1,5, sambungan "
        "dan box 1,0. Gempa vertikal 2/3 spektrum konstruksi, tidak dibagi R."
    ),
)

# ---------------------------------------------------------------------------
# Masa konstruksi (AASHTO)
# ---------------------------------------------------------------------------
KUAT_KONSTRUKSI = Rumus(
    kunci="kuat_konstruksi",
    judul="Kombinasi kekuatan masa konstruksi",
    typst=(
        'sum gamma Q = 1","1 ("DC" + "DIFF") + 1","3 ("CEQ" + "CLL") + A + "AI" '
        '#h(2em) sum gamma Q = "DC" + "CEQ" + A + "AI"'
    ),
    teks="KK1 = 1,1(DC + DIFF) + 1,3(CEQ + CLL) + A + AI; KK2 = DC + CEQ + A + AI",
    pasal="AASHTO LRFD 2020 Ps.5.12.5.3.4a (2007 Ps.5.14.2.3.4 tanpa CLL)",
    keterangan=(
        "Pemeriksaan kekuatan kondisi kecelakaan bangunan atas, bukan pengganti "
        "pemeriksaan tegangan layan Tabel 5.12.5.3.3-1. DC dipetakan ke MS."
    ),
)

#: Seluruh rumus, dikunci ``kunci``-nya.
# ---------------------------------------------------------------------------
# Tekanan tanah (TA)
# ---------------------------------------------------------------------------
TA_LATERAL = Rumus(
    kunci="ta_lateral",
    judul="Tekanan tanah lateral",
    typst='p = k gamma_s z #h(2em) gamma\' = gamma_"sat" - gamma_w',
    teks="p = k x gamma_s x z; di bawah muka air gamma' = gamma_sat - gamma_w",
    pasal="SNI 1725:2016 Ps.7.4.4.5 Pers.5",
    keterangan=(
        "k = k0, ka, atau kp; gamma_s berat jenis tanah; z kedalaman dari permukaan tanah. "
        "Di bawah muka air dipakai berat jenis terendam dan tekanan air hidrostatik "
        "ditambahkan (Ps.7.4.2). Resultan tanah urukan homogen bekerja pada H/3 dari dasar."
    ),
)

TA_K0 = Rumus(
    kunci="ta_k0",
    judul="Koefisien tekanan tanah diam",
    typst="k_0 = (1 - sin phi') \"OCR\"^(sin phi')",
    teks="k0 = (1 - sin phi') x OCR^(sin phi'); OCR = 1 untuk tanah terkonsolidasi normal",
    pasal="SNI 1725:2016 Ps.7.4.4.6 Pers.6-7",
    keterangan=(
        "phi' sudut geser efektif tanah, OCR rasio overkonsolidasi. Untuk tanah "
        "terkonsolidasi normal (OCR = 1) rumus menjadi k0 = 1 - sin phi'."
    ),
)

TA_KA = Rumus(
    kunci="ta_ka",
    judul="Koefisien tekanan tanah aktif Coulomb",
    typst=(
        "k_a = (sin^2 (theta + phi')) / (Gamma sin^2 theta sin(theta - delta)) #h(2em) "
        "Gamma = [1 + sqrt((sin(phi' + delta) sin(phi' - beta)) / "
        "(sin(theta - delta) sin(theta + beta)))]^2"
    ),
    teks=(
        "ka = sin^2(theta + phi') / (Gamma x sin^2(theta) x sin(theta - delta)); "
        "Gamma = [1 + akar(sin(phi' + delta) sin(phi' - beta) / "
        "(sin(theta - delta) sin(theta + beta)))]^2"
    ),
    pasal="SNI 1725:2016 Ps.7.4.4.7 Pers.8-9",
    keterangan=(
        "delta sudut geser urukan-dinding (uji laboratorium atau Tabel 6), beta kemiringan "
        "urukan, theta sudut dinding belakang menurut Gambar 1 = 180 derajat - theta isian. "
        "Resultan aktif membentuk sudut delta terhadap normal dinding."
    ),
)

TA_KP = Rumus(
    kunci="ta_kp",
    judul="Tekanan tanah pasif",
    typst="p_p = k_p gamma_s z + 2 c sqrt(k_p) #h(2em) k_p = (1 + sin phi') / (1 - sin phi')",
    teks="pp = kp x gamma_s x z + 2 c akar(kp); kp Rankine = (1 + sin phi') / (1 - sin phi')",
    pasal="SNI 1725:2016 Ps.7.4.4.8 Pers.10",
    keterangan=(
        "SNI memberi kp tanah nonkohesif lewat Gambar 2 dan 3. Tools memakai kp Rankine "
        "untuk dinding vertikal, tanah datar, delta = 0, dan kp Coulomb bila ada sudut geser "
        "dinding (dibatasi phi'/2); atau kp Gambar 2 (delta/phi' = -1) dikali faktor "
        "reduksi R; atau isian manual."
    ),
)

TA_FLUIDA = Rumus(
    kunci="ta_fluida",
    judul="Metode fluida ekivalen",
    typst='p = gamma_"eq" z #h(2em) p_v = p_h tan beta',
    teks="p = gamma_eq x z; komponen vertikal timbunan miring p_v = p_h x tan(beta)",
    pasal="SNI 1725:2016 Ps.7.4.4.9 Pers.11-13",
    keterangan=(
        "gamma_eq dari Tabel 7 (tidak kurang dari 4,8 kN/m3), hanya untuk urukan free "
        "draining dan dinding setinggi maks. 6 m. Resultan bekerja pada H/3 dari dasar."
    ),
)

TA_GEOFOAM = Rumus(
    kunci="ta_geofoam",
    judul="Tekanan pada dinding dengan timbunan geofoam",
    typst=(
        "p = 1/10 sigma_v #h(2em) P_A = 1/2 gamma_s H^2 K_A #h(2em) "
        "K_A = lr([ frac(sin(theta - phi) slash sin theta, sqrt(sin(theta + delta)) + "
        "sqrt(sin(phi + delta) sin phi slash sin theta)) ])^2"
    ),
    teks=(
        "p = 0,1 x sigma_v; P_A = 1/2 gamma_s H^2 K_A; K_A = [ (sin(theta - phi) / sin(theta)) / "
        "(akar(sin(theta + delta)) + akar(sin(phi + delta) sin(phi) / sin(theta))) ]^2"
    ),
    pasal="NCHRP Report 529 Bab 6.2 Pers.51-52",
    keterangan=(
        "sigma_v = tegangan vertikal perkerasan, q_s, dan beban hidup di atas geofoam. gamma_s, "
        "phi = tanah asli di belakang geofoam; theta = sudut galiannya dari horizontal; "
        "delta = phi. P_A diteruskan penuh ke dinding; K_A = 0 bila theta <= phi. Tekanan "
        "akibat berat geofoam diabaikan."
    ),
)

TA_TIMBUNAN = Rumus(
    kunci="ta_timbunan",
    judul="Tekanan akibat beban tambahan (timbunan) merata",
    typst="p = k_s q_s",
    teks="p = ks x qs",
    pasal="SNI 1725:2016 Ps.7.4.5.1 Pers.21",
    keterangan=(
        "q_s beban tambahan merata pada permukaan urukan (mis. perkerasan, pelat injak); "
        "k_s sama dengan k varian yang ditinjau."
    ),
)

TA_BEBAN_HIDUP = Rumus(
    kunci="ta_beban_hidup",
    judul="Tekanan akibat beban hidup tambahan",
    typst='p = k gamma_s h_"eq"',
    teks="p = k x gamma_s x h_eq",
    pasal="SNI 1725:2016 Ps.7.4.5.4 Pers.26",
    keterangan=(
        "h_eq dari Tabel 8 (kepala jembatan tegak lurus lalu lintas) atau Tabel 9 (dinding "
        "paralel lalu lintas), interpolasi linier; alternatif tanah setebal 0,7 m (Ps.7.4). "
        "Hanya untuk arah lateral, dengan faktor beban tekanan tanah lateral."
    ),
)


TA_GEMPA_KAE = Rumus(
    kunci="ta_gempa_kae",
    judul="Koefisien tekanan tanah aktif seismik Mononobe-Okabe",
    typst=(
        'K_"AE" = (cos^2 (phi - theta - beta_a)) / (cos theta cos^2 beta_a '
        "cos(delta + theta + beta_a)) [1 + sqrt((sin(delta + phi) sin(phi - theta - i)) / "
        "(cos(delta + theta + beta_a) cos(i - beta_a)))]^(-2) #h(2em) "
        "theta = arctan k_h / (1 - k_v) #h(2em) k_h = 0.5 A_s"
    ),
    teks=(
        "K_AE = cos^2(phi - theta - beta_a) / (cos theta cos^2 beta_a cos(delta + theta + "
        "beta_a)) x [1 + akar(sin(delta + phi) sin(phi - theta - i) / (cos(delta + theta + "
        "beta_a) cos(i - beta_a)))]^-2; theta = arctan(k_h / (1 - k_v)); k_h = 0,5 A_s"
    ),
    pasal="SNI 2833:2016 Ps.9.6 Pers.76, 79",
    keterangan=(
        "A_s = F_PGA x PGA percepatan puncak di permukaan; k_v umumnya 0. beta_a kemiringan "
        "dinding terhadap vertikal (theta isian - 90 derajat), i kemiringan timbunan, "
        "delta sudut geser tanah-dinding. Dengan k_h = 0, K_AE sama dengan ka Coulomb."
    ),
)

TA_GEMPA_EAE = Rumus(
    kunci="ta_gempa_eae",
    judul="Inkremen dinamis tekanan tanah aktif gempa",
    typst=(
        'E_"AE" = 1/2 gamma H_t^2 (1 - k_v) K_"AE" #h(2em) '
        'Delta E_"AE" = E_"AE" - 1/2 gamma H_t^2 k_a #h(2em) '
        'p_"atas" = (2 Delta E_"AE") / H_t'
    ),
    teks=(
        "E_AE = 1/2 gamma H_t^2 (1 - k_v) K_AE; Delta E_AE = E_AE - 1/2 gamma H_t^2 ka; "
        "p_atas = 2 Delta E_AE / H_t (segitiga terbalik, resultan 2H/3 dari dasar)"
    ),
    pasal="SNI 2833:2016 Ps.9.6 Pers.75",
    keterangan=(
        "Load case EAE memuat inkremen dinamis saja karena TA statik sudah ikut Ekstrem I; "
        "distribusinya segitiga terbalik (besar di atas, nol di dasar). Beban tambahan q_s, "
        "beban hidup, dan air tidak ikut. Tekanan pasif gempa (Pers.77-78) tidak ditinjau "
        "(OQ-30)."
    ),
)


SEMUA: dict[str, Rumus] = {
    r.kunci: r
    for r in (
        KOMBINASI,
        ETA,
        GAMMA_P,
        SH_SEGMENTAL,
        Q_BTR,
        W_BTR,
        P_BGT,
        FBD,
        LE,
        JUMLAH_LAJUR,
        TT,
        TB,
        TR,
        TP,
        V_DZ,
        P_D,
        W_EWS,
        W_EWL,
        ANGIN_KONSTRUKSI,
        GAYA_GEMPA,
        SPEKTRUM_PARAMETER,
        CSM,
        GEMPA_ORTOGONAL,
        GEMPA_VERTIKAL,
        ASD_GEMPA,
        GEMPA_KONSTRUKSI,
        KUAT_KONSTRUKSI,
        TA_LATERAL,
        TA_K0,
        TA_KA,
        TA_KP,
        TA_FLUIDA,
        TA_GEOFOAM,
        TA_TIMBUNAN,
        TA_BEBAN_HIDUP,
        TA_GEMPA_KAE,
        TA_GEMPA_EAE,
    )
}


def ambil(kunci: str) -> Rumus:
    """Satu rumus berdasarkan kuncinya."""
    return SEMUA[kunci]


def baris_komentar_mct(kunci_rumus: list[str], prefiks: str = "; ") -> list[str]:
    """Rumus sebagai baris komentar MCT (ASCII murni)."""
    return [f"{prefiks}{SEMUA[k].judul} ({SEMUA[k].pasal}): {SEMUA[k].teks}" for k in kunci_rumus]
