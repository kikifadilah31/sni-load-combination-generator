"""Halaman Load Case: tipe beban, varian, nama, sumber construction stage, kode MIDAS."""

from __future__ import annotations

from collections.abc import Callable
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


def _st() -> dict[str, Any]:
    """Baris yang rinciannya sedang dibuka, per tab peramban."""
    return k.state_halaman("loadcase", {"buka": []})


def _punya_rincian(kode: str, info: dict[str, Any]) -> bool:
    """Pada mode hitung, beban tanpa pilihan apa pun tidak perlu tombol rincian."""
    pilihan = info.get("varian") or info.get("dimensi") in ("penurunan", "pola") or kode == "TA"
    return bool(pilihan) or not SESI.hanya_hitung


def _ringkas(kode: str, info: dict[str, Any]) -> str:
    """Isi kolom Ringkasan: varian, skenario, pola, dan sumber beban."""
    lc = SESI.proyek.load_cases[kode]
    bagian: list[str] = []
    varian = info.get("varian") or {}
    if varian:
        bagian.append("varian " + ", ".join(lc.varian) if lc.varian else "tanpa varian (V-09)")
    if info.get("dimensi") == "penurunan":
        bagian.append(f"{lc.jumlah_skenario} skenario")
    if (info.get("dimensi") == "pola" or kode == "TA") and lc.ikut_pola:
        bagian.append("per pola bentang")
    if SESI.hanya_hitung:
        return " · ".join(bagian)
    if lc.dari_cs:
        bagian.append("construction stage" + ("" if lc.nama_cs else ", nama CS kosong (V-17)"))
    elif kode in sni_data.grup_sumber_cs():
        bagian.append("statik")
    if (lc.lctype, lc.anal) != (info["lctype"], info["anal"]):
        bagian.append("kode MIDAS diubah")
    return " · ".join(bagian)


def _baris(kode: str, info: dict[str, Any]) -> None:
    """Satu tipe beban: saklar, nama, ringkasan; klik untuk membuka rinciannya."""

    @ui.refreshable
    def isi() -> None:
        p = SESI.proyek
        lc = p.load_cases[kode]
        nonaktif_mode = kode == "PR_SEC" and p.mode_prategang == "total"
        aktif = lc.aktif and not nonaktif_mode
        buka = _st()["buka"]

        def buka_tutup() -> None:
            buka.remove(kode) if kode in buka else buka.append(kode)
            isi.refresh()

        @k.aman
        def nyalakan(e: Any) -> None:
            _ubah(kode, "aktif")(e)
            # Beban yang baru dinyalakan langsung menampilkan pilihannya.
            if e.value and kode not in buka:
                buka.append(kode)
            isi.refresh()

        @k.aman
        def nama(e: Any) -> None:
            mentah = str(e.value or "")
            bersih = sanitasi_nama(mentah) or kode
            if bersih != mentah:
                ui.notify(f"Nama disesuaikan menjadi {bersih} (huruf, angka, _ dan -)")
                e.sender.value = bersih
            if bersih != SESI.proyek.load_cases[kode].nama:
                _ubah(kode, "nama")(bersih)

        with ui.element("div").classes("lc-baris"):
            saklar = ui.switch(value=aktif).props(f'dense aria-label="Aktifkan {kode}"')
            saklar.mark(f"aktif-{kode}").on_value_change(nyalakan)
            with ui.column().classes("gap-0 min-w-0" + ("" if aktif else " redup")) as judul:
                with ui.row().classes("items-baseline gap-2 no-wrap w-full"):
                    ui.label(kode).classes("font-mono font-semibold text-primary shrink-0")
                    ui.label(info["nama"]).classes("text-sm truncate min-w-0").tooltip(info["nama"])
                ui.label(f"Pasal {info['pasal']} · {info['tabel']}").classes(
                    "teks-bantu truncate w-full"
                )
            masukan = ui.input(value=lc.nama).props(
                f"debounce=600 maxlength={sni_data.panjang_nama_maks()} "
                f'aria-label="Nama load case {kode}"'
            )
            masukan.on_value_change(nama)
            ringkas = ui.label(_ringkas(kode, info) if aktif else "").classes(
                "teks-bantu lc-ringkas"
            )
            if aktif and _punya_rincian(kode, info):
                judul.classes("cursor-pointer").on("click", buka_tutup)
                ringkas.classes("cursor-pointer").on("click", buka_tutup)
                ui.button(
                    icon="expand_less" if kode in buka else "expand_more", on_click=buka_tutup
                ).props(f'flat round dense size=sm aria-label="Rincian {kode}"').mark(
                    f"rinci-{kode}"
                )
            if not aktif:
                masukan.disable()
        if nonaktif_mode:
            saklar.disable()
            saklar.tooltip("Mode prategang total: sekunder sudah termasuk di PR")
            ui.label("Tidak dipakai pada mode prategang total.").classes("teks-bantu ml-14")
        elif aktif and kode in buka and _punya_rincian(kode, info):
            with ui.column().classes("lc-rinci gap-3"):
                _rinci(
                    kode,
                    info,
                    isi.refresh,
                    lambda: ringkas.set_text(_ringkas(kode, info)),
                )

    with ui.column().classes("lc-butir gap-0"):
        isi()


def _rinci(
    kode: str, info: dict[str, Any], segarkan: Callable[[], Any], ringkaskan: Callable[[], Any]
) -> None:
    """Pilihan lengkap satu tipe beban, di bawah barisnya."""
    p = SESI.proyek
    lc = p.load_cases[kode]
    varian = info.get("varian") or {}
    if varian:

        @k.aman
        def pilih_varian(e: Any) -> None:
            dipilih = [v for v in varian if v in (e.value or [])]
            _ubah(kode, "varian")(dipilih)
            segarkan()

        ui.select(
            {v: f"{v} - {t}" for v, t in varian.items()},
            label="Varian yang ditinjau",
            value=[v for v in lc.varian if v in varian],
            multiple=True,
        ).props("use-chips").classes("w-full").on_value_change(pilih_varian)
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
        ).props("debounce=500").classes("w-60").on_value_change(
            lambda e: (
                (_ubah(kode, "jumlah_skenario")(int(e.value)), ringkaskan()) if e.value else None
            )
        )
    if info.get("dimensi") == "pola" or kode == "TA":
        ui.switch("Ikut pola papan catur", value=lc.ikut_pola).on_value_change(
            lambda e: (_ubah(kode, "ikut_pola")(e), ringkaskan())
        ).tooltip(
            "OQ-8: default tidak untuk TA; aktifkan bila tekanan tanah mengikuti lalu lintas."
            if kode == "TA"
            else "Satu load case per pola bentang terbeban"
        )

    if SESI.hanya_hitung:
        return
    if kode in sni_data.grup_sumber_cs():

        @k.aman
        def sumber(e: Any) -> None:
            _ubah(kode, "sumber")(e)
            if kode == "PR":
                SESI.ubah(lambda p: p.ganti_mode_prategang(p.mode_prategang))
            segarkan()

        ui.select(LABEL_SUMBER_BEBAN, label="Sumber beban", value=lc.sumber).classes(
            "w-full"
        ).on_value_change(sumber)
        if lc.dari_cs:

            @k.aman
            def nama_cs(e: Any) -> None:
                daftar = [x.strip() for x in str(e.value or "").splitlines() if x.strip()]
                _ubah(kode, "nama_cs")(daftar)
                tulis_pesan()
                ringkaskan()

            ui.textarea(
                "Nama hasil construction stage (satu per baris)", value="\n".join(lc.nama_cs)
            ).props("autogrow debounce=700").classes("w-full").on_value_change(nama_cs)
            pesan = ui.label()

            def tulis_pesan() -> None:
                nama = SESI.proyek.load_cases[kode].nama_cs
                pesan.classes(replace="teks-bantu" if nama else "text-xs text-negative")
                pesan.set_text(
                    f"{SESI.proyek.nama_perantara(kode)} akan berisi: "
                    + " + ".join(f"CS, {n}, 1" for n in nama)
                    + f". {kode} tidak ditulis ke *STLDCASE karena bukan static load case."
                    if nama
                    else "Belum ada nama load case CS: combo perantara akan kosong (V-17)."
                )

            tulis_pesan()

    with (
        ui.expansion("Kode MIDAS (lanjutan)", icon="code").classes("w-full text-sm").props("dense")
    ):
        ui.label(
            "Kode MCT berbeda antar versi MIDAS. Bila impor ditolak karena salah satu kode, "
            "ubah di sini (OQ-2)."
        ).classes("teks-bantu")
        with ui.row().classes("gap-3 items-center"):
            for field, label in (("lctype", "LCTYPE"), ("anal", "ANAL")):
                ui.input(label, value=getattr(lc, field)).props("debounce=600").classes(
                    "w-28"
                ).on_value_change(
                    lambda e, f=field: (
                        _ubah(kode, f)(str(e.value).strip() or info[f]),
                        ringkaskan(),
                    )
                )
            if (lc.lctype, lc.anal) != (info["lctype"], info["anal"]):
                ui.label(f"Default: LCTYPE {info['lctype']}, ANAL {info['anal']}").classes(
                    "text-xs text-warning"
                )


def _registri() -> Any:
    p = SESI.efektif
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
    aktif = ("Tipe beban aktif", str(sum(1 for kk in p.load_cases if p.aktif(kk))), "")
    if SESI.hanya_hitung:
        k.baris_nilai([aktif, ("Load case", str(len(reg.load_cases)), "")])
        return
    k.baris_nilai(
        [
            aktif,
            ("Load case statik", str(len(reg.load_cases)), "Ditulis ke *STLDCASE"),
            ("Combo perantara", str(len(reg.perantara)), "Bernama C_<nama load case>"),
        ]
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
    if SESI.hanya_hitung:
        lc = [{kk: v for kk, v in b.items() if kk not in ("LCTYPE", "ANAL")} for b in lc]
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
    with (
        ui.tabs()
        .props("no-caps align=left active-color=primary")
        .classes("w-full tab-rapat")
        .mark("loadcase-tab")
    ) as tab:
        t_lc = ui.tab("Load case")
        t_per = ui.tab("Combo perantara")
        t_per.set_visibility(not SESI.hanya_hitung)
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
        "Beban yang nonaktif tidak muncul di kombinasi maupun berkas keluaran",
        "layers",
    )
    p = SESI.proyek
    with k.kartu(
        "Mode prategang",
        "linear_scale",
        bantuan="Total: efek primer dan sekunder dihitung sebagai satu beban PR. Terpisah: "
        "sekunder menjadi beban PR_SEC sendiri dan dijumlahkan di kombinasi."
        if SESI.hanya_hitung
        else CATATAN_PRATEGANG,
    ):

        @k.aman
        def mode(e: Any) -> None:
            SESI.ubah(lambda p: p.ganti_mode_prategang(e.value))
            ui.navigate.reload()

        with ui.row().classes("w-full items-center gap-4"):
            ui.toggle(
                {kk: v.split(" - ")[0] for kk, v in LABEL_MODE_PRATEGANG.items()},
                value=p.mode_prategang,
            ).props("no-caps unelevated").on_value_change(mode)
            keterangan = LABEL_MODE_PRATEGANG[p.mode_prategang].split(" - ", 1)[1]
            if SESI.hanya_hitung:
                keterangan = keterangan.split(" (", 1)[0]
            ui.label(keterangan).classes("teks-sub")

    for kategori, judul, ikon in KATEGORI:
        _daftar(kategori, judul, ikon)

    with k.kartu("Pratinjau daftar load case final", "preview"):
        _pratinjau()


def _daftar(kategori: str, judul: str, ikon: str) -> None:
    """Satu kelompok beban; kelompok pelaksanaan tertutup bila tidak ada yang aktif."""
    semua = sni_data.tipe_beban()
    kode = [kk for kk, info in semua.items() if info["kategori"] == kategori]

    def hitung() -> str:
        return f"{sum(SESI.proyek.aktif(kk) for kk in kode)} dari {len(kode)} aktif"

    def isi() -> None:
        with ui.element("div").classes("lc-wadah"):
            with ui.element("div").classes("lc-baris teks-bantu pb-1"):
                ui.label("Aktif")
                ui.label("Tipe beban")
                ui.label("Nama" if SESI.hanya_hitung else "Nama di MIDAS")
                ui.label("Ringkasan").classes("lc-ringkas")
                ui.element("div")
            for kk in kode:
                _baris(kk, semua[kk])

    if kategori == "pelaksanaan":
        with k.panel_lipat(
            judul, ikon, hitung(), terbuka=any(SESI.proyek.aktif(kk) for kk in kode)
        ) as panel:
            isi()
        SESI.dengar_untuk(panel, lambda: panel.props(f'caption="{hitung()}"'))
        return
    with k.kartu():
        with ui.row().classes("w-full items-center gap-2 no-wrap"):
            ui.icon(ikon, size="sm").classes("text-primary")
            ui.label(judul).classes("judul-kartu")
            ui.space()
            jumlah = ui.label(hitung()).classes("rujukan")
        isi()
    SESI.dengar_untuk(jumlah, lambda: jumlah.set_text(hitung()))
