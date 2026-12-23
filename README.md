# SNI-MCT Generator

Menghitung beban jembatan dan menyusun kombinasinya, dengan berkas **MCT** untuk
**MIDAS Civil NX** sebagai keluaran tambahan, berdasarkan
**SNI 1725:2016 — Pembebanan untuk Jembatan** (rujukan gempa SNI 2833:2008), dengan
ketentuan tambahan dari **Pedoman No. 13/P/BM/2025 — Penyelenggaraan Keamanan
Jembatan Khusus**.

Setiap proyek memakai salah satu dari dua mode, dipilih di halaman Proyek:

| Mode | Keluaran |
|---|---|
| **Hitung beban saja** | besaran beban dan kombinasi sebagai CSV dan PDF; tidak perlu MIDAS |
| **Hitung beban + MIDAS** (bawaan) | semuanya, ditambah berkas MCT siap impor |

Lihat [Mode proyek](#mode-proyek).

Menggantikan workbook `Form_Kombinasi_Beban_SNI_V0_5_(midas).xlsx`.

Tersedia sebagai **aplikasi** (`loadcomb-ui`, jendela native atau peramban) dan
**baris perintah** (`sni-mct`). Keduanya memakai mesin hitung yang sama, jadi
keluarannya identik.

---

## Apa yang dihasilkan

Berkas `.mct` hanya ditulis pada mode *Hitung beban + MIDAS*.

| Berkas | Isi |
|---|---|
| `01_loadcase.mct` | `*STLDCASE` — definisi seluruh load case |
| `02_beban_TD.mct` | `*BEAMLOAD` / `*PRESSURE` / `*CONLOAD` — beban lajur "D" (BTR + BGT) riil |
| `03_loadcomb.mct` | `*LOADCOMB` — kombinasi pembebanan SNI |
| `04_beban_angin.mct` | `*BEAMLOAD` — beban angin pada struktur atas (EWS) dan kendaraan (EWL) riil |
| `05_spektrum.mct` | `*EIGEN-CTRL`, `*SFUNCTION`, `*SPLDCASE` — analisis eigenvalue, fungsi spektrum SNI 2833, dan load case response spectrum |
| `rekap_kombinasi.csv` | satu baris per kombinasi × load case, lengkap dengan rujukan pasal |
| `matriks_kombinasi.csv` | matriks lebar kombinasi × load case, untuk membandingkan antar revisi |
| `daftar_load_case.csv` | nama, tipe, deskripsi, pola bentang terbeban |
| `beban_angin.csv` | V_DZ, P_D, dan beban garis EWS / EWL per sudut serang |
| `beban_angin_elemen.csv` | tinggi bidang angin dan beban EWS di ujung I / J tiap elemen (mode tinggi dari penampang) |
| `beban_lalu_lintas.csv` / `beban_lalu_lintas.pdf` | beban D, T, TB, TR, dan TP lengkap (hanya mode *Hitung beban saja*, menggantikan `beban_D.csv`) |
| `spektrum.csv` | titik T - C_sm spektrum rencana dan saat konstruksi |
| `tekanan_tanah.csv` | tekanan (kPa dan × lebar B, kN/m), gaya, lengan, momen, dan nilai terfaktor Tabel 5 tekanan tanah per varian (Aktif, Diam, Pasif, Vertikal) dan komponen (bila TA aktif) |
| `tekanan_tanah_diagram.csv` | tekanan nominal per kedalaman tiap komponen (bila TA aktif) |
| `laporan.pdf` | lampiran perhitungan resmi, termasuk matriks faktor yang benar-benar ditulis ke MCT |
| `audit.json` / `audit.csv` | log seluruh keputusan otomatis dan override manual |
| `<proyek>.sniproj.json` | konfigurasi proyek, dapat dimuat ulang |

Seluruh berkas membawa **hash konfigurasi** yang sama sehingga dapat dipasangkan.

---

## Memasang

Aplikasi dipasang sekali (butuh internet), lalu berjalan **lokal tanpa internet**.
Tidak perlu git, Python, atau Typst terpisah: cukup [`uv`](https://docs.astral.sh/uv/),
yang mengunduh Python dan semua paket yang dibutuhkan.

### Cara termudah: `run_sni_mct.bat` (Windows)

1. Pasang uv sekali. Di PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. Unduh [`run_sni_mct.bat`](https://github.com/kikifadilah31/sni-load-combination-generator/raw/main/run_sni_mct.bat),
   simpan di mana saja, lalu klik dua kali.
3. Pilih **[2] Pasang / perbarui** saat pertama kali.
4. Berikutnya pilih **[1] Jalankan**.

| Menu | Fungsi | Internet |
|---|---|---|
| [1] Jalankan | buka aplikasi versi terpasang | tidak perlu |
| [2] Pasang / perbarui | pasang atau ganti ke versi terbaru | perlu |
| [3] Versi tertentu | pasang versi bertag, misalnya `v2.3.1` | perlu |
| [4] Sekali jalan | jalankan tanpa memasang permanen | perlu |
| [5] Di peramban | buka di tab peramban bila jendela aplikasi tidak muncul | tidak perlu |
| [6] Hapus | lepas pemasangan dari PC | tidak perlu |

### Lewat terminal

| Cara | Perintah |
|---|---|
| Pasang permanen (tanpa git) | `uv tool install "sni-mct-generator @ https://github.com/kikifadilah31/sni-load-combination-generator/archive/refs/heads/main.zip"` |
| Pasang versi tertentu | `uv tool install "sni-mct-generator @ https://github.com/kikifadilah31/sni-load-combination-generator/archive/refs/tags/v2.3.1.zip"` |
| Perbarui | ulangi perintah pasang dengan `--force` |
| Sekali jalan | `uvx --from https://github.com/kikifadilah31/sni-load-combination-generator/archive/refs/heads/main.zip loadcomb-ui` |
| Hapus | `uv tool uninstall sni-mct-generator` |

Setelah itu tersedia dua perintah di mana pun:

| Perintah | Isi |
|---|---|
| `loadcomb-ui` | aplikasi: jendela native (pywebview), atau peramban dengan `--browser` |
| `sni-mct` | antarmuka baris perintah |

```bash
loadcomb-ui                                   # jendela baru, proyek kosong
loadcomb-ui proyek.sniproj.json               # langsung membuka berkas proyek
loadcomb-ui --browser                         # di peramban, mis. bila WebView2 tidak tersedia
sni-mct generate proyek.sniproj.json --out dist/
```

Mode native di Windows memakai Microsoft Edge WebView2, yang sudah terpasang di
Windows 10/11 modern.

### Masalah umum

| Gejala | Penyelesaian |
|---|---|
| `uv belum terpasang` | pasang uv (langkah 1), lalu buka ulang jendela |
| `loadcomb-ui` tidak dikenali setelah pasang | tutup dan buka ulang terminal (PATH diperbarui oleh `uv tool update-shell`) |
| Jendela aplikasi tidak muncul | pilih **[5] Di peramban** atau jalankan `loadcomb-ui --browser` |

---

## Menjalankan dari sumber

```bash
uv sync --extra dev
```

Aplikasi:

```bash
uv run loadcomb-ui                 # jendela native
uv run loadcomb-ui --browser       # peramban
```

CLI (tanpa antarmuka apa pun, dipakai juga oleh uji golden):

```bash
uv run python cli.py generate tests/golden/benchmark_3bentang.sniproj.json --out dist/
```

Uji:

```bash
uv run pytest
```

Cakupan uji:

```bash
uv run pytest --cov=core --cov=report --cov=ui_nicegui --cov-report=term-missing
```

Kualitas kode:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy core report cli.py ui_nicegui
```

---

## Antarmuka

Aplikasi [NiceGUI](https://nicegui.io) (paket `ui_nicegui/`): tiga belas halaman di
panel kiri, dikelompokkan menurut alur kerja (Data proyek, Beban, Kombinasi,
Keluaran, Bantuan), masing-masing dengan status kelengkapan (lengkap, perlu
perhatian, belum diisi, error) dan ringkasan satu baris. Chip di header menghitung
langkah yang perlu perhatian; klik untuk melihat daftarnya.

| No | Halaman | Isi |
|---|---|---|
| 1 | Proyek | mode proyek, metadata dokumen, buka/simpan `.sniproj.json`, berkas terakhir, dasbor status |
| 2 | Geometri & Material | bentang, lebar lantai (m), override jumlah lajur, potongan melintang interaktif, material, klasifikasi, faktor eta |
| 3 | Model MIDAS | elemen model dari MCT / CSV, garis girder, daftar elemen manual, dan beban yang memakainya; hanya pada mode *Hitung beban + MIDAS* |
| 4 | Load Case | tipe beban aktif, varian, nama, sumber statik / construction stage, `LCTYPE` / `ANAL`, mode prategang |
| 5 | Beban Lalu Lintas | BTR + BGT riil per pola, gaya rem, gaya sentrifugal dan alinemen |
| 6 | Tekanan Tanah | tekanan tanah (TA) pada kepala jembatan: k0 / ka / kp (rumus, Gambar 2 / 3 x R, manual), fluida ekivalen, timbunan geofoam (NCHRP 529), beban tambahan, air, ilustrasi geometri (θ, β, δ) dan beban, tabel bantu Tabel 6 - 9; tekanan tanah aktif gempa Mononobe-Okabe (EAE, SNI 2833 Ps.9.6) |
| 7 | Beban Angin | angin pada struktur atas (EWS) dan kendaraan (EWL), sudut serang, angin saat konstruksi |
| 8 | Gempa | sudut serang, rasio ortogonal, target desain, respons spektra SNI 2833, nama load case RS, EQV, gempa saat konstruksi |
| 9 | Pola Pembebanan | pola papan catur atau kustom, estimasi jumlah kombinasi |
| 10 | Faktor Beban | kombinasi dasar dan masa konstruksi, opsi ekspansi, tab desain, matriks Tabel 1, override beralasan |
| 11 | Generate | perkiraan jumlah kombinasi, opsi keluaran, jalankan pipeline |
| 12 | Output | validasi berfilter, simpan per berkas / folder / ZIP, pratinjau isi berkas, rekap kombinasi, pratinjau PDF |
| 13 | Referensi | tabel SNI, tipe beban, glosarium token nama, versi dan asumsi terbuka |

Pintasan: `Ctrl+K` palet perintah, `Ctrl+S` simpan, `Ctrl+O` buka, `Ctrl+G` generate.

- **Berkas.** Mode native memakai dialog buka/simpan OS; mode peramban memakai
  unggah/unduh. Membuka proyek lain atau membuat proyek baru saat ada perubahan
  yang belum disimpan memunculkan konfirmasi, dan jendela native bertanya dulu
  sebelum ditutup.
- **Turunan langsung.** Besaran turunan (L_E, FBD, spektrum, beban per pola,
  matriks faktor) dihitung ulang setiap kali masukan berubah; grafik memakai
  ECharts interaktif (zoom dengan Ctrl + gulir).
- **Rumus.** Ditampilkan sebagai SVG Typst dari sumber yang sama dengan laporan PDF.
- **Tema** terang/gelap dan daftar berkas terakhir diingat di `~/.sni-mct`
  (ubah lewat variabel lingkungan `NICEGUI_STORAGE_PATH`).
- **Satu pengguna.** State proyek hidup di satu proses; mode `--browser` tidak
  dimaksudkan untuk dibuka banyak orang sekaligus. Pilihan tampilan (tab yang
  dibuka, varian yang dilihat, filter temuan) disimpan per tab peramban, jadi dua
  tab tidak saling mengubah pilihan.
- **Tampilan tidak melompat.** Saat masukan berubah, tabel dan gambar diperbarui
  isinya di tempat: tab yang dipilih, pilihan dropdown, panel yang terbuka, urutan
  dan posisi gulir tabel tetap.
- **Lebar lantai dalam meter.** Lebar bersih, lebar trotoar (per sisi, di kedua
  sisi), dan lebar terbeban B diisi dalam meter. Berkas proyek lama (skema 1.18 ke
  bawah, lebar bersih dan trotoar dalam mm) dikonversi otomatis saat dibuka. Batas
  Tabel 11 di berkas data tetap dalam mm seperti di SNI.
- **Load Case.** Satu baris per tipe beban: saklar, nama, dan ringkasan.
  Klik baris untuk membuka varian, sumber beban, dan kode MIDAS. Kelompok beban
  masa konstruksi tertutup selama tidak ada yang aktif.
- **Halaman beban.** Geometri, Lalu Lintas, Angin, dan Gempa menaruh isian di kiri
  dan hasil di kanan; rumusnya ada di panel lipat *Dasar perhitungan*. Lalu Lintas
  dan Faktor Beban dibagi per tab.
- **Model MIDAS.** Satu tempat untuk data model yang dipakai beban lalu lintas dan
  angin. Kartu *Dipakai oleh* menunjukkan data yang diambil tiap beban dan apakah
  sudah siap. Statusnya *opsional* bila tidak ada beban aktif yang memerlukannya.
- **Tekanan Tanah.** Isian terbagi dalam lima tab di kiri; koefisien dan gambar di
  kanan tetap terlihat saat halaman digulir. Tab yang berisi nilai ditolak diberi
  titik merah, dan peringatan titik kuning. Diagram beban dapat diperbesar selebar
  jendela.
- **Potongan melintang.** Halaman Geometri & Material menggambar lantai: lebar
  bersih dibagi menjadi lajur rencana (Tabel 11 atau override), trotoar, median,
  dan garis ukur lebar bersih, lebar total, serta B. Gambar mengikuti masukan;
  arahkan mouse ke lajur, trotoar, atau garis ukur untuk melihat nilainya. Garis B
  berwarna merah bila B lebih lebar dari lebar bersih.

Rujukan "halaman Beban Angin" dan sejenisnya di dokumen ini mengacu ke nama
halaman di tabel di atas.

---

## Arsitektur

Mesin perhitungan **terpisah penuh** dari antarmuka — `core/`, `report/`, dan
`cli.py` tidak boleh meng-import `nicegui` maupun `ui_nicegui`, dan aturan itu
ditegakkan uji otomatis. Konsekuensinya mesin dapat diuji, dipanggil dari CLI,
dan dibungkus antarmuka lain tanpa penulisan ulang.

```
ui_nicegui/  antarmuka NiceGUI (13 halaman, perintah loadcomb-ui)
core/        mesin: model, pola, faktor, kombinasi, gempa, validasi, penulis MCT
report/      CSV + PDF (Typst)
data/        sni1725_2016.yaml, sni2833_2016.yaml  <- seluruh angka SNI ada di sini
tests/       unit, properti, golden, simulasi antarmuka
cli.py       antarmuka baris perintah
run_sni_mct.bat  wizard pemasangan dan peluncur untuk pengguna Windows (tanpa git)
```

### Satu mesin untuk antarmuka dan CLI

Antarmuka dan CLI memanggil `core.pipeline.jalankan()` yang sama, jadi hasilnya
identik byte per byte — dijaga uji `test_generate_antarmuka_sama_dengan_cli`.
Istilah layar bersumber dari [`core/label.py`](core/label.py) dan rumusnya dari
[`core/rumus.py`](core/rumus.py), yang juga dipakai laporan PDF. Pipeline di
halaman Generate berjalan di thread terpisah pada salinan proyek, sehingga
jendela tetap responsif dan hash pada hasil menjadi potret saat generate.

### Di mana angka SNI disimpan

Semua faktor beban ada di [`data/sni1725_2016.yaml`](data/sni1725_2016.yaml).
**Tidak ada faktor yang di-hard-code di dalam kode Python.** Berkas itu sengaja
dibuat agar dapat di-review oleh engineer tanpa membaca kode. Setiap nilai
membawa field `sumber` (mis. `"Tabel 3"`) yang ikut sampai ke CSV dan laporan PDF.

---

## Format MCT yang sudah terbukti

Keempat berkas keluaran pernah diimpor penuh ke MIDAS Civil NX pada model
produksi (JORR — Kali Pesangrahan, Oktober 2026) tanpa error. Hal berikut
karenanya bukan lagi asumsi:

| Bagian | Yang terbukti |
|---|---|
| `*STLDCASE` | urutan field `LCNAME, LCTYPE, DESC`; kode `LCTYPE` `D` `L` `W` `WL` `E` `T` `TPG` `PS` `STL` `USER` |
| `*LOADCOMB` | urutan field `NAME=…, KIND, ACTIVE, bES, iTYPE, DESC, …`; `KIND` = `GEN`/`CONC`/`STEEL` memang memisahkan tab desain, dan rujukan antar-combo memakai `CB`/`CBC`/`CBS` sesuai tabnya **(OQ-2 terjawab)** |
| `*BEAMLOAD` | urutan field lengkap termasuk blok `[ECCEN]` dan `[ADDITIONAL]`; `ELEM_LIST` berisi bilangan bulat, satu baris per elemen |
| `*USE-STLD` | inilah penunjuk load case tujuan di berkas beban — bukan `LCNAME=` |
| `ANAL` | `ST`, `CB`/`CBC`/`CBS`, `RS`, `CS` seluruhnya diterima |
| `*BEAMLOAD` eksentris | blok `[ECCEN]` aktif `YES, 1, LZ, e, e, NO` dengan arah `LX`, untuk `UNILOAD` maupun `CONLOAD`. Diimpor tanpa error, dan rujukan lengan eksentrisitas di dialog *Element Beam Loads* sesuai maksud **(OQ-10 terjawab)** |
| `*BEAMLOAD` eksentris Centroid | blok `[ECCEN]` `YES, 0, LZ, 0, 0, NO` untuk beban angin EWS arah `GY` / `GX`: gaya di titik berat elemen. Diimpor tanpa error dan terbaca sebagai *Centroid* di dialog *Element Beam Loads* **(OQ-18 terjawab)** |
| `*BEAMLOAD` trapezoidal | `UNILOAD` dengan `0, w_I, 1, w_J` per elemen untuk EWS dari tinggi penampang; `D1 = 0` adalah ujung I elemen. Diimpor tanpa error dan beban terbaca mengikuti tinggi penampang **(OQ-21 terjawab)** |
| `*EIGEN-CTRL`, `*SFUNCTION`, `*SPLDCASE` | Kontrol eigen Lanczos, fungsi spektrum `USER`, dan load case RS arah `XY` maupun `Z` (`EQK_Z`) diimpor tanpa error **(OQ-22 terjawab)** |

Yang terbukti adalah **parser MIDAS menerima berkasnya**, bukan bahwa
keluarannya benar secara teknis. Load case, faktor beban, dan kombinasi tetap
wajib diverifikasi perencana — lihat [Disclaimer](#disclaimer).

---

## Asumsi yang masih terbuka

Hal-hal berikut **wajib diverifikasi** terhadap MIDAS Civil NX yang Anda pakai.
Rincian, status pembuktian, letak pengaturan, dan cara menutup tiap asumsi ada di
issue-nya — berlabel [`asumsi-terbuka`](https://github.com/kikifadilah31/sni-load-combination-generator/issues?q=label%3Aasumsi-terbuka). Halaman
**Referensi** di aplikasi menampilkan daftar yang sama beserta nomor issue,
supaya tetap terlihat saat bekerja offline.

| # | Asumsi | Issue |
|---|---|---|
| OQ-1 | Batas pasti panjang nama dan deskripsi DESC | [#1](https://github.com/kikifadilah31/sni-load-combination-generator/issues/1) |
| OQ-1/2 | Arti nilai tetap `bES`, `iSERV-TYPE`, `nLCOMTYPE`, `nSEISTYPE`, `LcomFactor` | [#2](https://github.com/kikifadilah31/sni-load-combination-generator/issues/2) |
| OQ-16 | Format `*PRESSURE` dan `*CONLOAD` belum pernah diimpor | [#3](https://github.com/kikifadilah31/sni-load-combination-generator/issues/3) |
| OQ-2 | Kode `LCTYPE` dan `ANAL` berbeda antar versi MIDAS | [#4](https://github.com/kikifadilah31/sni-load-combination-generator/issues/4) |
| OQ-3 | Ambang peringatan jumlah kombinasi 1.000 | [#5](https://github.com/kikifadilah31/sni-load-combination-generator/issues/5) |
| OQ-4 | Gempa response spectrum dengan ekspansi tanda | [#6](https://github.com/kikifadilah31/sni-load-combination-generator/issues/6) |
| OQ-5 | Skenario penurunan diekspansi silang penuh, hanya kombinasi layan | [#7](https://github.com/kikifadilah31/sni-load-combination-generator/issues/7) |
| OQ-7 | Posisi kritis BGT kedua ditentukan manual | [#9](https://github.com/kikifadilah31/sni-load-combination-generator/issues/9) |
| OQ-9 | CSV panjang elemen terurut sepanjang sumbu jembatan | [#11](https://github.com/kikifadilah31/sni-load-combination-generator/issues/11) |
| OQ-11 | BTR pada kriteria rem 5 % memakai lebar satu lajur 2,75 m | [#12](https://github.com/kikifadilah31/sni-load-combination-generator/issues/12) |
| OQ-12 | Dasar gaya sentrifugal: berat truk 500 kN, bukan BTR + BGT | [#13](https://github.com/kikifadilah31/sni-load-combination-generator/issues/13) |
| OQ-13 | Gaya sentrifugal pada semua lajur, jari-jari penentu terkecil | [#14](https://github.com/kikifadilah31/sni-load-combination-generator/issues/14) |
| OQ-14 | Tanda gaya sentrifugal terhadap sumbu y lokal elemen | [#15](https://github.com/kikifadilah31/sni-load-combination-generator/issues/15) |
| OQ-15 | Koreksi faktor fatik gaya sentrifugal (f = 1,0) | [#16](https://github.com/kikifadilah31/sni-load-combination-generator/issues/16) |
| OQ-17 | Minimum beban angin gelagar 4,4 kN/m dan penerapannya pada sudut serang | [#17](https://github.com/kikifadilah31/sni-load-combination-generator/issues/17) |
| OQ-19 | Beban angin di seluruh elemen, arah global, dan H konstan | [#19](https://github.com/kikifadilah31/sni-load-combination-generator/issues/19) |
| OQ-20 | Tinggi bidang angin dari poligon luar `*SECT-PSCVALUE` | [#20](https://github.com/kikifadilah31/sni-load-combination-generator/issues/20) |
| OQ-23 | Edisi AASHTO bawaan 2020 untuk kombinasi masa konstruksi | [#23](https://github.com/kikifadilah31/sni-load-combination-generator/issues/23) |
| OQ-24 | Besaran gempa dan angin saat konstruksi | [#24](https://github.com/kikifadilah31/sni-load-combination-generator/issues/24) |
| OQ-25 | Faktor CLL 1,5 pada Kuat I saat konstruksi | [#25](https://github.com/kikifadilah31/sni-load-combination-generator/issues/25) |
| OQ-26 | Kombinasi masa konstruksi merujuk load case yang sama | [#26](https://github.com/kikifadilah31/sni-load-combination-generator/issues/26) |
| OQ-27 | Beban hidup tambahan pada urukan: h_eq Tabel 8 / 9 atau tanah 0,7 m | [#28](https://github.com/kikifadilah31/sni-load-combination-generator/issues/28) |
| OQ-28 | Tekanan air di belakang abutmen bukan TA | [#29](https://github.com/kikifadilah31/sni-load-combination-generator/issues/29) |
| OQ-29 | kp dari rumus Rankine / Coulomb, bukan grafik Gambar 2 / 3 | [#30](https://github.com/kikifadilah31/sni-load-combination-generator/issues/30) |
| OQ-30 | Tekanan pasif gempa E_PE tidak dihitung; Pers.78 SNI 2833 diduga salah cetak tanda | [#31](https://github.com/kikifadilah31/sni-load-combination-generator/issues/31) |

Nomor OQ adalah ID tetap: OQ yang terjawab tidak membuat nomor lain bergeser
(OQ-10, OQ-18, OQ-21, dan OQ-22 sudah terjawab dan pindah ke *Format MCT yang sudah terbukti*).
OQ-6 dan OQ-8 juga sudah diputuskan. OQ-6: kombinasi ASD **hanya untuk fondasi**, lihat
[ketentuan pedoman](#ketentuan-pedoman-no-13pbm2025). OQ-8: tekanan tanah `TA` **tidak ikut** pola papan catur, jadi load
case-nya hanya per varian (`TA_V`, `TA_A`, `TA_P`, `TA_D`). Sebaliknya, beban hidup (TD, TT, TB,
TR, TP) **selalu** ikut pola di halaman Pola Pembebanan; untuk membebani semua bentang
sekaligus, pakai pola kustom `111`. Pilihan `ikut_pola` dihapus di skema 1.25, dan berkas lama
yang mematikannya kembali mengikuti pola.

Lihat [`core/mct/templates/README.md`](core/mct/templates/README.md) untuk cara
memasang hasil export MIDAS NX asli sebagai acuan format.

---

## Ketentuan Pedoman No. 13/P/BM/2025

Selain SNI 1725:2016, tools memuat empat ketentuan dari pedoman jembatan khusus.
Semuanya **nonaktif secara default** dan dipilih pengguna:

| Kombinasi / beban | Ketentuan | Pasal |
|---|---|---|
| `ASD_NG` | ASD **tanpa** gempa = kombinasi **Layan I** apa adanya | 5.1.5(d) |
| `ASD_EQ` | ASD **dengan** gempa = kombinasi **Ekstrem I** dengan faktor **0,70** di setiap beban gempa | 5.1.5(e) |
| `FT_INF` | Fatik infinit: faktor beban hidup fatik **0,75 → 1,50** | 5.1.5(b) |
| `EQV` | Gempa vertikal ekivalen **±25 % DL** (DL = MS + MA), token `_VP` / `_VN` | 5.1.7.1(e) |

Catatan penting:

- `ASD_NG` dan `ASD_EQ` **hanya untuk daya dukung fondasi**. Keduanya ditulis ke tab `GEN` saja,
  supaya tidak ikut desain beton atau baja struktur atas dan pilar di MIDAS, dan `ASD_EQ` hanya
  dibuat untuk target gempa bertanda **Fondasi (ASD)**. Versi 1.1 sampai 2.12 keliru menulis
  `ASD_EQ` ke tab `CONC` dan `ASD_NG` ke `GEN` + `CONC` pada proyek baru; berkas yang masih
  memakai bawaan itu dikoreksi saat dibuka (skema 1.25).
- `ASD_EQ` mewarisi **γ_p ultimit** Ekstrem I (γ_MS = 1,30 untuk beton cor di
  tempat), bukan γ_p layan. Versi 1.0 keliru memakai γ_p layan mengikuti Excel
  V0.5 dan memberi hasil terlalu ringan.
- Faktor beban `EQV` **tidak dibagi faktor R** (Ps.5.1.7.2 butir 4), berbeda dari
  gempa horizontal yang memakai 1/R.

Besaran ±25 % DL dimodelkan sendiri oleh pengguna di MIDAS sebagai load case
`EQV_P` / `EQV_N`; tools hanya menyusun kombinasinya.

---

## Rumus

Seluruh rumus tinggal di satu tempat, [`core/rumus.py`](core/rumus.py), dengan
dua penyajian dari sumber yang sama sehingga tidak mungkin berbeda:

| Penyajian | Dipakai di | Cara render |
|---|---|---|
| `typst` | Laporan PDF dan antarmuka | Typst: native dan bernomor di PDF; SVG di antarmuka ([`report/typst_rumus.py`](report/typst_rumus.py)) |
| `teks` | Komentar berkas MCT | ASCII polos |

Typst dipasang sebagai paket Python (`typst`) yang membawa compiler sendiri, jadi
tidak perlu LaTeX atau instalasi sistem. Rumus bercabang (`cases`), pecahan, dan
indeks ditata native tanpa dipecah per baris. Font sistem diabaikan sehingga
rumus identik di semua mesin. Di antarmuka, warna rumus mengikuti tema terang
atau gelap. Matplotlib kini hanya dipakai untuk grafik (profil angin, respons spektra).

---

## Kode MIDAS per tipe beban

Setiap tipe beban membawa dua kode MCT yang harus cocok dengan MIDAS Anda:

- **`LCTYPE`** — tipe load case pada `*STLDCASE` (`D`, `L`, `W`, `E`, `T`,
  `TPG`, `WL`, `PS`, `CS`, `STL`, `USER`). Temperatur seragam (`EUN`) memakai
  `T`, temperatur gradien (`TG`) memakai `TPG`; angin pada struktur (`EWS`)
  memakai `W`, angin pada kendaraan (`EWL`) memakai `WL`.
- **`ANAL`** — tipe analisis yang dirujuk baris `*LOADCOMB` (`ST`, `CB`, `RS`,
  `MV`, `SM`, `CS`).

Khusus rujukan ke **load combination**, kodenya berbeda per tab desain karena
tiap tab punya daftar kombinasi sendiri:

| Tab (`KIND`) | Kode rujukan |
|---|---|
| `GEN` | `CB` |
| `CONC` | `CBC` |
| `STEEL` | `CBS` |

Konsekuensinya, **combo perantara ditulis ulang di setiap tab yang
merujuknya**. Kombinasi Kuat I di tab Concrete memakai `CBC, TD_1, 1.8`, jadi
`TD_1` harus ada juga di tab Concrete; kombinasi Layan I di tab General
memakai `CB, TD_1, 1` dan membaca `TD_1` milik tab General. Pemetaannya ada
di `anal_combo_per_kind` pada [`data/sni1725_2016.yaml`](data/sni1725_2016.yaml).

Keduanya dapat diubah dari UI halaman **Load Case** → *Kode MIDAS
(lanjutan)*, tanpa menyentuh kode program. Defaultnya ada di
[`data/sni1725_2016.yaml`](data/sni1725_2016.yaml).

Catatan khusus **beban penurunan (`ES` / `ES_n`)**: `LCTYPE` yang benar adalah
**`STL`** (settlement) — nilai `SM` ditolak MIDAS dan membuat load case tidak
dapat diimpor. Karena `ES_n` ditulis ke `*STLDCASE`, baris kombinasi juga
merujuknya sebagai **`ST`**, bukan `SM`; `SM` menunjuk load case *Support
Settlement Analysis* yang berada di section tersendiri dan tidak pernah ditulis
tools, sehingga rujukannya akan menggantung.

Faktor penurunan mengikuti **Tabel 17**: γ_ES = 1,0 pada keadaan batas layan
dan **N/A pada ultimit**. Walaupun Tabel 1 mencantumkan γ_ES di kolom Kuat I,
II, III, dan V, penurunan tidak dimasukkan ke kombinasi tersebut — hanya ke
Daya layan I, III, dan IV. Override manual di halaman Faktor Beban tetap dapat
memaksanya bila proyek membutuhkan.

Nama load case-nya `ES_1 … ES_m`, sesuai simbol SNI. PRD §5.2 menulis `SE_n`,
yang merupakan salah ketik; berkas proyek lama dengan nama bawaan `SE`
dimigrasi otomatis menjadi `ES`.

---

## Tabel panjang elemen model

Tools semula hanya tahu panjang bentang yang diketik pengguna, sehingga tidak
dapat menyebut **elemen mana** yang dibebani pada tiap pola papan catur.
Akibatnya seluruh pola memakai daftar elemen yang sama, dan beban terpusat BGT
mendarat di setiap elemen.

Impor tabel elemen di halaman **Model MIDAS**, dari salah satu sumber:

| Sumber | Isi | Yang diperoleh |
|---|---|---|
| **MCT model** | export MIDAS berisi `*NODE`, `*ELEMENT`, dan `*SECT-PSCVALUE` | panjang dari koordinat node, urutan dari rantai sambungan node, dan **tinggi penampang ujung I / J** |
| CSV | tabel `No, Type, L` | panjang saja |

Untuk MCT, ketik **daftar elemen** lantai jembatan dengan sintaks MIDAS
(`1001to1083`, `to` / `by`) agar elemen pilar, perletakan, dan cross beam tidak
ikut; kosong berarti semua elemen BEAM. Tinggi penampang = Y maks − Y min
poligon luar (`OPOLY=YES` ujung I, `OPOLY=NO` ujung J), jadi sudah termasuk
kemiringan melintang lantai (OQ-20). Kotak centang *Pakai tinggi penampang
untuk beban angin* (bawaan aktif) langsung mengalihkan sumber tinggi angin di
halaman Beban Angin ke "dari penampang".

Elemen dipetakan ke bentang lewat **jumlah panjang kumulatif** dengan toleransi
1 mm, karena panjang dari koordinat menyisakan galat pembulatan. Hasilnya dapat
dikoreksi per baris lewat kolom *Bentang*.

| Bentang | Elemen | Sigma L |
|---|---|---|
| 1 | 1001–1024 | 75 m |
| 2 | 1025–1059 | 120 m |
| 3 | 1060–1083 | 75 m |

Dari tabel itu diperoleh tiga hal sekaligus:

- **Daftar elemen per pola** — pola `001` hanya membebani bentang 3, bukan
  seluruh jembatan.
- **Panjang bentang menurut model** — dapat dipakai sebagai L pada rumus BTR.
- **Titik BGT** — satu beban terpusat per bentang terbeban, pada elemen yang
  memuat posisi `posisi_bgt_rasio`. Sebelumnya P_BGT penuh ditulis ke setiap
  elemen.

### Sumber L: pilihan, bukan tebakan

Panjang dari model dan dari halaman Geometri & Material bisa berbeda, dan mana yang benar
bergantung keadaan — model yang masih kasar membuat Σ L meleset, sementara
angka ketik bisa saja sudah usang. Karena itu `beban_td.sumber_panjang_bentang`
dipilih pengguna:

| Setelan | L pada rumus BTR | Bila tabel elemen kosong |
|---|---|---|
| `model` (bawaan) | jumlah panjang elemen per bentang | jatuh ke angka halaman Geometri |
| `geometri` | angka halaman Geometri apa adanya | sama |

Apa pun setelannya, **daftar elemen yang dibebani selalu dari tabel elemen**.
Halaman Model MIDAS menyandingkan kedua angka per bentang beserta selisihnya, dan
validator **V-23** memperingatkan bila Σ L menyimpang lebih dari 0,5 % atau ada
bentang yang tidak kebagian elemen. **V-22** menolak nomor elemen duplikat;
**V-24** mengingatkan bila tabel maupun daftar manual sama-sama kosong.

---

## Mode proyek

Pemilih *Keluaran yang dibutuhkan* di halaman **Proyek** (`mode`, skema 1.24) berlaku untuk
seluruh proyek dan terlihat sebagai chip di header. Berganti mode tidak menghapus isian apa
pun. CLI mengikuti mode di berkas proyek.

Pada mode **Hitung beban saja**:

- **Lalu lintas:** panjang bentang dari halaman Geometri & Material, satu garis beban untuk
  seluruh lebar jembatan.
- **Angin:** kN/m sepanjang jembatan dengan tinggi H isian manual.
- **Kombinasi:** merujuk load case langsung, tanpa combo perantara, construction stage, dan
  load case response spectrum. Jumlah, nama, dan faktornya sama dengan mode MIDAS.
- **Isian khusus MIDAS** (halaman Model MIDAS, target beban, garis girder, arah DIR, `LCTYPE` / `ANAL`, nama load case
  RS, tab desain) disembunyikan.
- **Generate** menulis CSV, PDF, dan berkas proyek tanpa `.mct`; validator **V-49** (info)
  mengingatkannya, dan pemeriksaan yang hanya menyangkut MCT dilewati.

Berkas skema 1.23 ke bawah yang lalu lintasnya memakai mode hitung (`beban_td.mode`) dibuka
sebagai proyek mode hitung, jadi MCT lainnya juga tidak ditulis sampai modenya diganti. Berkas
lain tetap pada mode MIDAS.

### Beban lalu lintas pada mode hitung

Kelima beban dihitung apa pun saklarnya di halaman Load Case. **Tabel hasil (CSV)** dan
**Tabel hasil (PDF)** di halaman Beban Lalu Lintas tidak perlu Generate. Jalannya hitungan ada di
[lembar hitungnya](#lembar-hitung-beban-lalu-lintas).

| Beban | Pasal | Hasil |
|---|---|---|
| Lajur D (BTR + BGT) | 8.3 | q, w, dan P per pola |
| Truk T (TT) | 8.4 | beban gandar dan roda, tekanan kontak, dan jumlah per lajur terbeban |
| Rem (TB) | 8.7 | total, merata, dan bagian tiap bentang (sebanding panjangnya) |
| Sentrifugal (TR) | 8.8 | total, merata, dan bagian tiap bentang; nol bila alinemen kosong |
| Pejalan kaki (TP) | 8.9 | 5 kPa x lebar trotoar, hanya bila trotoar lebih lebar dari 600 mm |

Truk T memakai gandar 50, 225, dan 225 kN dengan FBD 30 %: roda belakang menjadi 146,25 kN, atau
780 kPa pada bidang kontak 750 x 250 mm. Faktor kepadatan lajur (Tabel 14) 1,2 untuk satu lajur
dan 1,0 untuk dua lajur atau lebih.

Semua angka adalah **beban nominal** untuk seluruh lebar jembatan, belum dikali faktor beban.
Momen, geser, dan reaksi tidak dihitung. TT dan TP hanya ada di `beban_lalu_lintas.csv` /
`.pdf` dan lembar hitung, tidak ikut MCT dan laporan lengkap.

### Lembar hitung Beban Lalu Lintas

**Unduh Typst** dan **Unduh PDF** di atas halaman Beban Lalu Lintas menghasilkan lembar hitung
dengan kop dan tata letak yang sama seperti lembar beban lainnya, tanpa perlu Generate. Mode
*Hitung beban saja* menulis kelima beban; mode MIDAS hanya beban yang load case-nya aktif (TT dan
TP ikut bila dinyalakan, sebagai besaran untuk dimodelkan sendiri).

- **Lajur rencana dan FBD:** jumlah lajur Tabel 11, L_av, L_E, dan FBD.
- **Lajur D, rem:** langkah lengkap untuk pola dengan L terbesar dan terkecil, lalu tabel seluruh
  pola termasuk jumlah BTR dan BGT (kN) dan bagian rem tiap bentang.
- **Truk T:** beban roda, tekanan bidang kontak, dan jumlah truk per lajur terbeban.
- **Sentrifugal:** jari-jari penentu (diinterpolasi bila jatuh di tengah spiral), C, TR, beban
  merata, dan bagian tiap bentang.
- **Rekapitulasi:** beban nominal seluruh pola, faktor beban pada kombinasi yang aktif, dan beban
  terfaktor pada pola dengan L terbesar.

---

## Gaya rem (TB)

Gaya rem dihitung per pola papan catur, mengikuti bentang yang sama dengan
BTR dan BGT: pada pola yang membebani suatu bentang, bentang itu juga
menerima gaya rem. Blok `TB_n` ditulis di bawah `BGT_n` pada
`02_beban_TD.mct`.

Pasal 8.7 — per lajur diambil yang terbesar dari 25 % berat gandar truk
desain, atau 5 % berat truk rencana ditambah BTR:

```
TB_lajur = maks( 0,25 · 500 ,  0,05 · (500 + q · 2,75 · L) )   [kN]
TB       = n_searah · m · TB_lajur
```

`q` dan `L` sama dengan BTR pola itu, `n_searah` = lajur berisi lalu lintas
searah (bawaan: setengah lajur rencana dibulatkan ke atas), dan `m` = faktor
jumlah lajur Tabel 14. Faktor ini **selalu** dikenakan pada gaya rem karena
Pasal 8.7 menyatakannya berlaku, terlepas dari opsi faktor kepadatan untuk
beban TD.

Kriteria yang menentukan berpindah sesuai panjang terbeban. Pada model
dengan bentang 75/120/75 m dan 2 lajur searah:

| Pola | L | TB_lajur | Kriteria | TB |
|---|---|---|---|---|
| 001 | 75 m | 125,000 kN | 25 % berat truk | 250,000 kN |
| 011 | 195 m | 164,219 kN | 5 % (truk + BTR) | 328,438 kN |
| 111 | 270 m | 210,625 kN | 5 % (truk + BTR) | 421,250 kN |

Cara meletakkannya dipilih di halaman **Beban Lalu Lintas**, karena setiap perencana
punya kebiasaan sendiri:

| Bentuk | Penulisan |
|---|---|
| **merata** (bawaan) | `UNILOAD` arah `LX` pada setiap elemen bentang terbeban, `w = TB / Σ L elemen` |
| **terpusat** | `CONLOAD` arah `LX`, satu per bentang terbeban di titik BGT, dibagi sebanding panjang bentang |

Pembagi beban merata adalah **jumlah panjang elemen yang benar-benar
dibebani**, sehingga total gaya di MIDAS tepat sama dengan `TB` apa pun
setelan sumber panjang bentangnya. Eksentrisitas bawaan 1,8 m pada sumbu `LZ`
lokal, dapat diubah. Nilai 0 menulis baris tanpa eksentrisitas; validator
**V-26** mencatatnya karena momen akibat lengan tidak terbentuk. **V-25**
memperingatkan bila target beban D bukan `*BEAMLOAD`, karena gaya rem
longitudinal hanya dapat ditulis sebagai beban balok.

Untuk saat ini gaya rem bekerja **satu arah**. Rem dua arah dan papan catur
arah transversal untuk TD (lajur kiri saja, kanan saja, keduanya) disiapkan
sebagai tahap berikutnya untuk jalan non-tol dua arah.

---

## Gaya sentrifugal (TR) dan alinemen horizontal

Pasal 8.8: `C = f · v² / (g · R_l)` dan `TR = n · m · C · W_truk`, dengan
`f = 4/3` selain keadaan batas fatik dan `1,0` untuk fatik, `v` dalam m/detik,
`g = 9,8 m/detik²`, `W_truk = 500 kN`. Gaya bekerja horizontal 1,8 m di atas
permukaan jalan, **menjauhi pusat lengkung**.

Satu bentang dapat memuat peralihan — lurus, spiral, lalu busur — sehingga
jari-jari tidak tunggal. Karena itu `R_l` ditentukan dari **alinemen horizontal
per STA**, bukan dari satu angka. Jembatan lurus tidak memerlukan alinemen:
TR memang nol dan tidak ditulis.

### Input alinemen

Halaman **Beban Lalu Lintas**: ketik di tabel atau impor CSV, bersama STA awal
jembatan dan kecepatan rencana. Satu baris per segmen:

```
Tipe,STA_awal,STA_akhir,R_awal,R_akhir,Arah
Lurus,11+900,12+050,,,
Spiral,12+050,12+110,inf,300,kanan
Busur,12+110,12+230,300,300,kanan
Spiral,12+230,12+290,300,inf,kanan
```

| Kolom | Isi |
|---|---|
| `Tipe` | `lurus`, `spiral` (peralihan), atau `busur` |
| `STA_awal`, `STA_akhir` | meter, atau berformat `12+345.6` |
| `R_awal`, `R_akhir` | jari-jari (m); kosong atau `inf` = tak hingga. Spiral berubah dari R awal ke R akhir |
| `Arah` | sisi pusat lengkung terhadap arah STA bertambah: `kiri` atau `kanan` |

Pada spiral, **kelengkungan `1/R`** — bukan `R` — yang berubah linier terhadap
STA. Di tengah spiral dari lurus ke R = 300 m, kelengkungannya separuh sehingga
R = 600 m, bukan 150 m. Nama kolom dan format STA toleran; angka 0 sengaja tidak
dianggap tak hingga karena ambigu, dan ditolak dengan pesan yang jelas.

### Satu TR per lengkung

Satu truk berada di satu titik di lengkung, jadi gayanya disebar merata sepanjang
**seluruh lengkung**, bukan per bentang. Lengkung adalah rangkaian segmen
melengkung yang bersambung (mis. spiral – busur – spiral), dipotong pada ujung
jembatan:

```
w = TR / L_lengkung          TR = n · m · C(R_penentu) · W_truk
```

Dengan begitu **w sama di sepanjang lengkung** meskipun lengkung melintasi batas
bentang. Bentang yang hanya dilewati sebagian lengkung menerima bagian TR sebanding
panjang lengkung di dalamnya; bila seluruh lengkung terbeban, total gayanya tepat
satu truk per lajur.

| Pilihan jari-jari | R_penentu |
|---|---|
| **terkecil** (bawaan) | jari-jari terkecil di seluruh lengkung — konservatif, truk dianggap dapat berada di titik mana pun |
| **titik BGT** | jari-jari di titik BGT tiap bentang; bentang yang titik BGT-nya lurus tidak mendapat gaya |

Contoh alinemen di atas dengan jembatan 75 / 120 / 75 m mulai STA 12+000,
80 km/jam, dan 4 lajur. Lengkung di jembatan 12+050 – 12+270 = 220 m dengan
R terkecil 300 m, sehingga TR = 4 × 111,98 = 447,92 kN dan
w = 447,92 / 220 = 2,036 kN/m di ketiga bentang:

| Bentang | Lengkung di bentang | Bagian TR |
|---|---|---|
| 1 (12+000 – 12+075) | 25 m (spiral) | 50,90 kN |
| 2 (12+075 – 12+195) | 120 m | 244,32 kN |
| 3 (12+195 – 12+270) | 75 m | 152,70 kN |

Gaya diterapkan **di setiap bentang yang menerima BTR dan BGT** pada pola itu,
tetapi **hanya pada bagian yang dilewati lengkung**. Elemen di bagian lurus
(jari-jari tak hingga) tidak dibebani. Bentuknya pilihan pengguna, seperti gaya
rem:

| Bentuk | Penerapan |
|---|---|
| **merata** | `w = TR / L_lengkung` pada elemen yang dilewati lengkung saja. Elemen yang melintasi awal spiral dibebani parsial lewat D1/D2 relatif, sehingga panjang yang dibebani tepat sama dengan panjang lengkung |
| **terpusat** | satu gaya per bentang sebesar bagian TR bentang itu, di titik **berjari-jari terkecil** bentang yang paling dekat ke titik BGT — tidak pernah di bagian lurus |

Pada contoh di atas, bentang 1 lurus 50 m lalu spiral 25 m: beban merata hanya
pada 25 m spiral (elemen 1015 dari D1 = 0,625, lalu 1016–1024 penuh) dengan
w = 2,036 kN/m; elemen 1001–1014 tidak dibebani. Beban terpusatnya pindah dari
titik BGT 12+037,5 (masih lurus) ke 12+075, titik jari-jari terkecil bentang itu.

Arahnya `LY` (tegak lurus sumbu jembatan) dengan eksentrisitas 1,8 m pada `LZ`.
Tandanya otomatis: gaya menjauhi pusat lengkung, diterjemahkan ke sumbu y lokal
elemen lewat setelan *sumbu y lokal*.

Berbeda dari gaya rem, gaya sentrifugal bekerja pada **semua lajur rencana**
karena menjauhi pusat lengkung untuk kendaraan di arah mana pun.

### Faktor fatik

`f = 1,0` pada keadaan batas fatik padahal satu load case `TR_n` dipakai semua
kombinasi. `TR_n` ditulis dengan `f = 4/3`, dan kombinasi fatik (`FT`, `FT_INF`)
mengalikan faktornya dengan 3/4 — sehingga faktor `FT` menjadi 0,5625 (0,75 × 0,75).
Koreksi ini hanya berlaku **bila alinemen terisi**; proyek yang memodelkan TR
sendiri tetap memakai 0,75 apa adanya.

Validator: **V-27** (error) segmen tidak valid, mis. STA akhir tidak lebih besar
dari STA awal; **V-28** celah, tumpang tindih, atau bagian jembatan di luar
alinemen; **V-29** TR tidak dapat ditulis karena target bukan `*BEAMLOAD` atau
tabel panjang elemen belum diimpor.

---

## Tekanan tanah (TA)

Halaman **Tekanan Tanah** menghitung beban tekanan tanah pada kepala jembatan
menurut SNI 1725:2016 Ps.7.4, per meter lebar dinding. Hasilnya tampil di
aplikasi, laporan PDF, `tekanan_tanah.csv`, dan `tekanan_tanah_diagram.csv`.
**MCT tidak berubah**: beban dimasukkan sendiri ke model MIDAS. Mesin hitungnya
ada di [`core/loads/tanah.py`](core/loads/tanah.py), ilustrasinya di
[`report/tanah_svg.py`](report/tanah_svg.py).

| Besaran | Rujukan |
|---|---|
| p = k·γs·z; berat terendam γ' = γsat − γw di bawah muka air, ditambah tekanan air | Ps.7.4.4.5 Pers.5, Ps.7.4.2 |
| k0 = (1 − sin φ')·OCR^(sin φ') | Ps.7.4.4.6 Pers.6-7 |
| ka Coulomb (θ, δ, β sesuai Gambar 1; δ dapat dipilih dari Tabel 6) | Ps.7.4.4.7 Pers.8-9 |
| p_p = kp·γs·z + 2c·√kp | Ps.7.4.4.8 Pers.10 |
| Fluida ekivalen γeq (Tabel 7, interpolasi β 0-25°), p_v = p_h·tan β | Ps.7.4.4.9 Pers.11-13 |
| Geofoam: K_A tanah asli di bidang galian, 1/10 σ_v dari beban di atasnya | NCHRP Report 529 Bab 6 Pers.51-52 (bukan SNI) |
| Beban tambahan merata (SNI: "timbunan merata") p = ks·qs, mis. perkerasan atau pelat injak; lalu lintas tidak dimasukkan di sini | Ps.7.4.5.1 Pers.21 |
| Beban hidup tambahan p = k·γs·h_eq (Tabel 8 / 9 atau tanah 0,7 m) | Ps.7.4.5.4 Pers.26, Ps.7.4 |
| Faktor beban layan / ultimit biasa / terkurangi | Tabel 5 |

### Metode Geofoam

Pilih **Geofoam EPS** di tab Tanah untuk timbunan blok EPS di belakang dinding
(skema 1.22). SNI 1725 tidak mengaturnya, jadi hitungannya mengikuti NCHRP Report 529
Bab 6; faktor beban tetap Tabel 5 SNI.

| Komponen varian A | Nilai |
|---|---|
| Perkerasan, q_s, dan beban hidup (18 × h_eq bila γ_s = 18) | 1/10 tegangan vertikalnya, merata setinggi H |
| Tanah asli di belakang geofoam | segitiga ½·γs·H²·K_A, diteruskan penuh sebagai gaya mendatar |
| Berat geofoam sendiri | diabaikan |

**Sudut galian** tanah asli diukur dari horizontal, mulai dari ujung tumit (90° = tegak).
K_A memakai φ' tanah asli dan δ = φ'. Bila sudut galian ≤ φ', K_A = 0 dan muncul
peringatan untuk membuktikan stabilitas lerengnya. Gambar geometri menampilkan blok EPS,
perkerasan, garis galian beserta kemiringannya (V : H), dan arah P_A.

- γ_s, γ_sat, dan φ' menjadi milik **tanah asli**, juga untuk tanah pasif di depan dinding.
- Dinding dianggap tegak dan permukaan datar; isian δ, β, θ, dan OCR tidak dipakai.
- Varian **D** tidak dihitung. Varian **V** berisi geofoam dan perkerasan di atas tumit.
- **EAE**: Mononobe-Okabe pada bidang galian. Inersia perkerasan dianggap ditahan gesekan
  antarblok (tan 30°); peringatan muncul bila k_h melebihinya.
- **Tidak dihitung:** gaya angkat air pada geofoam, tegangan izin blok EPS, dan stabilitas
  lereng galian.

### Lembar hitung (calculation sheet)

Lembar hitung juga tersedia untuk [Beban Lalu Lintas](#lembar-hitung-beban-lalu-lintas),
[Beban Angin](#lembar-hitung-beban-angin), dan [Gempa](#lembar-hitung-gempa). **Unduh Typst**
dan **Unduh PDF** di atas halaman Tekanan Tanah menghasilkan lembar hitung
dengan tata letak kft-calc: kop, kolom catatan di kanan, lalu setiap langkah berupa rumus,
substitusi angka, dan hasil beserta rujukan pasalnya. Tidak perlu Generate, dan semua varian
yang tampil di halaman ikut dihitung.

- **Kop:** Client = Klien, Project = Nama proyek, Project No = Nomor dokumen, Job = Pekerjaan,
  Version = Revisi, Engineer = Penyusun, Checked By = Pemeriksa, Reviewer = Peninjau. Semuanya
  diisi di halaman Proyek (Klien, Pekerjaan, dan Peninjau baru di skema 1.23).
- **Jumlah tiap varian:** tekanan total per kedalaman, jumlah gaya dan momen, lengan resultan,
  serta nilainya selebar B. Besarannya sama dengan yang tertulis pada diagram beban.
- **Kolom kanan:** OK / NOT OK untuk batas berlakunya rumus, mis. β <= φ'. Lembar ini
  menghitung beban, bukan kapasitas, jadi tidak ada pemeriksaan kekuatan.
- **Berkas `.typ`** berdiri sendiri: templat dan gambar sudah di dalamnya, sehingga dapat
  diedit lalu dikompilasi dengan `typst compile`. Untuk logo, isi `logo:` dengan nama berkas
  gambar di folder yang sama.

### Tekanan tanah aktif gempa (EAE)

Saklar **Tekanan tanah akibat gempa** di halaman Tekanan Tanah menyalakan load
case `EAE` (static, LCTYPE E) dan varian **AE** pada diagram. Rumusnya
Mononobe-Okabe menurut SNI 2833:2016 Ps.9.6:

| Besaran | Rujukan |
|---|---|
| k_h = 0,5·A_s; A_s = F_PGA·PGA dari spektrum halaman Gempa, atau isian manual; k_v umumnya 0 | Pers.79 |
| θ = arctan(k_h / (1 − k_v)); K_AE dengan β_a = θ dinding − 90°, i = β urukan | Pers.76 |
| E_AE = ½·γ·H²·(1 − k_v)·K_AE | Pers.75 |
| ΔE_AE = E_AE − ½·γ·H²·ka, segitiga terbalik: p_atas = 2ΔE_AE/H, nol di dasar, resultan 2H/3 dari dasar | tools |

Load case EAE berisi **inkremen dinamis** saja karena TA statik sudah ikut
Ekstrem I lewat γ_p. EAE hanya masuk **Ekstrem I** dengan faktor 1,0 (tidak
dibagi R) dan ASD gempa fondasi dengan 0,70; tidak ikut Ekstrem I saat
konstruksi. Beban tambahan, beban hidup, dan air tidak ikut, dan timbunan
dianggap tidak jenuh. Tekanan pasif gempa (Pers.77-78) tidak dihitung (OQ-30).

Varian yang dihitung mengikuti varian load case TA: **A** (aktif) dan **D**
(diam) di belakang dinding setinggi H, **P** (pasif) di depan dinding setinggi
Hp, dan **V** (berat tanah di atas tumit). Lengan gaya lateral diukur dari dasar
fondasi; lengan V dari ujung kaki. V mencakup baji tanah di atas muka belakang
yang miring.

**Sudut dinding θ** diukur dari horizontal di sisi urukan
pada kaki muka belakang. θ = 90° berarti tegak; θ > 90° berarti puncak muka
belakang condong ke arah kaki. Muka depan tetap tegak, dan **tebal dinding**
diukur di dasar dinding (tepat di atas telapak). Resultan aktif Coulomb
membentuk sudut δ terhadap normal muka belakang, yaitu δ + θ − 90 di bawah
horizontal. Gambar 1 SNI mengukur θ dari sisi dinding, sehingga θ di Pers.8-9 = 180° − θ
isian. Sampai v2.7.2 konversi ini belum ada: ka dan K_AE untuk θ ≠ 90° tertukar arahnya
(θ > 90° terlalu kecil), jadi hitung ulang proyek dengan dinding miring.

Halaman ini menampilkan dua gambar penampang sesuai skala masukan:

- **geometri berdimensi**: H, dinding (muka belakang miring sesuai θ), kaki,
  tumit, telapak, tanah pasif, muka air, busur β dan θ, arah resultan P dengan
  busur δ terhadap normal, dan lebar tinjau B;
- **beban pada abutmen**: diagram tiap komponen yang ditumpuk di belakang
  dinding (beban merata q_s dan beban hidup sebagai pita lurus yang menempel ke
  dinding), panah beban merata, nilai p (kPa) dan p × B (kN/m) di puncak / muka
  air / dasar, resultan beserta lengannya, tekanan pasif, dan berat tanah di
  atas tumit. Setiap gaya ditulis per meter lebar beserta totalnya (× B).
  Nilainya dapat dipilih nominal, layan, ultimit biasa, atau ultimit
  terkurangi.

Kedua gambar juga masuk laporan PDF.

Gambar beban di aplikasi **interaktif**. Arahkan mouse ke gambar untuk melihat
garis bantu dan tooltip berisi tekanan setiap komponen pada ketinggian itu (kPa
dan × B). Klik untuk menyematkan penanda, atau ketik elevasinya di isian
**Elevasi (m dari dasar)**. Panel di bawah gambar lalu menampilkan elemen
(dinding atau telapak), p dan p × B tiap komponen, serta gaya horizontal dan
momen dari tekanan di atas potongan itu (per m dan × B), untuk varian dan
keadaan nilai yang dipilih. Laporan PDF tetap memakai gambar statis.

Sakelar **Pisahkan dinding dan telapak (2 elemen)** membagi beban lateral di
puncak telapak, untuk model yang memakai elemen berbeda untuk dinding dan
telapak. Untuk tiap varian dan komponen, gambar dan tabel menampilkan elevasi
elemen, p atas / bawah (kPa dan × B), gaya (kN/m dan × B), serta lengan dari
dasar fondasi dan dari dasar elemen itu sendiri (lokal). Jumlah kedua bagian sama
dengan resultan gabungannya. Tampilan ini hanya ada di aplikasi.

Kartu **Tabel bantu SNI** menampilkan Tabel 6 (klik baris untuk mengisi δ),
Tabel 7, Tabel 8 / 9 dengan baris pengapit yang disorot dan h_eq hasil
interpolasi, serta tab **Gambar 2 / 3**: petunjuk baca, tabel faktor reduksi R
dengan sel pengapit, dan grafik kp terhadap φ' dari rumus (bukan reproduksi
Gambar 2) dengan titik kp proyek.

Peringatan dan penolakan nilai tampil tepat di bawah isian penyebabnya, mis.
β > φ' di bawah isian β, atau puncak dinding terlalu tipis di bawah isian yang
baru diubah.

Asumsi dan batasan:

- **Timbunan ringan selain metode Geofoam (mis. mortar busa):** γ_s boleh berapa pun di
  atas 0. Di bawah 10 kN/m³ muncul peringatan (V-45), karena koefisien SNI disusun untuk
  tanah. Beban hidup γ_s × h_eq ikut mengecil, jadi pilih "Tidak ditinjau" lalu isi q_s,
  mis. 18 × h_eq.
- **kp (OQ-29):** SNI memberi kp tanah nonkohesif lewat grafik Gambar 2 dan 3. Ada
  tiga mode:
  - **rumus** (bawaan): kp Rankine untuk δ = 0 dan kp Coulomb untuk δ > 0, dengan
    δ dibatasi φ'/2;
  - **dari Gambar 2 / 3**: isi kp yang dibaca pada kurva δ/φ' = −1, lalu tools
    mengalikannya dengan faktor reduksi R (interpolasi bilinear, dijepit di
    tepi tabel φ' 10-45°);
  - **manual**: isi kp akhir.

  Tabel R diambil dari Gambar 3, karena pada Gambar 2 baris φ' 20 dan 25 tampak
  tertukar dan salah cetak. Baris φ' 45 kolom −0,2 tertulis 0,339 di kedua gambar
  dan dipertahankan sesuai SNI.
- **Beban hidup tambahan (OQ-27):** Ps.7.4 memberi tanah setara 0,7 m, sedangkan
  Ps.7.4.5.4 memberi h_eq Tabel 8 / 9. Bawaannya Tabel 8; 0,7 m dapat dipilih.
  Pada Tabel 9, jarak ke tepi lalu lintas < 0,3 m memakai kolom 0 m.
- **Tekanan air (OQ-28):** dihitung dan dilaporkan, tetapi bukan TA, sehingga tidak
  dikalikan faktor Tabel 5.
- **Tanah pasif:** dianggap kering.
- **Kohesi tanah urukan:** diabaikan untuk tekanan aktif dan diam (konservatif).
- **Tidak dicakup:** dinding terangkur, MSE, modular, kantilever nongravitasi,
  beban titik/strip Boussinesq, dan pengaruh gempa (Mononobe-Okabe).

Validator: **V-45** peringatan perhitungan, misalnya β > φ', metode fluida
dengan H > 6 m atau dengan muka air, atau δ pasif yang dibatasi; **V-46** TA
aktif tetapi tidak ada varian yang dapat dihitung.

---

## Beban angin (EWS dan EWL)

Halaman **Beban Angin** menghitung angin pada struktur atas (Ps.9.6.1.1) dan
pada kendaraan (Ps.9.6.1.2), lalu menulisnya ke `04_beban_angin.mct`. Berkas
ini hanya merujuk load case, jadi cukup diimpor setelah `01_loadcase.mct`.

```
V_DZ = 2,5 · V0 · (V10 / VB) · ln(Z / Z0)     Z > 10 m;  V_DZ = V10 bila Z ≤ 10 m
P_D  = P_B · (V_DZ / VB)²                      P_B dari Tabel 30, kolom gelagar
w_EWs = k · P_D · H                            k = maks(1 ; 4,4 kN/m / (P_D,0 · H))
w_EWl = 1,46 kN/m                              komponen sudut lain dari Tabel 31
```

| Input | Isi |
|---|---|
| Kondisi hulu | lahan terbuka / sub urban / kota — V0 dan Z0 dari Tabel 28 |
| VB, V10 | VB bawaan 126 km/jam (SNI: 90–126); V10 = VB bila tidak diatur |
| Z | elevasi struktur dari muka tanah atau air, satu nilai seluruh jembatan |
| H | tinggi bidang struktur atas yang terkena angin, termasuk lantai dan railing. Kosong = EWS tidak ditulis |
| Sudut serang | *transversal saja* (sudut 0) atau *transversal + longitudinal* dengan sudut pilihan dari Tabel 30 |

Beban bekerja di **seluruh elemen tabel panjang elemen**, tidak ikut pola
papan catur, dan dibagi jumlah garis girder. EWS bekerja di titik berat elemen
dengan eksentrisitas rujukan **Centroid**; EWL bekerja 1,8 m di atas permukaan
jalan dengan format eksentrisitas yang sama seperti gaya rem:

```
*USE-STLD, EWS_P
  1001, BEAM   , UNILOAD, GY, NO , YES, 0, LZ, 0, 0, NO, 0, 14.2276, 1, 14.2276, 0, 0, 0, 0, , NO, 0, 0, NO,
*USE-STLD, EWL_P
  1001, BEAM   , UNILOAD, GY, NO , YES, 1, LZ, 1.8, 1.8, NO, 0, 1.46, 1, 1.46, 0, 0, 0, 0, , NO, 0, 0, NO,
```

### Tinggi bidang angin dari penampang model

Bila tabel elemen diimpor dari **MCT model**, pilih sumber tinggi *dari penampang*
di halaman Beban Angin. Tinggi bidang angin tiap ujung elemen menjadi:

```
H = tinggi penampang (MCT) + tinggi tambahan di atas lantai (barrier / parapet / railing)
w = k · P_D · H          k = maks(1 ; 4,4 kN/m / (P_D,0 · H))   per titik ujung
```

EWS ditulis **trapezoidal per elemen** (`0, w_I, 1, w_J`), sehingga beban di
daerah pilar yang tinggi gelagarnya 6,19 m jauh lebih besar daripada di tengah
bentang (3,11 m):

```
  1020, BEAM   , UNILOAD, GY, NO , YES, 0, LZ, 0, 0, NO, 0, 36.093, 1, 37.7096, 0, 0, 0, 0, , NO, 0, 0, NO,
  1042, BEAM   , UNILOAD, GY, NO , YES, 0, LZ, 0, 0, NO, 0, 22.5586, 1, 22.5586, 0, 0, 0, 0, , NO, 0, 0, NO,
```

(Z = 21 m, lahan terbuka, tambahan 1,1 m.) Minimum 4,4 kN/m diperiksa di tiap
ujung elemen. Elemen tanpa tinggi penampang memakai H manual bila diisi; bila
tidak, elemen itu tidak dibebani EWS. EWL tidak bergantung tinggi penampang.
Tabel per elemen ada di halaman Beban Angin, laporan PDF, dan `beban_angin_elemen.csv`.
Halaman Beban Angin dan laporan PDF juga menampilkan **grafik profil**: tinggi bidang angin
H dan beban w EWS sepanjang jembatan, dengan batas bentang dan garis minimum
4,4 kN/m, sehingga bentuk beban di sekitar pilar dapat diperiksa sekilas.

Validator: **V-35** sebagian elemen tanpa tinggi penampang; **V-36** minimum
4,4 kN/m menentukan pada sebagian elemen.

### Gempa saat konstruksi (EQK, EQK_Z)

SNI 1725 Ps.10.3 tidak mewajibkan gempa saat pelaksanaan; PBM 13/P/BM/2025
Ps.5.1.7.2 memintanya untuk jembatan khusus. Karena itu fitur ini opsional
(halaman Gempa, bagian **Gempa saat konstruksi**). Aturannya (Buku 7.6.3):

| Hal | Nilai |
|---|---|
| Spektrum | rencana / 2, ditulis sebagai fungsi `<nama>_K` di `05_spektrum.mct` |
| Load case RS | `EQK_X_<sudut>` (ANGLE theta) dan `EQK_Y_<sudut>` (theta + 90) |
| Faktor horizontal | 1 / (R x pengali R konstruksi); bawaan PIER 1,5, target lain 1,0 (sambungan dan box tidak diperbesar) |
| Vertikal | `EQK_Z`, DIR `Z`, SCALE 1 dengan fungsi spektrum sendiri `<nama>_KV` = 2/3 x spektrum konstruksi; faktor 1 tanpa R; tanda lewat `C_EQK_ZP` / `C_EQK_ZN` |
| Kombinasi | **E1_K** (Ekstrem I saat konstruksi): turunan E1, tanpa MA dan lalu lintas, ekspansi arah 100/30 dan tanda sama dengan EQ. Nama di MCT berawalan `EK_` (mis. `EK_PIER_MX_X000PP_VP`) karena MIDAS membatasi nama kombinasi 20 karakter |

E1_K aktif bawaan, tetapi baru dibuat bila EQK dinyalakan. Nama load case RS
konstruksi dapat dipetakan sendiri di tabel nama RS (sumbu `KX`, `KY`, `KZ`).
Pengali R per target diatur di kolom **Pengali R konstruksi** tabel target.
Proyek lama tetap memakai pengali 1,0 sampai diubah. Validator **V-41**: EQKZ
aktif tanpa EQK, atau EQK memakai RS sementara respons spektra nonaktif.

### Kombinasi masa konstruksi (AASHTO 5.12.5.3)

Halaman Faktor Beban, bagian **Kombinasi masa konstruksi**: centang *Tinjau masa
konstruksi* lalu pilih edisi AASHTO LRFD (bawaan 2020). Beban konstruksi
diaktifkan di halaman Load Case (kelompok *Beban masa konstruksi*) dan besarannya
dimodelkan sendiri di MIDAS:

| Kode | AASHTO | Isi |
|---|---|---|
| `DIFF` | DIFF | 2 % berat satu lengan kantilever |
| `U` | U | segmen tidak seimbang |
| `CLL` | CLL | beban hidup pelaksanaan 0,48 / 0,24 kPa |
| `CEQ` | CEQ + IE | traveller / peralatan khusus beserta dinamisnya |
| `CLE` | CLE | beban longitudinal peralatan |
| `WUP` | WUP | angin angkat 0,24 kPa satu lengan (LCTYPE `W`) |
| `WE` | WE | angin pada peralatan 4,8 kPa (LCTYPE `W`) |
| `A`, `AI` | A, AI | segmen jatuh dan respons dinamisnya |

Kombinasi yang dibuat (semuanya non-SNI, dapat dimatikan satu per satu):

| Kode | Sumber | Isi |
|---|---|---|
| `KA` ... `KF` | 2020 Tabel 5.12.5.3.3-1 / 2007 Tabel 5.14.2.3.3-1 | layan baris a - f; WS = EWK (2020: 1,0; 2007: 0,7 pada c, d dan 0,3 pada e, f) |
| `KK1` | 2020 Ps.5.12.5.3.4a / 2007 Ps.5.14.2.3.4 | 1,1(MS + DIFF) + 1,3(CEQ + CLL) + A + AI; edisi 2007 tanpa CLL; 1,1 hanya untuk MS |
| `KK2` | idem | MS + CEQ + A + AI |
| `K1_K`, `K3_K`, `K5_K` | **hanya 2020** Ps.5.12.5.3.4b; SNI 1725 Ps.6.2.1 | Kuat I/III/V bangunan bawah: DIFF dan CEQ ikut faktor MS, WUP ikut faktor angin (EWK), CLL 1,5 menggantikan lalu lintas, WE menggantikan EWL |

Pemetaan beban: DC -> beban permanen (MS, PR, SH, ...), TU -> EUN, TG -> TG,
WA -> EU, ES -> ES, WS -> EWK. MA (DW) dikecualikan karena belum terpasang
saat kantilever. Faktor tiap baris ada di `data/sni1725_2016.yaml` beserta
sumbernya; bila Anda punya daftar kombinasi konstruksi sendiri, cukup ganti
isi YAML. Validator **V-42**: masa konstruksi ditinjau tanpa beban konstruksi
aktif (warning) atau tanpa EWK (info).

### Angin saat konstruksi (EWK)

Saat kantilever maksimum, jembatan berdiri lebih lama dari sekadar hitungan
hari, tetapi jauh lebih singkat dari umur rencana. PBM 13/P/BM/2025
Ps.5.1.9.3 l menetapkan angin tahap konstruksi berperiode ulang **30 tahun**,
dan Ps.5.1.9 menyatakan besaran aksi sebanding ln periode ulang. Pada
kecepatan angin hal itu memberi:

```
P_D,konstruksi = P_D . (ln 30 / ln 50)^2 = 0,756 P_D
```

Contoh buku 8.2: kondisi kota, Z = 21 m, P_D = 1,594 kPa menjadi 1,205 kPa.
Barrier belum dicor, jadi tinggi bidang angin hanya tinggi penampang box
(tinggi di atas lantai saat konstruksi bawaannya 0 m). Beban ditulis sebagai
load case **EWK_P / EWK_N** (LCTYPE `W`) di `04_beban_angin.mct`, trapezoidal per
elemen bila tinggi dari penampang, dan ikut grafik profil sebagai garis
putus-putus. EWK dipakai kombinasi masa konstruksi (AASHTO 5.12.5.3, beban WS).
Periode ulang, tinggi tambahan, dan H manual saat konstruksi dapat diubah di
halaman Beban Angin. Besaran EWK tampil di tabel beban per sudut dan per elemen di halaman yang sama,
di `beban_angin.csv`, `beban_angin_elemen.csv`, dan laporan PDF. Validator **V-40**:
EWK aktif tanpa tinggi bidang angin; **V-44**: EWK memakai H manual yang sama dengan
EWS (umumnya sudah termasuk barrier) karena *H manual saat konstruksi* kosong.

### Komponen bangunan atas (Tabel 29)

Halaman Beban Angin menyediakan pilihan komponen bangunan atas yang menentukan tekanan
angin dasar P_B, kolom Tabel 30 untuk sudut serang, dan gaya minimum
Ps.9.6.1.1:

| Komponen | P_B tekan / hisap (MPa) | Sudut serang | Minimum |
|---|---|---|---|
| **Balok / gelagar** (bawaan) | 0,0024 / - | Tabel 30 kolom gelagar | 4,4 kN/m |
| **Rangka, kolom, pelengkung** | 0,0024 / 0,0012 | Tabel 30 kolom rangka (0 derajat = 0,0036) | 4,4 tekan + 2,2 hisap = 6,6 kN/m |
| **Permukaan datar** | 0,0019 / - | kolom gelagar x 0,0019/0,0024 | 4,4 kN/m |

Tabel 30 tidak memuat permukaan datar, sehingga rasio lateral/longitudinal per
sudut diambil dari kolom gelagar. SNI tidak menyebut minimum untuk permukaan
datar; tools memakai 4,4 kN/m seperti balok (konservatif). Komponen yang dipilih
dan P_B sudut 0 dicatat di header `04_beban_angin.mct`.

### Lembar hitung Beban Angin

**Unduh Typst** dan **Unduh PDF** di atas halaman Beban Angin menghasilkan lembar hitung
dengan kop dan tata letak yang sama seperti lembar Tekanan Tanah, tanpa perlu Generate dan pada
kedua mode proyek. Hanya beban yang aktif (EWS, EWL, EWK) yang ditulis.

- **Langkah:** V_DZ, tekanan tiap sudut serang, tinggi H, pembesar minimum k, dan beban garis.
  Tekanan ditulis dalam kPa agar hasilnya langsung kN/m.
- **H dari penampang model:** langkah lengkap ditulis untuk titik dengan H terbesar dan
  terkecil, ditambah grafik profil dan tabel seluruh elemen.
- **Gaya total:** beban garis dikali panjang, per bentang dan per sudut serang (kN), agar dapat
  dibandingkan dengan jumlah reaksi tumpuan. Panjangnya dari tabel elemen, atau dari Geometri
  bila tabel kosong.
- **Rekapitulasi:** beban nominal, nilai bertanda tiap varian load case, dan beban terfaktor
  pada kombinasi yang aktif.
- **Kolom kanan:** OK / NOT OK untuk rentang V_B, dan MINIMUM bila gaya minimum SNI yang
  menentukan.

### Varian sudut serang

Mode transversal mempertahankan `EWS_P` / `EWS_N` seperti sebelumnya. Bila
komponen memanjang ditinjau, setiap sudut di atas 0 menghasilkan empat load
case — sisi melintang × tanda memanjang — dan keduanya ditulis di load case yang
sama karena SNI meminta keduanya diterapkan bersamaan:

| Varian | Melintang (GY) | Memanjang (GX) | Token kombinasi |
|---|---|---|---|
| `EWS_P` | + | — | `WP` |
| `EWS_P15P` | + | + | `WP15P` |
| `EWS_P15N` | + | − | `WP15N` |
| `EWS_N15P` | − | + | `WN15P` |

EWS dan EWL memakai kunci varian yang sama, jadi angin pada struktur dan pada
kendaraan selalu searah dalam satu kombinasi. Setiap sudut tambahan menambah
empat varian angin, sehingga kombinasi Kuat III, Kuat V, Layan I, dan Layan IV
ikut berlipat.

Validator: **V-30** H belum diisi; **V-31** VB di luar 90–126 km/jam; **V-32**
beban dinaikkan ke minimum 4,4 kN/m; **V-33** sisi varian EWS dan EWL berbeda;
**V-34** (error) mode longitudinal tanpa sudut serang.

Di luar cakupan: angin vertikal Ps.9.6.2, angin pada rangka/pelengkung, dan angin
langsung pada struktur bawah.

---

## Penulisan beban D ke MCT

`02_beban_TD.mct` mengikuti struktur export MIDAS Civil NX asli:

```
*USE-STLD, BTR_1

*BEAMLOAD    ; Element Beam Loads
; ELEM_LIST, CMD, TYPE, DIR, bPROJ, [ECCEN], [VALUE], GROUP
  1060, BEAM   , UNILOAD, GZ, NO , NO, LY, , , , 0, -66.906, 1, -66.906, 0, 0, 0, 0, , NO, 0, 0, NO,
```

Dua hal yang wajib diperhatikan bila Anda menyesuaikan format ini:

- **`*USE-STLD` menunjuk load case tujuan, bukan `LCNAME=`.** Versi sampai
  v1.10 menulis `LCNAME=BTR_1` di dalam `*BEAMLOAD`; MIDAS membacanya sebagai
  field pertama (ELEM_LIST) lalu menolaknya dengan
  `The expression for the integer list is invalid` — satu error per load case.
- **ELEM_LIST hanya menerima bilangan bulat.** Nama Structure Group tidak sah
  di sana; tools menempatkannya di field `GROUP`, dan nomor elemen selalu
  diambil dari tabel panjang elemen atau daftar ID manual.

---

## Laporan PDF

Laporan ditata **Typst** dari templat [`report/typst/laporan.typ`](report/typst/laporan.typ)
dan data JSON yang disiapkan [`report/data_laporan.py`](report/data_laporan.py) dari
fungsi yang sama dengan antarmuka dan CSV. Teks, tabel, dan rumus tetap vektor;
rumus bernomor (Pers. 1, 2, ...) dan dirujuk dari teks hasil.

Setiap bagian dibuka dengan **dasar teori** sesuai SNI, lalu hasil proyek:

| Bagian | Dasar teori dan rumus |
|---|---|
| 1. Data proyek | LRFD dan Pers. 1 SNI 1725 Ps.6.1, faktor pengubah respons Ps.5.5-5.7 |
| 2. Load case | beban permanen/transien, combo perantara, mode prategang, sumber CS |
| 3. Pola papan catur | penempatan beban lajur D (Ps.8.3, 8.4) |
| 4. Beban lalu lintas | BTR/BGT (Ps.8.3), FBD dan L_E (Ps.8.6), jumlah lajur (Tabel 11), TB (Ps.8.7), TR (Ps.8.8) |
| 5. Beban angin | V_DZ, P_D, Tabel 28-31, minimum, EWL (Ps.9.6), angin saat konstruksi (PBM 13/2025) |
| 6. Beban gempa | SNI 2833:2016 Ps.5.1, 5.4.1-5.4.2 (A_s, S_DS, S_D1, C_sm), Ps.5.8 ortogonal, gempa vertikal, ASD, gempa saat konstruksi |
| 7. Faktor beban dan kombinasi | keadaan batas Tabel 1, gamma_p maks/min, faktor SH, temperatur; matriks faktor (landscape) |
| 8. Masa konstruksi | AASHTO 5.12.5.3: tabel a-f edisi terpilih, kekuatan kondisi kecelakaan, Kuat I/III/V bangunan bawah |
| 9-10. Daftar kombinasi, validasi | - |
| Lampiran A, B | tabel faktor SNI, matriks faktor teraplikasi di MCT |

Bagian angin, gempa, gaya rem, gaya sentrifugal, dan masa konstruksi hanya muncul
bila bebannya aktif. Tag aksesibilitas PDF dimatikan: untuk ribuan sel tabel tag
itu membengkakkan berkas sekitar 25 kali tanpa manfaat bagi laporan teknis.

Dua bagian mudah tertukar:

| Bagian | Isi | Untuk apa |
|---|---|---|
| **7.2 Matriks Faktor Beban** | kombinasi *dasar* (K1…S4) × tipe beban, nilai default beserta rujukan pasal | memeriksa faktor terhadap Tabel 1 SNI |
| **Lampiran B - Matriks Teraplikasi** | setiap kombinasi yang dihasilkan × nama load case di MCT | mengontrol isi berkas MCT baris per baris |

Lampiran B memuat satu baris per kombinasi dengan kolom sesuai nama load case
pada MCT. Sel kosong berarti beban tidak ditinjau sehingga barisnya memang tidak
ditulis. Karena load case bisa mencapai puluhan, matriks dibagi beberapa blok
kolom dengan kolom nama kombinasi diulang di setiap blok.

Lampiran ini menambah puluhan halaman — untuk benchmark 351 kombinasi, laporan
tumbuh dari 26 menjadi 54 halaman. Matikan lewat *Sertakan lampiran matriks
faktor di laporan PDF* pada halaman **Generate** bila hanya perlu laporan
ringkas; pilihannya ikut tersimpan di berkas proyek.

---

## Beban permanen dan construction stage

Enam beban permanen berbeda sifat dari beban lain: sumbernya bergantung pada ada
atau tidaknya **construction stage analysis** di model — keputusan yang tools
tidak bisa ketahui dan sering berubah di tengah proyek.

| Beban | Umumnya |
|---|---|
| `SH`, `PR_SEC` | hampir selalu dari hasil CS bila CS ada |
| `MS`, `PR` | boleh statik meski CS ada |
| `MA`, `PL` | tergantung tahapan pemodelan |

Karena itu keenamnya (`MS`, `MA`, `PL`, `PR`, `PR_SEC`, `SH`) **selalu dibungkus
combo perantara** `C_<nama>`. Keputusan CS-vs-statik hidup di 6 combo itu, bukan
tersebar di ratusan kombinasi — persis alasan PRD F-6.5.1 memilih struktur dua
tingkat. `TA` tidak termasuk: tekanan tanah bukan hasil tahapan pelaksanaan.

Sumber diatur per beban di UI halaman **Load Case**:

| Sumber | `*STLDCASE` | Isi combo perantara |
|---|---|---|
| Load case statik | ditulis biasa | `ST, MS, 1` |
| Construction stage | **tidak ditulis** — hasil CS bukan static load case, entrinya akan yatim | `CS, Creep Secondary, 1 + CS, Shrinkage Secondary, 1` |

### Faktor beban SH (susut & rangkak)

Halaman Faktor Beban, *Opsi ekspansi*, menyediakan tiga pilihan faktor SH pada keadaan batas
ultimit dan ekstrem (layan selalu 1,0):

| Pilihan | Ultimit maks / min | Acuan |
|---|---|---|
| **SNI Tabel 21** (bawaan) | 0,50 / 0,50 | SNI 1725 Tabel 21; Ps.6.1 membatasinya untuk jembatan non-segmental dengan inersia bruto pilar beton |
| **Inersia efektif / pilar baja** | 1,00 / 1,00 | SNI 1725 Ps.6.1; AASHTO 2020 Tabel 3.4.1-3 |
| **Segmental: ikut MS** | sama dengan MS, mis. beton cor 1,30 / 0,75 | AASHTO 2020 Tabel 3.4.1-3: pada jembatan segmental CR dan SH difaktorkan gamma_p DC karena analisis efek jangka panjangnya nonlinier |

Opsi segmental berlaku untuk seluruh kombinasi yang memakai gamma_p (Kuat,
Ekstrem, ASD, dan Kuat I/III/V saat konstruksi), termasuk gamma_p Kuat IV AASHTO
bila opsinya aktif. Sumber sel menyebut AASHTO 2020 Tabel 3.4.1-3 dan tidak
dicatat sebagai DEVIASI. AASHTO 2007 belum memuat aturan segmental ini (TU, CR, SH
satu kolom 0,50 / 1,20).

### Mode prategang

Halaman Load Case menyediakan dua pilihan, sesuai cara model dibuat:

| Mode | Untuk model | Combo perantara | Isi |
|---|---|---|---|
| **Terpisah** | dengan construction stage | `C_PR` + `C_PR_SEC` | primer (`Tendon Primary`) dan sekunder (`Tendon Secondary`) terpisah; kombinasi menjumlahkan keduanya |
| **Total** (bawaan proyek baru) | tanpa construction stage | `C_PR_TOTAL` | satu load case PR = primer + sekunder; PR_SEC tidak dipakai, target gempa yang memakai PR_SEC otomatis memakai PR total |

Load case tendon statik tanpa CS di MIDAS sudah memberi efek total, jadi
memakai mode terpisah dengan PR statik membuat sekunder terhitung dua kali.
Pada mode total dengan sumber CS, PR merujuk `Tendon Primary` + `Tendon
Secondary` (validator **V-43** bila salah satunya hilang). Proyek yang dibuat
sebelum v1.16 tetap memakai mode terpisah. Target gempa PDS memakai PR +
PR_SEC karena gaya prategang di pondasi berasal dari efek sekunder.

Kombinasi akhir selalu merujuk `CBC, C_MS, 1.3` dan seterusnya, tidak peduli
sumbernya. Mengubah `SH` dari statik ke CS cukup satu klik — ratusan kombinasi
yang merujuknya tidak tersentuh.

Nama hasil CS (`Creep Secondary`, `Tendon Secondary`, …) **dibuat MIDAS dan
berbeda antar model**. Tools mengisinya dengan penamaan umum sebagai titik awal;
**wajib dicocokkan dengan model Anda** dan dapat diedit dari UI. Nama ditulis apa
adanya (tidak dibersihkan) karena harus cocok persis; validator **V-18**
memperingatkan bila memuat karakter yang merusak MCT, dan **V-17** menolak
sumber CS tanpa nama.

Catatan: `SH` sebelumnya memakai `LCTYPE = CS`, yang membuat load case tidak
dapat dipanggil di load combination sama sekali. Untuk sumber statik, tipenya
kini `USER`.

---

## Respons spektra SNI 2833:2016

Halaman **Gempa** membuat respons spektra rencana dari PGA, S_s, dan S_1
(peta gempa 7 % dalam 75 tahun, Gambar 1 - 3) serta kelas situs (Tabel 2):

```
F_PGA, F_a  : Tabel 3      F_v : Tabel 4      (interpolasi linier, dijepit di tepi tabel)
A_s = F_PGA . PGA    S_DS = F_a . S_s    S_D1 = F_v . S_1          (pers. 8 - 10)
T_s = S_D1 / S_DS    T_0 = 0,2 T_s                                  (Ps.5.4.2)
C_sm = (S_DS - A_s) T / T_0 + A_s  (T < T_0);  S_DS  (T_0 <= T <= T_s);  S_D1 / T  (T > T_s)
```

Zona gempa diambil dari S_D1 (Tabel 5). Kelas situs **SF** tidak punya
spektrum umum, sehingga ditolak (V-37) dan wajib dianalisis spesifik situs.
Contoh buku (kelas E, PGA 0,275; S_s 0,65; S_1 0,225) memberi F_PGA 1,325,
F_a 1,40, F_v 3,10, sehingga A_s = 0,364 g, S_DS = 0,91 g, T_0 = 0,153 detik, dan
T_s = 0,766 detik.

Bila diaktifkan, `05_spektrum.mct` berisi tiga blok, dengan urutan field
disalin dari export MIDAS Civil NX:

| Blok | Isi |
|---|---|
| `*EIGEN-CTRL` | analisis eigenvalue Lanczos; jumlah frekuensi = **jumlah ragam** (bawaan 20). Bisa dimatikan bila model sudah punya pengaturan eigen |
| `*SFUNCTION` | fungsi spektrum rencana (`FUNC=<nama>`), titik tiap 0,06 detik sampai 6 detik ditambah titik patah T_0 dan T_s, 4 desimal |
| `*SPLDCASE` | load case `EQ_X_<sudut>` (ANGLE = θ) dan `EQ_Y_<sudut>` (ANGLE = θ + 90), CQC, daftar ragam sepanjang jumlah ragam. Nama mengikuti pemetaan nama load case RS, sehingga kombinasi merujuk nama yang sama |

Untuk data contoh buku, baris data berkas ini identik dengan export MIDAS
pengguna. Load case RS hanya ditulis bila EQ aktif dan mode analisis
response spectrum; selain itu hanya fungsinya (V-39). Grafik dan tabel
T - C_sm tampil di halaman Gempa, laporan PDF bagian 4b, dan `spektrum.csv`.

### Lembar hitung Gempa

**Unduh Typst** dan **Unduh PDF** di atas halaman Gempa menghasilkan lembar hitung dengan kop
dan tata letak yang sama seperti lembar Tekanan Tanah dan Beban Angin, tanpa perlu Generate dan
pada kedua mode proyek. Hanya beban yang aktif (EQ, EQV, EQK, EQKZ) yang ditulis.

- **Spektrum:** interpolasi F_PGA, F_a, F_v, lalu A_s, S_DS, S_D1, T_s, T_0, zona gempa, ketiga
  cabang C_sm, dan kurvanya.
- **Koefisien gaya:** tabel C_sm / R tiap target pada beberapa periode. Tools tidak menerima
  periode getar T dan berat W_t, jadi lembar ini berhenti pada koefisien terhadap W_t, bukan kN.
- **Arah:** 1/R dan r/R tiap target, denah arah, dan faktor bertanda tiap varian.
- **Gempa saat konstruksi:** spektrum / 2, 1/(R x pengali), dan vertikal 2/3 tanpa R.
- **Rekapitulasi:** faktor beban gempa pada kombinasi yang aktif, termasuk ASD x 0,70.
- **Kolom kanan:** OK / NOT OK untuk pengali R saat konstruksi, paling besar 1,5.

Respons spektra yang nonaktif, kelas situs SF, atau PGA / S_s / S_1 yang masih 0 ditulis sebagai
keterangan; faktor R dan arahnya tetap dihitung.

## Load case gempa response spectrum

Hasil **response spectrum** juga bukan static load case: ia lahir dari Response
Spectrum Analysis Data di model (fungsi spektrum, arah, damping, kombinasi
ragam) — jauh di luar lingkup tools yang hanya menyusun kombinasi. Karena itu
pada mode ini tools **hanya merujuk**, tidak mendefinisikan.

| `mode_analisis` | `*STLDCASE` | Combo perantara | Dirujuk kombinasi |
|---|---|---|---|
| `response_spectrum` | **tidak ditulis** | `C_EQ_X_000` berisi `RS, <nama di model>, 1` | `CBC, C_EQ_X_000, 1` |
| `static_equivalent` | ditulis, `LCTYPE = E`, `ANAL = ST` | `C_EQ_X_000` berisi `ST, EQ_X_000, 1` | `CBC, C_EQ_X_000, 1` |

Nama yang dirujuk **wajib cocok persis** dengan model; bila tidak, MIDAS menolak
impor dengan pesan `The specified load name ((null)) does not exist` yang tidak
menyebut nama apa pun. Tools mengisinya dengan konvensi `EQ_<sumbu>_<sudut>`
sebagai titik awal dan menyediakan tabel edit di UI halaman **Gempa**.
Validator **V-19** memperingatkan bila nama memuat karakter yang merusak MCT;
nama tetap ditulis apa adanya karena harus cocok persis.

Agar kegagalan itu mudah didiagnosis, `03_loadcomb.mct` membuka dengan daftar
periksa seluruh load case non-statik yang dirujuknya:

```
; PENTING: load case berikut TIDAK didefinisikan berkas ini dan harus
; sudah ada di model sebelum impor. Tools hanya merujuknya.
;   Response spectrum (RS):
;     EQ_X_000
;     EQ_Y_000
```

**Ekspansi tanda.** Hasil response spectrum MIDAS tidak selalu positif: dengan
opsi *Signs of Results: Along the Major Mode Direction* hasilnya membawa tanda
ragam dominan. Karena itu ekspansi 4 tanda per sumbu dominan (8 kombinasi per
sudut, PRD F-6.3.4) tersedia di kedua mode dan aktif untuk proyek baru. Tandanya
diletakkan pada baris kombinasi (`CBC, C_EQ_X_000, -1`), bukan pada combo
perantara, sehingga `C_EQ_X_000` tetap satu baris `RS, EQ_X_000, 1`. Bila model
memakai SRSS/CQC tanpa opsi tanda, hasilnya absolut dan kombinasi bertanda
negatif hanya menjadi cermin — tetap aman, sekadar lebih banyak; matikan
opsinya di halaman Gempa bila ingin ringkas. Berkas proyek lama bermode response
spectrum dimigrasi dengan ekspansi **nonaktif** agar jumlah kombinasinya tidak
berubah diam-diam.

**ASD dengan gempa hanya untuk fondasi.** Kombinasi `ASD_EQ` (Pedoman
13/P/BM/2025 Ps.5.1.5(e)) dipakai untuk daya dukung fondasi, jadi hanya
diekspansi ke target desain gempa yang dicentang **Fondasi (ASD)** di halaman Gempa —
bawaannya `PDS`. Berkas proyek lama dimigrasi dengan menandai target bernama
`PDS`; bila tidak ada, validator **V-20** memperingatkan bahwa tidak satu pun
kombinasi ASD_EQ dibuat.

`EQV` (gempa vertikal ekivalen) tidak termasuk — besaran ±25 % DL dimodelkan
sendiri sebagai load case statik biasa.

Ketiganya berakar sama: **beban yang hasilnya berasal dari analisis non-statik
tidak boleh dideklarasikan sebagai static load case.**

| Kode | Hasil berasal dari | Ditangani |
|---|---|---|
| `STL` | Support Settlement Analysis | v1.1.1 |
| `CS` | Construction Stage | v1.2.0 |
| `RS` | Response Spectrum | v1.4.0 |

---

## Karakter khusus pada berkas MCT

**Panjang deskripsi.** MIDAS juga menolak `DESC` yang terlalu panjang.
Deskripsi 79 karakter terbukti diterima dan 108 karakter ditolak; batas pasti
belum terverifikasi, jadi tools memakai **80 karakter**
(`batas_mct.panjang_deskripsi_maks` di `data/sni1725_2016.yaml`). Teks yang lebih
panjang dipotong di batas kata dan dilaporkan validator **V-21**. Kombinasi
pedoman memakai nama ringkas (`nama_mct`), misalnya
`ASD gempa fondasi - PDS (R 1) - Pedoman No. 13-P-BM-2025 Ps.5.1.5(e)`.

MIDAS menolak sejumlah karakter di dalam field `DESC` (`*STLDCASE` dan
`*LOADCOMB`), antara lain tanda kutip dan garis miring. Pembersihannya
terpusat di `teks_deskripsi()` pada
[`core/mct/formatting.py`](core/mct/formatting.py):

| Karakter | Diganti | Alasan |
|---|---|---|
| `,` | spasi | pemisah field MCT |
| `;` | spasi | mengawali komentar MCT |
| `"` `'` | dibuang | ditolak parser |
| `/` `\` `\|` | `-` | ditolak parser |
| `*` | dibuang | mengawali nama section |
| `=` | spasi | dipakai pada `NAME=` |
| `&` | `dan` | — |
| `%` | `persen` | — |

Sisanya disaring dengan daftar putih `KARAKTER_DESKRIPSI_LEGAL` (huruf, angka,
spasi, dan `. - _ ( ) + :`), termasuk membuang non-ASCII. Daftar itu sengaja
sempit; longgarkan bila export MIDAS Anda terbukti menerima lebih banyak.

Dua hal yang **tidak** ikut dibersihkan:

- **Baris komentar** (diawali `;`) — diabaikan parser MIDAS, jadi rumus dan
  keterangan tetap ditulis apa adanya agar terbaca benar (mis. `15/L`).
- **Nama elemen dan structure group** — harus cocok persis dengan model MIDAS,
  jadi tools tidak boleh mengubahnya. Bila memuat karakter yang merusak
  struktur MCT, validator **V-16** memperingatkan agar Anda mengganti namanya
  di model.

Teks di UI, CSV, dan laporan PDF tetap memakai ejaan aslinya
(`Beban lajur "D"`); pembersihan hanya terjadi saat menulis MCT.

---

## Penyimpangan yang disengaja dari tabel contoh PRD

Tabel contoh PRD §7.1 menuliskan `q = 9,000 kPa` untuk pola `001` dan `100`
(L = 90 m). Nilai itu tidak konsisten dengan rumus di dokumen yang sama:
90 m > 30 m sehingga cabang kedua yang berlaku,
`q = 9,0 (0,5 + 15/90) = 6,000 kPa`. Baris tabel lainnya (150, 180, 240,
330 m) seluruhnya cocok dengan rumus, dan nilai benchmark Lampiran C
(`w_BTR = 58,909 kN/m` untuk pola `111`) juga cocok. Tools mengikuti
**rumus Pasal 8.3.1** karena rumus itu yang normatif. Lihat
`tests/test_lane_d.py::test_q_btr_l90_mengikuti_rumus_bukan_tabel_prd`.

---

## Disclaimer

> Perangkat ini adalah alat bantu perhitungan beban, penyusunan kombinasi, dan input
> pembebanan MIDAS Civil, disusun berdasarkan SNI 1725:2016. Perangkat ini **tidak
> menggantikan** pertimbangan teknis perencana. Seluruh load case, faktor beban,
> kombinasi, dan hasil analisis wajib diverifikasi oleh perencana yang berkompeten
> sebelum digunakan untuk perencanaan. Penyusun tidak bertanggung jawab atas
> kerugian akibat penggunaan keluaran perangkat ini. Pembebanan khusus di luar
> SNI 1725:2016 dan modifikasi dengan izin pemilik pekerjaan (Pasal 1) menjadi
> tanggung jawab perencana.
