"""Halaman Faktor Beban: kombinasi dasar, opsi ekspansi, tab desain, matriks, override."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from core import sni_data
from core.combos import kombinasi_dipakai
from core.factors import Konteks, resolve, ringkasan_faktor_sh
from core.label import (
    CATATAN_KONSTRUKSI,
    KETERANGAN_EDISI,
    LABEL_EDISI_AASHTO,
    LABEL_FAKTOR_SH,
    LABEL_ITYPE,
    LABEL_LAYAN_II,
    LABEL_MODE_REFERENSI,
)
from core.models import Proyek
from ui_nicegui import komponen as k
from ui_nicegui.state import SESI

TAB_DESAIN = ("GEN", "CONC", "STEEL")


def matriks(p: Proyek) -> tuple[list[dict[str, Any]], dict[tuple[str, str], str]]:
    """Baris matriks faktor (kombinasi dasar x tipe beban) beserta rujukan per sel.

    Sel bertanda ``*`` menyimpang dari default SNI (override atau opsi non-SNI).
    """
    kode_beban = [kk for kk in sni_data.tipe_beban() if p.aktif(kk)]
    baris: list[dict[str, Any]] = []
    sumber: dict[tuple[str, str], str] = {}
    for dasar in kombinasi_dipakai(p):
        info = sni_data.kombinasi_dasar()[dasar]
        ctx = Konteks(kombinasi=dasar, keadaan_batas=info["keadaan_batas"], ada_beban_hidup=True)
        rec: dict[str, Any] = {
            "Kombinasi": dasar,
            "Nama": info["nama"],
            "Keadaan": info["keadaan_batas"],
        }
        for kode in kode_beban:
            lc = p.load_cases[kode]
            f = resolve(kode, ctx, p, varian_beban=lc.varian[0] if lc.varian else None)
            rec[kode] = "-" if f is None else f"{f.nilai:g}" + (" *" if f.deviasi else "")
            if f is not None:
                sumber[(dasar, kode)] = f.sumber
        baris.append(rec)
    return baris, sumber


def _opsi(field: str) -> Any:
    @k.aman
    def tulis(e: Any) -> None:
        nilai = getattr(e, "value", e)
        if nilai is None or nilai == getattr(SESI.proyek.opsi_kombinasi, field):
            return
        SESI.perbarui("opsi_kombinasi", **{field: nilai})

    return tulis


def _centang(kode: str) -> Any:
    @k.aman
    def tulis(e: Any) -> None:
        aktif = dict(SESI.proyek.opsi_kombinasi.kombinasi_aktif)
        aktif[kode] = bool(e.value)
        SESI.perbarui("opsi_kombinasi", kombinasi_aktif=aktif)

    return tulis


def _kotak_kombinasi(daftar: list[str]) -> None:
    opsi = SESI.proyek.opsi_kombinasi
    with ui.grid(columns="repeat(auto-fill, minmax(260px, 1fr))").classes("w-full gap-1"):
        for kode in daftar:
            info = sni_data.kombinasi_dasar()[kode]
            label = f"{kode} - {info['nama']}" + (" (non-SNI)" if info.get("non_sni") else "")
            c = ui.checkbox(label, value=opsi.menyala(kode)).on_value_change(_centang(kode))
            if info.get("deskripsi"):
                c.tooltip(info["deskripsi"])
            edisi = info.get("edisi")
            if edisi and opsi.edisi_aashto not in edisi:
                c.disable()


@ui.refreshable
def _konstruksi() -> None:
    opsi = SESI.proyek.opsi_kombinasi
    if not opsi.tinjau_konstruksi:
        return
    ui.select(LABEL_EDISI_AASHTO, label="Edisi AASHTO LRFD", value=opsi.edisi_aashto).props(
        "outlined dense"
    ).classes("w-full max-w-xl").on_value_change(
        lambda e: (_opsi("edisi_aashto")(e), _konstruksi.refresh())
    )
    semua = sni_data.kombinasi_dasar()
    _kotak_kombinasi([kk for kk, i in semua.items() if i.get("kelompok") == "konstruksi_aashto"])
    ui.label(KETERANGAN_EDISI[opsi.edisi_aashto]).classes("text-xs opacity-70")


@ui.refreshable
def _ringkasan_sh() -> None:
    ui.label(ringkasan_faktor_sh(SESI.proyek)).classes("text-xs opacity-70")
    if SESI.proyek.opsi_kombinasi.kuat_iv_aashto:
        ui.label(
            "Opsi non-SNI aktif: gamma_p Kuat IV = 1,50 untuk MS dan MA, tercetak sebagai "
            "DEVIASI di laporan (V-08)."
        ).classes("text-xs text-warning")


@ui.refreshable
def _tab_desain() -> None:
    p = SESI.proyek
    tab = p.opsi_kombinasi.tab_desain
    baris = [
        {
            "Kombinasi": d,
            "Nama": sni_data.kombinasi_dasar()[d]["nama"],
            **{t: t in tab.get(d, []) for t in TAB_DESAIN},
        }
        for d in kombinasi_dipakai(p)
    ]

    def simpan(rows: list[dict[str, Any]]) -> None:
        baru = dict(SESI.proyek.opsi_kombinasi.tab_desain)
        for r in rows:
            baru[str(r["Kombinasi"])] = [t for t in TAB_DESAIN if r.get(t)] or ["GEN"]
        SESI.perbarui("opsi_kombinasi", tab_desain=baru)

    k.tabel_edit(
        [
            {"field": "Kombinasi", "editable": False, "width": 110},
            {"field": "Nama", "editable": False, "flex": 1},
            *({"field": t, "cellDataType": "boolean", "width": 90} for t in TAB_DESAIN),
        ],
        baris,
        simpan,
        tinggi="h-72",
    )


def _kolom_matriks(kolom: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "field": c,
            "pinned": "left" if c in ("Kombinasi",) else None,
            "width": 110 if c in ("Kombinasi", "Keadaan") else (220 if c == "Nama" else 82),
        }
        for c in kolom
    ]


def _rujukan(sumber: dict[tuple[str, str], str], dasar: str) -> list[dict[str, Any]]:
    return [{"Tipe beban": kode, "Rujukan": s} for (d, kode), s in sumber.items() if d == dasar]


def _matriks() -> None:
    """Matriks faktor dan rujukan pasal per sel.

    Grid dan pilihan kombinasi dasar dibangun sekali; saat proyek berubah hanya
    isinya yang diganti sehingga pilihan dan posisi gulir pengguna tetap.
    """
    st = k.state_halaman("faktor", {"dasar": None})
    kosong = ui.label("Tidak ada kombinasi dasar aktif.").classes("opacity-70")
    with ui.column().classes("w-full gap-2") as isi:
        grid = (
            ui.aggrid(
                {
                    "columnDefs": [],
                    "rowData": [],
                    "defaultColDef": {"resizable": True, "sortable": False},
                },
                auto_size_columns=False,
            )
            .classes("w-full h-[420px]")
            .mark("faktor-matriks")
        )
        ui.label("Rujukan pasal per sel").classes("text-sm font-medium mt-2")
        pilih = (
            ui.select([], label="Kombinasi dasar")
            .props("outlined dense")
            .classes("w-60")
            .mark("faktor-rujukan-dasar")
        )
        grid_rujukan = k.tabel([], tinggi="h-56", flex=1)

    def ganti_dasar(e: Any) -> None:
        st["dasar"] = e.value
        k.isi_tabel(grid_rujukan, _rujukan(matriks(SESI.proyek)[1], e.value or ""), flex=1)

    pilih.on_value_change(ganti_dasar)

    def perbarui() -> None:
        baris, sumber = matriks(SESI.proyek)
        kosong.set_visibility(not baris)
        isi.set_visibility(bool(baris))
        kolom = _kolom_matriks(list(baris[0]) if baris else [])
        if grid.options.get("columnDefs") != kolom or grid.options.get("rowData") != baris:
            grid.options["columnDefs"] = kolom
            grid.options["rowData"] = baris
            grid.update()
        pilihan = sorted({d for d, _ in sumber})
        if st["dasar"] not in pilihan:
            st["dasar"] = pilihan[0] if pilihan else None
        if pilih.options != pilihan:
            pilih.set_options(pilihan, value=st["dasar"])
        elif pilih.value != st["dasar"]:
            pilih.value = st["dasar"]
        k.isi_tabel(grid_rujukan, _rujukan(sumber, st["dasar"] or ""), flex=1)

    perbarui()
    SESI.dengar_untuk(grid, perbarui)


@ui.refreshable
def _override() -> None:
    p = SESI.proyek
    dipakai = kombinasi_dipakai(p)
    kode = [kk for kk in sni_data.tipe_beban() if p.aktif(kk)]
    with ui.row().classes("w-full gap-3 items-end no-wrap"):
        dasar = (
            ui.select(dipakai, label="Kombinasi", value=dipakai[0] if dipakai else None)
            .props("outlined dense")
            .classes("w-40")
        )
        beban = (
            ui.select(kode, label="Tipe beban", value=kode[0] if kode else None)
            .props("outlined dense")
            .classes("w-36")
        )
        nilai = (
            ui.number("Faktor", value=1.0, step=0.05, format="%.4g")
            .props("outlined dense")
            .classes("w-32")
        )
        alasan = (
            ui.input("Alasan (wajib, mis. mengikuti praktik AASHTO)")
            .props("outlined dense")
            .classes("flex-1")
            .mark("alasan-override")
        )

        @k.aman
        def pasang() -> None:
            teks = (alasan.value or "").strip()
            if len(teks) < 3:
                ui.notify("Alasan wajib diisi minimal 3 karakter", type="negative")
                return
            if not dasar.value or not beban.value or nilai.value is None:
                return
            d, kb, v = str(dasar.value), str(beban.value), float(nilai.value)
            SESI.ubah(lambda pr: pr.set_override(d, kb, v, teks))
            ui.notify(
                f"Override {d}.{kb} = {v:g} tercatat", type="positive", position="bottom-right"
            )
            _override.refresh()

        ui.button("Pasang", icon="push_pin", on_click=pasang).props(
            "unelevated no-caps color=primary"
        ).mark("pasang-override")

    if not p.matriks_faktor:
        ui.label("Belum ada override. Seluruh faktor memakai default SNI 1725:2016.").classes(
            "text-sm opacity-70"
        )
        return
    with ui.list().props("separator bordered").classes("w-full rounded-lg"):
        for d, sel in p.matriks_faktor.items():
            for kb, ov in sel.items():
                with ui.item():
                    with ui.item_section():
                        ui.item_label(f"{d}.{kb} = {ov.nilai:g}").classes("font-medium")
                        ui.item_label(ov.alasan).props("caption")
                    with ui.item_section().props("side"):

                        @k.aman
                        def hapus(d: str = d, kb: str = kb) -> None:
                            SESI.ubah(lambda pr: pr.hapus_override(d, kb))
                            _override.refresh()

                        ui.button(icon="delete", on_click=hapus).props(
                            "flat round dense color=negative"
                        )


def halaman() -> None:
    k.judul_halaman(
        "Faktor Beban", "Matriks Tabel 1 SNI 1725:2016 dan opsi ekspansi kombinasi", "functions"
    )
    p = SESI.proyek
    opsi = p.opsi_kombinasi
    semua = sni_data.kombinasi_dasar()

    with k.kartu("Kombinasi dasar yang digenerate", "checklist"):
        _kotak_kombinasi(
            [kk for kk, i in semua.items() if i.get("kelompok") != "konstruksi_aashto"]
        )

    with k.kartu("Kombinasi masa konstruksi (AASHTO 5.12.5.3)", "construction"):
        ui.html(CATATAN_KONSTRUKSI, sanitize=False).classes("text-sm opacity-80")
        ui.switch("Tinjau masa konstruksi", value=opsi.tinjau_konstruksi).on_value_change(
            lambda e: (_opsi("tinjau_konstruksi")(e), _konstruksi.refresh())
        )
        _konstruksi()

    with ui.row().classes("w-full gap-5 items-start"):
        with k.kartu("Opsi ekspansi", "tune", kelas="flex-1 min-w-[420px]"):
            ui.switch(
                "Varian gamma_p maksimum & minimum (_MX / _MN)", value=opsi.gamma_p_min_max
            ).on_value_change(_opsi("gamma_p_min_max")).tooltip(
                "Ps.6.1: faktor dipilih yang menghasilkan pengaruh terbesar; "
                "menggandakan kombinasi ultimit"
            )
            ui.switch(
                "Set terpisah gamma_EUn gaya & deformasi (_UG / _UD)",
                value=opsi.gamma_eun_gaya_deformasi,
            ).on_value_change(_opsi("gamma_eun_gaya_deformasi"))
            ui.switch(
                "gamma_p Kuat IV = 1,50 (praktik AASHTO, non-SNI)", value=opsi.kuat_iv_aashto
            ).on_value_change(lambda e: (_opsi("kuat_iv_aashto")(e), _ringkasan_sh.refresh()))
            ui.select(
                LABEL_FAKTOR_SH, label="Faktor beban SH (susut & rangkak)", value=opsi.faktor_sh
            ).props("outlined dense").classes("w-full").on_value_change(
                lambda e: (_opsi("faktor_sh")(e), _ringkasan_sh.refresh())
            )
            _ringkasan_sh()
            ui.select(
                LABEL_LAYAN_II, label="Layan II (kontrol leleh baja)", value=opsi.layan_ii
            ).props("outlined dense").classes("w-full").on_value_change(_opsi("layan_ii"))
            ui.number(
                "Ambang peringatan jumlah kombinasi",
                value=opsi.ambang_peringatan,
                min=1,
                step=100,
                format="%d",
            ).props("outlined dense debounce=500").classes("w-full").on_value_change(
                lambda e: _opsi("ambang_peringatan")(int(e.value)) if e.value else None
            )

        with k.kartu("Tab desain & tipe kombinasi MIDAS", "tab", kelas="flex-1 min-w-[420px]"):
            ui.select(
                LABEL_ITYPE, label="Tipe kombinasi (iTYPE)", value=opsi.tipe_kombinasi_midas
            ).props("outlined dense").classes("w-full").on_value_change(
                _opsi("tipe_kombinasi_midas")
            )
            ui.select(
                LABEL_MODE_REFERENSI, label="Struktur referensi baris", value=opsi.mode_referensi
            ).props("outlined dense").classes("w-full").on_value_change(_opsi("mode_referensi"))
            ui.switch(
                "Combo perantara berstatus ACTIVE", value=opsi.combo_perantara_aktif
            ).on_value_change(_opsi("combo_perantara_aktif")).tooltip(
                "Matikan agar combo perantara tidak mengotori tabel hasil MIDAS (F-6.5.3)"
            )
            ui.label("Tab desain per kombinasi dasar").classes("text-sm font-medium")
            _tab_desain()

    with k.kartu(
        "Matriks faktor beban",
        "grid_on",
        'Nilai "-" = tidak ditinjau (tidak ditulis ke MCT); "*" = menyimpang dari default SNI. '
        "Nilai varian gamma_p maksimum; varian minimum dan temperatur dihitung saat generate.",
    ):
        _matriks()

    with k.kartu(
        "Override manual",
        "edit",
        "Override wajib beralasan, dicatat di log audit, dan dicetak sebagai DEVIASI (F-5.9). "
        "Nilai override dipakai apa adanya - faktor eta tidak dikalikan lagi.",
    ):
        _override()

    with k.kartu("Dasar teori", "school"):
        for kunci in ("kombinasi", "gamma_p", "sh_segmental", "asd_gempa"):
            k.rumus(kunci)
            ui.separator()

    SESI.dengar(_tab_desain.refresh)
