"""Mode "Hitung beban saja": besaran beban lalu lintas tanpa isian model MIDAS."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import run, ui

from core.combos import daftar_pola_proyek
from core.label import LABEL_RADIUS_PENENTU
from core.loads import lalu_lintas as ll
from core.loads.lane_d import (
    HasilPola,
    fbd,
    fbd_truk,
    jumlah_lajur_proyek,
    jumlah_lajur_rem,
    jumlah_lajur_tr,
    panjang_ekuivalen,
    ringkas_alinemen,
)
from report import csv as csv_report
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.halaman.lalu_lintas.bersama import _lajur, isian_alinemen
from ui_nicegui.state import SESI

#: Baris yang tampil tanpa menggulir; pola lebih banyak dari ini digulir.
BARIS_TAMPIL = 12


def _hasil() -> list[HasilPola]:
    p = SESI.proyek
    return ll.hitung_saja(p, daftar_pola_proyek(p))


def _tabel(baris: list[dict[str, Any]]) -> ui.aggrid:
    """Tabel setinggi isinya, dengan lebar kolom mengikuti teks terpanjang."""
    grid = k.tabel(baris, tinggi="")
    for kolom in grid.options["columnDefs"]:
        isi_kolom = max(len(str(r[kolom["field"]])) for r in baris)
        judul = max(len(kata) for kata in kolom["field"].split())
        kolom["minWidth"] = kolom["flex"] = max(74, 7 * isi_kolom + 36, 8 * judul + 34)
    if len(baris) > BARIS_TAMPIL:
        return grid.style(f"height: {78 + 42 * BARIS_TAMPIL}px")
    grid.options["domLayout"] = "autoHeight"
    return grid.style("height: auto")


def _panel(gambar: Callable[[], Any]) -> None:
    """Hasil yang dihitung ulang setiap proyek berubah; galat tampil di tempatnya."""

    @ui.refreshable
    def isi_panel() -> None:
        try:
            gambar()
        except ValueError as exc:
            ui.label(str(exc)).classes("text-negative")

    with ui.column().classes("w-full gap-3") as wadah:
        isi_panel()
    SESI.dengar_untuk(wadah, isi_panel.refresh)


def _dari_geometri(isi_nilai: Callable[[], list[tuple[str, str, str]]]) -> None:
    """Nilai yang berasal dari halaman Geometri, dengan tautan untuk mengubahnya."""
    with k.kartu("Data dari Geometri", "straighten"):
        _panel(lambda: k.daftar_nilai(isi_nilai()))
        ui.link("Ubah di Geometri & Material", "/geometri").classes("text-primary text-sm")


# ---------------------------------------------------------------------------
# Unduhan
# ---------------------------------------------------------------------------
async def _unduh_csv() -> None:
    p = SESI.proyek
    try:
        teks = csv_report.beban_lalu_lintas(p, daftar_pola_proyek(p))
    except ValueError as exc:
        ui.notify(str(exc), type="negative")
        return
    await shell.simpan_bytes(f"beban_lalu_lintas_{p.hash8}.csv", teks.encode("utf-8"))


async def _unduh_pdf(tombol: ui.button) -> None:
    from report.pdf import buat_pdf_lalu_lintas

    p = SESI.proyek
    tombol.props("loading")
    try:
        isi_pdf = await run.io_bound(buat_pdf_lalu_lintas, p, daftar_pola_proyek(p))
    except Exception as exc:
        ui.notify(f"PDF gagal dibuat: {exc}", type="negative", multi_line=True)
        return
    finally:
        tombol.props(remove="loading")
    await shell.simpan_bytes(f"beban_lalu_lintas_{p.hash8}.pdf", isi_pdf)


# ---------------------------------------------------------------------------
# Tab
# ---------------------------------------------------------------------------
def _tab_lajur() -> None:
    def geometri() -> list[tuple[str, str, str]]:
        g = SESI.proyek.geometri
        le = panjang_ekuivalen(g.bentang_m, g.tipe)
        return [
            ("Bentang", " + ".join(f"{x:g}" for x in g.bentang_m) + " m", g.tipe),
            ("L_E", f"{le:.2f} m", "panjang bentang ekuivalen"),
            ("FBD", f"{fbd(le):.1%}", "hanya untuk BGT"),
            ("Pola", str(len(daftar_pola_proyek(SESI.proyek))), "dari Pola Pembebanan"),
        ]

    def hasil() -> None:
        _tabel(ll.rekap_d(_hasil())).mark("hitung-tabel-d")

    with k.tata_letak() as (kiri, kanan):
        with kiri:
            _dari_geometri(geometri)
            _kartu_lebar()
        with (
            kanan,
            k.kartu(
                "Beban lajur D per pola",
                "view_week",
                rujukan="Ps.8.3",
                bantuan="BTR dan BGT bekerja bersamaan pada bentang terbeban. L pada rumus BTR "
                "adalah total panjang bentang terbeban. FBD hanya dikenakan pada BGT.",
            ),
        ):
            _panel(hasil)


def _kartu_lebar() -> None:
    p = SESI.proyek
    td = p.beban_td
    with k.kartu("Lebar terbeban B", "swap_horiz"), ui.row().classes("w-full items-center gap-3"):
        lebar = (
            ui.number(
                "B",
                value=td.lebar_terbeban_m or p.geometri.lebar_terbeban_m,
                min=0.01,
                max=1000,
                step=0.5,
                suffix="m",
                format="%.2f",
            )
            .props("debounce=500")
            .classes("w-32")
        )
        saklar = ui.switch("Atur sendiri", value=td.lebar_terbeban_m is not None)
        saklar.tooltip(
            f"Bila mati, dipakai lebar terbeban geometri: {p.geometri.lebar_terbeban_m:g} m."
        )
        lebar.set_enabled(saklar.value)

        @k.aman
        def simpan(_e: Any) -> None:
            lebar.set_enabled(saklar.value)
            if not saklar.value:
                lebar.set_value(SESI.proyek.geometri.lebar_terbeban_m)
            nilai = float(lebar.value) if saklar.value and lebar.value else None
            if nilai != SESI.proyek.beban_td.lebar_terbeban_m:
                SESI.perbarui("beban_td", lebar_terbeban_m=nilai)

        saklar.on_value_change(simpan)
        lebar.on_value_change(simpan)


def _tab_truk() -> None:
    def ringkas() -> None:
        k.baris_nilai(
            [
                ("Berat truk", f"{ll.berat_truk_kn():g} kN", "Gambar 26"),
                ("FBD", f"{fbd_truk():.0%}", "tetap untuk truk T (Ps.8.6)"),
                (
                    "Lajur rencana",
                    str(jumlah_lajur_proyek(SESI.proyek)),
                    "dari lebar bersih di halaman Geometri (Tabel 11)",
                ),
                ("Jarak gandar", "5 m + (4 - 9) m", "jarak belakang dipilih yang menentukan"),
                ("Jarak roda", "1,75 m", "arah melintang"),
            ]
        )

    def lajur() -> None:
        ringkas()
        _tabel(ll.rekap_truk_lajur(SESI.proyek)).mark("hitung-tabel-truk")

    with k.kartu("Beban truk T per jumlah lajur", "local_shipping", rujukan="Ps.8.4.3"):
        _panel(lajur)
        ui.label(ll.CATATAN_TRUK).classes("teks-bantu")
    with k.kartu(
        "Beban gandar dan roda",
        "trip_origin",
        rujukan="Ps.8.4.1",
        bantuan="Satu truk, tanpa faktor kepadatan lajur. Bidang kontak satu roda ditulis "
        "melintang × memanjang.",
    ):
        _tabel(ll.rekap_gandar()).mark("hitung-tabel-gandar")


def _tab_rem() -> None:
    def hasil() -> None:
        _tabel(ll.rekap_rem(_hasil())).mark("hitung-tabel-rem")

    with k.kartu(
        "Gaya rem (TB)",
        "do_not_step",
        rujukan="Ps.8.7",
        bantuan="Terbesar dari 25 % berat truk atau 5 % (truk + BTR) per lajur. Bekerja "
        "horizontal memanjang jembatan, 1,8 m di atas permukaan jalan.",
    ):
        with ui.row().classes("w-full items-center gap-3"):
            _lajur(
                "beban_tb",
                "jumlah_lajur_searah",
                jumlah_lajur_rem(SESI.proyek),
                "otomatis setengah, dibulatkan ke atas",
            )
        _panel(hasil)


def _tab_sentrifugal() -> None:
    def hasil() -> None:
        p = SESI.proyek
        if not p.alinemen.segmen:
            ui.label(
                "Alinemen belum diisi: jembatan dianggap lurus dan gaya sentrifugal nol."
            ).classes("teks-sub")
            return
        baris = ll.rekap_sentrifugal(_hasil())
        if baris:
            # R dan C sudah ada di tabel jari-jari per bentang di bawah.
            ringkas = [{n: v for n, v in b.items() if n not in ("R (m)", "C")} for b in baris]
            _tabel(ringkas).mark("hitung-tabel-sentrifugal")
        else:
            ui.label("Tidak ada bentang yang melengkung; gaya sentrifugal nol.").classes("teks-sub")
        ui.label("Jari-jari per bentang").classes("judul-bagian")
        _tabel(ringkas_alinemen(ll.proyek_hitung(p)))

    p = SESI.proyek
    tr = p.beban_tr
    with k.kartu("Alinemen horizontal", "route"):
        with ui.grid(columns="repeat(auto-fill, minmax(220px, 1fr))").classes("w-full gap-3"):
            ui.number(
                "STA awal jembatan (m)",
                value=p.alinemen.sta_awal_jembatan_m,
                step=10,
                format="%.3f",
            ).props("debounce=600").on_value_change(
                k.perbarui("alinemen", "sta_awal_jembatan_m")
            ).tooltip("STA ujung awal jembatan dalam meter, mis. 12+000 = 12000.")
            ui.number(
                "Kecepatan rencana (km/jam)",
                value=tr.kecepatan_kmh,
                min=1,
                max=300,
                step=10,
                format="%.1f",
            ).props("debounce=500").on_value_change(k.perbarui("beban_tr", "kecepatan_kmh"))
            ui.select(
                LABEL_RADIUS_PENENTU, label="Jari-jari penentu", value=tr.radius_penentu
            ).on_value_change(k.perbarui("beban_tr", "radius_penentu"))
            ui.number(
                "Posisi BGT dalam bentang",
                value=p.beban_td.posisi_bgt_rasio,
                min=0,
                max=1,
                step=0.05,
                format="%.2f",
            ).props("debounce=500").on_value_change(
                k.perbarui("beban_td", "posisi_bgt_rasio")
            ).tooltip("Rasio panjang bentang; dipakai bila jari-jari penentu di titik BGT.")
        with ui.row().classes("w-full items-center gap-3"):
            _lajur(
                "beban_tr",
                "jumlah_lajur",
                jumlah_lajur_tr(p),
                "semua lajur, apa pun arah lalu lintasnya",
            )
        isian_alinemen()
    with k.kartu(
        "Gaya sentrifugal (TR)",
        "turn_right",
        rujukan="Ps.8.8",
        bantuan="Bekerja horizontal menjauhi pusat lengkung, 1,8 m di atas permukaan jalan. Satu "
        "TR per lengkung, disebar merata sepanjang lengkung di jembatan.",
    ):
        _panel(hasil)


def _tab_pejalan() -> None:
    def geometri() -> list[tuple[str, str, str]]:
        b = SESI.proyek.geometri.lebar_trotoar_m
        return [
            ("Lebar trotoar", f"{b:g} m", "per sisi, di kedua sisi"),
            ("q_TP", f"{ll.q_pejalan(b):g} kPa", "5 kPa bila trotoar > 0,60 m"),
        ]

    def hasil() -> None:
        baris = ll.rekap_pejalan(SESI.proyek, _hasil())
        if baris:
            _tabel(baris).mark("hitung-tabel-pejalan")
            ui.label(ll.CATATAN_PEJALAN).classes("teks-bantu")
        else:
            ui.label(ll.keterangan_pejalan(SESI.proyek)).classes("teks-sub")

    with k.tata_letak() as (kiri, kanan):
        with kiri:
            _dari_geometri(geometri)
        with kanan, k.kartu("Beban pejalan kaki (TP)", "directions_walk", rujukan="Ps.8.9"):
            _panel(hasil)


def isi() -> None:
    """Isi halaman pada mode "Hitung beban saja"."""
    with ui.row().classes("w-full items-center gap-3"):
        ui.label(ll.CATATAN_NOMINAL).classes("teks-bantu flex-1 min-w-[260px]")
        ui.button("Tabel hasil (CSV)", icon="table_view", on_click=_unduh_csv).props(
            "outline no-caps"
        ).mark("hitung-csv")
        pdf = ui.button("Tabel hasil (PDF)", icon="picture_as_pdf").props("outline no-caps")
        pdf.on_click(lambda: _unduh_pdf(pdf)).mark("hitung-pdf")
    k.tab_halaman(
        k.state_halaman("lalu_lintas_hitung", {}),
        {
            "lajur": ("Lajur D", "view_week", _tab_lajur),
            "truk": ("Truk T", "local_shipping", _tab_truk),
            "rem": ("Rem", "do_not_step", _tab_rem),
            "sentrifugal": ("Sentrifugal", "turn_right", _tab_sentrifugal),
            "pejalan": ("Pejalan kaki", "directions_walk", _tab_pejalan),
        },
    )
    k.panel_rumus(
        ("q_btr", "w_btr", "p_bgt", "fbd", "tt", "tb", "tr", "tp"), "SNI 1725 Ps.8.3 - 8.9"
    )
