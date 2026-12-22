"""Halaman Beban Lalu Lintas: lajur D (BTR + BGT), gaya rem TB, gaya sentrifugal TR."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from core.combos import daftar_pola_proyek
from core.label import (
    LABEL_BENTUK_TB,
    LABEL_MODE_ELEMEN,
    LABEL_RADIUS_PENENTU,
    LABEL_SISI,
    LABEL_SUMBER_PANJANG,
    LABEL_TARGET_TD,
)
from core.loads.alinemen import (
    ARAH_PILIHAN,
    TIPE_PILIHAN,
    FormatAlinemenSalah,
    dari_baris_tabel,
    ke_baris_tabel,
)
from core.loads.alinemen import baca_csv as baca_csv_alinemen
from core.loads.elemen import FormatCSVSalah, baca_csv, ringkas
from core.loads.lane_d import (
    HasilPola,
    elemen_proyek,
    hitung_proyek,
    jumlah_lajur_proyek,
    jumlah_lajur_rem,
    jumlah_lajur_tr,
    panjang_ekuivalen,
    rekap_tb,
    rekap_tr,
    ringkas_alinemen,
)
from core.loads.lane_d import fbd as hitung_fbd
from core.loads.model_mct import FormatMCTSalah, baca_mct, dekode
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI

TIPE_CSV = ("CSV (*.csv)", "Semua berkas (*.*)")
TIPE_MCT = ("MIDAS MCT (*.mct)", "Semua berkas (*.*)")

#: Pilihan halaman ini yang bukan bagian proyek (tidak disimpan ke berkas).


def _st() -> dict[str, Any]:
    """Pilihan tampilan per tab (bukan bagian proyek)."""
    return k.state_halaman("lalu_lintas", {"pakai_tinggi": True})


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


def impor_csv_alinemen(teks: str) -> str:
    segmen = baca_csv_alinemen(teks)
    SESI.perbarui("alinemen", segmen=segmen)
    return f"{len(segmen)} segmen alinemen diimpor."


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


def _aman_impor(judul: str, tipe: tuple[str, ...], accept: str, proses: Any) -> Any:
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
        _tabel_elemen.refresh()
        _tabel_alinemen.refresh()

    return jalankan


def _teks(data: bytes) -> str:
    return data.decode("utf-8-sig")


# ---------------------------------------------------------------------------
# Bagian halaman
# ---------------------------------------------------------------------------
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


@ui.refreshable
def _banding() -> None:
    p = SESI.proyek
    td = p.beban_td
    elemen = elemen_proyek(p)
    if elemen:
        with ui.row().classes("w-full gap-3"):
            k.metrik("Jumlah elemen", str(len(elemen)), ikon="tag")
            k.metrik("ΣL elemen", f"{sum(e.panjang_m for e in elemen):g} m", ikon="straighten")
            k.metrik(
                "Σ bentang (Geometri)", f"{sum(p.geometri.bentang_m):g} m", ikon="architecture"
            )
        ui.label("Panjang bentang: model vs halaman Geometri").classes("text-sm font-medium")
        k.tabel(ringkas(elemen, p.geometri.bentang_m), tinggi="h-44", flex=1)
    elif not td.elemen.nilai:
        ui.label(
            "Tabel panjang elemen belum diimpor dan daftar elemen manual kosong. MCT beban akan "
            "memuat penanda <ISI_DAFTAR_ELEMEN> yang harus diganti manual sebelum impor."
        ).classes("text-sm text-warning")
    else:
        ui.label(
            "Tanpa tabel panjang elemen, seluruh pola memakai daftar elemen yang sama dan BGT "
            "jatuh di setiap elemen. Impor CSV/MCT agar tiap pola membebani bentangnya sendiri."
        ).classes("teks-sub")
    s = (
        ui.select(
            LABEL_SUMBER_PANJANG,
            label="Sumber panjang bentang untuk L (rumus BTR)",
            value=td.sumber_panjang_bentang,
        )
        .classes("w-full max-w-xl")
        .on_value_change(k.perbarui("beban_td", "sumber_panjang_bentang"))
    )
    s.tooltip("Menentukan angka L pada rumus BTR saja; elemen yang dibebani selalu dari tabel.")
    if not elemen:
        s.disable()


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
            ui.number(
                "Jumlah garis girder",
                value=td.jumlah_garis_girder,
                min=1,
                max=50,
                step=1,
                format="%d",
            ).props("debounce=500").on_value_change(
                lambda e: (
                    k.aman(SESI.perbarui)("beban_td", jumlah_garis_girder=int(e.value))
                    if e.value
                    else None
                )
            ).tooltip("Beban dibagi rata ke sejumlah garis ini.")
        with ui.row().classes("w-full items-center gap-4 no-wrap"):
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


def _kartu_identifikasi() -> None:
    td = SESI.proyek.beban_td
    with k.kartu(
        "Identifikasi elemen / node",
        "ads_click",
        bantuan="Dipakai hanya bila tabel panjang elemen kosong. Nama Structure Group masuk ke "
        "field GROUP; "
        "ELEM_LIST selalu berisi nomor elemen.",
    ):
        ui.select(
            LABEL_MODE_ELEMEN, label="Cara menunjuk sasaran beban", value=td.elemen.mode
        ).classes("w-full max-w-xl").on_value_change(
            lambda e: k.aman(SESI.perbarui)(
                "beban_td", elemen={**SESI.proyek.beban_td.elemen.model_dump(), "mode": e.value}
            )
        )

        @k.aman
        def nilai_elemen(e: Any) -> None:
            teks = str(e.value or "")
            nilai = [
                x.strip() for x in teks.replace("\n", ",").replace(" ", ",").split(",") if x.strip()
            ]
            SESI.perbarui(
                "beban_td", elemen={**SESI.proyek.beban_td.elemen.model_dump(), "nilai": nilai}
            )

        ui.textarea(
            "Daftar sasaran",
            value=", ".join(td.elemen.nilai),
            placeholder="GIRDER_S1, GIRDER_S2  atau  101, 102, 103to120",
        ).props("autogrow debounce=700").classes("w-full").on_value_change(nilai_elemen)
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
            _kartu_identifikasi()
        with kanan:
            _kartu_hasil()


def _tab_elemen() -> None:
    td = SESI.proyek.beban_td
    with k.kartu(
        "Tabel panjang elemen model",
        "table_rows",
        bantuan="Impor MCT model (berisi `*NODE`, `*ELEMENT`, `*SECT-PSCVALUE`) atau CSV "
        "panjang elemen (kolom No, Type, L). Dari tabel ini tools tahu elemen milik bentang "
        "mana, sehingga tiap pola "
        "membebani bentangnya sendiri dan BGT jatuh satu kali per bentang. MCT juga memberi tinggi "
        "penampang ujung I / J untuk beban angin trapezoidal.",
    ):
        daftar = (
            ui.input(
                "Daftar elemen dari MCT",
                value=td.daftar_elemen_mct,
                placeholder="mis. 1001to1083 - kosong = semua elemen BEAM",
            )
            .classes("w-full max-w-xl")
            .tooltip(
                "Elemen lantai jembatan, sintaks MIDAS (to / by). Pilar, perletakan, dan "
                "cross beam "
                "sebaiknya tidak ikut."
            )
        )
        with ui.row().classes("gap-2 items-center"):
            ui.button(
                "Impor MCT model",
                icon="upload_file",
                on_click=_aman_impor(
                    "Impor MCT model",
                    TIPE_MCT,
                    ".mct",
                    lambda d: impor_mct_model(
                        d, (daftar.value or "").strip(), _st()["pakai_tinggi"]
                    ),
                ),
            ).props("unelevated no-caps color=primary")
            ui.button(
                "Impor CSV panjang elemen",
                icon="upload_file",
                on_click=_aman_impor(
                    "Impor panjang elemen",
                    TIPE_CSV,
                    ".csv",
                    lambda d: (impor_csv_elemen(_teks(d)), []),
                ),
            ).props("outline no-caps")

            @k.aman
            def kosongkan() -> None:
                SESI.perbarui("beban_td", elemen_model=[])
                _tabel_elemen.refresh()

            ui.button("Kosongkan tabel", icon="delete_sweep", on_click=kosongkan).props(
                "flat no-caps color=negative"
            )
        ui.checkbox("Pakai tinggi penampang MCT untuk beban angin").bind_value(
            _st(), "pakai_tinggi"
        ).tooltip(
            "Bila MCT memuat tinggi penampang, sumber tinggi bidang angin diset 'dari penampang' "
            "sehingga EWS ditulis trapezoidal per elemen."
        )
        _tabel_elemen()
        _banding()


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

    for fungsi in (_banding.refresh, _hasil.refresh, _tb_hasil.refresh, _tr_hasil.refresh):
        SESI.dengar(fungsi)


def halaman() -> None:
    k.judul_halaman(
        "Beban Lalu Lintas",
        'Lajur "D" (BTR + BGT), gaya rem TB, dan gaya sentrifugal TR',
        "local_shipping",
    )
    if not SESI.proyek.aktif("TD"):
        _nonaktif("TD", ui.navigate.reload)
        return
    tanda = k.tab_halaman(
        _st(),
        {
            "lajur": ("Beban lajur D", "view_week", _tab_lajur),
            "elemen": ("Elemen model", "table_rows", _tab_elemen),
            "rem": ("Gaya rem", "do_not_step", _tab_rem),
            "sentrifugal": ("Gaya sentrifugal", "turn_right", _tab_sentrifugal),
        },
    )
    k.panel_rumus(("q_btr", "w_btr", "p_bgt", "fbd", "tb", "tr"), "SNI 1725 Ps.8.3 - 8.8")

    def tandai() -> None:
        # Tanpa tabel elemen maupun daftar manual, MCT beban belum bisa diimpor.
        p = SESI.proyek
        tanda["elemen"].set_visibility(not elemen_proyek(p) and not p.beban_td.elemen.nilai)

    tandai()
    SESI.dengar_untuk(tanda["elemen"], tandai)
    for fungsi in (_banding.refresh, _hasil.refresh, _tb_hasil.refresh, _tr_hasil.refresh):
        SESI.dengar(fungsi)
