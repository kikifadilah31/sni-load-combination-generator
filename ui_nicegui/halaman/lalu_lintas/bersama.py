"""Isian yang dipakai kedua mode halaman Beban Lalu Lintas: lajur dan alinemen."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from core.loads.alinemen import (
    ARAH_PILIHAN,
    TIPE_PILIHAN,
    FormatAlinemenSalah,
    dari_baris_tabel,
    ke_baris_tabel,
)
from core.loads.alinemen import baca_csv as baca_csv_alinemen
from core.loads.elemen import FormatCSVSalah
from core.loads.lane_d import jumlah_lajur_proyek
from core.loads.model_mct import FormatMCTSalah
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI

TIPE_CSV = ("CSV (*.csv)", "Semua berkas (*.*)")


def impor_csv_alinemen(teks: str) -> str:
    segmen = baca_csv_alinemen(teks)
    SESI.perbarui("alinemen", segmen=segmen)
    return f"{len(segmen)} segmen alinemen diimpor."


def _aman_impor(
    judul: str,
    tipe: tuple[str, ...],
    accept: str,
    proses: Any,
    segarkan: Callable[[], Any],
) -> Any:
    """Bungkus impor berkas: pilih berkas, proses, toast sukses / gagal."""

    async def jalankan() -> None:
        dipilih = await shell.pilih_berkas(judul, tipe, accept)
        if dipilih is None:
            return
        nama, data = dipilih
        try:
            pesan, peringatan = proses(data)
        except (FormatCSVSalah, FormatMCTSalah, FormatAlinemenSalah, ValueError, OSError) as exc:
            ui.notify(f"{nama} tidak dapat dibaca: {exc}", type="negative", multi_line=True)
            return
        ui.notify(pesan, type="positive", position="bottom-right", multi_line=True)
        for teks in peringatan:
            ui.notify(teks, type="warning", multi_line=True, timeout=0, close_button=True)
        segarkan()

    return jalankan


def _teks(data: bytes) -> str:
    return data.decode("utf-8-sig")


def _lajur(bagian: str, field: str, otomatis: int, ket: str) -> None:
    nilai = getattr(getattr(SESI.proyek, bagian), field)
    manual = nilai is not None

    n = (
        ui.number("Lajur", value=nilai if manual else otomatis, min=1, max=12, step=1, format="%d")
        .props("debounce=500")
        .classes("w-28")
    )
    saklar = ui.switch("Atur sendiri", value=manual)
    ket_label = ui.label().classes("teks-bantu")

    def tampil(aktif: bool) -> None:
        n.set_enabled(aktif)
        ket_label.set_text(
            f"dari {jumlah_lajur_proyek(SESI.proyek)} lajur rencana"
            + ("" if aktif else f" - {ket}")
        )

    @k.aman
    def ganti_manual(e: Any) -> None:
        if not e.value:
            n.set_value(otomatis)
        SESI.perbarui(bagian, **{field: int(n.value or otomatis) if e.value else None})
        tampil(bool(e.value))

    @k.aman
    def ganti_nilai(e: Any) -> None:
        if saklar.value and e.value:
            SESI.perbarui(bagian, **{field: int(e.value)})

    saklar.on_value_change(ganti_manual)
    n.on_value_change(ganti_nilai)
    tampil(manual)


@ui.refreshable
def _tabel_alinemen() -> None:
    @k.aman
    def simpan(rows: list[dict[str, Any]]) -> None:
        segmen, masalah = dari_baris_tabel(rows)
        if masalah:
            # Tabel separuh jadi: pertahankan alinemen terakhir yang valid.
            ui.notify("; ".join(masalah), type="warning", multi_line=True, position="bottom-right")
            return
        SESI.perbarui("alinemen", segmen=segmen)

    angka = {"cellDataType": "number", "width": 130}
    k.tabel_edit(
        [
            {
                "field": "Tipe",
                "cellEditor": "agSelectCellEditor",
                "cellEditorParams": {"values": list(TIPE_PILIHAN)},
                "width": 110,
            },
            {"field": "STA awal (m)", **angka},
            {"field": "STA akhir (m)", **angka},
            {"field": "R awal (m)", **angka},
            {"field": "R akhir (m)", **angka},
            {
                "field": "Arah",
                "cellEditor": "agSelectCellEditor",
                "cellEditorParams": {"values": list(ARAH_PILIHAN)},
                "width": 100,
            },
        ],
        ke_baris_tabel(SESI.proyek.alinemen.segmen),
        simpan,
        baru=lambda: {
            "Tipe": "busur",
            "STA awal (m)": 0.0,
            "STA akhir (m)": 100.0,
            "R awal (m)": 300.0,
            "R akhir (m)": 300.0,
            "Arah": "kanan",
        },
        tinggi="h-48",
    )


def isian_alinemen() -> None:
    """Tabel segmen alinemen horizontal beserta tombol impor dan kosongkan."""
    ui.label(
        "Satu baris per segmen. Jari-jari 0 berarti tak hingga (lurus). Spiral berubah dari R awal "
        "ke R akhir; kelengkungan 1/R berubah linier terhadap STA."
    ).classes("teks-bantu")
    with ui.row().classes("gap-2"):
        ui.button(
            "Impor CSV alinemen",
            icon="upload_file",
            on_click=_aman_impor(
                "Impor alinemen horizontal",
                TIPE_CSV,
                ".csv",
                lambda d: (impor_csv_alinemen(_teks(d)), []),
                _tabel_alinemen.refresh,
            ),
        ).props("outline no-caps")

        @k.aman
        def kosongkan() -> None:
            SESI.perbarui("alinemen", segmen=[])
            _tabel_alinemen.refresh()

        ui.button("Kosongkan alinemen", icon="delete_sweep", on_click=kosongkan).props(
            "flat no-caps color=negative"
        )
    _tabel_alinemen()
