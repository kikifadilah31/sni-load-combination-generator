"""Halaman Pola Pembebanan: skenario bentang terbeban (papan catur) dan estimasi kombinasi."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core.combos import estimasi_jumlah
from core.label import LABEL_MODE_POLA
from core.loads.lane_d import hitung_proyek
from core.patterns import pilih_pola, pola_penuh, pola_tereduksi
from ui_nicegui import grafik, shell
from ui_nicegui import komponen as k
from ui_nicegui.state import SESI


def _simpan_kustom(daftar: list[str]) -> None:
    n = SESI.proyek.geometri.n_bentang
    salah = [b for b in daftar if len(b) != n or set(b) - {"0", "1"}]
    if salah:
        ui.notify(f"Pola tidak valid untuk {n} bentang: {', '.join(salah)}", type="negative")
        return
    daftar = [b for b in daftar if "1" in b]
    if daftar and daftar != SESI.proyek.pola.daftar:
        SESI.perbarui("pola", daftar=daftar)


@ui.refreshable
def _kustom() -> None:
    p = SESI.proyek
    if p.pola.mode != "kustom":
        return
    n = p.geometri.n_bentang
    awal = [b for b in (p.pola.daftar or pilih_pola(n, "auto")) if len(b) == n] or ["1" * n]
    kolom = [
        {"field": f"B{i + 1}", "headerName": f"B{i + 1}", "cellDataType": "boolean", "width": 80}
        for i in range(n)
    ]

    def ke_pola(rows: list[dict[str, Any]]) -> None:
        _simpan_kustom(
            ["".join("1" if r.get(f"B{i + 1}") else "0" for i in range(n)) for r in rows]
        )

    with k.kartu(
        "Pola kustom", "edit_note", "Centang bentang yang terbeban; satu baris = satu pola"
    ):
        k.tabel_edit(
            kolom,
            [{f"B{i + 1}": b[i] == "1" for i in range(n)} for b in awal],
            ke_pola,
            baru=lambda: {f"B{i + 1}": False for i in range(n)},
            tinggi="h-56",
            minimal=1,
        )

        @k.aman
        def tempel(e: Any) -> None:
            teks = str(e.value or "").strip()
            if teks:
                _simpan_kustom(
                    [b.strip() for b in teks.replace(",", "\n").split("\n") if b.strip()]
                )
                _hasil.refresh()

        ui.textarea("atau tempel daftar biner (satu pola per baris, mis. 101)").props(
            "autogrow debounce=800"
        ).classes("w-full").on_value_change(tempel)


@ui.refreshable
def _hasil() -> None:
    p = SESI.proyek
    n = p.geometri.n_bentang
    try:
        daftar = pilih_pola(n, p.pola.mode, p.pola.daftar)
    except ValueError as exc:
        ui.label(str(exc)).classes("text-negative")
        return
    with k.kartu("Pola terpilih", "view_module"), ui.column().classes("w-full gap-2"):
        k.baris_nilai(
            [
                ("Dipakai", str(len(daftar)), f"mode {p.pola.mode}"),
                ("Penuh", str(len(pola_penuh(n))), f"2^{n} - 1 kombinasi bentang terbeban"),
                ("Tereduksi", str(len(pola_tereduksi(n))), "pola papan catur yang menentukan"),
            ]
        )
        for h in hitung_proyek(p, daftar):
            with ui.row().classes("items-center gap-3 no-wrap"):
                ui.label(f"L{h.indeks}").classes("w-8 teks-bantu")
                with ui.row().classes("gap-1 no-wrap"):
                    for b, nyala in enumerate(h.pola, start=1):
                        ui.label(f"B{b}").classes(
                            "px-3 py-1 rounded-md text-xs font-medium "
                            + ("bg-primary text-white" if nyala == "1" else "bg-grey-5/30")
                        )
                ui.label(f"L = {h.l_terbeban_m:g} m").classes("text-xs w-24")
                ui.label(f"q = {h.q_kpa:.4f} kPa").classes("teks-bantu")
    rekap = estimasi_jumlah(p)
    total, ambang = rekap["TOTAL"], p.opsi_kombinasi.ambang_peringatan
    with k.kartu(
        "Estimasi jumlah kombinasi",
        "bar_chart",
        bantuan="Hasil kali dimensi yang aktif pada tiap kombinasi dasar, sebelum generate.",
    ):
        if total > ambang:
            ui.label(
                f"Perkiraan {total} kombinasi melebihi ambang {ambang} (V-07). Pertimbangkan pola "
                "tereduksi, matikan varian gamma_p maks/min, atau kurangi skenario penurunan."
            ).classes("text-sm text-warning")
        else:
            ui.label(f"Perkiraan total {total} kombinasi (ambang {ambang}).").classes(
                "text-sm text-positive"
            )
        n_bar = sum(1 for kk, v in rekap.items() if kk != "TOTAL" and v)
        ui.echart(grafik.opsi_estimasi(rekap, gelap=shell.gelap())).classes("w-full").style(
            f"height: {max(200, 26 * n_bar + 60)}px"
        )


def halaman() -> None:
    k.judul_halaman("Pola Pembebanan", "Skenario bentang terbeban untuk beban hidup", "grid_view")

    @k.aman
    def mode(e: Any) -> None:
        p = SESI.proyek
        n = p.geometri.n_bentang
        if e.value == "kustom" and not [b for b in p.pola.daftar if len(b) == n]:
            # Titik awal kustom = pola otomatis, supaya proyek langsung valid.
            SESI.perbarui("pola", mode="kustom", daftar=pilih_pola(n, "auto"))
        else:
            SESI.perbarui("pola", mode=e.value)
        _kustom.refresh()

    with k.tata_letak() as (kiri, kanan):
        with kiri:
            with k.kartu(
                "Pemilihan pola",
                "rule",
                bantuan=(
                    "Pola penuh berisi semua kombinasi bentang terbeban (2^n − 1 untuk n bentang); "
                    "bentang 1 adalah bit paling kiri. Pola diterapkan seragam ke TD, TT, TB, TR, "
                    "dan TP, jadi satu indeks pola = satu skenario lalu lintas."
                ),
            ):
                ui.select(LABEL_MODE_POLA, label="Mode", value=SESI.proyek.pola.mode).classes(
                    "w-full"
                ).mark("mode-pola").on_value_change(mode)
            _kustom()
        with kanan:
            _hasil()
    SESI.dengar(_hasil.refresh)
