"""Halaman Load Case: tipe beban, varian, nama, sumber construction stage, kode MIDAS."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core import sni_data
from core.combos import daftar_pola_proyek
from core.label import CATATAN_PRATEGANG, LABEL_MODE_PRATEGANG, LABEL_SUMBER_BEBAN
from core.loadcases import bangun
from core.models import Proyek
from core.naming import sanitasi_nama
from ui_nicegui import komponen as k
from ui_nicegui.state import SESI

#: Kategori yang dikelola halaman ini. EWK, EQK, EQKZ diatur di halaman angin dan gempa.
KATEGORI = (
    ("permanen", "Beban permanen", "foundation"),
    ("transien", "Beban transien", "bolt"),
    ("pelaksanaan", "Beban masa konstruksi (AASHTO 5.12.5.3.2)", "construction"),
)


def _ubah(kode: str, field: str) -> Any:
    @k.aman
    def tulis(e: Any) -> None:
        nilai = getattr(e, "value", e)

        def ubah(p: Proyek) -> None:
            setattr(p.load_cases[kode], field, nilai)

        SESI.ubah(ubah)

    return tulis


def _kartu(kode: str, info: dict[str, Any]) -> None:
    @ui.refreshable
    def isi() -> None:
        p = SESI.proyek
        lc = p.load_cases[kode]
        nonaktif_mode = kode == "PR_SEC" and p.mode_prategang == "total"
        with ui.row().classes("w-full items-center gap-3 no-wrap"):
            saklar = (
                ui.switch(value=lc.aktif and not nonaktif_mode).props("dense").mark(f"aktif-{kode}")
            )
            if nonaktif_mode:
                saklar.disable()
                saklar.tooltip("Mode prategang total: sekunder sudah termasuk di PR")

            @k.aman
            def nyalakan(e: Any) -> None:
                _ubah(kode, "aktif")(e)
                isi.refresh()

            saklar.on_value_change(nyalakan)
            with ui.column().classes("gap-0 flex-1 min-w-0 overflow-hidden"):
                with ui.row().classes("items-center gap-2 no-wrap w-full overflow-hidden"):
                    ui.label(kode).classes("font-mono font-semibold text-primary")
                    ui.label(info["nama"]).classes("text-sm truncate min-w-0").tooltip(info["nama"])
                ui.label(f"Pasal {info['pasal']} · {info['tabel']}").classes(
                    "text-xs opacity-60 truncate"
                )

            @k.aman
            def nama(e: Any) -> None:
                mentah = str(e.value or "")
                bersih = sanitasi_nama(mentah) or kode
                if bersih != mentah:
                    ui.notify(f"Nama disesuaikan menjadi {bersih} (karakter legal MCT)")
                    e.sender.value = bersih
                if bersih != SESI.proyek.load_cases[kode].nama:
                    _ubah(kode, "nama")(bersih)

            masukan = (
                ui.input("Nama load case", value=lc.nama)
                .props(f"outlined dense debounce=600 maxlength={sni_data.panjang_nama_maks()}")
                .classes("w-40")
            )
            masukan.on_value_change(nama)
            if not lc.aktif:
                masukan.disable()
        if nonaktif_mode:
            ui.label("Tidak dipakai pada mode prategang total.").classes("text-xs opacity-60")
            return
        if not lc.aktif:
            return

        varian = info.get("varian") or {}
        if varian:

            @k.aman
            def pilih_varian(e: Any) -> None:
                dipilih = [v for v in varian if v in (e.value or [])]
                _ubah(kode, "varian")(dipilih)
                isi.refresh()

            ui.select(
                {v: f"{v} - {t}" for v, t in varian.items()},
                label="Varian yang ditinjau",
                value=[v for v in lc.varian if v in varian],
                multiple=True,
            ).props("outlined dense use-chips").classes("w-full").on_value_change(pilih_varian)
            if not lc.varian:
                ui.label(
                    "Tidak ada varian dipilih: beban ini tidak muncul di kombinasi mana pun (V-09)."
                ).classes("text-xs text-warning")
            if kode == "TA":
                k.tips_aktif_diam()

        if info.get("dimensi") == "penurunan":
            ui.number(
                "Jumlah skenario penurunan",
                value=lc.jumlah_skenario,
                min=1,
                max=50,
                step=1,
                format="%d",
            ).props("outlined dense debounce=500").classes("w-60").on_value_change(
                lambda e: _ubah(kode, "jumlah_skenario")(int(e.value)) if e.value else None
            )
        if info.get("dimensi") == "pola" or kode == "TA":
            ui.switch("Ikut pola papan catur", value=lc.ikut_pola).on_value_change(
                _ubah(kode, "ikut_pola")
            ).tooltip(
                "OQ-8: default tidak untuk TA; aktifkan bila tekanan tanah mengikuti lalu lintas."
                if kode == "TA"
                else "Satu load case per pola bentang terbeban"
            )

        if kode in sni_data.grup_sumber_cs():

            @k.aman
            def sumber(e: Any) -> None:
                _ubah(kode, "sumber")(e)
                if kode == "PR":
                    SESI.ubah(lambda p: p.ganti_mode_prategang(p.mode_prategang))
                isi.refresh()

            ui.select(LABEL_SUMBER_BEBAN, label="Sumber beban", value=lc.sumber).props(
                "outlined dense"
            ).classes("w-full").on_value_change(sumber)
            if lc.dari_cs:

                @k.aman
                def nama_cs(e: Any) -> None:
                    daftar = [x.strip() for x in str(e.value or "").splitlines() if x.strip()]
                    _ubah(kode, "nama_cs")(daftar)

                ui.textarea(
                    "Nama hasil construction stage (satu per baris)", value="\n".join(lc.nama_cs)
                ).props("outlined dense autogrow debounce=700").classes("w-full").on_value_change(
                    nama_cs
                )
                if lc.nama_cs:
                    isi_cs = " + ".join(f"CS, {n}, 1" for n in lc.nama_cs)
                    ui.label(
                        f"{p.nama_perantara(kode)} akan berisi: {isi_cs}. {kode} tidak ditulis "
                        "ke *STLDCASE karena hasil construction stage bukan static load case."
                    ).classes("text-xs opacity-70")
                else:
                    ui.label(
                        "Belum ada nama load case CS: combo perantara akan kosong (V-17)."
                    ).classes("text-xs text-negative")

        with (
            ui.expansion("Kode MIDAS (lanjutan)", icon="code")
            .classes("w-full text-sm")
            .props("dense")
        ):
            ui.label(
                "Kode MCT berbeda antar versi MIDAS. Bila impor ditolak karena salah satu kode, "
                "ubah di sini (OQ-2)."
            ).classes("text-xs opacity-70")
            with ui.row().classes("gap-3 items-center"):
                for field, label in (("lctype", "LCTYPE"), ("anal", "ANAL")):
                    ui.input(label, value=getattr(lc, field)).props(
                        "outlined dense debounce=600"
                    ).classes("w-28").on_value_change(
                        lambda e, f=field: _ubah(kode, f)(str(e.value).strip() or info[f])
                    )
                if (lc.lctype, lc.anal) != (info["lctype"], info["anal"]):
                    ui.label(f"Default: LCTYPE {info['lctype']}, ANAL {info['anal']}").classes(
                        "text-xs text-warning"
                    )

    with ui.card().classes("kartu p-4 gap-2 w-full").props("flat"):
        isi()


def _registri() -> Any:
    p = SESI.proyek
    try:
        return bangun(p, daftar_pola_proyek(p)), ""
    except ValueError as exc:
        return None, str(exc)


@ui.refreshable
def _ringkasan() -> None:
    p = SESI.proyek
    reg, galat = _registri()
    if reg is None:
        ui.label(galat).classes("text-negative")
        return
    with ui.row().classes("w-full gap-3"):
        k.metrik("Load case statik", str(len(reg.load_cases)), "ditulis ke *STLDCASE", "layers")
        k.metrik("Combo perantara", str(len(reg.perantara)), "C_<nama>", "merge_type")
        k.metrik(
            "Tipe beban aktif", str(sum(1 for kk in p.load_cases if p.aktif(kk))), "", "toggle_on"
        )


def _baris_pratinjau() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    reg, _ = _registri()
    if reg is None:
        return [], []
    lc = [
        {
            "Nama": x.nama,
            "Kode": x.kode,
            "LCTYPE": x.lctype,
            "ANAL": x.anal,
            "Pola": x.pola or "",
            "Deskripsi": x.deskripsi,
        }
        for x in reg.load_cases
    ]
    per = [
        {
            "Nama": c.nama,
            "Isi": " + ".join(f"{a},{n},{f:g}" for a, n, f in c.anggota),
            "Keterangan": c.deskripsi,
        }
        for c in reg.perantara
    ]
    return lc, per


def _pratinjau() -> None:
    """Ringkasan dan tabel load case final.

    Tab dan tabel dibangun sekali; saat proyek berubah hanya isinya yang diganti
    sehingga tab yang dipilih, urutan, dan posisi gulir tabel tetap.
    """
    _ringkasan()
    lc, per = _baris_pratinjau()
    with ui.tabs().classes("w-full").mark("loadcase-tab") as tab:
        t_lc = ui.tab("Load case")
        t_per = ui.tab("Combo perantara")
    with ui.tab_panels(tab, value=t_lc).classes("w-full bg-transparent"):
        with ui.tab_panel(t_lc).classes("p-0"):
            grid_lc = k.tabel(lc, tinggi="h-80").mark("loadcase-tabel-lc")
        with ui.tab_panel(t_per).classes("p-0"):
            grid_per = k.tabel(per, tinggi="h-80").mark("loadcase-tabel-perantara")

    def perbarui() -> None:
        baru_lc, baru_per = _baris_pratinjau()
        k.isi_tabel(grid_lc, baru_lc)
        k.isi_tabel(grid_per, baru_per)

    SESI.dengar(_ringkasan.refresh)
    SESI.dengar_untuk(grid_lc, perbarui)


def halaman() -> None:
    k.judul_halaman(
        "Load Case",
        "Tipe beban yang ditinjau, variannya, dan nama load case di MIDAS",
        "layers",
    )
    ui.label(
        "Beban yang dinonaktifkan tidak muncul di load case, kombinasi, laporan, maupun MCT "
        "(F-3.4)."
    ).classes("text-sm opacity-70")

    with k.kartu("Mode prategang", "linear_scale"):
        ui.html(CATATAN_PRATEGANG, sanitize=False).classes("text-sm opacity-80")

        @k.aman
        def mode(e: Any) -> None:
            SESI.ubah(lambda p: p.ganti_mode_prategang(e.value))
            ui.navigate.reload()

        ui.toggle(LABEL_MODE_PRATEGANG, value=SESI.proyek.mode_prategang).props(
            "no-caps unelevated"
        ).on_value_change(mode)

    semua = sni_data.tipe_beban()
    for kategori, judul, ikon in KATEGORI:
        kode = [kk for kk, info in semua.items() if info["kategori"] == kategori]
        with ui.row().classes("items-center gap-2 mt-2"):
            ui.icon(ikon).classes("text-primary")
            ui.label(judul).classes("text-lg font-semibold")
            ui.badge(str(len(kode)), color="grey-6").props("outline")
        with ui.grid(columns="repeat(auto-fill, minmax(420px, 1fr))").classes("w-full gap-3"):
            for kk in kode:
                _kartu(kk, semua[kk])

    with k.kartu("Pratinjau daftar load case final", "preview"):
        _pratinjau()
