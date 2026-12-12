# Template MCT

Folder ini **sengaja kosong**. Isinya adalah tempat menaruh hasil export
MIDAS Civil NX asli dari model Anda, sebagai acuan format.

## Mengapa perlu

Format MCT berbeda antar versi MIDAS. Urutan field `*STLDCASE`, `*LOADCOMB`,
dan `*BEAMLOAD` di `core/mct/writer.py` sudah terbukti diterima MIDAS Civil NX
lewat impor penuh pada model produksi, tetapi itu **satu versi MIDAS saja**.
Yang masih terbuka: makna nilai tetap `LOADCOMB_*`, batas pasti panjang nama
dan deskripsi, serta `*PRESSURE` dan `*CONLOAD` yang belum pernah diimpor
(Risiko R1, OQ-1, OQ-1/2, OQ-16).

Taruh export dari model Anda di sini bila versi MIDAS Anda menolak keluaran
tools, atau bila Anda memakai target beban selain `*BEAMLOAD`.

## Cara memverifikasi

1. Di MIDAS Civil NX, buka model yang sudah punya:
   - beberapa Static Load Case,
   - beberapa Load Combination di tab **General** *dan* tab **Concrete Design**,
   - satu `*BEAMLOAD` (atau `*PRESSURE` / `*CONLOAD`) apa saja.
2. Export ke MCT: `File > Export > MIDAS Civil MCT File`.
3. Simpan hasilnya di folder ini, mis. `contoh_export_NX2024.mct`.
4. Bandingkan tiga hal dengan keluaran tools:

   | Yang dibandingkan | Di mana disesuaikan |
   |---|---|
   | Urutan & jumlah field tiap section | konstanta `FIELD_*` di `core/mct/writer.py` |
   | Nilai tetap `bES`, `iSERV-TYPE`, `nLCOMTYPE`, `nSEISTYPE`, `LcomFactor` | konstanta `LOADCOMB_*` di `core/mct/writer.py` |
   | Apakah `KIND` = `CONC`/`STEEL` memang cara membedakan tab desain, atau ada section terpisah (OQ-2) | `tulis_loadcomb()` di `core/mct/writer.py` |

5. Batas panjang nama load case & kombinasi (OQ-1) diatur di
   `data/sni1725_2016.yaml` → `batas_mct.panjang_nama_maks` (default 32).
   Coba impor nama sepanjang batas itu ke MIDAS; bila ditolak, turunkan nilainya.

## Uji impor

Setelah generate, impor `01_loadcase.mct` lalu `03_loadcomb.mct` ke model
kosong. Kriteria lolos:

- nol error dan nol warning saat impor;
- jumlah load combination di MIDAS **sama** dengan jumlah baris di
  `rekap_kombinasi.csv` (hitung nama kombinasi unik);
- faktor beban pada beberapa kombinasi sampel cocok dengan kolom `faktor`
  di CSV rekap.

Simpan template per versi MIDAS bila tim memakai lebih dari satu versi.
