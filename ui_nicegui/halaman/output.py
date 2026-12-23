"""Halaman Output: validasi, berkas hasil, dan pratinjau laporan PDF."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from nicegui import ui

from core.mode import mode_hitung
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI

IKON_BERKAS = {".mct": "integration_instructions", ".csv": "table_view", ".pdf": "picture_as_pdf"}
#: Berkas yang sedang dipratinjau dan kata kuncinya (bertahan selama sesi).


def _st() -> dict[str, Any]:
    """Pilihan tampilan halaman per tab: filter temuan dan berkas yang dipratinjau."""
    return k.state_halaman("output", {"tingkat": "semua", "berkas": "", "cari": "", "kunci": None})


BARIS_PRATINJAU = 400


def teks_pratinjau(isi: str, cari: str) -> tuple[str, str]:
    """Potongan isi berkas bernomor baris beserta keterangannya."""
    baris = isi.splitlines()
    cari = cari.strip().lower()
    if cari:
        cocok = [(i + 1, b) for i, b in enumerate(baris) if cari in b.lower()]
        teks = "\n".join(f"{no:>6}: {b}" for no, b in cocok[:BARIS_PRATINJAU])
        if len(cocok) > BARIS_PRATINJAU:
            teks += f"\n... {len(cocok) - BARIS_PRATINJAU} baris cocok lainnya tidak ditampilkan"
        return teks, f"{len(cocok)} baris cocok dari {len(baris)} baris."
    teks = "\n".join(f"{i + 1:>6}: {b}" for i, b in enumerate(baris[:BARIS_PRATINJAU]))
    return (
        teks,
        f"{len(baris)} baris. Menampilkan {min(len(baris), BARIS_PRATINJAU)} baris pertama.",
    )


@ui.refreshable
def _isi_berkas() -> None:
    paket = SESI.paket
    if paket is None:
        return
    nama = _st()["berkas"]
    isi = paket.berkas.get(nama)
    if isi is None:
        return
    if not isinstance(isi, str):
        ui.label(
            f"{nama} adalah berkas biner ({len(isi):,} byte) - simpan untuk membukanya."
        ).classes("teks-sub")
        return
    teks, ket = teks_pratinjau(isi, _st()["cari"])
    ui.label(ket).classes("teks-bantu")
    with ui.scroll_area().classes("w-full h-[420px] rounded-lg border border-gray-500/30"):
        ui.label(teks).classes("font-mono text-xs whitespace-pre")


def _pratinjau_berkas() -> None:
    paket = SESI.paket
    if paket is None:
        return
    teks = [n for n, v in paket.berkas.items() if isinstance(v, str)]
    if _st()["berkas"] not in paket.berkas:
        _st()["berkas"] = teks[0] if teks else ""
    with ui.row().classes("w-full gap-3 no-wrap"):
        ui.select(list(paket.berkas), label="Berkas", value=_st()["berkas"] or None).classes(
            "w-72"
        ).on_value_change(lambda e: (_st().update(berkas=e.value or ""), _isi_berkas.refresh()))
        ui.input(
            "Cari di dalam berkas", value=_st()["cari"], placeholder="mis. K1_L3 atau EQ_X_000"
        ).props("clearable debounce=400").classes("flex-1").on_value_change(
            lambda e: (_st().update(cari=e.value or ""), _isi_berkas.refresh())
        )
    _isi_berkas()


def baris_rekap() -> list[dict[str, object]]:
    paket = SESI.paket
    if paket is None:
        return []
    hanya_hitung = mode_hitung(paket.proyek)
    return [
        {
            "Nama": kb.nama,
            "Dasar": kb.dasar,
            "Keadaan": kb.keadaan_batas,
            **({} if hanya_hitung else {"Tab": "+".join(kb.tab_desain)}),
            "Deviasi": "YA" if kb.ada_deviasi else "",
            "Isi": kb.isi(hanya_hitung),
        }
        for kb in paket.hasil.kombinasi
    ]


async def _simpan_folder() -> None:
    paket = SESI.paket
    if paket is None:
        return
    if not shell.native():
        ui.download.content(paket.zip_bytes(), f"sni_mct_{paket.hash8}.zip")
        return
    hasil = await shell.dialog_os("folder")
    if not hasil:
        return
    folder = Path(hasil[0])
    for nama, isi in paket.berkas.items():
        (folder / nama).write_bytes(isi if isinstance(isi, bytes) else isi.encode("utf-8"))
    ui.notify(
        f"{len(paket.berkas)} berkas disimpan ke {folder}", type="positive", position="bottom-right"
    )


def _gaya(aktif: bool) -> str:
    return "unelevated" if aktif else "outline"


def _baris_temuan(tingkat: str) -> list[dict[str, Any]]:
    paket = SESI.paket
    if paket is None:
        return []
    return [
        {"Kode": t.kode, "Tingkat": t.tingkat, "Lokasi": t.lokasi, "Pesan": t.pesan}
        for t in paket.laporan.temuan
        if tingkat == "semua" or t.tingkat == tingkat
    ]


def _validasi() -> None:
    """Tombol filter dan tabel temuan.

    Mengganti filter hanya mengganti baris tabel, jadi urutan dan lebar kolom
    pengguna tetap.
    """
    paket = SESI.paket
    assert paket is not None
    st = _st()
    lap = paket.laporan
    tombol: dict[str, Any] = {}
    with ui.row().classes("items-center gap-2"):
        for nilai, label, warna in (
            ("semua", f"Semua ({len(lap.temuan)})", "primary"),
            ("error", f"Error ({len(lap.error)})", "negative"),
            ("warning", f"Peringatan ({len(lap.warning)})", "warning"),
            ("info", f"Info ({len(lap.info)})", "info"),
        ):
            tombol[nilai] = (
                ui.button(label, on_click=lambda n=nilai: pilih(n))
                .props(f"no-caps dense rounded color={warna}")
                .mark(f"filter-{nilai}")
            )
    with ui.row().classes("items-center gap-2 text-positive py-2") as kosong:
        ui.icon("verified")
        ui.label("Tidak ada temuan.")
    grid = (
        ui.aggrid(
            {
                "columnDefs": [
                    {"field": "Kode", "width": 90},
                    {"field": "Tingkat", "width": 100},
                    {"field": "Lokasi", "width": 180},
                    {"field": "Pesan", "flex": 1, "wrapText": True, "autoHeight": True},
                ],
                "rowData": [],
                "defaultColDef": {"sortable": True, "resizable": True},
            },
            auto_size_columns=False,
        )
        .classes("w-full h-72")
        .mark("tabel-temuan")
    )

    def pilih(tingkat: str) -> None:
        st["tingkat"] = tingkat
        for nilai, b in tombol.items():
            b.props(remove="unelevated outline")
            b.props(_gaya(nilai == tingkat))
        baris = _baris_temuan(tingkat)
        kosong.set_visibility(not baris)
        grid.set_visibility(bool(baris))
        if grid.options.get("rowData") != baris:
            grid.options["rowData"] = baris
            grid.update()

    pilih(st["tingkat"])


@ui.refreshable
def _isi() -> None:
    paket = SESI.paket
    if paket is None:
        with k.kartu(), ui.column().classes("w-full items-center py-10 gap-3"):
            ui.icon("inventory_2", size="xl").classes("opacity-40")
            ui.label("Belum ada hasil generate.").classes("text-lg")
            ui.button("Generate sekarang", icon="bolt", on_click=shell.aksi_generate).props(
                "unelevated no-caps color=primary"
            )
        return

    if not SESI.paket_sesuai:
        with ui.row().classes("w-full items-center gap-3 p-3 rounded-xl bg-amber-500/15"):
            ui.icon("history", color="warning")
            ui.label("Input berubah sejak generate terakhir - hasil di bawah sudah usang.").classes(
                "flex-1"
            )
            ui.button("Generate ulang", icon="bolt", on_click=shell.aksi_generate).props(
                "unelevated no-caps color=warning dense"
            )

    lap = paket.laporan
    hanya_hitung = mode_hitung(paket.proyek)
    jenis = "CSV, PDF" if hanya_hitung else "MCT, CSV, PDF"
    with ui.row().classes("w-full gap-3"):
        k.metrik(
            "Kombinasi",
            f"{paket.hasil.jumlah:,}".replace(",", "."),
            f"hash {paket.hash8}",
            "functions",
        )
        k.metrik("Berkas", str(len(paket.berkas)), jenis, "folder_zip")
        k.metrik(
            "Error", str(len(lap.error)), "memblokir berkas" if lap.error else "tidak ada", "cancel"
        )
        k.metrik("Peringatan", str(len(lap.warning)), f"{len(lap.info)} info", "error")

    with ui.row().classes("w-full gap-5 items-start"):
        with k.kartu("Berkas hasil", "folder", kelas="flex-1 min-w-[420px]"):
            with ui.row().classes("gap-2"):
                label = "Simpan semua ke folder" if shell.MODE["native"] else "Unduh semua (ZIP)"
                ui.button(label, icon="download", on_click=_simpan_folder).props(
                    "unelevated no-caps color=primary"
                )
            with ui.list().props("separator").classes("w-full"):
                for nama, isi in paket.berkas.items():
                    ukuran = len(isi) if isinstance(isi, bytes) else len(isi.encode("utf-8"))
                    with ui.item():
                        with ui.item_section().props("avatar"):
                            ui.icon(IKON_BERKAS.get(Path(nama).suffix, "description")).classes(
                                "text-primary"
                            )
                        with ui.item_section():
                            ui.item_label(nama)
                            ui.item_label(f"{ukuran / 1024:,.1f} KB").props("caption")
                        with ui.item_section().props("side"):
                            data = isi if isinstance(isi, bytes) else isi.encode("utf-8")
                            ui.button(
                                icon="save_alt",
                                on_click=lambda n=nama, d=data: shell.simpan_bytes(n, d),
                            ).props("flat round dense").tooltip("Simpan berkas")
        with k.kartu("Hasil validasi", "rule", kelas="flex-[1.4] min-w-[480px]"):
            _validasi()

    with k.kartu("Pratinjau berkas", "plagiarism"):
        _pratinjau_berkas()

    with k.kartu(
        "Rekap kombinasi",
        "list_alt",
        bantuan="Satu baris per kombinasi, dengan deviasi."
        if hanya_hitung
        else "Satu baris per kombinasi, dengan tab tujuan dan deviasi.",
    ):
        rekap = baris_rekap()
        if rekap:
            per_dasar: dict[str, int] = {}
            for r in rekap:
                per_dasar[str(r["Dasar"])] = per_dasar.get(str(r["Dasar"]), 0) + 1
            with ui.row().classes("gap-2 flex-wrap"):
                for dasar, n in per_dasar.items():
                    ui.chip(f"{dasar}: {n}").props("outline dense")
            k.tabel(rekap, tinggi="h-96")

    if "laporan.pdf" in paket.berkas:
        with k.kartu("Pratinjau laporan", "picture_as_pdf"):
            ui.element("iframe").props(f'src="/berkas/laporan.pdf?h={paket.hash8}"').classes(
                "w-full rounded-lg border-0"
            ).style("height: 78vh")


def _kunci_isi() -> tuple[int, bool]:
    return id(SESI.paket), SESI.paket_sesuai


def halaman() -> None:
    k.judul_halaman(
        "Output",
        "Validasi, berkas CSV, dan laporan PDF"
        if SESI.hanya_hitung
        else "Validasi, berkas MCT / CSV, dan laporan PDF",
        "inventory_2",
    )
    _isi()
    st = _st()
    st["kunci"] = _kunci_isi()

    @ui.refreshable
    def _penjaga() -> None:
        # Isi halaman (termasuk pratinjau PDF) hanya dibangun ulang bila hasil
        # generate atau kecocokannya dengan input berubah, bukan pada setiap
        # perubahan lain (mis. ganti tema atau simpan proyek).
        kunci = _kunci_isi()
        if kunci != st["kunci"]:
            st["kunci"] = kunci
            _isi.refresh()

    _penjaga()
    SESI.dengar(_penjaga.refresh)
