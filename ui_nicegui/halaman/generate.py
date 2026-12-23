"""Halaman Generate: perkiraan jumlah kombinasi dan menjalankan pipeline."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.combos import estimasi_jumlah
from ui_nicegui import grafik, shell
from ui_nicegui import komponen as k
from ui_nicegui.state import SESI


def _st() -> dict[str, Any]:
    """Pilihan tampilan per tab (bukan bagian proyek)."""
    return k.state_halaman("generate", {"pdf": True})


@ui.refreshable
def _estimasi() -> None:
    p = SESI.proyek
    try:
        rekap = estimasi_jumlah(p)
    except ValueError as exc:
        ui.label(f"Input belum lengkap: {exc}").classes("text-warning")
        return
    total = rekap["TOTAL"]
    ambang = p.opsi_kombinasi.ambang_peringatan
    with ui.row().classes("w-full gap-3"):
        k.metrik(
            "Perkiraan kombinasi",
            f"{total:,}".replace(",", "."),
            f"ambang {ambang:,}".replace(",", "."),
            "functions",
        )
        k.metrik(
            "Kombinasi dasar",
            str(sum(1 for kk, v in rekap.items() if kk != "TOTAL" and v)),
            "",
            "category",
        )
        k.metrik(
            "Load case aktif",
            str(sum(1 for kk in p.load_cases if p.aktif(kk))),
            "tipe beban",
            "layers",
        )
    if total > ambang:
        with ui.row().classes("items-center gap-2 text-warning"):
            ui.icon("warning")
            ui.label("Jumlah kombinasi melebihi ambang - pertimbangkan pola tereduksi (V-07).")
    n_bar = len([v for kk, v in rekap.items() if kk != "TOTAL" and v])
    ui.echart(grafik.opsi_estimasi(rekap, gelap=shell.gelap())).classes("w-full").style(
        f"height: {max(220, 26 * n_bar + 60)}px"
    )


@ui.refreshable
def _tombol() -> None:
    sibuk = SESI.sedang_generate
    with ui.row().classes("items-center gap-4"):
        ui.button(
            "Sedang menyusun..." if sibuk else shell.teks_generate(),
            icon="bolt",
            on_click=lambda: shell.aksi_generate(_st()["pdf"]),
        ).props(f"unelevated no-caps size=lg color=primary {'loading' if sibuk else ''}").classes(
            "rounded-xl px-6"
        ).tooltip("Ctrl+G").mark("jalankan-generate")
        if SESI.paket is not None:
            if SESI.paket_sesuai:
                k.chip_status("lengkap", f"hasil terakhir cocok ({SESI.paket.hash8})")
            else:
                k.chip_status("perhatian", "input berubah sejak generate terakhir")


def _opsi_mct() -> None:
    opsi = SESI.proyek.opsi_kombinasi

    @k.aman
    def stempel(e: Any) -> None:
        SESI.perbarui("opsi_kombinasi", sertakan_timestamp=not e.value)

    ui.switch(
        "Matikan stempel waktu di header MCT", value=not opsi.sertakan_timestamp
    ).on_value_change(stempel).tooltip(
        "Keluaran byte-identik untuk input yang sama - berguna saat membandingkan revisi."
    )
    ui.switch("Tulis *VERSION dan *UNIT", value=opsi.tulis_version_unit).on_value_change(
        k.perbarui("opsi_kombinasi", "tulis_version_unit")
    ).tooltip("Header versi dan satuan (kN, m) di awal setiap MCT")


def halaman() -> None:
    k.judul_halaman(
        "Generate",
        "Susun kombinasi SNI 1725 dan seluruh berkas "
        + ("CSV / PDF" if SESI.hanya_hitung else "MCT / CSV / PDF"),
        "bolt",
    )
    opsi = SESI.proyek.opsi_kombinasi
    with k.kartu("Jalankan", "play_circle"):
        with ui.grid(columns="repeat(auto-fit, minmax(300px, 1fr))").classes("w-full gap-1"):
            matriks = ui.switch(
                "Lampiran matriks faktor di PDF", value=opsi.sertakan_matriks_pdf
            ).on_value_change(k.perbarui("opsi_kombinasi", "sertakan_matriks_pdf"))
            matriks.tooltip(
                "Satu baris per kombinasi dengan kolom nama load case. Menambah puluhan "
                "halaman - matikan untuk laporan ringkas."
            )

            def pdf(e: Any) -> None:
                _st().update(pdf=bool(e.value))
                matriks.set_enabled(bool(e.value))

            ui.switch("Sertakan laporan PDF (Typst)", value=_st()["pdf"]).on_value_change(pdf).mark(
                "sertakan-pdf"
            ).move(target_index=0)
            matriks.set_enabled(_st()["pdf"])

            if not SESI.hanya_hitung:
                _opsi_mct()
        _tombol()
    with k.kartu("Perkiraan jumlah kombinasi per kombinasi dasar", "bar_chart"):
        _estimasi()
    SESI.dengar(_estimasi.refresh)
    SESI.dengar(_tombol.refresh)
