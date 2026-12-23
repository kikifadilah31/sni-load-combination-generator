// ============================================================
// TEMPLAT LEMBAR HITUNG (CALCULATION SHEET)
// Diadaptasi dari github.com/kikifadilah31/kft-calc (template.typ).
// Seluruh templat ditulis di berkas ini agar berkas .typ dapat
// diedit dan dikompilasi sendiri tanpa berkas lain.
// ============================================================

// Indentasi baris perhitungan
#let tab = h(2em)

// Catatan di kolom margin kanan
#let margin-note(content) = place(
  left, dx: 154mm,
  block(width: 33mm, text(size: 10pt)[#content]),
)

// Satuan berwarna biru
#let u(satuan, color: rgb("0055cc")) = text(fill: color)[#satuan]

#let ok = text(fill: rgb("008000"))[*OK*]
#let not-ok = text(fill: red)[*NOT OK*]

// Persamaan dengan rujukan pasal rata kanan
#let custom-eq(tag, eq) = box(width: 100%, grid(
  columns: (1fr, auto),
  align: (left + horizon, right + horizon),
  [#tab#eq], text(size: 9pt, tag),
))

// Satu langkah hitungan tidak terpotong antarhalaman
#let langkah(isi) = block(breakable: false, width: 100%, isi)

// Isian kop: huruf mengecil bila teks lebih panjang dari kolomnya
#let isian(teks) = layout(ruang => {
  let ukuran = 10pt
  while ukuran > 6pt and measure(text(size: ukuran, teks)).width > ruang.width {
    ukuran -= 0.5pt
  }
  set par(leading: 0.3em, justify: false)
  align(right, text(size: ukuran, teks))
})

#let calc-sheet(
  client: "",
  project: "",
  project-number: "",
  job: "",
  date: "",
  version: "",
  engineer: "",
  checked-by: "",
  reviewer: "",
  logo: none, // nama berkas logo di folder yang sama, atau none
  font-family: "New Computer Modern",
  font-size: 10pt,
  v-spacing: 0.9em,
  line-spacing: 0.9em,
  content-bg: rgb("e6f2ff"),
  header-bg: rgb("f2f2f2"),
  border-width: 0.5mm,
  body,
) = {
  set text(size: font-size, font: font-family, lang: "id")
  set par(spacing: v-spacing, leading: line-spacing, justify: true)
  set heading(numbering: "1.1")
  set table(stroke: 0.5pt + luma(150), inset: 4pt)

  let bg-structure = context {
    // Kotak isi
    place(top + left, dx: 10mm, dy: 45mm,
      rect(width: 155mm, height: 242mm, fill: content-bg, stroke: border-width))
    // Kotak catatan margin
    place(top + left, dx: 165mm, dy: 45mm,
      rect(width: 37mm, height: 242mm, fill: content-bg, stroke: border-width))
    // Kotak kop
    place(top + left, dx: 10mm, dy: 10mm, block(
      width: 192mm,
      height: 30mm,
      fill: header-bg,
      stroke: border-width,
      inset: (x: 4pt, y: 2pt),
      align(horizon, grid(
        columns: (1fr, 65mm),
        align: (left + horizon, center + horizon),
        text(size: 10pt, table(
          columns: (auto, 1fr, auto, 1fr),
          align: (left + horizon, right + horizon, left + horizon, right + horizon),
          stroke: (x, y) => (left: if x == 2 { 0.5pt } else { 0pt }, rest: 0pt),
          inset: 3pt,
          [*Client*], isian(client), [*Page*], [#counter(page).display() / #counter(page).final().at(0)],
          [*Project*], isian(project), [*Date*], [#date],
          [*Project No*], isian(project-number), [*Version*], isian(version),
          [*Job*], isian(job), [*Engineer*], isian(engineer),
          [*Checked By*], isian(checked-by), [*Reviewer*], isian(reviewer),
        )),
        if logo != none { image(logo, width: 90%, height: 26mm, fit: "contain") },
      )),
    ))
  }

  set page(
    paper: "a4",
    margin: (left: 13mm, right: 46mm, top: 48mm, bottom: 16mm),
    background: bg-structure,
  )

  // Tinggi baris mengikuti isi agar pecahan tidak bertabrakan
  set text(top-edge: "bounds", bottom-edge: "bounds")
  // Pecahan di dalam kalimat ditampilkan ukuran penuh
  show math.equation.where(block: false): it => {
    if it.has("label") and it.label == <disp> { it } else {
      [#math.equation(block: false, math.display(it.body)) <disp>]
    }
  }

  body
}
