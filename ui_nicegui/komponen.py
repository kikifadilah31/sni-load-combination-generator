"""Komponen UI bersama: kartu, metrik, chip status, rumus Typst, masukan aman."""

from __future__ import annotations

import copy
import functools
import html
import re
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from nicegui import app, ui

from core import rumus as rumus_mod
from core.label import TIPS_AKTIF_DIAM
from core.status import KodeStatus
from report.typst_rumus import svg_rumus
from ui_nicegui.state import SESI, GagalUbah

WARNA_STATUS: dict[KodeStatus, str] = {
    "lengkap": "positive",
    "perhatian": "warning",
    "kosong": "grey-6",
    "error": "negative",
}
IKON_STATUS: dict[KodeStatus, str] = {
    "lengkap": "check_circle",
    "perhatian": "error",
    "kosong": "radio_button_unchecked",
    "error": "cancel",
}

#: Koma desimal: isian angka peramban membuang koma, sehingga "18,5" menjadi 185.
#: Koma yang diketik atau ditempel diubah menjadi titik.
SKRIP_KOMA = """<script>
(function () {
  if (window.__komaDesimal) return;
  window.__komaDesimal = true;
  const angka = (e) => e.target instanceof HTMLInputElement && e.target.type === 'number';
  const sisip = (e, teks) => {
    e.preventDefault();
    document.execCommand('insertText', false, teks);
  };
  document.addEventListener('beforeinput', (e) => {
    if (e.inputType === 'insertText' && e.data === ',' && angka(e)) sisip(e, '.');
  }, true);
  document.addEventListener('paste', (e) => {
    const teks = angka(e) ? e.clipboardData.getData('text').trim() : '';
    if (!teks.includes(',')) return;
    // Pemisah yang muncul terakhir adalah desimal; yang lain pemisah ribuan.
    const koma = teks.lastIndexOf(',') > teks.lastIndexOf('.');
    sisip(e, koma ? teks.replaceAll('.', '').replace(',', '.') : teks.replaceAll(',', ''));
  }, true);
})();
</script>"""

#: Tooltip umum: elemen ber-``data-tip`` (mis. bagian SVG) menampilkan teksnya saat
#: disorot mouse. Dipasang sekali per klien oleh kerangka aplikasi.
SKRIP_TIP = """<script>
(function () {
  if (window.__tipSni) return;
  let tip = null;
  window.__tipSni = function () {
    if (!tip) {
      tip = document.createElement('div');
      tip.style.cssText = 'position:fixed;z-index:9999;pointer-events:none;display:none;' +
        'background:rgba(33,37,41,.94);color:#fff;font:12px Inter,Segoe UI,sans-serif;' +
        'padding:6px 9px;border-radius:6px;max-width:360px;line-height:1.5';
      document.body.appendChild(tip);
    }
    return tip;
  };
  document.addEventListener('mousemove', (ev) => {
    const el = ev.target && ev.target.closest ? ev.target.closest('[data-tip]') : null;
    const t = window.__tipSni();
    if (!el) { t.style.display = 'none'; return; }
    t.textContent = el.dataset.tip;
    t.style.display = 'block';
    const kiri = ev.clientX + 16 + t.offsetWidth > window.innerWidth;
    t.style.left = (kiri ? ev.clientX - 16 - t.offsetWidth : ev.clientX + 16) + 'px';
    t.style.top = Math.min(ev.clientY + 16, window.innerHeight - t.offsetHeight - 8) + 'px';
  });
})();
</script>"""


def state_halaman(nama: str, bawaan: dict[str, Any]) -> dict[str, Any]:
    """Pilihan tampilan sebuah halaman, terpisah per tab/jendela (``app.storage.client``).

    Berbeda dari proyek (:data:`SESI`, satu untuk seluruh aplikasi), pilihan
    seperti tab, varian yang dilihat, atau filter tidak boleh saling memengaruhi
    antar tab peramban. Kunci yang belum ada diisi dari ``bawaan``.
    """
    simpan = app.storage.client.setdefault("halaman", {})
    st: dict[str, Any] = simpan.setdefault(nama, {})
    for kunci, nilai in bawaan.items():
        if kunci not in st:
            st[kunci] = copy.deepcopy(nilai)
    return st


def responsif(svg: str, lebar_maks: int = 900) -> str:
    """SVG mengikuti lebar kartu; ukuran tetapnya tetap dipakai laporan PDF."""
    return svg.replace("<svg ", f"<svg style='width:100%;height:auto;max-width:{lebar_maks}px' ", 1)


def aman(fungsi: Callable[..., Any]) -> Callable[..., Any]:
    """Bungkus handler: tolakan validasi tampil sebagai toast, bukan crash.

    ``functools.wraps`` menjaga signature asli: NiceGUI memeriksanya untuk
    memutuskan apakah argumen event diteruskan ke handler.
    """

    @functools.wraps(fungsi)
    def pembungkus(*args: Any, **kwargs: Any) -> Any:
        try:
            return fungsi(*args, **kwargs)
        except GagalUbah as exc:
            ui.notify(f"Nilai ditolak - {exc}", type="negative", position="bottom-right")
        return None

    return pembungkus


def perbarui(bagian: str, field: str) -> Callable[[Any], None]:
    """Handler ``on_change`` yang menulis ``proyek.<bagian>.<field>``."""

    @aman
    def tulis(e: Any) -> None:
        nilai = getattr(e, "value", e)
        if nilai is None or nilai == "":
            return
        if nilai == getattr(getattr(SESI.proyek, bagian), field):
            return
        SESI.perbarui(bagian, **{field: nilai})

    return tulis


#: ``K_AE`` atau ``γ_s``: huruf, lalu garis bawah, lalu subskripnya.
_POLA_SIMBOL = re.compile(r"([^\W\d_]+)_([^\W_]+)")


def html_simbol(teks: str) -> str:
    """Teks dengan notasi ``K_AE`` menjadi HTML bersubskrip (``K<sub>AE</sub>``)."""
    return _POLA_SIMBOL.sub(r"\1<sub>\2</sub>", html.escape(teks, quote=False))


def simbol(teks: str) -> ui.html:
    """Label yang menampilkan simbol dengan subskrip."""
    return ui.html(html_simbol(teks), sanitize=False).classes("simbol")


def label_simbol(isian: ui.element) -> None:
    """Tampilkan label isian Quasar dengan subskrip, bila memuat simbol."""
    teks = str(isian.props.get("label") or "")
    if html_simbol(teks) != html.escape(teks, quote=False):
        with isian.add_slot("label"):
            simbol(teks)


def bantuan(teks: str) -> None:
    """Tombol ``?`` yang membuka penjelasan (markdown), di luar alur isian."""
    with (
        ui.button(icon="help_outline")
        .props('flat round dense size=sm color=grey-6 aria-label="Penjelasan"')
        .mark("bantuan"),
        ui.menu().props("max-width=380px"),
    ):
        ui.markdown(teks).classes("text-sm px-4 py-2")


def _kepala(judul: str, ikon: str, rujukan: str, teks_bantuan: str, kelas: str) -> None:
    with ui.row().classes("items-center gap-2 w-full no-wrap"):
        if ikon:
            ui.icon(ikon, size="sm").classes("text-primary")
        ui.label(judul).classes(kelas)
        if teks_bantuan:
            bantuan(teks_bantuan)
        if rujukan:
            ui.space()
            ui.label(rujukan).classes("rujukan")


@contextmanager
def kartu(
    judul: str = "",
    ikon: str = "",
    keterangan: str = "",
    kelas: str = "",
    rujukan: str = "",
    bantuan: str = "",
) -> Iterator[ui.card]:
    """Kartu berjudul; ``rujukan`` = pasal di kanan judul, ``bantuan`` = isi tombol ?."""
    with ui.card().classes(f"kartu w-full p-5 gap-3 {kelas}").props("flat") as c:
        if judul:
            _kepala(judul, ikon, rujukan, bantuan, "judul-kartu")
            if keterangan:
                ui.label(keterangan).classes("teks-bantu -mt-2")
        yield c


def bagian(judul: str, rujukan: str = "", bantuan: str = "") -> None:
    """Judul bagian di dalam kartu."""
    _kepala(judul, "", rujukan, bantuan, "judul-bagian")


@contextmanager
def panel_lipat(
    judul: str, ikon: str, rujukan: str = "", terbuka: bool = False
) -> Iterator[ui.expansion]:
    """Kartu yang tertutup sampai dibuka: rumus, tabel bantu, dasar perhitungan."""
    with (
        ui.card().classes("kartu w-full p-0").props("flat"),
        ui.expansion(judul, caption=rujukan or None, icon=ikon, value=terbuka)
        .classes("w-full")
        .props('header-class="judul-kartu py-3"') as e,
        ui.column().classes("w-full gap-3 px-3 pb-3"),
    ):
        yield e


@contextmanager
def tata_letak() -> Iterator[tuple[ui.column, ui.column]]:
    """Dua kolom ``(isian, hasil)``; kolom hasil tetap terlihat saat digulir."""
    with ui.element("div").classes("tata-wadah"), ui.element("div").classes("tata"):
        kiri = ui.column().classes("w-full gap-5")
        kanan = ui.column().classes("w-full gap-5 tata-hasil")
        yield kiri, kanan


def ajakan_aktif(teks: str, tombol: str, aksi: Callable[[], Any]) -> ui.card:
    """Satu ajakan untuk halaman yang load case-nya nonaktif."""
    with (
        ui.card().classes("kartu w-full px-5 py-3").props("flat") as c,
        ui.row().classes("w-full items-center gap-3 no-wrap"),
    ):
        ui.icon("info", size="sm").classes("text-primary")
        ui.label(teks).classes("text-sm flex-1")
        ui.button(tombol, on_click=aksi).props("unelevated no-caps color=primary").classes(
            "rounded-lg shrink-0"
        )
    return c


def baris_nilai(isi: list[tuple[str, str, str]]) -> ui.row:
    """Nilai utama ``(simbol, nilai, keterangan)`` sebaris; keterangan jadi tooltip."""
    with ui.row().classes("w-full items-center gap-x-5 gap-y-1") as wadah:
        for nama, nilai, ket in isi:
            with ui.row().classes("items-baseline gap-2 no-wrap") as butir:
                simbol(nama).classes("teks-sub")
                ui.label(nilai).classes("text-base font-semibold metrik-nilai")
            if ket:
                butir.tooltip(ket)
    return wadah


def tab_halaman(
    st: dict[str, Any], isi: dict[str, tuple[str, str, Callable[[], None]]]
) -> dict[str, ui.badge]:
    """Halaman panjang dibagi per tab ``kunci -> (judul, ikon, pembuat isi)``.

    Tab yang dibuka diingat di ``st["tab"]``. Mengembalikan titik penanda per tab
    (tersembunyi) untuk menandai tab yang perlu perhatian.
    """
    tanda: dict[str, ui.badge] = {}
    if st.get("tab") not in isi:
        st["tab"] = next(iter(isi))
    with (
        ui.tabs()
        .props(
            "no-caps inline-label align=left breakpoint=0 active-color=primary "
            "outside-arrows mobile-arrows"
        )
        .classes("w-full tab-rapat")
        .mark("tab-halaman") as tabs
    ):
        for kunci, (judul, ikon, _) in isi.items():
            with ui.tab(kunci, label=judul, icon=ikon):
                tanda[kunci] = ui.badge(color="warning").props("floating rounded")
                tanda[kunci].set_visibility(False)
    with ui.tab_panels(tabs, value=st["tab"]).classes("w-full bg-transparent tab-isi"):
        for kunci, (_, _, buat) in isi.items():
            with (
                ui.tab_panel(kunci).classes("p-0"),
                ui.column().classes("w-full gap-5"),
            ):
                buat()
    tabs.on_value_change(lambda e: st.update(tab=e.value))
    return tanda


def daftar_nilai(baris: list[tuple[str, str, str]]) -> ui.element:
    """Daftar ringkas ``(simbol, nilai, keterangan)`` untuk hasil di sela isian."""
    with ui.element("div").classes("daftar-nilai") as wadah:
        for nama, nilai, ket in baris:
            simbol(nama).classes("text-sm")
            ui.label(nilai).classes("text-sm font-semibold metrik-nilai text-right")
            simbol(ket).classes("teks-bantu")
    return wadah


def metrik(label: str, nilai: str, ket: str = "", ikon: str = "") -> None:
    with ui.card().classes("kartu p-4 gap-1 min-w-[150px] flex-1 self-stretch").props("flat"):
        with ui.row().classes("items-center gap-1"):
            if ikon:
                ui.icon(ikon, size="xs").classes("opacity-60")
            simbol(label).classes("teks-bantu")
        ui.label(nilai).classes("text-xl font-semibold metrik-nilai")
        if ket:
            simbol(ket).classes("teks-bantu")


def chip_status(kode: KodeStatus, teks: str = "") -> None:
    ui.chip(teks or kode, icon=IKON_STATUS[kode], color=WARNA_STATUS[kode]).props(
        "dense outline"
    ).classes("text-xs")


def rumus(kunci: str, keterangan: bool = True) -> None:
    """Rumus registry sebagai SVG Typst (vektor), dengan pasal dan keterangannya."""
    r = rumus_mod.ambil(kunci)
    with ui.column().classes("w-full gap-1"):
        with ui.row().classes("w-full items-baseline justify-between no-wrap"):
            ui.label(r.judul).classes("text-sm font-medium")
            ui.label(r.pasal).classes("teks-bantu text-right")
        ui.html(svg_rumus(kunci, ukuran_pt=12, warna="#111827"), sanitize=False).classes(
            "rumus w-full flex justify-center py-1"
        )
        teks = r.keterangan_untuk(SESI.hanya_hitung)
        if keterangan and teks:
            ui.label(teks).classes("teks-bantu")


def panel_rumus(daftar: Iterable[str], rujukan: str, judul: str = "Dasar perhitungan") -> None:
    """Rumus sebuah halaman dalam panel yang tertutup, disusun berkolom."""
    with (
        panel_lipat(judul, "functions", rujukan),
        ui.grid(columns="repeat(auto-fit, minmax(380px, 1fr))").classes("w-full gap-5"),
    ):
        for kunci in daftar:
            rumus(kunci)


def tips_aktif_diam(terbuka: bool = False) -> None:
    """Panel lipat: kapan memakai tekanan tanah aktif (A) atau diam (D)."""
    t = TIPS_AKTIF_DIAM
    with (
        ui.expansion(str(t["judul"]), icon="lightbulb", value=terbuka)
        .classes("w-full")
        .props("dense")
        .mark("tips-aktif-diam")
    ):
        ui.markdown(
            f"- {t['aktif']}\n"
            f"- {t['diam']}\n"
            + "".join(f"    - {c};\n" for c in t["contoh_diam"])
            + f"\n{t['ragu']}"
        ).classes("text-sm")


def judul_halaman(judul: str, sub: str, ikon: str) -> None:
    with ui.row().classes("items-center gap-3 mb-2"):
        with ui.element("div").classes("rounded-xl p-2 bg-primary/10"):
            ui.icon(ikon, size="md").classes("text-primary")
        with ui.column().classes("gap-0"):
            ui.label(judul).classes("text-2xl font-bold")
            ui.label(sub).classes("teks-sub")


#: Kolom berisi kalimat, dibuat lebih lebar daripada kolom nilai.
KOLOM_TEKS = ("Deskripsi", "Isi", "Keterangan", "Arti", "Kriteria", "Penerapan per garis")


def _kolom_tabel(baris: list[dict[str, Any]], opsi: dict[str, Any]) -> list[dict[str, Any]]:
    """Definisi kolom yang mengisi lebar tabel; menggulir bila tabel terlalu sempit."""
    return [
        {
            "field": nama,
            "headerName": nama,
            "wrapHeaderText": True,
            "autoHeaderHeight": True,
            "flex": 4 if nama in KOLOM_TEKS else 1,
            "minWidth": 260 if nama in KOLOM_TEKS else 100,
            **opsi,
        }
        for nama in (baris[0] if baris else ())
    ]


def tabel(baris: list[dict[str, Any]], tinggi: str = "h-80", **opsi_kolom: Any) -> ui.aggrid:
    """Tabel AG Grid baca-saja dari daftar dict."""
    return ui.aggrid(
        {
            "columnDefs": _kolom_tabel(baris, opsi_kolom),
            "rowData": baris,
            # cellDataType False: kolom campuran angka/teks ("lurus", "-") tidak
            # ditebak sebagai angka sehingga tidak tampil "Invalid Number".
            "defaultColDef": {
                "sortable": True,
                # Tabel pendek terbaca sekaligus; tombol filter hanya memotong judulnya.
                "filter": len(baris) > 15,
                "resizable": True,
                "cellDataType": False,
            },
            "animateRows": True,
        },
        auto_size_columns=False,
    ).classes(f"w-full {tinggi}")


def isi_tabel(grid: ui.aggrid, baris: list[dict[str, Any]], **opsi_kolom: Any) -> None:
    """Ganti isi tabel dari :func:`tabel` di tempat.

    Grid tidak dibangun ulang, jadi urutan, filter, lebar kolom, dan posisi
    gulir pengguna tetap. Definisi kolom hanya dikirim ulang bila berubah.
    """
    kolom = _kolom_tabel(baris, opsi_kolom)
    if baris and grid.options.get("columnDefs") != kolom:
        grid.options["columnDefs"] = kolom
    if grid.options.get("rowData") == baris:
        return
    grid.options["rowData"] = baris
    grid.update()


def tabel_edit(
    kolom: list[dict[str, Any]],
    baris: list[dict[str, Any]],
    saat_berubah: Callable[[list[dict[str, Any]]], None],
    baru: Callable[[], dict[str, Any]] | None = None,
    tinggi: str = "h-64",
    minimal: int = 0,
) -> ui.aggrid:
    """Tabel AG Grid yang dapat diedit, dengan tombol tambah / hapus baris.

    ``saat_berubah`` menerima seluruh baris setiap kali satu sel diedit atau
    baris ditambah / dihapus. Pengurutan dimatikan supaya indeks baris grid
    selalu sama dengan indeks data. Penolakan validasi tampil sebagai toast.
    """
    data = [dict(b) for b in baris]
    grid = ui.aggrid(
        {
            "columnDefs": [{"editable": True, **k} for k in kolom],
            "rowData": data,
            "defaultColDef": {"resizable": True, "sortable": False},
            "stopEditingWhenCellsLoseFocus": True,
            "singleClickEdit": True,
            "rowSelection": {
                "mode": "singleRow",
                "checkboxes": False,
                "enableClickSelection": True,
            },
        },
        auto_size_columns=False,
    ).classes(f"w-full {tinggi}")

    def segarkan() -> None:
        grid.options["rowData"] = data
        grid.update()

    @aman
    def berubah(e: Any) -> None:
        i = int(e.args["rowIndex"])
        data[i] = {**data[i], **e.args["data"]}
        try:
            saat_berubah(data)
        except (TypeError, ValueError) as exc:
            ui.notify(f"Nilai ditolak - {exc}", type="negative", position="bottom-right")

    grid.on("cellValueChanged", berubah)

    if baru is not None:

        @aman
        def tambah() -> None:
            data.append(baru())
            saat_berubah(data)
            segarkan()

        async def hapus() -> None:
            dipilih = await grid.get_selected_row()
            if not dipilih:
                ui.notify("Pilih barisnya dulu (klik baris)", type="warning")
                return
            if len(data) <= minimal:
                ui.notify(f"Minimal {minimal} baris", type="warning")
                return
            i = next((n for n, b in enumerate(data) if b == dipilih), None)
            if i is None:
                return
            data.pop(i)
            aman(saat_berubah)(data)
            segarkan()

        with ui.row().classes("gap-2"):
            ui.button("Baris", icon="add", on_click=tambah).props("outline no-caps dense")
            ui.button("Hapus terpilih", icon="delete", on_click=hapus).props(
                "flat no-caps dense color=negative"
            )
    return grid
