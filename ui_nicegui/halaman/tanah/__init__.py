"""Halaman Tekanan Tanah: TA dan EAE pada kepala jembatan (SNI 1725 Ps.7.4, SNI 2833 Ps.9.6).

Isian bertab di kiri, gambar dan koefisien yang tetap terlihat di kanan, lalu
rekap gaya, tabel bantu, dan rumus selebar halaman. Peringatan dan penolakan nilai
ditampilkan di bawah isian penyebabnya dan ditandai pada tab-nya. Hasilnya masuk
laporan PDF dan CSV; MCT tidak berubah.
"""

from __future__ import annotations

from nicegui import run, ui

from report.lembar_tanah import sumber_lembar_tanah
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.halaman.tanah import beban, isian, tabel_bantu
from ui_nicegui.halaman.tanah.beban import SKRIP_PROBE, _klik_probe, _pakai_elevasi
from ui_nicegui.halaman.tanah.dasar import tampilan
from ui_nicegui.state import SESI

__all__ = ["_klik_probe", "_pakai_elevasi", "halaman"]

RUMUS = (
    "ta_lateral",
    "ta_k0",
    "ta_ka",
    "ta_kp",
    "ta_fluida",
    "ta_geofoam",
    "ta_timbunan",
    "ta_beban_hidup",
    "ta_gempa_kae",
    "ta_gempa_eae",
)
#: Tab isian -> gambar yang paling relevan di kanan (tab lain tidak memindahkan gambar).
GAMBAR_TAB = {"geometri": "gambar", "beban": "diagram", "gempa": "diagram"}


def _saklar_ta() -> None:
    """Saklar TA dan variannya, selaras dengan halaman Load Case."""
    with ui.column().classes("gap-0 items-end shrink-0"):
        saklar = (
            ui.switch("Tekanan tanah (TA) aktif", value=SESI.proyek.aktif("TA"))
            .props("dense")
            .on_value_change(isian.nyalakan)
            .mark("tanah-aktif")
        )
        varian = ui.label().classes("teks-bantu")

    def selaraskan() -> None:
        p = SESI.proyek
        saklar.set_value(p.aktif("TA"))
        varian.set_text("Varian: " + ", ".join(p.load_cases["TA"].varian))

    selaraskan()
    SESI.dengar_untuk(saklar, selaraskan)


@k.aman
def _aktifkan() -> None:
    SESI.ubah(lambda p: setattr(p.load_cases["TA"], "aktif", True))


async def _unduh_typst() -> None:
    p = SESI.proyek
    sumber = sumber_lembar_tanah(p)
    await shell.simpan_bytes(f"tekanan_tanah_{p.hash8}.typ", sumber.encode("utf-8"))


async def _unduh_pdf(tombol: ui.button) -> None:
    from report.pdf import buat_pdf_tekanan_tanah

    p = SESI.proyek
    tombol.props("loading")
    try:
        isi_pdf = await run.io_bound(buat_pdf_tekanan_tanah, p)
    except Exception as exc:
        ui.notify(f"PDF gagal dibuat: {exc}", type="negative", multi_line=True)
        return
    finally:
        tombol.props(remove="loading")
    await shell.simpan_bytes(f"tekanan_tanah_{p.hash8}.pdf", isi_pdf)


def _baris_unduh() -> None:
    with ui.row().classes("w-full items-center gap-3"):
        ui.label(
            "Lembar hitung memuat rumus, substitusi, dan hasil setiap langkah. "
            "Isian kopnya ada di halaman Proyek."
        ).classes("teks-bantu flex-1 min-w-[260px]")
        ui.button("Unduh Typst", icon="code", on_click=_unduh_typst).props("outline no-caps").mark(
            "tanah-typst"
        )
        pdf = ui.button("Unduh PDF", icon="picture_as_pdf").props("unelevated no-caps")
        pdf.on_click(lambda: _unduh_pdf(pdf)).mark("tanah-pdf")


def halaman() -> None:
    st = tampilan()
    for kunci in ("galat", "isian", "kontrol", "tanda"):
        st[kunci] = {}
    ui.add_head_html(SKRIP_PROBE)
    ui.on("tanah_probe", _klik_probe)

    with ui.row().classes("w-full items-start justify-between gap-3 no-wrap"):
        k.judul_halaman(
            "Tekanan Tanah",
            "Beban pada kepala jembatan: statik (TA) dan akibat gempa (EAE)",
            "landscape",
        )
        _saklar_ta()
    ajakan = k.ajakan_aktif(
        "TA dan EAE nonaktif: hasil halaman ini belum ikut laporan PDF dan CSV.",
        "Aktifkan TA",
        _aktifkan,
    ).mark("tanah-nonaktif")
    _baris_unduh()

    with ui.column().classes("w-full gap-5") as isi:
        with k.tata_letak() as (kiri, kanan):
            with kanan:
                tab_hasil = beban.panel_hasil()

            def pindah(tab: str) -> None:
                if tab in GAMBAR_TAB:
                    tab_hasil.set_value(GAMBAR_TAB[tab])

            with kiri:
                isian.panel_isian(pindah)
        beban.rekap()
        tabel_bantu.panel_tabel()
        k.panel_rumus(RUMUS, "SNI 1725 Ps.7.4, SNI 2833 Ps.9.6")

    def selaraskan() -> None:
        aktif = SESI.proyek.aktif("TA") or SESI.proyek.aktif("EAE")
        ajakan.set_visibility(not aktif)
        isi.classes(remove="redup") if aktif else isi.classes("redup")

    selaraskan()
    SESI.dengar_untuk(isi, selaraskan)
    for fn in (*isian.SEGARKAN, *beban.SEGARKAN, *tabel_bantu.SEGARKAN):
        SESI.dengar(fn)
