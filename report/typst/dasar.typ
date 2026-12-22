// Gaya dan fungsi bantu bersama seluruh laporan Typst.
//
// data.json disiapkan report/data_laporan.py; rumus berasal dari registry core/rumus.py.

#let d = json("data.json")
#let biru = rgb("#1f4e79")
#let kepala-isi = rgb("#dce6f1")
#let sorot = rgb("#fde9d9")

// Gaya halaman, dipakai dengan `#show: gaya.with("Judul")`.
#let gaya(judul, isi) = {
  set document(title: judul + " - " + d.meta.nama_proyek, author: "SNI-MCT Generator")
  set page(
    paper: "a4",
    margin: (x: 18mm, top: 16mm, bottom: 18mm),
    footer: context [
      #set text(7pt, fill: luma(110))
      Konfigurasi: #d.meta.hash
      #h(1fr) SNI-MCT Generator - SNI 1725:2016 #h(1fr)
      Halaman #counter(page).display() dari #counter(page).final().first()
    ],
  )
  set text(lang: "id", size: 9.5pt)
  set par(justify: true, leading: 0.62em)
  set heading(numbering: "1.1")
  show heading.where(level: 1): it => {
    set text(size: 13pt, fill: biru)
    block(above: 1.2em, below: 0.8em, it)
  }
  show heading.where(level: 2): it => {
    set text(size: 11pt, fill: biru)
    block(above: 1.1em, below: 0.6em, it)
  }
  show heading.where(level: 3): it => block(above: 0.9em, below: 0.5em, it)
  set math.equation(numbering: "(1)", supplement: "Pers.")
  isi
}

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
