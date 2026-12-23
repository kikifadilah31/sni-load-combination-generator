"""Halaman Gempa: arah, target desain, respons spektra SNI 2833, gempa saat konstruksi."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from core import sni_data
from core.label import LABEL_MODE_GEMPA
from core.loadcases import nama_lc_gempa, nama_rs_vertikal
from core.loads.spektrum import KelasSitusSpesifik, parameter_spektrum
from core.models import Gempa as GempaModel
from core.naming import sanitasi_nama
from core.seismic import jumlah_varian
from report.lembar_gempa import KODE_GEMPA, sumber_lembar_gempa
from report.pdf import buat_pdf_beban_gempa
from ui_nicegui import grafik, shell
from ui_nicegui import komponen as k
from ui_nicegui.halaman.lembar import baris_unduh
from ui_nicegui.state import SESI


def _nyalakan(kode: str) -> Any:
    @k.aman
    def tulis(e: Any) -> None:
        def ubah(p: Any) -> None:
            p.load_cases[kode].aktif = bool(e.value)
            if kode == "EQK" and not e.value:
                p.load_cases["EQKZ"].aktif = False

        SESI.ubah(ubah)

    return tulis


def _ubah_spektrum(field: str, konversi: Callable[[Any], Any] | None = None) -> Any:
    @k.aman
    def tulis(e: Any) -> None:
        if e.value is None or e.value == "":
            return
        nilai = konversi(e.value) if konversi else e.value
        g = SESI.proyek.gempa
        SESI.perbarui("gempa", spektrum={**g.spektrum.model_dump(), field: nilai})

    return tulis


@ui.refreshable
def _ringkasan_arah() -> None:
    g = SESI.proyek.gempa
    n = jumlah_varian(g)
    with ui.row().classes("w-full gap-3"):
        k.metrik(
            "Sudut serang",
            str(len(g.sudut_deg)),
            ", ".join(f"{s:g}°" for s in g.sudut_deg),
            "explore",
        )
        k.metrik("Varian per target", str(n), "arah x tanda", "call_split")
        k.metrik("Target aktif", str(len(g.target_aktif)), "", "my_location")
        k.metrik(
            "Kombinasi gempa", str(n * len(g.target_aktif)), "per kombinasi dasar", "functions"
        )


@ui.refreshable
def _spektrum() -> None:
    p = SESI.proyek
    sp = p.gempa.spektrum
    if not sp.aktif:
        ui.label(
            "Nyalakan respons spektra untuk melihat kurvanya."
            if SESI.hanya_hitung
            else "Nyalakan respons spektra untuk melihat kurvanya dan menulis fungsinya ke MIDAS."
        ).classes("teks-sub")
        return
    try:
        par = parameter_spektrum(sp)
    except KelasSitusSpesifik as exc:
        ui.label(str(exc)).classes("text-negative text-sm")
        return
    k.baris_nilai(
        [
            ("A_s", f"{par.a_s:.4f} g", f"F_PGA = {par.f_pga:.3f}"),
            ("S_DS", f"{par.s_ds:.4f} g", f"F_a = {par.f_a:.3f}"),
            ("S_D1", f"{par.s_d1:.4f} g", f"F_v = {par.f_v:.3f}"),
            ("T_0", f"{par.t_0:.3f} s", ""),
            ("T_s", f"{par.t_s:.3f} s", ""),
            ("Zona gempa", str(par.zona), "Tabel 5"),
        ]
    )
    if not (sp.pga and sp.ss and sp.s1):
        ui.label("PGA, Ss, atau S1 masih 0: isi dari peta gempa SNI 2833.").classes(
            "text-warning text-sm"
        )
        return
    ui.echart(
        grafik.opsi_spektrum(
            sp,
            konstruksi=p.aktif("EQK"),
            vertikal=p.aktif("EQKZ"),
            gelap=shell.gelap(),
        )
    ).classes("w-full h-96")


def _tabel_target() -> None:
    def baris() -> list[dict[str, Any]]:
        return [
            {
                "aktif": t.aktif,
                "nama": t.nama,
                "R": t.R,
                "rasio_khusus": t.rasio_ortogonal_khusus,
                "pengali_r": t.pengali_r_konstruksi,
                "permanen": ", ".join(t.load_case_permanen),
                "asd": t.untuk_asd,
                "deskripsi": t.deskripsi,
            }
            for t in SESI.proyek.gempa.target
        ]

    def ke_model(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "aktif": bool(r["aktif"]),
                "nama": str(r["nama"]).strip() or "BARU",
                "R": float(r["R"]),
                "rasio_ortogonal_khusus": (
                    None if r["rasio_khusus"] in (None, "", 0) else float(r["rasio_khusus"])
                ),
                "pengali_r_konstruksi": float(r["pengali_r"] or 1.0),
                "load_case_permanen": [
                    x.strip() for x in str(r["permanen"]).split(",") if x.strip()
                ],
                "untuk_asd": bool(r["asd"]),
                "deskripsi": str(r["deskripsi"] or ""),
            }
            for r in rows
        ]

    data = baris()
    grid = ui.aggrid(
        {
            "columnDefs": [
                {
                    "field": "aktif",
                    "headerName": "Aktif",
                    "editable": True,
                    "width": 80,
                    "cellDataType": "boolean",
                },
                {"field": "nama", "headerName": "Target", "editable": True, "width": 110},
                {
                    "field": "R",
                    "headerName": "R",
                    "editable": True,
                    "width": 80,
                    "cellDataType": "number",
                },
                {
                    "field": "rasio_khusus",
                    "headerName": "Rasio khusus",
                    "editable": True,
                    "width": 120,
                    "cellDataType": "number",
                },
                {
                    "field": "pengali_r",
                    "headerName": "Pengali R konstr.",
                    "editable": True,
                    "width": 140,
                    "cellDataType": "number",
                },
                {"field": "permanen", "headerName": "Beban permanen", "editable": True, "flex": 1},
                {
                    "field": "asd",
                    "headerName": "Fondasi (ASD)",
                    "headerTooltip": "Target fondasi: hanya target ini yang ikut kombinasi ASD_EQ",
                    "editable": True,
                    "width": 125,
                    "cellDataType": "boolean",
                },
                {"field": "deskripsi", "headerName": "Deskripsi", "editable": True, "flex": 1},
            ],
            "rowData": data,
            "stopEditingWhenCellsLoseFocus": True,
            "singleClickEdit": True,
        },
        auto_size_columns=False,
    ).classes("w-full h-56")

    @k.aman
    def berubah(e: Any) -> None:
        i = int(e.args["rowIndex"])
        data[i] = {**data[i], **e.args["data"]}
        try:
            SESI.perbarui("gempa", target=ke_model(data))
        except (TypeError, ValueError) as exc:
            ui.notify(f"Nilai ditolak - {exc}", type="negative")

    grid.on("cellValueChanged", berubah)

    @k.aman
    def tambah() -> None:
        data.append(
            {
                "aktif": True,
                "nama": "BARU",
                "R": 1.0,
                "rasio_khusus": None,
                "pengali_r": 1.0,
                "permanen": "MS, MA",
                "asd": False,
                "deskripsi": "",
            }
        )
        SESI.perbarui("gempa", target=ke_model(data))
        grid.options["rowData"] = data
        grid.update()

    async def hapus() -> None:
        dipilih = await grid.get_selected_row()
        if not dipilih:
            ui.notify("Pilih baris target dulu (klik barisnya)", type="warning")
            return
        if len(data) <= 1:
            ui.notify("Minimal satu target", type="warning")
            return
        data[:] = [r for r in data if r["nama"] != dipilih["nama"]]
        k.aman(lambda: SESI.perbarui("gempa", target=ke_model(data)))()
        grid.options["rowData"] = data
        grid.update()

    grid.options["rowSelection"] = {
        "mode": "singleRow",
        "checkboxes": False,
        "enableClickSelection": True,
    }
    with ui.row().classes("gap-2"):
        ui.button("Target", icon="add", on_click=tambah).props("outline no-caps dense")
        ui.button("Hapus terpilih", icon="delete", on_click=hapus).props(
            "flat no-caps dense color=negative"
        )


@ui.refreshable
def _tabel_rs() -> None:
    """Nama load case RS yang dirujuk MCT kombinasi (harus sama dengan di MIDAS)."""
    p = SESI.proyek
    g = p.gempa
    prefix = p.load_cases["EQ"].nama
    baris: list[dict[str, Any]] = [
        {
            "Sumbu": sb,
            "Sudut": f"{s_:g}",
            "Nama load case RS": g.nama_rs_untuk(sb, s_, nama_lc_gempa(prefix, sb, s_)),
        }
        for s_ in g.sudut_deg
        for sb in ("X", "Y")
    ]
    if p.aktif("EQK"):
        baris += [
            {
                "Sumbu": f"K{sb}",
                "Sudut": f"{s_:g}",
                "Nama load case RS": g.nama_rs_untuk(
                    f"K{sb}", s_, nama_lc_gempa(p.load_cases["EQK"].nama, sb, s_)
                ),
            }
            for s_ in g.sudut_deg
            for sb in ("X", "Y")
        ]
    if p.aktif("EQKZ"):
        baris.append(
            {
                "Sumbu": "KZ",
                "Sudut": "0",
                "Nama load case RS": g.nama_rs_untuk("KZ", 0.0, nama_rs_vertikal(p)),
            }
        )

    def simpan(rows: list[dict[str, Any]]) -> None:
        nama_rs: dict[str, str] = {}
        for r in rows:
            nama = sanitasi_nama(str(r.get("Nama load case RS") or "").strip())
            if nama:
                nama_rs[GempaModel.kunci_rs(str(r["Sumbu"]), float(r["Sudut"]))] = nama
        SESI.perbarui("gempa", nama_rs=nama_rs)

    k.tabel_edit(
        [
            {"field": "Sumbu", "editable": False, "width": 90},
            {"field": "Sudut", "editable": False, "width": 90},
            {"field": "Nama load case RS", "flex": 1},
        ],
        baris,
        simpan,
        tinggi="h-48",
    )


@ui.refreshable
def _eqv() -> None:
    if not SESI.proyek.aktif("EQV"):
        ui.label("Nyalakan saklar EQV di atas untuk meninjau gempa vertikal.").classes("teks-sub")
        return
    lc = SESI.proyek.load_cases["EQV"]
    pilihan = sni_data.info_beban("EQV")["varian"] or {}

    @k.aman
    def tulis(e: Any) -> None:
        dipilih = [v for v in pilihan if v in (e.value or [])] or list(pilihan)
        SESI.ubah(lambda pr: setattr(pr.load_cases["EQV"], "varian", dipilih))

    ui.select(
        {v: f"{v} - {t}" for v, t in pilihan.items()},
        label="Arah yang ditinjau",
        value=list(lc.varian),
        multiple=True,
    ).props("use-chips").classes("w-full").on_value_change(tulis)


def _kartu_arah() -> None:
    p = SESI.proyek
    g = p.gempa
    with k.kartu("Arah dan analisis", "explore"):
        if not SESI.hanya_hitung:
            ui.select(LABEL_MODE_GEMPA, label="Mode analisis", value=g.mode_analisis).classes(
                "w-full"
            ).on_value_change(k.perbarui("gempa", "mode_analisis"))

        @k.aman
        def sudut(e: Any) -> None:
            try:
                nilai = [float(x) for x in str(e.value).split(",") if x.strip()]
            except ValueError:
                return
            if nilai and nilai != SESI.proyek.gempa.sudut_deg:
                SESI.perbarui("gempa", sudut_deg=nilai)

        ui.input(
            "Sudut serang (derajat, pisahkan koma)",
            value=", ".join(f"{s:g}" for s in g.sudut_deg),
        ).props("debounce=600").classes("w-full").on_value_change(sudut)
        with ui.row().classes("w-full items-center gap-3 no-wrap"):
            ui.label("Rasio ortogonal").classes("text-sm w-32")
            ui.slider(min=0, max=1, step=0.05, value=g.rasio_ortogonal).props(
                "label-always"
            ).classes("flex-1 min-w-0").on_value_change(k.perbarui("gempa", "rasio_ortogonal"))
        ui.switch("Ekspansi 4 tanda per sumbu dominan", value=g.ekspansi_tanda).on_value_change(
            k.perbarui("gempa", "ekspansi_tanda")
        )


def _kartu_spektrum() -> None:
    p = SESI.proyek
    g = p.gempa
    with k.kartu("Respons spektra", "show_chart", rujukan="SNI 2833:2016"):
        sp = g.spektrum
        ui.switch(
            "Buat respons spektra"
            if SESI.hanya_hitung
            else "Buat respons spektra dan fungsi MIDAS",
            value=sp.aktif,
        ).on_value_change(_ubah_spektrum("aktif"))
        with ui.row().classes("w-full gap-3 no-wrap"):
            kelas = {k_: f"{k_} - {v}" for k_, v in sni_data.sni2833()["kelas_situs"].items()}
            ui.select(kelas, label="Kelas situs", value=sp.kelas_situs).classes(
                "flex-1 min-w-0"
            ).on_value_change(_ubah_spektrum("kelas_situs"))
            if not SESI.hanya_hitung:
                ui.input("Nama fungsi", value=sp.nama_fungsi).props("debounce=500").classes(
                    "w-40"
                ).on_value_change(_ubah_spektrum("nama_fungsi"))
        with ui.row().classes("w-full gap-3 no-wrap"):
            for field, label in (("pga", "PGA (g)"), ("ss", "S_s (g)"), ("s1", "S_1 (g)")):
                isian = (
                    ui.number(label, value=getattr(sp, field), min=0, step=0.01, format="%.3f")
                    .props("debounce=500")
                    .classes("flex-1 min-w-0")
                    .on_value_change(_ubah_spektrum(field))
                )
                k.label_simbol(isian)
        judul = (
            "Rentang periode"
            if SESI.hanya_hitung
            else "Analisis lanjutan (periode, redaman, ragam)"
        )
        with ui.expansion(judul, icon="tune").classes("w-full"):
            with ui.row().classes("w-full gap-3 no-wrap"):
                for field, label, mn, mx, langkah in (
                    ("t_maks", "Periode maks (s)", 0.5, 20.0, 0.5),
                    ("langkah_t", "Langkah (s)", 0.005, 1.0, 0.01),
                    ("redaman", "Redaman", 0.005, 0.5, 0.005),
                ):
                    if field == "redaman" and SESI.hanya_hitung:
                        continue
                    ui.number(
                        label,
                        value=getattr(sp, field),
                        min=mn,
                        max=mx,
                        step=langkah,
                        format="%.3f",
                    ).props("debounce=500").classes("flex-1 min-w-0").on_value_change(
                        _ubah_spektrum(field)
                    )
            if SESI.hanya_hitung:
                return
            with ui.row().classes("w-full gap-3 items-center no-wrap"):
                ui.number(
                    "Jumlah ragam",
                    value=sp.jumlah_ragam,
                    min=1,
                    max=500,
                    step=1,
                    format="%d",
                ).props("debounce=500").classes("w-40").on_value_change(
                    _ubah_spektrum("jumlah_ragam", int)
                ).tooltip("iFREQ pada *EIGEN-CTRL dan panjang daftar ragam *SPLDCASE")
                ui.switch("Tulis *EIGEN-CTRL", value=sp.tulis_eigen).on_value_change(
                    _ubah_spektrum("tulis_eigen")
                )


def _kartu_eqv() -> None:
    with k.kartu(
        "Gempa vertikal ekivalen (EQV)",
        "height",
        rujukan="PBM 13/2025 Ps.5.1.7.1",
        bantuan=(
            "Menambah dimensi ekspansi `_VP` / `_VN` pada Ekstrem I. Besaran ±25 % DL "
            + ("dihitung" if SESI.hanya_hitung else "dimodelkan")
            + " sendiri "
            + ("" if SESI.hanya_hitung else "di MIDAS ")
            + "sebagai load case EQV_P dan EQV_N; tools hanya menyusun "
            "kombinasinya. Faktor gempa vertikal tidak dibagi R."
        ),
    ):
        _eqv()


def _kartu_konstruksi() -> None:
    p = SESI.proyek
    with k.kartu("Gempa saat konstruksi", "construction", rujukan="PBM 13/2025 Ps.5.1.7.2"):
        ui.switch("Gempa horizontal (EQK_X / EQK_Y)", value=p.aktif("EQK")).on_value_change(
            _nyalakan("EQK")
        )
        ui.switch("Gempa vertikal (EQK_Z)", value=p.aktif("EQKZ")).on_value_change(
            _nyalakan("EQKZ")
        )


def _kartu_target() -> None:
    with k.kartu(
        "Target desain",
        "my_location",
        bantuan="Faktor gempa = 1/R. Klik sel untuk mengedit.",
    ):
        _tabel_target()


def _kartu_nama_rs() -> None:
    with k.kartu(
        "Nama load case RS",
        "label",
        bantuan="Nama yang dirujuk kombinasi harus sama persis dengan load case RS di MIDAS. "
        "Klik sel untuk mengganti; kosongkan untuk kembali ke nama bawaan.",
    ):
        _tabel_rs()


def halaman() -> None:
    k.judul_halaman(
        "Gempa",
        "Arah gempa, target desain, respons spektra, dan gempa saat konstruksi",
        "waves",
    )
    p = SESI.proyek
    with ui.row().classes("items-center gap-6"):
        ui.switch("Tinjau gempa (EQ)", value=p.aktif("EQ")).props("dense").on_value_change(
            _nyalakan("EQ")
        )
        ui.switch("Gempa vertikal ekivalen (EQV)", value=p.aktif("EQV")).props(
            "dense"
        ).on_value_change(_nyalakan("EQV"))
    unduh = baris_unduh(
        "beban_gempa",
        "gempa",
        lambda: SESI.efektif,
        sumber_lembar_gempa,
        buat_pdf_beban_gempa,
    )

    def selaraskan_unduh() -> None:
        pr = SESI.proyek
        unduh.set_visibility(pr.gempa.spektrum.aktif or any(pr.aktif(kode) for kode in KODE_GEMPA))

    selaraskan_unduh()
    SESI.dengar_untuk(unduh, selaraskan_unduh)
    _ringkasan_arah()

    with k.tata_letak() as (kiri, kanan):
        with kiri:
            _kartu_arah()
            _kartu_spektrum()
            _kartu_eqv()
            _kartu_konstruksi()
        with kanan:
            with k.kartu("Spektrum desain", "insights"):
                _spektrum()
            if not SESI.hanya_hitung:
                _kartu_nama_rs()
    _kartu_target()
    k.panel_rumus(
        (
            "gaya_gempa",
            "spektrum_parameter",
            "csm",
            "gempa_ortogonal",
            "gempa_vertikal",
            "gempa_konstruksi",
        ),
        "SNI 2833:2016, PBM 13/P/BM/2025",
    )

    SESI.dengar(_ringkasan_arah.refresh)
    SESI.dengar(_spektrum.refresh)
    SESI.dengar(_tabel_rs.refresh)
    SESI.dengar(_eqv.refresh)
