"""Kerangka aplikasi: header, navigasi berstatus, palet perintah, berkas, tema."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nicegui import app, run, ui

from core.label import TEKS
from ui_nicegui import komponen as k
from ui_nicegui.state import SESI


@dataclass(frozen=True)
class Halaman:
    rute: str
    judul: str
    ikon: str
    #: Kunci status di :data:`core.status.LANGKAH`; kosong = tanpa status.
    langkah: str


HALAMAN = (
    Halaman("/", "Proyek", "folder_open", "Proyek"),
    Halaman("/geometri", "Geometri & Material", "straighten", "Geometri & Material"),
    Halaman("/loadcase", "Load Case", "layers", "Load Case"),
    Halaman("/pola", "Pola Pembebanan", "grid_view", "Pola Pembebanan"),
    Halaman("/faktor", "Faktor Beban", "functions", "Faktor Beban"),
    Halaman("/gempa", "Gempa", "waves", "Gempa"),
    Halaman("/lalu-lintas", "Beban Lalu Lintas", "local_shipping", "Beban Lalu Lintas"),
    Halaman("/tekanan-tanah", "Tekanan Tanah", "landscape", "Tekanan Tanah"),
    Halaman("/angin", "Beban Angin", "air", "Beban Angin"),
    Halaman("/generate", "Generate", "bolt", "Generate"),
    Halaman("/output", "Output", "inventory_2", "Output"),
    Halaman("/referensi", "Referensi", "menu_book", ""),
)

#: Mode jendela native (diisi app.main); menentukan dialog berkas OS vs unggah/unduh.
MODE = {"native": False}
#: Rute halaman yang sedang tampil, untuk menyorot navigasi.
AKTIF = {"rute": "/"}

#: Filter dialog berkas OS. pywebview hanya menerima deskripsi berupa huruf, angka,
#: garis bawah, dan spasi: tanda hubung (mis. "SNI-MCT") membuat dialog gagal dibuka.
TIPE_PROYEK = ("Proyek SNIMCT (*.sniproj.json;*.json)", "Semua berkas (*.*)")


def native() -> bool:
    """Apakah aplikasi berjalan di jendela native yang sudah siap."""
    return MODE["native"] and app.native.main_window is not None


async def dialog_os(jenis: str, **opsi: Any) -> list[str] | None:
    """Dialog berkas OS (``"open"``, ``"save"``, ``"folder"``) di jendela native.

    Mengembalikan daftar jalur, atau ``None`` bila dibatalkan atau gagal. Kegagalan
    ditampilkan sebagai notifikasi alih-alih tertelan diam-diam.
    """
    import webview

    tipe = {
        "open": webview.FileDialog.OPEN,
        "save": webview.FileDialog.SAVE,
        "folder": webview.FileDialog.FOLDER,
    }[jenis]
    assert app.native.main_window is not None
    try:
        hasil = await app.native.main_window.create_file_dialog(tipe, **opsi)
    except Exception as exc:
        ui.notify(f"Dialog berkas gagal dibuka: {exc}", type="negative", multi_line=True)
        return None
    if not hasil:
        return None
    return [hasil] if isinstance(hasil, str) else list(hasil)


def gelap() -> bool:
    return bool(app.storage.general.get("gelap", False))


# ---------------------------------------------------------------------------
# Dialog bantu
# ---------------------------------------------------------------------------
async def konfirmasi(judul: str, teks: str, ya: str = "Lanjutkan") -> bool:
    with ui.dialog() as d, ui.card().classes("kartu p-6 gap-4 max-w-md"):
        ui.label(judul).classes("text-lg font-semibold")
        ui.label(teks).classes("text-sm opacity-80")
        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Batal", on_click=lambda: d.submit(False)).props("flat")
            ui.button(ya, on_click=lambda: d.submit(True)).props("unelevated color=primary")
    hasil = await d
    d.delete()
    return bool(hasil)


async def boleh_buang() -> bool:
    if not SESI.ada_perubahan:
        return True
    return await konfirmasi(
        "Perubahan belum disimpan",
        "Proyek saat ini punya perubahan yang belum disimpan. Buang perubahan itu?",
        ya="Buang",
    )


async def simpan_bytes(nama: str, data: bytes) -> Path | None:
    """Simpan bytes: dialog simpan OS (native) atau unduhan peramban."""
    if native():
        hasil = await dialog_os("save", save_filename=nama)
        if not hasil:
            return None
        jalur = Path(hasil[0])
        jalur.write_bytes(data)
        ui.notify(f"Disimpan: {jalur}", type="positive", position="bottom-right")
        return jalur
    ui.download.content(data, nama)
    return None


async def pilih_berkas(judul: str, tipe: tuple[str, ...], accept: str) -> tuple[str, bytes] | None:
    """Pilih satu berkas untuk diimpor: dialog OS (native) atau unggah (peramban).

    Mengembalikan ``(nama, isi)`` atau ``None`` bila dibatalkan.
    """
    if native():
        hasil = await dialog_os("open", file_types=tipe)
        if not hasil:
            return None
        jalur = Path(hasil[0])
        return jalur.name, jalur.read_bytes()

    with ui.dialog() as d, ui.card().classes("kartu p-6 gap-3"):
        ui.label(judul).classes("text-lg font-semibold")

        async def unggah(e: Any) -> None:
            d.submit((e.file.name, await e.file.read()))

        ui.upload(on_upload=unggah, auto_upload=True).props(f'accept="{accept}" flat bordered')
    hasil_dialog: tuple[str, bytes] | None = await d
    return hasil_dialog


# ---------------------------------------------------------------------------
# Aksi proyek
# ---------------------------------------------------------------------------
async def aksi_baru() -> None:
    if await boleh_buang():
        SESI.baru()
        ui.notify("Proyek baru dibuat", position="bottom-right")
        ui.navigate.to("/")


TERAKHIR_MAKS = 8


def berkas_terakhir() -> list[Path]:
    """Berkas proyek yang terakhir dibuka / disimpan dan masih ada di disk."""
    return [Path(j) for j in app.storage.general.get("terakhir", []) if Path(j).is_file()]


def catat_terakhir(jalur: Path) -> None:
    if not jalur.is_absolute():
        return
    lama = [j for j in app.storage.general.get("terakhir", []) if j != str(jalur)]
    app.storage.general["terakhir"] = [str(jalur), *lama][:TERAKHIR_MAKS]


def _muat_jalur(jalur: Path) -> bool:
    try:
        SESI.muat(jalur)
    except Exception as exc:  # berkas rusak / skema tidak dikenal
        ui.notify(f"Gagal membuka: {exc}", type="negative", multi_line=True)
        return False
    catat_terakhir(jalur)
    ui.notify(f"Dibuka: {jalur.name}", type="positive", position="bottom-right")
    ui.navigate.reload()
    return True


async def aksi_buka_jalur(jalur: Path) -> None:
    """Buka berkas dari daftar berkas terakhir."""
    if await boleh_buang():
        _muat_jalur(jalur)


async def aksi_buka() -> None:
    if not await boleh_buang():
        return
    if native():
        hasil = await dialog_os("open", file_types=TIPE_PROYEK)
        if hasil:
            _muat_jalur(Path(hasil[0]))
        return

    with ui.dialog() as d, ui.card().classes("kartu p-6 gap-3"):
        ui.label("Buka proyek").classes("text-lg font-semibold")

        async def unggah(e: Any) -> None:
            try:
                teks = (await e.file.read()).decode("utf-8")
                SESI.muat_teks(teks, e.file.name)
            except Exception as exc:
                ui.notify(f"Gagal membuka: {exc}", type="negative", multi_line=True)
                return
            d.close()
            ui.notify(f"Dibuka: {e.file.name}", type="positive", position="bottom-right")
            ui.navigate.reload()

        ui.upload(on_upload=unggah, auto_upload=True).props('accept=".json" flat bordered')
    d.open()


async def aksi_simpan(sebagai: bool = False) -> None:
    data = SESI.proyek.to_json().encode("utf-8")
    if native():
        if SESI.berkas is not None and SESI.berkas.is_absolute() and not sebagai:
            SESI.simpan(SESI.berkas)
            catat_terakhir(SESI.berkas)
            ui.notify(f"Disimpan: {SESI.berkas.name}", type="positive", position="bottom-right")
            return
        jalur = await simpan_bytes(_nama_berkas(), data)
        if jalur is not None:
            SESI.simpan(jalur)
            catat_terakhir(jalur)
        return
    ui.download.content(data, _nama_berkas())
    SESI.tandai_tersimpan()


def _nama_berkas() -> str:
    if SESI.berkas is not None:
        return SESI.berkas.name
    dasar = "".join(c if c.isalnum() else "_" for c in SESI.proyek.meta.nama_proyek).strip("_")
    return f"{dasar or 'proyek'}.sniproj.json"


async def aksi_generate(sertakan_pdf: bool = True) -> None:
    if SESI.sedang_generate:
        return
    SESI.sedang_generate = True
    SESI.umumkan()
    notif = ui.notification("Menyusun kombinasi dan berkas MCT ...", spinner=True, timeout=None)
    try:
        paket = await run.io_bound(SESI.generate, sertakan_pdf)
    except Exception as exc:
        notif.dismiss()
        ui.notify(f"Generate gagal: {exc}", type="negative", multi_line=True)
        return
    finally:
        SESI.sedang_generate = False
    SESI.simpan_paket(paket)
    notif.dismiss()
    ui.notify(
        f"{paket.hasil.jumlah} kombinasi, {len(paket.berkas)} berkas - {paket.laporan.ringkas()}",
        type="positive" if paket.lolos else "warning",
        position="bottom-right",
    )
    ui.navigate.to("/output")


def ganti_tema() -> None:
    app.storage.general["gelap"] = not gelap()
    tema = app.storage.client.get("tema")
    if tema is not None:
        tema.set_value(gelap())
    SESI.umumkan()


# ---------------------------------------------------------------------------
# Header dan navigasi
# ---------------------------------------------------------------------------
@ui.refreshable
def info_proyek() -> None:
    with ui.row().classes("items-center gap-2 no-wrap"):
        ui.label(SESI.proyek.meta.nama_proyek).classes(
            "text-base font-medium truncate max-w-[340px]"
        )
        if SESI.ada_perubahan:
            ui.badge("belum disimpan", color="amber-7").props("rounded").classes("text-[10px]")
        if SESI.berkas is not None:
            ui.label(SESI.berkas.name).classes("text-xs opacity-70 truncate max-w-[220px]")


@ui.refreshable
def navigasi() -> None:
    status = SESI.status()
    with ui.list().classes("w-full"):
        for h in HALAMAN:
            aktif = AKTIF["rute"] == h.rute
            kode, teks = status.get(h.langkah, ("kosong", "")) if h.langkah else (None, "")
            with (
                ui.item(on_click=lambda r=h.rute: ui.navigate.to(r))
                .classes("nav-item" + (" nav-aktif" if aktif else ""))
                .props("clickable dense")
            ):
                with ui.item_section().props("avatar"):
                    ui.icon(h.ikon).classes("text-primary" if aktif else "opacity-70")
                with ui.item_section():
                    ui.item_label(h.judul).classes("font-medium" if aktif else "")
                    if teks:
                        ui.item_label(teks).props("caption").classes("truncate")
                if kode is not None:
                    with ui.item_section().props("side"):
                        ui.icon(k.IKON_STATUS[kode], size="xs", color=k.WARNA_STATUS[kode])


def _ke(rute: str) -> Callable[[], None]:
    def buka() -> None:
        ui.navigate.to(rute)

    return buka


def _perintah() -> list[tuple[str, str, Callable[[], Awaitable[None] | None]]]:
    daftar: list[tuple[str, str, Callable[[], Awaitable[None] | None]]] = [
        (f"Buka halaman {h.judul}", h.ikon, _ke(h.rute)) for h in HALAMAN
    ]
    daftar += [
        ("Proyek baru", "note_add", aksi_baru),
        ("Buka proyek...", "file_open", aksi_buka),
        ("Simpan proyek", "save", aksi_simpan),
        ("Simpan proyek sebagai...", "save_as", lambda: aksi_simpan(True)),
        ("Generate kombinasi dan MCT", "bolt", aksi_generate),
        ("Ganti tema terang / gelap", "contrast", ganti_tema),
    ]
    return daftar


def palet_perintah() -> ui.dialog:
    """Dialog pencarian perintah (Ctrl+K)."""
    with ui.dialog().props("position=top") as d, ui.card().classes("kartu w-[560px] p-0 mt-20"):
        cari = (
            ui.input(placeholder="Ketik perintah atau nama halaman...")
            .props("autofocus borderless clearable")
            .classes("w-full px-4 pt-2 text-base")
        )
        ui.separator()

        @ui.refreshable
        def hasil() -> None:
            kata = (cari.value or "").lower()
            cocok = [p for p in _perintah() if all(w in p[0].lower() for w in kata.split())]
            with ui.list().classes("w-full max-h-[360px] overflow-auto"):
                for teks, ikon, aksi in cocok[:12]:
                    with ui.item(on_click=lambda a=aksi: jalankan(a)).props("clickable"):
                        with ui.item_section().props("avatar"):
                            ui.icon(ikon).classes("opacity-70")
                        ui.item_section(teks)
                if not cocok:
                    ui.label("Tidak ada yang cocok").classes("p-4 opacity-60")

        async def jalankan(aksi: Callable[[], Awaitable[None] | None]) -> None:
            d.close()
            hasil_aksi = aksi()
            if hasil_aksi is not None:
                await hasil_aksi

        async def enter() -> None:
            kata = (cari.value or "").lower()
            cocok = [p for p in _perintah() if all(w in p[0].lower() for w in kata.split())]
            if cocok:
                await jalankan(cocok[0][2])

        cari.on_value_change(hasil.refresh)
        cari.on("keydown.enter", enter)
        hasil()
    return d


def kerangka(rute: dict[str, Callable[[], None]]) -> None:
    """Bangun kerangka aplikasi dan sub-halaman."""
    ui.add_css(k.CSS)
    ui.add_head_html(k.SKRIP_TIP)
    ui.colors(primary="#2563eb", secondary="#1f4e79", accent="#a855f7")
    app.storage.client["tema"] = ui.dark_mode(gelap())
    ui.query("body").classes("latar")
    palet = palet_perintah()

    with ui.left_drawer(value=True, bordered=True).classes("latar p-0").props("width=290") as laci:
        ui.label("ALUR KERJA").classes("text-[11px] tracking-widest opacity-60 px-5 pt-4 pb-1")
        navigasi()
        ui.label("SNI 1725:2016 · SNI 2833:2016 · AASHTO LRFD").classes(
            "text-[10px] opacity-50 px-5 pt-4"
        )

    with (
        ui.header().classes(
            "bg-gradient-to-r from-[#0f2f52] via-[#1f4e79] to-[#2563eb] text-white px-4 py-2"
        ),
        ui.row().classes("w-full items-center gap-3 no-wrap"),
    ):
        ui.button(icon="menu", on_click=lambda: laci.toggle()).props("flat round color=white")
        with ui.row().classes("items-center gap-2 no-wrap"):
            ui.icon("architecture", size="sm")
            ui.label(TEKS["judul_app"]).classes("text-lg font-semibold tracking-tight")
        ui.separator().props("vertical dark").classes("mx-2 opacity-40")
        info_proyek()
        ui.space()
        with (
            ui.button(on_click=palet.open)
            .props("flat no-caps color=white")
            .classes("bg-white/10 rounded-lg px-3")
        ):
            ui.icon("search", size="xs").classes("mr-2")
            ui.label("Cari perintah").classes("text-sm opacity-90")
            ui.badge("Ctrl K", color="white").props("outline").classes("ml-3 text-[10px]")
        for ikon, tip, aksi in (
            ("note_add", "Proyek baru", aksi_baru),
            ("file_open", "Buka proyek (Ctrl+O)", aksi_buka),
            ("save", "Simpan proyek (Ctrl+S)", aksi_simpan),
        ):
            ui.button(icon=ikon, on_click=aksi).props("flat round color=white").tooltip(tip)
        ui.button("Generate", icon="bolt", on_click=aksi_generate).props(
            "unelevated no-caps color=white text-color=primary"
        ).classes("rounded-lg font-semibold").tooltip("Generate (Ctrl+G)")
        ui.button(icon="contrast", on_click=ganti_tema).props("flat round color=white").tooltip(
            "Tema terang / gelap"
        )

    async def tombol(e: Any) -> None:
        if not e.action.keydown or not e.modifiers.ctrl:
            return
        tombol_k = str(e.key).lower()
        if tombol_k == "k":
            palet.open()
        elif tombol_k == "s":
            await aksi_simpan()
        elif tombol_k == "o":
            await aksi_buka()
        elif tombol_k == "g":
            await aksi_generate()

    ui.keyboard(on_key=tombol)
    SESI.dengar(info_proyek.refresh)
    SESI.dengar(navigasi.refresh)

    def bungkus(r: str, fungsi: Callable[[], None]) -> Callable[[], None]:
        def halaman() -> None:
            AKTIF["rute"] = r
            navigasi.refresh()
            with ui.column().classes("w-full max-w-7xl mx-auto px-6 py-6 gap-5"):
                fungsi()

        return halaman

    ui.sub_pages({r: bungkus(r, f) for r, f in rute.items()}).classes("w-full")
