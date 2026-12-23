"""Titik masuk aplikasi: ``loadcomb-ui [berkas.sniproj.json] [--browser] [--port N]``."""

from __future__ import annotations

import argparse
import mimetypes
import sys
from collections.abc import Callable
from pathlib import Path

from fastapi import Response
from nicegui import app, ui

from core.label import TEKS
from core.models import TOOL_VERSION
from ui_nicegui import shell
from ui_nicegui.halaman import (
    angin,
    faktor,
    gempa,
    generate,
    geometri,
    lalu_lintas,
    loadcase,
    model,
    output,
    pola,
    proyek,
    referensi,
    tanah,
)
from ui_nicegui.state import SESI

RUTE: dict[str, Callable[[], None]] = {
    "/": proyek.halaman,
    "/geometri": geometri.halaman,
    "/model": model.halaman,
    "/loadcase": loadcase.halaman,
    "/pola": pola.halaman,
    "/faktor": faktor.halaman,
    "/gempa": gempa.halaman,
    "/lalu-lintas": lalu_lintas.halaman,
    "/tekanan-tanah": tanah.halaman,
    "/angin": angin.halaman,
    "/generate": generate.halaman,
    "/output": output.halaman,
    "/referensi": referensi.halaman,
}


@app.get("/berkas/{nama}")
def berkas(nama: str) -> Response:
    """Berkas hasil generate terakhir (dipakai pratinjau PDF di halaman Output)."""
    paket = SESI.paket
    if paket is None or nama not in paket.berkas:
        return Response(status_code=404)
    isi = paket.berkas[nama]
    data = isi if isinstance(isi, bytes) else isi.encode("utf-8")
    jenis = mimetypes.guess_type(nama)[0] or "application/octet-stream"
    return Response(content=data, media_type=jenis, headers={"Cache-Control": "no-store"})


def root() -> None:
    shell.kerangka(RUTE)


#: Ikon jendela/tab: siluet jembatan pelengkung (SVG, tanpa emoji di kode sumber).
FAVICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    '<rect width="32" height="32" rx="7" fill="#1f4e79"/>'
    '<path d="M4 22h24M8 22v-6M24 22v-6M8 16q8-10 16 0" stroke="#fff" stroke-width="2.4" '
    'fill="none" stroke-linecap="round"/></svg>'
)


def main(argv: list[str] | None = None) -> int:
    """Titik masuk ``loadcomb-ui``; mengembalikan kode keluar proses."""
    parser = argparse.ArgumentParser(prog="loadcomb-ui", description=TEKS["judul_app"])
    parser.add_argument("--version", action="version", version=f"loadcomb-ui {TOOL_VERSION}")
    parser.add_argument(
        "berkas", nargs="?", type=Path, default=None, help="berkas proyek .sniproj.json (opsional)"
    )
    parser.add_argument(
        "--browser", action="store_true", help="jalankan di peramban, bukan jendela native"
    )
    parser.add_argument("--port", type=int, default=None, help="port server (bawaan: otomatis)")
    parser.add_argument(
        "--tanpa-buka", action="store_true", help="mode peramban tanpa membuka peramban otomatis"
    )
    arg = parser.parse_args(argv)

    if arg.berkas is not None:
        jalur = arg.berkas.resolve()
        try:
            SESI.muat(jalur)
        except OSError as exc:
            print(f"Berkas proyek tidak dapat dibaca: {exc}", file=sys.stderr)
            return 1
        except Exception as exc:  # JSON rusak, skema tidak dikenal, validasi gagal
            print(f"Berkas proyek tidak valid: {exc}", file=sys.stderr)
            return 1
        app.on_startup(lambda: shell.catat_terakhir(jalur))

    shell.MODE["native"] = not arg.browser
    if not arg.browser:
        # Jendela native selalu menanyakan konfirmasi sebelum ditutup supaya
        # perubahan yang belum disimpan tidak hilang karena salah klik.
        app.native.window_args["confirm_close"] = True
        app.native.start_args["localization"] = {
            "global.quitConfirmation": "Tutup SNI-MCT Generator? Perubahan yang belum "
            "disimpan akan hilang.",
            "global.ok": "Tutup",
            "global.cancel": "Batal",
        }
    ui.run(
        root,
        title=TEKS["judul_app"],
        native=not arg.browser,
        window_size=(1440, 920) if not arg.browser else None,
        port=arg.port,
        reload=False,
        show=arg.browser and not arg.tanpa_buka,
        language="id",
        favicon=FAVICON,
        storage_secret="sni-mct",
        show_welcome_message=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
elif __name__ == "__mp_main__":
    # Proses anak jendela native (multiprocessing spawn) mengimpor modul ini
    # sebagai __mp_main__; jangan sys.exit di sini atau jendela tidak terbuka.
    main()
