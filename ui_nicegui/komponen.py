"""Komponen UI bersama: kartu, metrik, chip status, rumus Typst, masukan aman."""

from __future__ import annotations

import copy
import functools
from collections.abc import Callable, Iterator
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

CSS = """
:root { --brand: #1f4e79; }
body { font-family: Inter, Roboto, 'Segoe UI', sans-serif; }
.kartu { border-radius: 14px; }
.body--light .kartu { background: #fff; border: 1px solid #e5e7eb;
  box-shadow: 0 1px 2px rgba(0,0,0,.04); }
.body--dark .kartu { background: #1e2430; border: 1px solid #2d3545; }
html, body.body--light { background: #f5f7fb !important; }
body.body--dark { background: #121620 !important; }
.body--light .latar { background: #f5f7fb; }
.body--dark .latar { background: #121620; }
.rumus svg { max-width: 100%; height: auto; }
.body--dark .rumus svg { filter: invert(0.88) hue-rotate(180deg); }
.metrik-nilai { font-variant-numeric: tabular-nums; }
.nav-item { border-radius: 10px; margin: 2px 8px; }
.nav-aktif { background: rgba(59,130,246,.14); }
.ag-theme-quartz-dark, .ag-theme-quartz { --ag-font-size: 13px; }
"""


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


@contextmanager
def kartu(
    judul: str = "", ikon: str = "", keterangan: str = "", kelas: str = ""
) -> Iterator[ui.card]:
    with ui.card().classes(f"kartu w-full p-5 gap-3 {kelas}").props("flat") as c:
        if judul:
            with ui.row().classes("items-center gap-2 w-full no-wrap"):
                if ikon:
                    ui.icon(ikon, size="sm").classes("text-primary")
                ui.label(judul).classes("text-base font-semibold")
            if keterangan:
                ui.label(keterangan).classes("text-xs opacity-70 -mt-2")
        yield c


def metrik(label: str, nilai: str, ket: str = "", ikon: str = "") -> None:
    with ui.card().classes("kartu p-4 gap-1 min-w-[150px] flex-1").props("flat"):
        with ui.row().classes("items-center gap-1"):
            if ikon:
                ui.icon(ikon, size="xs").classes("opacity-60")
            ui.label(label).classes("text-xs uppercase tracking-wide opacity-60")
        ui.label(nilai).classes("text-xl font-semibold metrik-nilai")
        if ket:
            ui.label(ket).classes("text-xs opacity-60")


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
            ui.label(r.pasal).classes("text-xs opacity-60 text-right")
        ui.html(svg_rumus(kunci, ukuran_pt=12, warna="#111827"), sanitize=False).classes(
            "rumus w-full flex justify-center py-1"
        )
        if keterangan and r.keterangan:
            ui.label(r.keterangan).classes("text-xs opacity-60")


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
            ui.label(sub).classes("text-sm opacity-70")


def tabel(baris: list[dict[str, Any]], tinggi: str = "h-80", **opsi_kolom: Any) -> ui.aggrid:
    """Tabel AG Grid baca-saja dari daftar dict."""
    kolom = list(baris[0]) if baris else []
    return ui.aggrid(
        {
            "columnDefs": [{"field": k, "headerName": k, **opsi_kolom} for k in kolom],
            "rowData": baris,
            # cellDataType False: kolom campuran angka/teks ("lurus", "-") tidak
            # ditebak sebagai angka sehingga tidak tampil "Invalid Number".
            "defaultColDef": {
                "sortable": True,
                "filter": True,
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
    kolom = [{"field": k, "headerName": k, **opsi_kolom} for k in (list(baris[0]) if baris else [])]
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
