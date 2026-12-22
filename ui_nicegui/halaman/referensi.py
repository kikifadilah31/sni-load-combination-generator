"""Halaman Referensi: tabel SNI, tipe beban, glosarium nama, versi dan asumsi terbuka."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core import sni_data
from core.label import ASUMSI_TERBUKA, FORMAT_TERBUKTI, GLOSARIUM_TOKEN, ISSUE_OQ, URL_ISSUE
from core.models import SCHEMA_VERSION, TOOL_VERSION
from ui_nicegui import komponen as k

TABEL_GAMMA_P = (
    "tabel_3",
    "tabel_4",
    "tabel_5",
    "tabel_12_13",
    "tabel_10",
    "tabel_21",
    "tabel_22",
    "tabel_32",
)

CATATAN_PRD = (
    "Tabel contoh PRD par.7.1 menuliskan q = 9,000 kPa untuk pola 001 dan 100 (L = 90 m). Nilai "
    "itu tidak konsisten dengan rumus di dokumen yang sama: 90 m > 30 m sehingga q = 9,0 (0,5 + "
    "15/90) = 6,000 kPa. Baris lainnya (150, 180, 240, 330 m) cocok dengan rumus. Tools mengikuti "
    "rumus Pasal 8.3.1 karena rumus itu yang normatif."
)


def _sub(teks: str) -> None:
    ui.label(teks).classes("text-base font-semibold mt-4")


def _catatan(teks: str) -> None:
    ui.label(teks).classes("teks-sub")


def _kotak(teks: str, jenis: str = "info") -> None:
    warna = {"info": "bg-sky-500/10", "awas": "bg-amber-500/15"}[jenis]
    ikon = {"info": "info", "awas": "warning"}[jenis]
    with ui.row().classes(f"w-full items-start gap-3 p-3 rounded-xl no-wrap {warna} mt-3"):
        ui.icon(ikon, color="primary" if jenis == "info" else "warning")
        ui.markdown(teks).classes("text-sm")


def baris_tabel_1() -> list[dict[str, Any]]:
    baris: list[dict[str, Any]] = []
    for kode, info in sni_data.kombinasi_dasar().items():
        rec: dict[str, Any] = {"Kode": kode, "Nama": info["nama"], "Keadaan": info["keadaan_batas"]}
        for kolom, nilai in info["faktor"].items():
            rec[kolom] = "-" if nilai is None else str(nilai)
        baris.append(rec)
    return baris


def _tab_faktor() -> None:
    d = sni_data.sni()
    _sub("Tabel 1 - Kombinasi & faktor beban")
    _catatan(
        "Nilai berawalan gamma_ adalah nilai turunan yang diselesaikan dari material, kondisi, dan "
        'keadaan batas proyek. "-" berarti beban tidak ditinjau pada kombinasi tersebut.'
    )
    k.tabel(baris_tabel_1(), tinggi="h-[420px]", width=100)

    for nama in TABEL_GAMMA_P:
        t = d[nama]
        label = t.get("label", {})
        _sub(f"{t['sumber']} - {t['judul']}")
        k.tabel(
            [
                {
                    "Baris": label.get(kk, kk),
                    "Layan": v["layan"],
                    "Ultimit biasa": v["ultimit_biasa"],
                    "Ultimit terkurangi": v["ultimit_terkurangi"],
                }
                for kk, v in t["nilai"].items()
            ],
            tinggi="h-48",
            flex=1,
        )
        if isinstance(t.get("catatan"), dict):
            for kunci, pesan in t["catatan"].items():
                _catatan(f"{label.get(kunci, kunci)}: {pesan}")

    _sub("Tabel 11 - Jumlah lajur lalu lintas rencana")
    with ui.row().classes("w-full gap-4"):
        for kunci, judul in (("tanpa_median", "Tanpa median"), ("dengan_median", "Dengan median")):
            with ui.column().classes("flex-1 min-w-[360px] gap-1"):
                ui.label(judul).classes("text-sm font-medium")
                k.tabel(
                    [
                        {
                            "Lebar min (mm)": r["min"],
                            "Lebar maks (mm)": r["maks"] or "tanpa batas",
                            "Jumlah lajur": r["n"],
                            "Tipe": r["tipe"],
                        }
                        for r in d["tabel_11"][kunci]
                    ],
                    tinggi="h-56",
                    flex=1,
                )

    tg, eun = d["gamma_TG"], d["gamma_EUN"]
    _sub("Faktor turunan lain")
    k.tabel(
        [
            {
                "Simbol": "gamma_TG",
                "Nilai": (
                    f"{tg['ultimit']:g} kekuatan & ekstrem; {tg['layan_tanpa_beban_hidup']:g} "
                    f"layan tanpa beban hidup; {tg['layan_dengan_beban_hidup']:g} layan dengan "
                    "beban hidup"
                ),
                "Rujukan": tg["sumber"],
            },
            {
                "Simbol": "gamma_ES",
                "Nilai": f"layan {d['gamma_ES']['layan']:g}; ultimit N/A",
                "Rujukan": d["gamma_ES"]["sumber"],
            },
            {
                "Simbol": "gamma_EUn",
                "Nilai": (
                    f"ultimit {eun['ultimit']['gaya']:g} gaya / {eun['ultimit']['deformasi']:g} "
                    f"deformasi; layan {eun['layan']['gaya']:g} / {eun['layan']['deformasi']:g}"
                ),
                "Rujukan": eun["sumber"],
            },
            {
                "Simbol": "gamma_EQ",
                "Nilai": "; ".join(f"{kk} = {v:g}" for kk, v in d["gamma_EQ"]["nilai"].items()),
                "Rujukan": d["gamma_EQ"]["sumber"],
            },
        ],
        tinggi="h-56",
        flex=1,
        wrapText=True,
        autoHeight=True,
    )


def _tab_beban() -> None:
    _catatan(
        "Seluruh angka berasal dari data SNI di dalam paket (core/data). Tidak ada faktor beban "
        "yang ditulis langsung di kode."
    )
    k.tabel(
        [
            {
                "Kode": kode,
                "Nama": info["nama"],
                "Kategori": info["kategori"],
                "Pasal": info["pasal"],
                "Tabel": info["tabel"],
                "Aktif default": "ya" if info["aktif_default"] else "tidak",
                "LCTYPE": info["lctype"],
                "ANAL": info["anal"],
                "Dimensi ekspansi": info.get("dimensi") or "-",
                "Varian": ", ".join(info.get("varian", {})) or "-",
            }
            for kode, info in sni_data.tipe_beban().items()
        ],
        tinggi="h-[560px]",
        width=130,
    )
    _kotak(sni_data.info_beban("EF")["catatan"])


def _tab_glosarium() -> None:
    _sub("Token pada nama kombinasi")
    ui.code(
        "<KODE>[_<sub>][_<target>][_L<n>][_MX|MN][_TP|TN][_UG|UD][_WP|WN][_S<n>][_<EQ>][_VP|VN]",
        language="text",
    ).classes("w-full")
    k.tabel(
        [{"Token": kk, "Arti": v} for kk, v in GLOSARIUM_TOKEN.items()],
        tinggi="h-[480px]",
        flex=1,
    )
    _sub("Contoh")
    for nama, arti in (
        ("K1_L3_MX_TP", "Kuat I, pola ke-3, gamma_p maksimum, temperatur naik"),
        (
            "E1_STR_L7_MX_X000PP",
            "Ekstrem I struktur atas, pola ke-7, gempa sumbu X sudut 0 derajat, tanda (+,+)",
        ),
        (
            "S1_L1_TN_WN_S2",
            "Daya layan I, pola 1, temperatur turun, angin negatif, skenario penurunan 2",
        ),
    ):
        with ui.row().classes("items-center gap-3"):
            ui.label(nama).classes("font-mono text-sm text-primary")
            ui.label(arti).classes("teks-sub")
    _catatan(
        f"Batas panjang nama: {sni_data.panjang_nama_maks()} karakter; nama yang melebihinya "
        "dipendekkan otomatis dengan sidik deterministik dan keunikannya divalidasi ulang."
    )


def _tab_versi() -> None:
    from report.data_laporan import DISCLAIMER

    d = sni_data.sni()
    meta = d["meta"]
    _sub("Versi")
    k.tabel(
        [
            {"Item": "Versi tools", "Nilai": TOOL_VERSION},
            {"Item": "Versi skema proyek", "Nilai": SCHEMA_VERSION},
            {"Item": "Versi data SNI", "Nilai": meta["versi_data"]},
            {"Item": "Standar", "Nilai": meta["standar"]},
            {"Item": "Rujukan gempa", "Nilai": meta["rujukan_gempa"]},
            {"Item": "Pedoman jembatan khusus", "Nilai": meta["pedoman_jembatan_khusus"]},
        ],
        tinggi="h-[300px]",
        flex=1,
    )
    _sub("Standar acuan")
    with ui.column().classes("w-full gap-2"):
        for s in meta["standar_acuan"]:
            with ui.row().classes("w-full gap-3 no-wrap items-start"):
                ui.label(s["kode"]).classes("font-semibold text-sm w-48 shrink-0")
                with ui.column().classes("gap-0"):
                    ui.label(s["judul"]).classes("text-sm")
                    ui.label(s["dipakai"]).classes("teks-bantu")
    _sub("Format MCT yang sudah terbukti")
    _catatan(
        "Ketiga berkas keluaran pernah diimpor penuh ke MIDAS Civil NX pada model produksi tanpa "
        "error. Yang terbukti adalah parser MIDAS menerima berkasnya, bukan bahwa keluarannya "
        "benar secara teknis."
    )
    k.tabel(
        [{"Bagian": b, "Yang terbukti": kk} for b, kk in FORMAT_TERBUKTI],
        tinggi="h-56",
        flex=1,
        wrapText=True,
        autoHeight=True,
    )
    _sub("Asumsi yang masih terbuka")
    _catatan(
        "Wajib diverifikasi terhadap MIDAS Civil NX yang Anda pakai. Rincian ada di issue-nya:"
    )
    with ui.list().props("separator bordered").classes("w-full rounded-lg"):
        for n, asumsi, lokasi in ASUMSI_TERBUKA:
            with ui.item(), ui.item_section():
                with ui.row().classes("items-center gap-2"):
                    ui.label(n).classes("font-mono teks-bantu")
                    ui.link(f"#{ISSUE_OQ[n]}", f"{URL_ISSUE}/{ISSUE_OQ[n]}", new_tab=True).classes(
                        "text-xs text-primary"
                    )
                ui.item_label(asumsi)
                ui.item_label(f"Diubah di: {lokasi}").props("caption")
    _sub("Catatan penyimpangan dari tabel contoh PRD")
    _kotak(CATATAN_PRD)
    _kotak(DISCLAIMER, "awas")


def halaman() -> None:
    k.judul_halaman(
        "Referensi", "Tabel SNI yang dipakai, glosarium nama, versi dan asumsi terbuka", "menu_book"
    )
    with (
        ui.tabs()
        .props("align=left no-caps inline-label breakpoint=0 active-color=primary")
        .classes("w-full tab-rapat") as tabs
    ):
        t1 = ui.tab("Tabel faktor beban", icon="grid_on")
        t2 = ui.tab("Tipe beban", icon="layers")
        t3 = ui.tab("Glosarium nama", icon="abc")
        t4 = ui.tab("Versi & asumsi terbuka", icon="verified")
    with (
        ui.tab_panels(tabs, value=t1).props("animated").classes("w-full kartu"),
    ):
        for tab, isi in (
            (t1, _tab_faktor),
            (t2, _tab_beban),
            (t3, _tab_glosarium),
            (t4, _tab_versi),
        ):
            with ui.tab_panel(tab):
                isi()
