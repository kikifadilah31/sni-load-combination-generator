"""Mode "Hitung beban + MIDAS": beban lajur D, rem, dan sentrifugal ditulis ke elemen model."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from core.combos import daftar_pola_proyek
from core.label import (
    LABEL_BENTUK_TB,
    LABEL_RADIUS_PENENTU,
    LABEL_SISI,
    LABEL_SUMBER_PANJANG,
    LABEL_TARGET_TD,
)
from core.loads.lane_d import (
    HasilPola,
    hitung_proyek,
    jumlah_lajur_rem,
    jumlah_lajur_tr,
    panjang_ekuivalen,
    rekap_tb,
    rekap_tr,
    ringkas_alinemen,
)
from core.loads.lane_d import fbd as hitung_fbd
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.halaman.lalu_lintas.bersama import (
    _lajur,
    isian_alinemen,
)
from ui_nicegui.halaman.model import baris_model
from ui_nicegui.state import SESI


def _st() -> dict[str, Any]:
    """Pilihan tampilan per tab (bukan bagian proyek)."""
    return k.state_halaman("lalu_lintas", {})


def _hasil_pola() -> list[HasilPola]:
    p = SESI.proyek
    return hitung_proyek(p, daftar_pola_proyek(p))


def baris_hasil(hasil: list[HasilPola]) -> list[dict[str, Any]]:
    return [
        {
            "Pola": h.pola,
            "Bentang terbeban": " ".join(str(b) for b in h.bentang_terbeban),
            "L (m)": h.l_terbeban_m,
            "q (kPa)": round(h.q_kpa, 4),
            "FBD": f"{h.fbd:.0%}",
            "w_BTR (kN/m)": round(h.w_btr_kn_per_m, 4),
            "P_BGT (kN)": round(h.p_bgt_kn, 4),
            "w per garis": round(h.w_btr_per_garis, 4),
            "P per garis": round(h.p_bgt_per_garis, 4),
            "Elemen BTR": f"{len(h.elemen_btr)} elemen" if h.elemen_btr else "daftar manual",
            "Elemen BGT": " ".join(str(e) for _b, e, _r in h.titik_bgt) if h.titik_bgt else "-",
        }
        for h in hasil
    ]


def _nonaktif(kode: str, segarkan: Callable[[], Any]) -> None:
    @k.aman
    def nyalakan() -> None:
        SESI.ubah(lambda p: setattr(p.load_cases[kode], "aktif", True))
        segarkan()

    k.ajakan_aktif(f"Tipe beban {kode} sedang nonaktif.", f"Aktifkan {kode}", nyalakan)


# ---------------------------------------------------------------------------
# Bagian halaman
# ---------------------------------------------------------------------------
@ui.refreshable
def _hasil() -> None:
    p = SESI.proyek
    td = p.beban_td
    le = panjang_ekuivalen(p.geometri.bentang_m, p.geometri.tipe)
    k.baris_nilai(
        [
            ("L_E", f"{le:.2f} m", "Panjang bentang ekuivalen"),
            ("FBD", f"{hitung_fbd(le):.0%}", "Faktor beban dinamis, hanya untuk BGT"),
            (
                "B",
                f"{td.lebar_terbeban_m or p.geometri.lebar_terbeban_m:g} m",
                "Lebar terbeban yang dipakai",
            ),
            ("Garis girder", str(td.jumlah_garis_girder), "Beban dibagi rata ke garis ini"),
        ]
    )
    try:
        hasil = _hasil_pola()
    except ValueError as exc:
        ui.label(str(exc)).classes("text-negative")
        return
    baris = baris_hasil(hasil)
    k.tabel(baris, tinggi="h-72")

    async def unduh() -> None:
        if not baris:
            return
        kolom = list(baris[0])
        teks = "\n".join([";".join(kolom), *(";".join(str(b[c]) for c in kolom) for b in baris)])
        await shell.simpan_bytes(f"beban_D_{SESI.proyek.hash8}.csv", (teks + "\n").encode("utf-8"))

    ui.button("Simpan tabel (CSV)", icon="download", on_click=unduh).props("outline no-caps")


@ui.refreshable
def _tb() -> None:
    p = SESI.proyek
    if not p.aktif("TB"):
        _nonaktif("TB", _tb.refresh)
        return
    tb = p.beban_tb
    with ui.row().classes("w-full gap-3 items-end"):
        ui.select(LABEL_BENTUK_TB, label="Bentuk beban", value=tb.bentuk).classes(
            "w-72"
        ).on_value_change(k.perbarui("beban_tb", "bentuk"))
        ui.number(
            "Eksentrisitas (m)", value=tb.eksentrisitas_m, min=0, max=20, step=0.1, format="%.3f"
        ).props("debounce=500").classes("w-44").on_value_change(
            k.perbarui("beban_tb", "eksentrisitas_m")
        ).tooltip(
            "Lengan gaya di atas sumbu elemen (LZ). Pasal 8.7: 1,8 m di atas permukaan jalan."
        )
        _lajur(
            "beban_tb",
            "jumlah_lajur_searah",
            jumlah_lajur_rem(p),
            "otomatis setengah, dibulatkan ke atas",
        )
    _tb_hasil()


@ui.refreshable
def _tb_hasil() -> None:
    p = SESI.proyek
    if p.aktif("TB"):
        k.tabel(rekap_tb(_hasil_pola(), p.beban_tb.bentuk), tinggi="h-60")


@ui.refreshable
def _tr_hasil() -> None:
    p = SESI.proyek
    if not p.alinemen.segmen:
        ui.label(
            "Alinemen belum diisi: jembatan dianggap lurus dan gaya sentrifugal tidak ditulis. "
            "Isi tabel atau impor CSV bila jembatan melengkung."
        ).classes("teks-sub")
        return
    ui.label("Jari-jari per bentang").classes("text-sm font-medium")
    k.tabel(ringkas_alinemen(p), tinggi="h-40")
    ui.label("Gaya sentrifugal per pola").classes("text-sm font-medium")
    baris = rekap_tr(_hasil_pola(), p.beban_tr.bentuk)
    if baris:
        k.tabel(baris, tinggi="h-56")
    else:
        ui.label("Tidak ada bentang melengkung yang menerima beban lajur.").classes("teks-sub")


@ui.refreshable
def _tr() -> None:
    p = SESI.proyek
    if not p.aktif("TR"):
        _nonaktif("TR", _tr.refresh)
        return
    tr = p.beban_tr
    with ui.grid(columns="repeat(auto-fill, minmax(240px, 1fr))").classes("w-full gap-3"):
        ui.number(
            "STA awal jembatan (m)", value=p.alinemen.sta_awal_jembatan_m, step=10, format="%.3f"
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
        ui.select(LABEL_BENTUK_TB, label="Bentuk beban", value=tr.bentuk).on_value_change(
            k.perbarui("beban_tr", "bentuk")
        )
        ui.select(
            LABEL_RADIUS_PENENTU, label="Jari-jari penentu", value=tr.radius_penentu
        ).on_value_change(k.perbarui("beban_tr", "radius_penentu")).tooltip(
            "Satu truk menempati satu titik, jadi satu jari-jari harus dipilih per bentang."
        )
        ui.select(LABEL_SISI, label="Sumbu y lokal elemen", value=tr.sumbu_y_lokal).on_value_change(
            k.perbarui("beban_tr", "sumbu_y_lokal")
        ).tooltip("Sisi sumbu y lokal terhadap arah STA bertambah; gaya menjauhi pusat lengkung.")
        ui.number(
            "Eksentrisitas (m)", value=tr.eksentrisitas_m, min=0, max=20, step=0.1, format="%.3f"
        ).props("debounce=500").on_value_change(k.perbarui("beban_tr", "eksentrisitas_m"))
    with ui.row().classes("items-center gap-3"):
        _lajur(
            "beban_tr",
            "jumlah_lajur",
            jumlah_lajur_tr(p),
            "semua lajur, apa pun arah lalu lintasnya",
        )

    ui.label("Alinemen horizontal").classes("text-sm font-medium mt-2")
    isian_alinemen()
    _tr_hasil()


def _kartu_target() -> None:
    p = SESI.proyek
    td = p.beban_td
    with k.kartu("Target penerapan", "my_location"):
        with ui.grid(columns=1).classes("w-full gap-3"):
            ui.select(
                LABEL_TARGET_TD, label="Bentuk beban di MIDAS", value=td.target
            ).on_value_change(k.perbarui("beban_td", "target"))
            ui.input("Arah beban", value=td.arah).props("debounce=600").on_value_change(
                k.perbarui("beban_td", "arah")
            ).tooltip("mis. GZ untuk global sumbu Z")
            sumber = ui.select(
                LABEL_SUMBER_PANJANG,
                label="Sumber panjang bentang untuk L (rumus BTR)",
                value=td.sumber_panjang_bentang,
            ).on_value_change(k.perbarui("beban_td", "sumber_panjang_bentang"))
            sumber.tooltip(
                "Menentukan angka L pada rumus BTR saja; elemen yang dibebani selalu dari tabel."
            )
            sumber.set_enabled(bool(td.elemen_model))
        with ui.row().classes("w-full items-center gap-4 no-wrap mt-4"):
            ui.label("Posisi BGT").classes("text-sm whitespace-nowrap").tooltip(
                "Rasio terhadap panjang bentang"
            )
            ui.slider(min=0, max=1, step=0.05, value=td.posisi_bgt_rasio).props(
                "label-always"
            ).classes("flex-1 max-w-md").on(
                "change",
                lambda e: k.aman(SESI.perbarui)("beban_td", posisi_bgt_rasio=float(e.args)),
            )
        with ui.row().classes("items-center gap-3"):
            lebar = (
                ui.number(
                    "Lebar khusus (m)",
                    value=td.lebar_terbeban_m or p.geometri.lebar_terbeban_m,
                    min=0.01,
                    max=1000,
                    step=0.5,
                    format="%.2f",
                )
                .props("debounce=500")
                .classes("w-40")
            )

            @k.aman
            def pakai(e: Any) -> None:
                SESI.perbarui("beban_td", lebar_terbeban_m=float(lebar.value) if e.value else None)
                lebar.set_enabled(bool(e.value))

            sw = ui.switch("Atur lebar terbeban sendiri", value=td.lebar_terbeban_m is not None)
            sw.on_value_change(pakai).tooltip(
                f"Bila mati, dipakai lebar terbeban geometri: {p.geometri.lebar_terbeban_m:g} m."
            )
            lebar.on_value_change(
                lambda e: (
                    k.aman(SESI.perbarui)("beban_td", lebar_terbeban_m=float(e.value))
                    if sw.value and e.value
                    else None
                )
            )
            lebar.set_enabled(td.lebar_terbeban_m is not None)
        ui.switch(
            "BGT kedua untuk momen negatif",
            value=td.bgt_kedua_untuk_momen_negatif,
        ).on_value_change(k.perbarui("beban_td", "bgt_kedua_untuk_momen_negatif")).tooltip(
            "Pasal 8.3.1. Ditulis sebagai baris contoh yang dikomentari; posisi kritis ditentukan "
            "perencana (OQ-7)."
        )


def _kartu_hasil() -> None:
    with k.kartu(
        "Hasil hitung per pola",
        "calculate",
        rujukan="Ps.8.3",
        bantuan=(
            "Beban riil, bukan beban satuan. Intensitas dihitung ulang per pola karena L pada "
            "rumus BTR adalah total panjang bentang yang terbeban pada pola itu."
        ),
    ):
        _hasil()


def _tab_lajur() -> None:
    with k.tata_letak() as (kiri, kanan):
        with kiri:
            _kartu_target()
        with kanan:
            _kartu_hasil()


def _tab_rem() -> None:
    with k.kartu(
        "Gaya rem (TB)",
        "do_not_step",
        rujukan="Ps.8.7",
        bantuan="Dihitung per pola: bentang yang menerima BTR dan BGT juga menerima gaya rem. Arah "
        "longitudinal (x lokal elemen), bekerja 1,8 m di atas permukaan jalan.",
    ):
        _tb()


def _tab_sentrifugal() -> None:
    with k.kartu(
        "Gaya sentrifugal (TR) dan alinemen horizontal",
        "turn_right",
        rujukan="Ps.8.8",
        bantuan="C = f v² / (g R) × berat truk 500 kN per lajur. Jari-jari ditentukan dari "
        "alinemen per STA; gaya diterapkan di setiap bentang yang menerima BTR dan BGT, "
        "tegak lurus "
        "sumbu jembatan, 1,8 m di atas permukaan jalan.",
    ):
        _tr()


def isi() -> None:
    """Isi halaman pada mode "Hitung beban + MIDAS"."""
    if not SESI.proyek.aktif("TD"):
        _nonaktif("TD", ui.navigate.reload)
        return
    baris_model()
    k.tab_halaman(
        _st(),
        {
            "lajur": ("Beban lajur D", "view_week", _tab_lajur),
            "rem": ("Gaya rem", "do_not_step", _tab_rem),
            "sentrifugal": ("Gaya sentrifugal", "turn_right", _tab_sentrifugal),
        },
    )
    k.panel_rumus(("q_btr", "w_btr", "p_bgt", "fbd", "tb", "tr"), "SNI 1725 Ps.8.3 - 8.8")
    for fungsi in (_hasil.refresh, _tb_hasil.refresh, _tr_hasil.refresh):
        SESI.dengar(fungsi)
