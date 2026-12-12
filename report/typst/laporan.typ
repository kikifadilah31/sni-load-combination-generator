// Laporan perhitungan kombinasi pembebanan jembatan - SNI-MCT Generator.
//
// Seluruh angka proyek dibaca dari data.json (disiapkan report/data_laporan.py);
// templat ini hanya mengatur tata letak dan teks dasar teori. Rumus diambil dari
// registry core/rumus.py lewat data.rumus sehingga identik dengan antarmuka.

#let d = json("data.json")
#let biru = rgb("#1f4e79")
#let kepala-isi = rgb("#dce6f1")
#let sorot = rgb("#fde9d9")

#set document(title: "Kombinasi Pembebanan - " + d.meta.nama_proyek, author: "SNI-MCT Generator")
#set page(
  paper: "a4",
  margin: (x: 18mm, top: 16mm, bottom: 18mm),
  footer: context [
    #set text(7pt, fill: luma(110))
    Konfigurasi: #d.meta.hash
    #h(1fr) SNI-MCT Generator - SNI 1725:2016 #h(1fr)
    Halaman #counter(page).display() dari #counter(page).final().first()
  ],
)
#set text(lang: "id", size: 9.5pt)
#set par(justify: true, leading: 0.62em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => {
  set text(size: 13pt, fill: biru)
  block(above: 1.2em, below: 0.8em, it)
}
#show heading.where(level: 2): it => {
  set text(size: 11pt, fill: biru)
  block(above: 1.1em, below: 0.6em, it)
}
#show heading.where(level: 3): it => block(above: 0.9em, below: 0.5em, it)
#set math.equation(numbering: "(1)", supplement: "Pers.")

// ---------------------------------------------------------------------------
// Fungsi bantu
// ---------------------------------------------------------------------------
#let rumus(k) = {
  let r = d.rumus.at(k)
  block(breakable: false, above: 0.9em, below: 0.9em)[
    #text(weight: "bold", r.judul) #h(1fr) #text(size: 8pt, fill: luma(90), r.pasal)
    #math.equation(block: true, eval(r.typst, mode: "math")) #label("eq-" + k)
    #if r.keterangan != "" { text(size: 8pt, fill: luma(60), r.keterangan) }
  ]
}

#let tabel(t, ukuran: 8pt, kolom: auto) = {
  if t == none { return }
  let n = t.kepala.len()
  let tandai = t.at("deviasi", default: ())
  set text(size: ukuran)
  set par(justify: false)
  table(
    columns: if kolom == auto { n } else { kolom },
    stroke: 0.4pt + luma(170),
    inset: (x: 3pt, y: 2.2pt),
    fill: (x, y) => if y == 0 { kepala-isi } else if tandai.contains(y - 1) { sorot },
    table.header(..t.kepala.map(h => strong(h))),
    ..t.baris.flatten(),
  )
}

#let catatan(isi) = block(
  fill: luma(245),
  inset: 6pt,
  radius: 2pt,
  width: 100%,
  text(size: 8.5pt, isi),
)

#let teori(isi) = block(
  stroke: (left: 2pt + biru),
  inset: (left: 8pt, y: 2pt),
  width: 100%,
  isi,
)

// ---------------------------------------------------------------------------
// Sampul
// ---------------------------------------------------------------------------
#page(footer: none)[
  #v(40mm)
  #align(center)[
    #text(12pt)[Lampiran Perhitungan] \
    #v(2mm)
    #text(22pt, weight: "bold", fill: biru)[Kombinasi Pembebanan Jembatan] \
    #v(2mm)
    #text(12pt)[SNI 1725:2016 - Pembebanan untuk Jembatan]
  ]
  #v(14mm)
  #align(center, box(width: 150mm, tabel(
    (
      kepala: ("Item", "Keterangan"),
      baris: (
        ("Nama proyek", d.meta.nama_proyek),
        ("Lokasi", d.meta.lokasi),
        ("Nomor dokumen", d.meta.no_dokumen),
        ("Penyusun", d.meta.penyusun),
        ("Pemeriksa", d.meta.pemeriksa),
        ("Tanggal", d.meta.tanggal),
        ("Hash konfigurasi", d.meta.hash),
        ("Versi tools", d.meta.versi),
        ("Jumlah kombinasi", d.meta.jumlah_kombinasi),
        ("Catatan", d.meta.catatan),
      ),
    ),
    ukuran: 9pt,
    kolom: (45mm, 1fr),
  )))
]

#heading(numbering: none, outlined: false)[Disclaimer]
#catatan(d.disclaimer)

#outline(title: [Daftar Isi], depth: 2, indent: auto)
#pagebreak()

// ---------------------------------------------------------------------------
// 1. Data proyek dan dasar perencanaan
// ---------------------------------------------------------------------------
= Data Proyek dan Dasar Perencanaan

== Dasar perencanaan
#teori[
  Perencanaan memakai metode faktor beban dan ketahanan (LRFD) menurut SNI 1725:2016.
  Setiap komponen harus memenuhi keadaan batas kekuatan, ekstrem, layan, dan fatik.
  Pengaruh beban terfaktor dihitung dengan @eq-kombinasi, yaitu jumlah setiap
  pengaruh beban $Q_i$ yang dikalikan faktor beban $gamma_i$ dan faktor pengubah
  respons $eta_i$.
  #rumus("kombinasi")
  Faktor pengubah respons memperhitungkan daktilitas, redundansi, dan kepentingan
  operasional jembatan (Ps.5.5 - 5.7). Bentuk perkaliannya bergantung pada apakah
  faktor beban yang dipakai bernilai maksimum atau minimum (@eq-eta).
  #rumus("eta")
]

== Data proyek
#tabel(d.data_proyek, kolom: (55mm, 1fr, 28mm))

// ---------------------------------------------------------------------------
// 2. Load case
// ---------------------------------------------------------------------------
= Daftar Load Case
#teori[
  Beban dikelompokkan menjadi beban permanen (MS, MA, TA, PL, PR, SH) dan beban
  transien (lalu lintas, angin, gempa, temperatur, dan lainnya) sesuai SNI 1725
  Ps.4. Setiap tipe beban yang diaktifkan menjadi satu atau beberapa load case di
  MIDAS; beban hidup dipecah per pola papan catur, beban bervarian (TA, EUN, TG,
  angin, gempa) per varian.

  Enam beban permanen (MS, MA, PL, PR, PR#sub[SEC], SH) selalu dibungkus _combo
  perantara_ `C_<nama>` agar keputusan sumber - load case statik atau hasil
  _construction stage_ - cukup diubah di satu tempat. Mode prategang:
  #d.load_case.mode_prategang.
  #if d.load_case.prategang_total [
    Pada mode total, load case PR memuat efek primer dan sekunder sekaligus
    (`C_PR_TOTAL`) dan PR#sub[SEC] tidak dipakai.
  ] else [
    Pada mode terpisah, kombinasi menjumlahkan `C_PR` (primer) dan `C_PR_SEC`
    (sekunder).
  ]
  Beban bersumber construction stage: #d.load_case.sumber_cs.
]
#tabel(d.load_case.load_case, ukuran: 7.5pt, kolom: (auto, auto, auto, auto, 1fr, auto))

#if d.load_case.perantara != none [
  == Combo perantara (struktur dua tingkat)
  #tabel(d.load_case.perantara, ukuran: 7.5pt, kolom: (auto, 1fr, 1fr))
]

// ---------------------------------------------------------------------------
// 3. Pola papan catur
// ---------------------------------------------------------------------------
= Pola Pembebanan Papan Catur
#teori[
  Beban lajur "D" ditempatkan pada bentang-bentang yang menghasilkan pengaruh
  terbesar (SNI 1725 Ps.8.3.1 dan 8.4). Pada jembatan menerus, pengaruh maksimum
  momen dan reaksi tidak selalu terjadi saat seluruh bentang terbeban, sehingga
  ditinjau beberapa pola bentang terbeban. Panjang $L$ pada @eq-q_btr adalah total
  panjang bentang yang terbeban pada pola tersebut. Tanda ■ menandai bentang terbeban.
]
Mode: *#d.pola.mode* - #d.pola.keterangan. Jumlah pola: #d.pola.jumlah.
#tabel(d.pola.tabel)

// ---------------------------------------------------------------------------
// 4. Beban lalu lintas
// ---------------------------------------------------------------------------
= Beban Lalu Lintas
== Dasar teori
#teori[
  Beban lajur "D" terdiri atas beban terbagi rata (BTR) dan beban garis terpusat
  (BGT) yang bekerja bersamaan (Ps.8.3). Intensitas BTR bergantung pada panjang
  terbeban $L$ (@eq-q_btr) dan diubah menjadi beban garis dengan lebar terbeban
  $B$ (@eq-w_btr).
  #rumus("q_btr")
  #rumus("w_btr")
  BGT bernilai 49,0 kN/m tegak lurus arah lalu lintas dan diperbesar faktor beban
  dinamis (@eq-p_bgt). FBD bergantung pada panjang bentang ekuivalen $L_E$
  (@eq-fbd, @eq-le).
  #rumus("p_bgt")
  #rumus("fbd")
  #rumus("le")
  Jumlah lajur lalu lintas rencana ditentukan dari lebar bersih jembatan (@eq-jumlah_lajur).
  #rumus("jumlah_lajur")
]

== Beban lajur "D" per pola
#tabel(d.lalu_lintas.d, ukuran: 7.5pt)

#if d.lalu_lintas.tb != none [
  == Gaya rem (TB)
  #teori[
    Gaya rem diambil yang terbesar dari 25 % berat gandar truk atau 5 % dari berat
    truk ditambah BTR, bekerja horizontal 1,8 m di atas permukaan jalan pada semua
    lajur searah (Ps.8.7, @eq-tb).
    #rumus("tb")
  ]
  #d.lalu_lintas.tb.ringkasan
  #tabel(d.lalu_lintas.tb.tabel, ukuran: 7pt)
]

#if d.lalu_lintas.tr != none [
  == Gaya sentrifugal (TR)
  #teori[
    Pada jembatan di tikungan, gaya sentrifugal sama dengan berat truk dikalikan
    koefisien $C$ yang bergantung pada kecepatan rencana dan jari-jari lajur
    (Ps.8.8, @eq-tr). Gaya bekerja horizontal 1,8 m di atas permukaan jalan,
    menjauhi pusat lengkung.
    #rumus("tr")
  ]
  #d.lalu_lintas.tr.ringkasan
  === Alinemen horizontal
  #tabel(d.lalu_lintas.tr.segmen, ukuran: 7pt)
  #tabel(d.lalu_lintas.tr.per_bentang, ukuran: 7pt)
  === Gaya sentrifugal per pola
  #tabel(d.lalu_lintas.tr.tabel, ukuran: 7pt)
]

// ---------------------------------------------------------------------------
// Tekanan tanah (TA)
// ---------------------------------------------------------------------------
#if d.tanah != none [
  = Tekanan Tanah
  == Dasar teori
  #teori[
    Tekanan tanah lateral diasumsikan linier terhadap kedalaman (SNI 1725:2016
    Ps.7.4.4.5, @eq-ta_lateral); di bawah muka air dipakai berat jenis terendam
    dan tekanan air hidrostatik ditambahkan (Ps.7.4.2).
    #rumus("ta_lateral")
    Koefisien tekanan tanah diam bergantung pada sudut geser efektif dan rasio
    overkonsolidasi (@eq-ta_k0); koefisien aktif mengikuti teori Coulomb
    (@eq-ta_ka, Gambar 1). Sudut $theta$ diukur dari horizontal di sisi urukan;
    resultan aktif membentuk sudut $delta$ terhadap normal muka belakang, dengan
    $delta$ dari uji atau Tabel 6.
    #rumus("ta_k0")
    #rumus("ta_ka")
    #tabel(d.tanah.tabel_6, ukuran: 7.5pt)
    Tekanan pasif tanah kohesif ditambah suku kohesi (@eq-ta_kp, Ps.7.4.4.8).
    #rumus("ta_kp")
    #if d.tanah.tabel_r != none [
      kp tanah nonkohesif dibaca dari Gambar 2 pada $delta slash phi' = -1$, lalu
      dikalikan faktor reduksi $R$ untuk rasio $delta slash phi'$ yang dipakai:
      #tabel(d.tanah.tabel_r, ukuran: 7.5pt)
    ]
    Untuk urukan free draining setinggi maks. 6 m dapat dipakai metode fluida
    ekivalen (@eq-ta_fluida, Tabel 7).
    #rumus("ta_fluida")
    #tabel(d.tanah.tabel_7)
    Beban tambahan merata (timbunan merata) dan beban lalu lintas di atas urukan
    menambah tekanan lateral
    yang konstan terhadap kedalaman (@eq-ta_timbunan, @eq-ta_beban_hidup); tinggi
    tanah ekivalen dari Tabel 8 (kepala jembatan) atau Tabel 9.
    #rumus("ta_timbunan")
    #rumus("ta_beban_hidup")
    #tabel(d.tanah.tabel_8)
    #if d.tanah.tabel_9 != none [ #tabel(d.tanah.tabel_9) ]
    Nilai rencana diperoleh dengan faktor beban Tabel 5; tekanan air bukan TA dan
    tidak dikalikan faktor Tabel 5.
    #if d.tanah.gempa != none [
      Tekanan tanah lateral akibat gempa dihitung dengan pendekatan pseudostatis
      Mononobe-Okabe (SNI 2833:2016 Ps.9.6): koefisien aktif seismik dari sudut
      $theta$ percepatan (@eq-ta_gempa_kae), lalu gaya total $E_"AE"$ (@eq-ta_gempa_eae).
      Load case EAE memuat inkremen dinamis $Delta E_"AE" = E_"AE" - E_A$ saja,
      berdistribusi segitiga terbalik, dan hanya ikut Ekstrem I dengan faktor 1,0.
      Tekanan pasif gempa tidak ditinjau (OQ-30).
      #rumus("ta_gempa_kae")
      #rumus("ta_gempa_eae")
    ]
  ]
  == Besaran tekanan tanah proyek
  #d.tanah.ringkasan
  #if d.tanah.gempa != none [ \ *Gempa (EAE):* #d.tanah.gempa ]
  #figure(image(d.tanah.geometri, width: 100%), caption: [Geometri kepala jembatan dan urukan])
  #for w in d.tanah.peringatan [ - #w \ ]
  #tabel(d.tanah.rekap, ukuran: 6.5pt)
  Gaya per meter lebar; lengan lateral diukur dari dasar fondasi, lengan bertanda
  \* (beban vertikal) dari ujung kaki.
  #for c in d.tanah.catatan [ #c \ ]
  #for g in d.tanah.figur [
    #figure(image(g.berkas, width: 100%), caption: [Beban tekanan tanah pada kepala jembatan, nilai #g.judul])
  ]
]

// ---------------------------------------------------------------------------
// 5. Beban angin
// ---------------------------------------------------------------------------
#if d.angin != none [
  = Beban Angin
  == Dasar teori
  #teori[
    Tekanan angin dihitung dari kecepatan angin rencana pada elevasi $Z$
    (Ps.9.6.1, @eq-v_dz). $V_0$ dan $Z_0$ bergantung pada kondisi permukaan hulu
    (Tabel 28).
    #rumus("v_dz")
    #tabel(d.angin.tabel_28)
    Tekanan angin rencana sebanding kuadrat rasio kecepatan (@eq-p_d). Tekanan
    angin dasar $P_B$ bergantung pada komponen bangunan atas (Tabel 29) dan sudut
    serang (Tabel 30); angin pada kendaraan diambil dari Tabel 31.
    #rumus("p_d")
    #tabel(d.angin.tabel_29)
    #v(2mm)
    #tabel(d.angin.tabel_30, ukuran: 7.5pt)
    Beban garis pada struktur atas adalah tekanan dikali tinggi bidang yang
    terkena angin, tidak kurang dari gaya minimum Ps.9.6.1.1 (@eq-w_ews). Angin
    pada kendaraan bekerja 1,8 m di atas lantai (@eq-w_ewl).
    #rumus("w_ews")
    #rumus("w_ewl")
    #if d.angin.ewk [
      Saat konstruksi, angin dihitung dengan periode ulang yang lebih pendek
      (PBM 13/P/BM/2025, @eq-angin_konstruksi) pada bidang box tanpa barrier.
      #rumus("angin_konstruksi")
    ]
  ]
  == Besaran beban angin proyek
  #d.angin.ringkasan
  #if d.angin.ewk [ Angin saat konstruksi (EWK): #d.angin.ewk_ringkasan ]
  #tabel(d.angin.per_sudut, ukuran: 7pt)
  #if d.angin.profil != none [
    #figure(image(d.angin.profil, width: 100%), caption: [Profil tinggi bidang dan beban angin sepanjang jembatan])
  ]
  #if d.angin.per_elemen != none [
    === Beban angin per elemen (sudut 0)
    #tabel(d.angin.per_elemen, ukuran: 6.5pt)
  ]
]

// ---------------------------------------------------------------------------
// 6. Gempa
// ---------------------------------------------------------------------------
#if d.gempa != none [
  = Beban Gempa
  == Dasar teori
  #teori[
    Beban gempa horizontal adalah koefisien respons elastik dikali berat struktur
    ekivalen dan dibagi faktor modifikasi respons $R$ (SNI 2833:2016 Ps.5.1,
    @eq-gaya_gempa). Pada analisis response spectrum di MIDAS, $1 slash R$
    menjadi faktor beban gempa di kombinasi, berbeda per target desain.
    #rumus("gaya_gempa")
    Respons spektra di permukaan ditentukan dari PGA, $S_s$, $S_1$ dan faktor
    amplifikasi kelas situs (Ps.5.4.1, @eq-spektrum_parameter), lalu koefisien
    respons elastik mengikuti @eq-csm (Ps.5.4.2).
    #rumus("spektrum_parameter")
    #rumus("csm")
    Gaya gempa bekerja dari semua arah lateral; 100 % pada satu arah
    dikombinasikan dengan 30 % pada arah tegak lurusnya (Ps.5.8, @eq-gempa_ortogonal).
    #rumus("gempa_ortogonal")
    #if d.gempa.eqv [ #rumus("gempa_vertikal") ]
    #if d.gempa.asd [ #rumus("asd_gempa") ]
    #if d.gempa.konstruksi [
      Saat pelaksanaan, spektrum diperkecil dan faktor $R$ pilar boleh diperbesar,
      sedangkan gempa vertikal diambil dari spektrum konstruksi tanpa $R$
      (@eq-gempa_konstruksi).
      #rumus("gempa_konstruksi")
    ]
  ]
  == Arah dan target desain
  #d.gempa.ringkasan
  #tabel(d.gempa.target, ukuran: 7.5pt, kolom: (auto, auto, auto, auto, auto, 1fr, auto))
  #if d.gempa.spektrum != none [
    == Respons spektra SNI 2833:2016
    #if d.gempa.spektrum.galat != none [ #d.gempa.spektrum.galat ] else [
      Fungsi spektrum *#d.gempa.spektrum.nama* (rencana)
      #if d.gempa.konstruksi [ dan *#(d.gempa.spektrum.nama + "_K")* (saat konstruksi) ]
      #if d.gempa.vertikal_konstruksi [ serta *#(d.gempa.spektrum.nama + "_KV")* (vertikal konstruksi) ]
      ditulis ke `05_spektrum.mct`.
      #tabel(d.gempa.spektrum.parameter)
      #figure(image(d.gempa.spektrum.gambar, width: 100%), caption: [Respons spektra])
    ]
  ]
]

// ---------------------------------------------------------------------------
// 7. Faktor beban dan kombinasi
// ---------------------------------------------------------------------------
= Faktor Beban dan Kombinasi
== Dasar teori
#teori[
  SNI 1725 Tabel 1 menetapkan kombinasi untuk setiap keadaan batas: *Kuat I - V*
  (kekuatan), *Ekstrem I* (gempa) dan *Ekstrem II* (tumbukan, banjir), *Layan I -
  IV* (lendutan, tegangan, retak), serta *Fatik*. Faktor beban permanen
  $gamma_p$ diambil dari tabel faktor beban masing-masing (Lampiran A), dengan
  nilai maksimum dan minimum (@eq-gamma_p).
  #rumus("gamma_p")
  Faktor susut dan rangkak mengikuti pilihan proyek (@eq-sh_segmental):
  #d.faktor.faktor_sh.
  #rumus("sh_segmental")
  Temperatur seragam $"EU"_n$ memakai faktor gaya 0,50 / deformasi 1,20 pada
  keadaan ultimit, dan gradien temperatur $gamma_"TG"$ bergantung pada ada
  tidaknya beban hidup pada keadaan layan (Lampiran A).
]

#page(flipped: true)[
  == Matriks faktor beban
  Nilai "-" berarti beban tidak ditinjau pada kombinasi tersebut (Tabel 1) dan
  barisnya tidak ditulis ke MCT. Baris berarsir memuat sel yang menyimpang dari
  default SNI.
  #tabel(d.faktor.tabel, ukuran: 6.5pt)
  #if d.faktor.catatan.len() > 0 [
    *Catatan deviasi:*
    #for c in d.faktor.catatan [- #c]
  ]
]

// ---------------------------------------------------------------------------
// 8. Masa konstruksi
// ---------------------------------------------------------------------------
#if d.konstruksi != none [
  = Kombinasi Masa Konstruksi
  #teori[
    Selama pelaksanaan kantilever, struktur memikul beban konstruksi yang tidak
    ada pada kondisi layan: beban diferensial DIFF, segmen tidak seimbang U, beban
    hidup pelaksanaan CLL, peralatan khusus CEQ, beban longitudinal peralatan CLE,
    angin angkat WUP, angin pada peralatan WE, serta segmen jatuh A dan AI
    (AASHTO LRFD #d.konstruksi.edisi). Kombinasi layan mengikuti tabel berikut,
    dengan WS dipetakan ke angin saat konstruksi EWK dan DC ke beban permanen.
    MA belum terpasang dan lalu lintas tidak ditinjau.
    #tabel(d.konstruksi.tabel_layan)
    Kekuatan pada kondisi kecelakaan diperiksa dengan @eq-kuat_konstruksi.
    #rumus("kuat_konstruksi")
    #if d.konstruksi.kuat_bawah [
      AASHTO 2020 Ps.5.12.5.3.4b juga mewajibkan Kuat I, III, dan V untuk bangunan
      bawah: DIFF dan CEQ ikut faktor DC, WUP ikut faktor WS, CLL dan WE
      menggantikan LL dan WL (SNI 1725 Ps.6.2.1: beban pelaksanaan $>= 1,5$).
    ]
  ]
  Beban masa konstruksi aktif: #d.konstruksi.beban_aktif. Kombinasi dibuat:
  #d.konstruksi.dipakai.
]

// ---------------------------------------------------------------------------
// 9. Daftar kombinasi
// ---------------------------------------------------------------------------
#page(flipped: true)[
  = Daftar Kombinasi
  Total #d.kombinasi.total kombinasi. Rincian - #d.kombinasi.rincian.
  #tabel(d.kombinasi.tabel, ukuran: 6.5pt, kolom: (auto, auto, auto, auto, auto, 1fr))
]

// ---------------------------------------------------------------------------
// 10. Validasi
// ---------------------------------------------------------------------------
= Hasil Validasi
Ringkasan: #d.validasi.ringkas.
#if d.validasi.tabel == none [
  Tidak ada temuan. Seluruh aturan validasi terpenuhi.
] else [
  #tabel(d.validasi.tabel, ukuran: 7.5pt, kolom: (auto, auto, auto, 1fr))
]

// ---------------------------------------------------------------------------
// Lampiran
// ---------------------------------------------------------------------------
#pagebreak()
#set heading(numbering: none)
= Lampiran A - Tabel Faktor Beban SNI
#for t in d.lampiran.tabel [
  === #t.judul
  #tabel(t, kolom: (1fr, auto, auto, auto))
]
=== Faktor turunan lain
#tabel(d.lampiran.lain, kolom: (auto, 1fr, auto))

#if d.lampiran_matriks != none [
  #page(flipped: true)[
    = Lampiran B - Matriks Faktor Beban Teraplikasi di MCT
    Satu baris per kombinasi yang dihasilkan, dengan kolom sesuai nama load case pada
    berkas MCT. Sel kosong berarti beban tidak ditinjau pada kombinasi tersebut.
    Karena ada #d.lampiran_matriks.jumlah_lc load case, matriks dibagi
    #d.lampiran_matriks.blok.len() blok kolom.
    #for (i, b) in d.lampiran_matriks.blok.enumerate() [
      #if i > 0 { pagebreak() }
      === #b.judul
      #tabel(b, ukuran: 6pt)
    ]
  ]
]
