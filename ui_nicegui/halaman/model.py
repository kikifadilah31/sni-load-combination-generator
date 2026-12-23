"""Halaman Model MIDAS: elemen model yang dipakai beban lalu lintas dan beban angin.

Datanya disimpan di ``beban_td`` (tabel elemen, daftar manual, garis girder); halaman ini
hanya tampil pada mode "Hitung beban + MIDAS".
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from core.label import LABEL_MODE_ELEMEN
from core.loads.elemen import baca_csv, ringkas
from core.loads.lane_d import elemen_proyek
from core.loads.model_mct import baca_mct, dekode
from core.model_midas import Pemakai, bertinggi, nomor_manual, pemakai_model, ringkas_model
from ui_nicegui import komponen as k
from ui_nicegui.halaman.impor import TIPE_CSV, aman_impor, teks_csv
from ui_nicegui.state import SESI

TIPE_MCT = ("MIDAS MCT (*.mct)", "Semua berkas (*.*)")

#: Rute dan tab tempat setiap beban diatur.
TUJUAN = {
    "TD": ("/lalu-lintas", "lajur"),
    "TB": ("/lalu-lintas", "rem"),
    "TR": ("/lalu-lintas", "sentrifugal"),
    "EWS": ("/angin", ""),
    "EWK": ("/angin", ""),
    "EWL": ("/angin", ""),
}
IKON_KEADAAN = {
    "siap": ("check_circle", "positive"),
    "perhatian": ("error", "warning"),
    "nonaktif": ("radio_button_unchecked", "grey"),
}


def _st() -> dict[str, Any]:
    """Pilihan tampilan per tab (bukan bagian proyek)."""
    return k.state_halaman("model", {"pakai_tinggi": True})


# ---------------------------------------------------------------------------
# Impor (fungsi murni terhadap SESI - dipakai tombol dan uji)
# ---------------------------------------------------------------------------
def impor_csv_elemen(teks: str) -> str:
    """Impor tabel panjang elemen dari CSV (kolom No, Type, L)."""
    elemen = baca_csv(teks)
    SESI.perbarui("beban_td", elemen_model=elemen)
    return f"{len(elemen)} elemen diimpor, total {sum(e.panjang_m for e in elemen):g} m."


def impor_mct_model(data: bytes, daftar: str, pakai_tinggi: bool) -> tuple[str, list[str]]:
    """Impor elemen, panjang, dan tinggi penampang dari MCT model.

    Mengembalikan pesan sukses dan daftar peringatan dari pembaca MCT.
    """
    hasil = baca_mct(dekode(data), daftar)
    SESI.perbarui("beban_td", elemen_model=hasil.elemen, daftar_elemen_mct=daftar)
    ke_penampang = pakai_tinggi and hasil.bertinggi > 0
    if ke_penampang:
        SESI.perbarui("beban_angin", sumber_tinggi="penampang")
    pesan = (
        f"{len(hasil.elemen)} elemen diimpor dari MCT, total "
        f"{sum(e.panjang_m for e in hasil.elemen):g} m; {hasil.bertinggi} elemen dengan "
        "tinggi penampang."
    )
    if ke_penampang:
        pesan += (
            " Beban angin kini memakai tinggi penampang - isi tinggi tambahan "
            "barrier/railing di halaman Beban Angin."
        )
    return pesan, list(hasil.peringatan)


@ui.refreshable
def _tabel_elemen() -> None:
    elemen = elemen_proyek(SESI.proyek)
    if not SESI.proyek.beban_td.elemen_model:
        ui.label("Tabel elemen belum diimpor.").classes("teks-sub")
        return
    baris = [
        {
            "No": e.id,
            "Type": e.tipe,
            "L (m)": e.panjang_m,
            "Section": "" if e.penampang is None else e.penampang,
            "H_I (m)": "" if e.tinggi_i_m is None else round(e.tinggi_i_m, 4),
            "H_J (m)": "" if e.tinggi_j_m is None else round(e.tinggi_j_m, 4),
            "Bentang": e.bentang or 0,
        }
        for e in elemen
    ]

    @k.aman
    def simpan(rows: list[dict[str, Any]]) -> None:
        peta = {
            int(r["No"]): (int(r["Bentang"]) if float(r.get("Bentang") or 0) > 0 else None)
            for r in rows
        }
        model = SESI.proyek.beban_td.elemen_model
        SESI.perbarui(
            "beban_td",
            elemen_model=[
                e.model_copy(update={"bentang": peta.get(e.id, e.bentang)}) for e in model
            ],
        )

    tetap = {"editable": False}
    k.tabel_edit(
        [
            {"field": "No", **tetap, "width": 90},
            {"field": "Type", **tetap, "width": 90},
            {"field": "L (m)", **tetap, "width": 100},
            {"field": "Section", **tetap, "width": 100},
            {"field": "H_I (m)", **tetap, "width": 100},
            {"field": "H_J (m)", **tetap, "width": 100},
            {
                "field": "Bentang",
                "cellDataType": "number",
                "width": 110,
                "headerTooltip": "Koreksi bila pembagian otomatis meleset. 0 = otomatis.",
            },
        ],
        baris,
        simpan,
        tinggi="h-64",
    )

    @k.aman
    def kosongkan() -> None:
        SESI.perbarui("beban_td", elemen_model=[])
        _tabel_elemen.refresh()

    ui.button("Kosongkan tabel", icon="delete_sweep", on_click=kosongkan).props(
        "flat no-caps color=negative"
    )


def baris_model() -> None:
    """Ringkasan model satu baris untuk halaman beban, dengan tombol ke halaman ini."""
    ringkas_teks = ringkas_model(SESI.proyek)
    with (
        ui.card().classes("kartu w-full px-5 py-3").props("flat").mark("ringkas-model"),
        ui.row().classes("w-full items-center gap-3 no-wrap"),
    ):
        ui.icon("hub", size="sm").classes("text-primary" if ringkas_teks else "text-warning")
        ui.label(
            f"Model MIDAS: {ringkas_teks}"
            if ringkas_teks
            else "Elemen model belum ada, jadi beban belum tahu ditulis ke elemen mana."
        ).classes("text-sm flex-1 min-w-0")
        ui.button("Buka Model MIDAS", on_click=lambda: ui.navigate.to("/model")).props(
            "outline no-caps color=primary"
        ).classes("rounded-lg shrink-0")


def _buka_beban(kode: str) -> None:
    rute, tab = TUJUAN[kode]
    if tab:
        k.state_halaman("lalu_lintas", {})["tab"] = tab
    ui.navigate.to(rute)


def _baris_pemakai(b: Pemakai) -> None:
    ikon, warna = IKON_KEADAAN[b.keadaan]
    redup = " redup" if b.keadaan == "nonaktif" else ""
    with ui.row().classes("w-full items-center gap-3 no-wrap").mark(f"pemakai-{b.kode}"):
        ui.icon(ikon, color=warna, size="xs").classes("shrink-0")
        ui.label(b.kode).classes("font-mono font-semibold text-primary w-10 shrink-0" + redup)
        with ui.column().classes("gap-0 flex-1 min-w-0" + redup):
            ui.label(f"{b.nama}: {b.data}").classes("text-sm")
            ui.label(b.keterangan).classes("teks-bantu")
        ui.button("Buka", on_click=lambda: _buka_beban(b.kode)).props(
            f'flat dense no-caps color=primary aria-label="Buka halaman {b.nama}"'
        ).classes("shrink-0")


@ui.refreshable
def _pemakai() -> None:
    for b in pemakai_model(SESI.proyek):
        _baris_pemakai(b)


@ui.refreshable
def _banding() -> None:
    p = SESI.proyek
    elemen = elemen_proyek(p)
    if not elemen:
        ui.label(
            "Dengan daftar manual, seluruh pola membebani elemen yang sama dan BGT jatuh di "
            "setiap elemen. Impor tabel agar tiap pola membebani bentangnya sendiri."
            if nomor_manual(p)
            else "Tanpa elemen, MCT beban memuat penanda <ISI_DAFTAR_ELEMEN> yang harus diganti "
            "sebelum diimpor ke MIDAS."
        ).classes("teks-sub")
        return
    k.baris_nilai(
        [
            ("Elemen", str(len(elemen)), ""),
            ("Panjang model", f"{round(sum(e.panjang_m for e in elemen), 3):g} m", ""),
            ("Geometri", f"{sum(p.geometri.bentang_m):g} m", "Jumlah bentang di halaman Geometri"),
            ("Tinggi penampang", "tersedia" if bertinggi(p) else "tidak ada", "Untuk beban angin"),
        ]
    )
    k.tabel(ringkas(elemen, p.geometri.bentang_m), tinggi="h-44", flex=1)


def _kartu_impor() -> None:
    td = SESI.proyek.beban_td
    with k.kartu(
        "Impor elemen model",
        "upload_file",
        bantuan="MCT model berisi `*NODE`, `*ELEMENT`, dan `*SECT-PSCVALUE`, dan memberi juga "
        "tinggi penampang ujung I / J untuk beban angin. CSV berisi kolom No, Type, L.",
    ):
        daftar = (
            ui.input(
                "Daftar elemen lantai",
                value=td.daftar_elemen_mct,
                placeholder="mis. 1001to1083; kosong = semua elemen BEAM",
            )
            .classes("w-full")
            .tooltip(
                "Sintaks MIDAS (to / by), dipakai saat mengimpor MCT. Pilar, perletakan, dan "
                "cross beam sebaiknya tidak ikut."
            )
        )
        ui.checkbox("Pakai tinggi penampang untuk beban angin").bind_value(
            _st(), "pakai_tinggi"
        ).tooltip(
            "Bila MCT memuat tinggi penampang, sumber tinggi bidang angin diset 'dari penampang' "
            "sehingga EWS ditulis trapezoidal per elemen."
        )
        with ui.row().classes("gap-2 items-center"):
            ui.button(
                "Impor MCT",
                icon="upload_file",
                on_click=aman_impor(
                    "Impor MCT model",
                    TIPE_MCT,
                    ".mct",
                    lambda d: impor_mct_model(
                        d, (daftar.value or "").strip(), _st()["pakai_tinggi"]
                    ),
                    _tabel_elemen.refresh,
                ),
            ).props("unelevated no-caps color=primary").mark("impor-mct")
            ui.button(
                "Impor CSV",
                icon="upload_file",
                on_click=aman_impor(
                    "Impor panjang elemen",
                    TIPE_CSV,
                    ".csv",
                    lambda d: (impor_csv_elemen(teks_csv(d)), []),
                    _tabel_elemen.refresh,
                ),
            ).props("outline no-caps").mark("impor-csv")


def _kartu_girder() -> None:
    with k.kartu("Garis girder", "view_column"):
        ui.number(
            "Jumlah garis girder",
            value=SESI.proyek.beban_td.jumlah_garis_girder,
            min=1,
            max=50,
            step=1,
            format="%d",
        ).props("debounce=500").classes("w-full").on_value_change(
            lambda e: (
                k.aman(SESI.perbarui)("beban_td", jumlah_garis_girder=int(e.value))
                if e.value
                else None
            )
        )
        ui.label("Beban lalu lintas dan angin dibagi rata ke garis-garis ini.").classes(
            "teks-bantu"
        )


def _kartu_manual() -> None:
    td = SESI.proyek.beban_td

    @k.aman
    def simpan(**nilai: Any) -> None:
        SESI.perbarui("beban_td", elemen={**SESI.proyek.beban_td.elemen.model_dump(), **nilai})

    def isi_daftar(e: Any) -> None:
        teks = str(e.value or "").replace("\n", ",").replace(" ", ",")
        simpan(nilai=[x.strip() for x in teks.split(",") if x.strip()])

    with k.kartu(
        "Tanpa tabel elemen",
        "ads_click",
        bantuan="Nomor elemen dipakai hanya bila tabel elemen kosong. Nama Structure Group "
        "ditulis ke field GROUP; nomor elemennya tetap harus ada.",
    ):
        ui.select(
            LABEL_MODE_ELEMEN, label="Cara menunjuk sasaran beban", value=td.elemen.mode
        ).classes("w-full").on_value_change(lambda e: simpan(mode=e.value))
        ui.textarea(
            "Daftar sasaran",
            value=", ".join(td.elemen.nilai),
            placeholder="101, 102, 103to120  atau  GIRDER_S1",
        ).props("autogrow debounce=700").classes("w-full").on_value_change(isi_daftar)


def _tawarkan_mode_midas() -> None:
    @k.aman
    def ganti() -> None:
        SESI.ubah(lambda p: setattr(p, "mode", "midas"))
        ui.navigate.reload()

    k.ajakan_aktif(
        "Proyek ini memakai mode Hitung beban saja, jadi elemen model tidak dipakai. Isian yang "
        "sudah ada tetap tersimpan.",
        "Ganti ke Hitung beban + MIDAS",
        ganti,
    )


def halaman() -> None:
    k.judul_halaman(
        "Model MIDAS",
        "Elemen model tempat beban lalu lintas dan angin ditulis",
        "hub",
    )
    if SESI.hanya_hitung:
        _tawarkan_mode_midas()
        return
    with k.tata_letak() as (kiri, kanan):
        with kiri:
            _kartu_impor()
            _kartu_girder()
            _kartu_manual()
        with kanan:
            with k.kartu("Dipakai oleh", "share"):
                _pemakai()
            with k.kartu("Panjang model dan Geometri", "straighten"):
                _banding()
            with k.kartu("Tabel elemen", "table_rows"):
                _tabel_elemen()
    segarkan: tuple[Callable[[], Any], ...] = (_pemakai.refresh, _banding.refresh)
    for fungsi in segarkan:
        SESI.dengar(fungsi)
