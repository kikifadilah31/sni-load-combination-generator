"""State tampilan dan hasil hitung yang dipakai bersama bagian halaman Tekanan Tanah."""

from __future__ import annotations

from typing import Any

from core.loads.tanah import (
    HasilTanah,
    hitung,
)
from report.tanah_svg import GELAP, TERANG
from ui_nicegui import komponen as k
from ui_nicegui import shell
from ui_nicegui.state import SESI

#: Pilihan tampilan halaman (bukan bagian proyek), disimpan per tab/jendela:
#:
#: - ``varian``, ``keadaan``: gambar beban yang ditampilkan;
#: - ``pisah``: gambar beban dipisah menjadi elemen dinding dan telapak;
#: - ``elevasi``: penanda (m dari dasar fondasi) yang diklik atau diketik;
#: - ``galat``: pesan penolakan validasi per field, ditampilkan di bawah isiannya;
#: - ``isian``: elemen isian per field, diselaraskan bila nilainya diubah dari
#:   tempat lain (mis. klik Tabel 6 mengisi delta);
#: - ``kontrol``: elemen kontrol gambar beban yang dibangun sekali per halaman;
#: - ``tab``, ``tab_hasil``: tab isian (kiri) dan tab gambar (kanan) yang dibuka;
#: - ``tanda``: titik merah / kuning per tab isian.
BAWAAN = {
    "varian": "A",
    "keadaan": "nominal",
    "pisah": False,
    "elevasi": None,
    "galat": {},
    "isian": {},
    "kontrol": {},
    "tab": "geometri",
    "tab_hasil": "gambar",
    "tanda": {},
}


def tampilan() -> dict[str, Any]:
    return k.state_halaman("tanah", BAWAAN)


# ---------------------------------------------------------------------------
# Hasil hitung (sekali per perubahan proyek)
# ---------------------------------------------------------------------------
_CACHE: dict[str, Any] = {"kunci": None, "hasil": None}


def hasil_hitung() -> HasilTanah:
    p = SESI.proyek
    lc = p.load_cases["TA"]
    kunci = (
        p.tekanan_tanah.model_dump_json()
        + ",".join(lc.varian)
        + f"|{p.aktif('EAE')}|"
        + p.gempa.spektrum.model_dump_json()
    )
    if _CACHE["kunci"] != kunci:
        _CACHE.update(kunci=kunci, hasil=hitung(p))
    hasil: HasilTanah = _CACHE["hasil"]
    return hasil


def palet() -> Any:
    return GELAP if shell.gelap() else TERANG


def rentang(nilai: list[float]) -> str:
    lo, hi = nilai
    return f"{lo:g}" if lo == hi else f"{lo:g}-{hi:g}"
