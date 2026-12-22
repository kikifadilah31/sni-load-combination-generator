"""Tema antarmuka: warna, jenis teks, bawaan isian, dan gaya tabel, di satu tempat.

Halaman memakai kelas dari sini (``kartu``, ``teks-bantu``, ``teks-sub``) dan tidak
menulis warna atau ukuran sendiri, supaya terang dan gelap selalu seragam.
"""

from __future__ import annotations

from nicegui import ui

CSS = """
:root {
  --brand: #1f4e79;
  --latar: #f5f7fb; --permukaan: #ffffff; --garis: #e2e6ed;
  --teks-redup: #586174; --sorot: rgba(37,99,235,.10);
  --bayang: 0 1px 2px rgba(15,23,42,.05);
  --radius: 14px; --radius-kecil: 10px; --tinggi-header: 58px;
}
body.body--dark {
  --latar: #121620; --permukaan: #1e2430; --garis: #2d3545;
  --teks-redup: #a4aec0; --sorot: rgba(96,165,250,.16); --bayang: none;
}
body { font-family: Inter, Roboto, 'Segoe UI', sans-serif; }
html, body.body--light, body.body--dark { background: var(--latar) !important; }
.latar { background: var(--latar); }

/* Kontras: kuning di latar terang dan biru di latar gelap. Lewat variabelnya, karena
   aturan !important Quasar tidak bisa ditimpa langsung. */
.body--light .text-warning { --q-warning: #a16207; }
.body--dark .q-page-container .text-primary, .body--dark .q-drawer .text-primary,
.body--dark .q-dialog .text-primary { --q-primary: #7db0fb; }

/* Kartu dan teks */
.kartu { background: var(--permukaan); border: 1px solid var(--garis);
  border-radius: var(--radius); box-shadow: var(--bayang); }
.judul-kartu { font-size: 1rem; line-height: 1.5; font-weight: 600; }
.judul-bagian { font-size: .875rem; line-height: 1.4; font-weight: 600; }
.teks-sub { font-size: .875rem; line-height: 1.5; color: var(--teks-redup); }
.teks-bantu { font-size: .75rem; line-height: 1.5; color: var(--teks-redup); }
.rujukan { font-size: .6875rem; line-height: 1.4; color: var(--teks-redup);
  border: 1px solid var(--garis); border-radius: 999px; padding: 1px 8px; white-space: nowrap; }
.metrik-nilai { font-variant-numeric: tabular-nums; }
.simbol sub { font-size: .72em; line-height: 0; vertical-align: baseline;
  position: relative; bottom: -.28em; }
.rumus svg { max-width: 100%; height: auto; }
.body--dark .rumus svg { filter: invert(0.88) hue-rotate(180deg); }

/* Tata letak dua kolom: isian di kiri, hasil menempel di kanan. Mengikuti lebar
   wadahnya, bukan lebar jendela, karena panel navigasi bisa terbuka atau tertutup. */
.tata-wadah { width: 100%; container-type: inline-size; }
.tata { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; align-items: start; }
.tata > * { min-width: 0; }
@container (min-width: 920px) {
  .tata { grid-template-columns: minmax(0, 440px) minmax(0, 1fr); }
  .tata-hasil { position: sticky; top: calc(var(--tinggi-header) + 16px); }
}
.redup { opacity: .6; }

/* Daftar nilai: simbol, angka, keterangan */
.daftar-nilai { display: grid; grid-template-columns: auto auto minmax(0, 1fr);
  width: 100%; align-items: baseline; }
.daftar-nilai > * { padding: 5px 16px 5px 0; border-bottom: 1px solid var(--garis); height: 100%; }

/* Navigasi */
.nav-grup { font-size: .6875rem; font-weight: 600; letter-spacing: .06em;
  color: var(--teks-redup); padding: 14px 20px 4px; }
.nav-item { border-radius: var(--radius-kecil); margin: 1px 8px; padding: 5px 12px; }
.nav-item .q-item__section--avatar { min-width: 36px; padding-right: 8px; }
.nav-aktif { background: var(--sorot); }

/* Panel tab tidak boleh menjadi wadah gulir: panel hasil di dalamnya tetap sticky */
.tab-isi, .tab-isi > .q-panel, .tab-isi > .q-panel > .q-tab-panel { overflow: visible; }

/* Tab di dalam kartu */
.tab-rapat .q-tab { padding: 0 10px; min-height: 38px; }
.tab-rapat { border-bottom: 1px solid var(--garis); }
.kartu > .tab-rapat:first-child { margin-top: -8px; }

/* Daftar load case: satu baris per tipe beban */
.lc-wadah { width: 100%; container-type: inline-size; }
.lc-baris { display: grid; align-items: center; column-gap: 16px; width: 100%;
  grid-template-columns: 40px minmax(0, 1fr) 150px 220px 32px; }
.lc-butir { border-top: 1px solid var(--garis); padding: 7px 0; width: 100%; }
.lc-rinci { width: calc(100% - 56px); margin: 6px 0 8px 56px; padding: 12px 16px;
  border-radius: var(--radius-kecil); background: var(--latar); }
@container (max-width: 760px) {
  .lc-baris { grid-template-columns: 40px minmax(0, 1fr) 130px 32px; }
  .lc-baris > .lc-ringkas { display: none; }
  .lc-rinci { width: 100%; margin-left: 0; }
}

/* AG Grid */
.nicegui-aggrid { --ag-font-size: 13px; --ag-border-color: var(--garis);
  --ag-background-color: var(--permukaan); --ag-wrapper-border-radius: var(--radius-kecil); }
.nicegui-aggrid .ag-cell-wrap-text { line-height: 1.45; padding-top: 10px; padding-bottom: 10px; }
"""

#: Isian yang bergaya sama di semua halaman.
_ISIAN = (ui.number, ui.input, ui.select, ui.textarea)


def pasang_bawaan() -> None:
    """Semua isian bergaya garis tepi dan rapat; halaman tidak mengulanginya."""
    for kelas in _ISIAN:
        kelas.default_props("outlined dense")


def pasang() -> None:
    """Pasang tema pada klien yang sedang dibangun (dipanggil kerangka)."""
    pasang_bawaan()
    ui.add_css(CSS)
    ui.colors(primary="#2563eb", secondary="#1f4e79", accent="#a855f7")
