// Laporan ringkas beban lalu lintas (mode "Hitung beban saja").
//
// Seluruh angka dibaca dari data.json (report/data_laporan.py: data_lalu_lintas).

#import "dasar.typ": *
#show: gaya.with("Beban Lalu Lintas")

// Tabel pendek tidak dipecah antarhalaman.
#let hasil(t, ..opsi) = block(breakable: t.baris.len() > 20, tabel(t, ..opsi))

#align(center)[
  #text(17pt, weight: "bold", fill: biru)[Beban Lalu Lintas Jembatan] \
  #text(10pt)[SNI 1725:2016 Pasal 8]
]
#v(2mm)
#tabel(
  (
    kepala: ("Item", "Keterangan"),
    baris: (
      ("Nama proyek", d.meta.nama_proyek),
      ("Lokasi", d.meta.lokasi),
      ("Nomor dokumen", d.meta.no_dokumen),
      ("Penyusun / Pemeriksa", d.meta.penyusun + " / " + d.meta.pemeriksa),
      ("Tanggal", d.meta.tanggal),
      ("Hash konfigurasi", d.meta.hash),
      ("Versi tools", d.meta.versi),
    ),
  ),
  ukuran: 9pt,
  kolom: (45mm, 1fr),
)
#catatan(d.nominal)

= Data Perencanaan
#tabel(d.masukan, ukuran: 8.5pt, kolom: (70mm, 1fr))
#rumus("le")
#rumus("fbd")
#rumus("jumlah_lajur")

= Beban Lajur "D"
#rumus("q_btr")
#rumus("w_btr")
#rumus("p_bgt")
#hasil(d.lajur_d)
BTR dan BGT bekerja bersamaan pada bentang terbeban. FBD hanya dikenakan pada BGT.

= Beban Truk "T"
#rumus("tt")
#hasil(d.gandar)
#d.jarak_gandar
#hasil(d.truk_lajur)
#catatan(d.catatan_truk)

= Gaya Rem (TB)
#rumus("tb")
#hasil(d.rem, ukuran: 7.5pt)
Gaya rem per bentang dibagi sebanding panjang bentang terbeban.

= Gaya Sentrifugal (TR)
#if d.sentrifugal == none [
  #d.tanpa_sentrifugal
] else [
  #rumus("tr")
  #hasil(d.alinemen)
  #hasil(d.radius)
  #hasil(d.sentrifugal, ukuran: 7.5pt)
]

= Beban Pejalan Kaki (TP)
#if d.pejalan == none [
  #d.tanpa_pejalan
] else [
  #rumus("tp")
  #hasil(d.pejalan)
  #catatan(d.catatan_pejalan)
]

#heading(numbering: none)[Disclaimer]
#catatan(d.disclaimer)
