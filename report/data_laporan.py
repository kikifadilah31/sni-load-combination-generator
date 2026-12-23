"""Isi laporan PDF sebagai data JSON untuk templat Typst.

Templat ``report/typst/laporan.typ`` hanya mengatur tata letak dan teks teori;
seluruh angka proyek disiapkan di sini sebagai string terformat dan tabel
(daftar baris berisi string). Fungsi yang dipakai sama dengan antarmuka dan
CSV, sehingga angka di laporan identik dengan yang ditampilkan dan ditulis ke
MCT. Gambar grafik dikembalikan terpisah sebagai bytes PNG.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from core import rumus as rumus_mod
from core import sni_data
from core.factors import Konteks, resolve
from core.mode import mode_hitung, proyek_hitung

if TYPE_CHECKING:
    from core.models import Proyek
    from core.pipeline import Paket

#: Teks disclaimer wajib (PRD 13.3), markdown ``**tebal**``.
DISCLAIMER = (
    "Perangkat ini adalah alat bantu perhitungan beban, penyusunan kombinasi, dan input "
    "pembebanan MIDAS Civil, disusun berdasarkan SNI 1725:2016. Perangkat ini "
    "**tidak menggantikan** pertimbangan teknis perencana. Seluruh load case, faktor beban, "
    "kombinasi, dan hasil analisis wajib diverifikasi oleh perencana yang berkompeten "
    "sebelum digunakan untuk perencanaan. Penyusun tidak bertanggung jawab atas kerugian "
    "akibat penggunaan keluaran perangkat ini. Pembebanan khusus di luar SNI 1725:2016 dan "
    "modifikasi dengan izin pemilik pekerjaan (Pasal 1) menjadi tanggung jawab perencana."
)

#: Lebar kolom tetap lampiran matriks (mm): nama kombinasi, kombinasi dasar, tab.
LEBAR_KOLOM_TETAP = (44.0, 13.0, 15.0)
#: Lebar minimum kolom load case agar angka empat desimal tetap muat.
LEBAR_KOLOM_LC_MIN = 12.0
#: Lebar bersih halaman landscape A4 setelah margin.
LEBAR_HALAMAN_LANDSCAPE = 262.0


def _f(x: object, fmt: str = "g", kosong: str = "-") -> str:
    return format(x, fmt) if isinstance(x, (int, float)) and not isinstance(x, bool) else kosong


def _ya(b: bool) -> str:
    return "ya" if b else "tidak"


def _tabel(kepala: list[str], baris: list[list[Any]], **lain: Any) -> dict[str, Any]:
    return {"kepala": kepala, "baris": [[str(x) for x in b] for b in baris], **lain}


# ---------------------------------------------------------------------------
# Matriks teraplikasi (dipakai juga oleh uji)
# ---------------------------------------------------------------------------
def urutan_kolom(paket: Paket) -> list[str]:
    """Nama load case yang dirujuk kombinasi, diurutkan mengikuti registry.

    Urutan kemunculan pertama menghasilkan kolom berselang-seling (TD_1, TB_1,
    TR_1, TD_2, ...). Mengikuti urutan registry membuat load case sejenis
    berkumpul sehingga matriksnya jauh lebih mudah dipindai.
    """
    dipakai = {b.load_case for k in paket.hasil.kombinasi for b in k.baris}
    urutan = [c.nama for c in paket.hasil.registry.perantara]
    urutan += [lc.nama for lc in paket.hasil.registry.load_cases]
    hasil: list[str] = []
    for nama in urutan:
        if nama in dipakai and nama not in hasil:
            hasil.append(nama)
    return hasil


def blok_kolom(kolom: list[str]) -> list[list[str]]:
    """Pecah kolom load case menjadi blok yang muat satu halaman landscape."""
    sisa = LEBAR_HALAMAN_LANDSCAPE - sum(LEBAR_KOLOM_TETAP)
    per_blok = max(1, int(sisa // LEBAR_KOLOM_LC_MIN))
    return [kolom[i : i + per_blok] for i in range(0, len(kolom), per_blok)]


# ---------------------------------------------------------------------------
# Bagian-bagian
# ---------------------------------------------------------------------------
def _meta(proyek: Proyek) -> dict[str, Any]:
    m = proyek.meta
    return {
        "nama_proyek": m.nama_proyek,
        "lokasi": m.lokasi or "-",
        "no_dokumen": f"{m.no_dokumen or '-'}  Rev {m.revisi}",
        "penyusun": m.penyusun or "-",
        "pemeriksa": m.pemeriksa or "-",
        "tanggal": m.tanggal.isoformat(),
        "hash": proyek.hash8,
        "versi": proyek.tool_version,
        "catatan": m.catatan or "-",
    }


def _data_proyek(paket: Paket) -> dict[str, Any]:
    from core.loads.lane_d import ringkas_geometri

    p = paket.proyek
    r = ringkas_geometri(p.geometri, p.material)
    d = sni_data.sni()
    lbl3, lbl4, lblq = d["tabel_3"]["label"], d["tabel_4"]["label"], d["gamma_EQ"]["label"]
    baris: list[list[Any]] = [
        ["Tipe struktur", p.geometri.tipe, "-"],
        ["Jumlah bentang", r["n_bentang"], "-"],
        ["Panjang bentang (m)", ", ".join(f"{x:g}" for x in p.geometri.bentang_m), "-"],
        ["Panjang total (m)", f"{r['panjang_total_m']:g}", "-"],
        ["L_av (m)", f"{r['l_av_m']:.4g}", "Ps.8.6"],
        ["L_max (m)", f"{r['l_max_m']:g}", "Ps.8.6"],
        ["Bentang ekuivalen L_E (m)", f"{r['le_m']:.4f}", "Ps.8.6"],
        ["Faktor beban dinamis FBD", f"{r['fbd']:.0%} (hanya untuk BGT)", "Ps.8.6"],
        ["Lebar bersih (m)", f"{p.geometri.lebar_bersih_m:g}", "Tabel 11"],
        ["Lebar trotoar per sisi (m)", f"{p.geometri.lebar_trotoar_m:g}", "-"],
        ["Median", _ya(p.geometri.median), "Tabel 11"],
        [
            "Jumlah lajur (Tabel 11)",
            f"{r['jumlah_lajur_tabel']} - {r['keterangan_lajur']}",
            "Tabel 11",
        ],
        ["Jumlah lajur dipakai", r["jumlah_lajur"], "Tabel 11"],
        ["Faktor kepadatan lajur", f"{r['faktor_kepadatan_lajur']:g}", "Tabel 14"],
        ["Lebar terbeban B (m)", f"{p.geometri.lebar_terbeban_m:g}", "Ps.8.3.3"],
        ["Material bangunan atas", lbl3.get(p.material.bangunan_atas, ""), "Tabel 3"],
        ["Boks girder baja", _ya(p.material.boks_girder_baja), "Tabel 12/13"],
        ["Kondisi beban mati tambahan", lbl4.get(p.material.kondisi_ma, ""), "Tabel 4"],
        ["Klasifikasi kepentingan", lblq.get(p.klasifikasi.kepentingan, ""), "Ps.6.1"],
        ["gamma_EQ", f"{p.klasifikasi.gamma_eq:g}", "Ps.6.1"],
        [
            "eta_D x eta_R x eta_I",
            f"{p.eta.d:g} x {p.eta.r:g} x {p.eta.i:g} = {p.eta.total:.4f}"
            + ("" if p.eta.terapkan else " (tidak diterapkan)"),
            "Ps.5.5-5.7",
        ],
    ]
    return _tabel(["Besaran", "Nilai", "Rujukan"], baris)


def _load_case(paket: Paket) -> dict[str, Any]:
    from core.label import LABEL_MODE_PRATEGANG

    reg = paket.hasil.registry
    p = paket.proyek
    hanya_hitung = mode_hitung(p)
    kode_midas = [] if hanya_hitung else ["LCTYPE", "ANAL"]
    lc = _tabel(
        ["Nama", "Kode", *kode_midas, "Deskripsi", "Bentang"],
        [
            [
                x.nama,
                x.kode,
                *([] if hanya_hitung else [x.lctype, x.anal]),
                x.deskripsi,
                " ".join(map(str, x.bentang_terbeban)),
            ]
            for x in reg.load_cases
        ],
    )
    perantara = _tabel(
        ["Nama", "Isi", "Keterangan"],
        [
            [c.nama, " + ".join(f"{a},{n},{f:g}" for a, n, f in c.anggota), c.deskripsi]
            for c in reg.perantara
        ],
    )
    sumber_cs = [
        f"{k} ({', '.join(p.load_cases[k].nama_cs)})"
        for k in sni_data.grup_sumber_cs()
        if p.aktif(k) and p.load_cases[k].dari_cs
    ]
    return {
        "load_case": lc,
        "perantara": perantara if reg.perantara else None,
        "mode_prategang": LABEL_MODE_PRATEGANG[p.mode_prategang],
        "prategang_total": p.mode_prategang == "total",
        "sumber_cs": ", ".join(sumber_cs) or "tidak ada (seluruhnya load case statik)",
    }


def _pola(paket: Paket) -> dict[str, Any]:
    p = paket.proyek
    n = p.geometri.n_bentang
    ket = {
        "auto": "otomatis - pola penuh untuk n <= 3 bentang, tereduksi untuk n > 3",
        "penuh": "seluruh 2^n - 1 kombinasi bentang terbeban",
        "tereduksi": (
            "semua bentang terbeban, tiap bentang tunggal, selang-seling ganjil, "
            "selang-seling genap, dan tiap pasangan bentang bersebelahan"
        ),
        "kustom": "daftar pola ditentukan pengguna",
    }[p.pola.mode]
    baris = [
        [
            h.indeks,
            h.pola,
            *["■" if b == "1" else "·" for b in h.pola],
            " ".join(map(str, h.bentang_terbeban)),
            f"{h.l_terbeban_m:g}",
        ]
        for h in paket.hasil_pola
    ]
    return {
        "mode": p.pola.mode,
        "keterangan": ket,
        "jumlah": str(len(paket.hasil_pola)),
        "tabel": _tabel(
            ["#", "Pola", *[f"B{i + 1}" for i in range(n)], "Bentang terbeban", "L (m)"], baris
        ),
    }


def _lalu_lintas(paket: Paket) -> dict[str, Any]:
    p = paket.proyek
    hanya_hitung = mode_hitung(p)
    kepala = ["Pola", "Bentang", "L (m)", "q (kPa)", "FBD", "w_BTR (kN/m)", "P_BGT (kN)"]
    d = _tabel(
        kepala if hanya_hitung else [*kepala, "per garis"],
        [
            [
                h.pola,
                " ".join(map(str, h.bentang_terbeban)),
                f"{h.l_terbeban_m:g}",
                f"{h.q_kpa:.4f}",
                f"{h.fbd:.0%}",
                f"{h.w_btr_kn_per_m:.4f}",
                f"{h.p_bgt_kn:.4f}",
                f"{h.w_btr_per_garis:.4f} / {h.p_bgt_per_garis:.4f}",
            ][: len(kepala) + (not hanya_hitung)]
            for h in paket.hasil_pola
        ],
    )
    hasil: dict[str, Any] = {"d": d, "tb": None, "tr": None}
    if p.aktif("TB"):
        from core.loads.lane_d import rekap_tb

        tb = p.beban_tb
        hasil["tb"] = {
            "ringkasan": (
                "Gaya rem ditinjau pada bentang yang sama dengan BTR dan BGT di setiap pola."
                if hanya_hitung
                else f"Bentuk {tb.bentuk}, arah {tb.arah}, eksentrisitas "
                f"{tb.eksentrisitas_m:g} m pada sumbu {tb.arah_eksentrisitas}. Gaya rem "
                "diterapkan pada bentang yang sama dengan BTR dan BGT di setiap pola."
            ),
            "tabel": _tabel(
                ["Pola", "L (m)", "TB lajur (kN)", "Kriteria", "n", "m", "TB (kN)", "Penerapan"],
                [
                    [
                        r["Pola"],
                        f"{r['L (m)']:g}",
                        f"{r['TB lajur (kN)']:.3f}",
                        r["Kriteria"],
                        r["n lajur"],
                        f"{r['m']:g}",
                        f"{r['TB (kN)']:.3f}",
                        r["Penerapan per garis"],
                    ]
                    for r in rekap_tb(paket.hasil_pola, tb.bentuk)
                ],
            ),
        }
    if p.aktif("TR") and p.alinemen.segmen:
        from core.loads.alinemen import format_sta
        from core.loads.lane_d import rekap_tr, ringkas_alinemen

        tr = p.beban_tr
        penentu = (
            "terkecil di seluruh lengkung" if tr.radius_penentu == "terkecil" else "di titik BGT"
        )
        hasil["tr"] = {
            "ringkasan": (
                f"Kecepatan rencana {tr.kecepatan_kmh:g} km/jam, STA awal jembatan "
                f"{format_sta(p.alinemen.sta_awal_jembatan_m)}. Jari-jari penentu: {penentu}. "
                "Satu TR per lengkung, disebar merata sepanjang lengkung di jembatan. "
                + (
                    "Gaya ditinjau per bentang yang melengkung. "
                    if hanya_hitung
                    else f"Bentuk {tr.bentuk}, arah {tr.arah}, eksentrisitas "
                    f"{tr.eksentrisitas_m:g} m pada sumbu {tr.arah_eksentrisitas}. "
                )
                + "Gaya bekerja menjauhi pusat lengkung."
            ),
            "segmen": _tabel(
                ["Tipe", "STA awal", "STA akhir", "R awal (m)", "R akhir (m)", "Arah"],
                [
                    [
                        s.tipe,
                        format_sta(s.sta_awal_m),
                        format_sta(s.sta_akhir_m),
                        f"{s.r_awal_m:g}" if s.r_awal_m else "tak hingga",
                        f"{s.r_akhir_m:g}" if s.r_akhir_m else "tak hingga",
                        s.arah,
                    ]
                    for s in p.alinemen.segmen
                ],
            ),
            "per_bentang": _tabel(
                ["Bentang", "STA", "R terkecil (m)", "R di BGT (m)", "C", "TR lajur (kN)"],
                [
                    [
                        r["Bentang"],
                        r["STA"],
                        r["R terkecil (m)"],
                        r["R di titik BGT (m)"],
                        f"{r['C']:.5f}",
                        f"{r['TR lajur (kN)']:.3f}",
                    ]
                    for r in ringkas_alinemen(p)
                ],
            ),
            "tabel": _tabel(
                ["Pola", "Bentang", "R penentu (m)", "TR lajur (kN)", "n", "m", "TR (kN)"],
                [
                    [
                        r["Pola"],
                        r["Bentang"],
                        r["R penentu (m)"],
                        r["TR lajur (kN)"],
                        r["n lajur"],
                        f"{r['m']:g}",
                        f"{r['TR (kN)']:.3f}",
                    ]
                    for r in rekap_tr(paket.hasil_pola, tr.bentuk)
                ],
            ),
        }
    return hasil


def _angin(paket: Paket, gambar: dict[str, bytes]) -> dict[str, Any] | None:
    p = paket.proyek
    if not (p.aktif("EWS") or p.aktif("EWL") or p.aktif("EWK")):
        return None
    from core.loads.angin import (
        data_angin,
        faktor_konstruksi,
        info_komponen,
        kecepatan_rencana,
        minimum_kn_m,
        pb_sudut,
        profil_angin,
        rekap_angin,
        rekap_angin_elemen,
    )
    from report.profil_gambar import png_profil_angin

    ba = p.beban_angin
    penampang = ba.sumber_tinggi == "penampang"
    hulu = data_angin()["tabel_28"][ba.kondisi_hulu]
    ewk = p.aktif("EWK")
    kepala = ["Sudut", "P_D lat (MPa)", "P_D long (MPa)", "EWS lat", "EWS long"]
    kepala += ["EWL lat", "EWL long"] + (["EWK lat", "EWK long"] if ewk else [])
    per_sudut = []
    for r in rekap_angin(p):
        baris = [
            f"{r['Sudut (deg)']}°",
            f"{r['P_D lateral (MPa)']:.6f}",
            f"{r['P_D longitudinal (MPa)']:.6f}",
            f"{r['EWS lateral (kN/m)']:.4f}",
            f"{r['EWS longitudinal (kN/m)']:.4f}",
            f"{r['EWL lateral (kN/m)']:.4f}",
            f"{r['EWL longitudinal (kN/m)']:.4f}",
        ]
        if ewk:
            baris += [
                _f(r.get("EWK lateral (kN/m)"), ".4f"),
                _f(r.get("EWK longitudinal (kN/m)"), ".4f"),
            ]
        per_sudut.append(baris)
    per_elemen = None
    if penampang:
        kepala_e = ["Elemen", "Bentang", "H_I (m)", "H_J (m)", "w_I (kN/m)", "w_J (kN/m)", "Min"]
        if ewk:
            kepala_e += ["EWK_I", "EWK_J"]
        baris_e = []
        for r in rekap_angin_elemen(p):
            b = [
                r["No"],
                r.get("Bentang") or "-",
                _f(r.get("H_I (m)"), ".3f"),
                _f(r.get("H_J (m)"), ".3f"),
                _f(r.get("w_I (kN/m)"), ".3f"),
                _f(r.get("w_J (kN/m)"), ".3f"),
                r.get("Minimum", ""),
            ]
            if ewk:
                b += [_f(r.get("EWK_I (kN/m)"), ".3f"), _f(r.get("EWK_J (kN/m)"), ".3f")]
            baris_e.append(b)
        per_elemen = _tabel(kepala_e, baris_e)
        profil = profil_angin(p)
        if profil is not None:
            gambar["profil_angin.png"] = png_profil_angin(profil, lebar_in=9.0, tinggi_in=4.2)
    if penampang:
        tinggi = (
            f"tinggi penampang model tiap ujung elemen + {ba.tinggi_tambahan_m:g} m di atas "
            "lantai, beban trapezoidal per elemen (kolom EWS berisi nilai terbesar)"
        )
    else:
        tinggi = f"{ba.tinggi_m:g} m" if ba.tinggi_m else "belum diisi (EWS belum dihitung)"
    komponen = info_komponen(ba)
    d = data_angin()
    tabel_28 = _tabel(
        ["Kondisi hulu", "V0 (km/jam)", "Z0 (mm)"],
        [
            [k.replace("_", " "), f"{v['v0_kmh']:g}", f"{v['z0_mm']:g}"]
            for k, v in d["tabel_28"].items()
        ],
    )
    tabel_29 = _tabel(
        ["Komponen", "Tekan (MPa)", "Hisap (MPa)", "Minimum (kN/m)"],
        [
            [
                v["nama"],
                f"{v['tekan_mpa']:g}",
                _f(v.get("hisap_mpa")),
                f"{v['minimum_kn_m']:g}",
            ]
            for v in d["tabel_29"].values()
        ],
    )
    tabel_30 = _tabel(
        [
            "Sudut",
            "Rangka lat",
            "Rangka long",
            "Gelagar lat",
            "Gelagar long",
            "EWL tegak",
            "sejajar",
        ],
        [
            [
                f"{s}°",
                *(f"{x:g}" for x in d["tabel_30_rangka"][s]),
                *(f"{x:g}" for x in d["tabel_30_gelagar"][s]),
                *(f"{x:g}" for x in d["tabel_31_kendaraan"][s]),
            ]
            for s in d["tabel_30_gelagar"]
        ],
    )
    return {
        "ringkasan": (
            f"Kondisi hulu {ba.kondisi_hulu.replace('_', ' ')} (V0 = {float(hulu['v0_kmh']):g} "
            f"km/jam, Z0 = {float(hulu['z0_mm']):g} mm), VB = {ba.v_b_kmh:g} km/jam, "
            f"V10 = {ba.v_10:g} km/jam, Z = {ba.z_m:g} m, sehingga V_DZ = "
            f"{kecepatan_rencana(ba):.3f} km/jam. Komponen bangunan atas: {komponen['nama']} "
            f"(P_B sudut 0 = {pb_sudut(ba, 0)[0]:g} MPa, minimum {minimum_kn_m(ba):g} kN/m). "
            f"Tinggi bidang angin H = {tinggi}. "
            + (
                "EWS bekerja di titik berat bidang struktur atas; EWL 1,8 m di atas lantai. Beban "
                "bekerja di sepanjang jembatan, tidak ikut pola papan catur. Satuan kN/m."
                if mode_hitung(p)
                else f"Arah {ba.arah_lateral} (melintang) dan "
                f"{ba.arah_longitudinal} (memanjang). EWS bekerja di titik berat elemen; EWL "
                f"dengan lengan {ba.ewl_eksentrisitas_m:g} m pada sumbu "
                f"{ba.ewl_arah_eksentrisitas}. Beban bekerja di seluruh elemen, tidak ikut pola "
                "papan catur. Satuan kN/m."
            )
        ),
        "ewk": ewk,
        "ewk_ringkasan": (
            f"Periode ulang konstruksi {ba.periode_ulang_konstruksi_tahun:g} tahun terhadap "
            f"{ba.periode_ulang_rencana_tahun:g} tahun: pengali tekanan "
            f"{faktor_konstruksi(ba):.4f}; "
            + (
                f"tinggi bidang saat konstruksi {ba.tinggi_konstruksi_m or ba.tinggi_m or 0:g} m."
                if mode_hitung(p)
                else f"tinggi di atas lantai saat konstruksi {ba.tinggi_tambahan_konstruksi_m:g} m."
            )
        ),
        "per_sudut": _tabel(kepala, per_sudut),
        "per_elemen": per_elemen,
        "profil": "profil_angin.png" if "profil_angin.png" in gambar else None,
        "tabel_28": tabel_28,
        "tabel_29": tabel_29,
        "tabel_30": tabel_30,
    }


def _tanah(paket: Paket, gambar: dict[str, bytes]) -> dict[str, Any] | None:
    """Tekanan tanah (TA, SNI 1725 Ps.7.4) dan gempa (EAE, SNI 2833 Ps.9.6), dengan ilustrasi."""
    p = paket.proyek
    if not (p.aktif("TA") or p.aktif("EAE")):
        return None
    from core.label import LABEL_BEBAN_HIDUP_TANAH, LABEL_METODE_LATERAL, LABEL_SUMBER_AS
    from core.loads.tanah import (
        as_gempa,
        data_tanah,
        delta_pasif,
        hitung,
        rekap_tanah,
        sudut_resultan,
        varian_terpakai,
    )
    from report.tanah_svg import angka_gamma, svg_beban, svg_geometri

    t = p.tekanan_tanah
    geofoam = t.metode_lateral == "geofoam"
    hasil = hitung(p)
    gambar["tanah_geometri.svg"] = svg_geometri(t).encode("utf-8")
    terpakai = varian_terpakai(p, hasil)
    lateral = next((h.varian for h in terpakai if h.sisi == "belakang" and h.varian != "AE"), None)
    figur = []
    if lateral is not None:
        for keadaan, judul in (("nominal", "nominal"), ("ultimit_biasa", "ultimit biasa")):
            nama = f"tanah_beban_{keadaan}.svg"
            gambar[nama] = svg_beban(p, lateral, keadaan, hasil=hasil).encode("utf-8")
            figur.append({"berkas": nama, "judul": judul})
    ae = hasil.ambil("AE")
    if ae is not None:
        gambar["tanah_beban_gempa.svg"] = svg_beban(p, "AE", "nominal", hasil=hasil).encode("utf-8")
        figur.append({"berkas": "tanah_beban_gempa.svg", "judul": "gempa (inkremen ΔE_AE)"})

    def f(x: object, n: int = 2) -> str:
        return (
            "-" if x is None else f"{x:.{n}f}".replace(".", ",") if isinstance(x, float) else str(x)
        )

    rekap = _tabel(
        [
            "Varian",
            "Komponen",
            "k",
            "p atas (kPa)",
            "p bawah (kPa)",
            "Gaya (kN/m)",
            "Lengan (m)",
            "M (kNm/m)",
            "γ_S",
            "γ_U biasa",
            "γ_U terk.",
            "Ult. biasa (kN/m)",
        ],
        [
            [
                r["nama_varian"],
                r["komponen"] + ("" if r["ta"] else " (bukan TA)"),
                f"{r['simbol_k']} = {f(r['k'], 3)}",
                f(r["p_atas_kpa"]),
                f(r["p_bawah_kpa"]),
                f(r["gaya_kn_m"]),
                f(r["lengan_m"]) + (" *" if r["arah"] == "vertikal" else ""),
                f(r["momen_kn_m_m"]),
                f(r["faktor_layan"]),
                f(r["faktor_ultimit_biasa"]),
                f(r["faktor_ultimit_terkurangi"]),
                f(r["gaya_ultimit_biasa_kn_m"]),
            ]
            for r in rekap_tanah(p, hanya_aktif=True)
        ],
    )
    d = data_tanah()
    tabel_7 = _tabel(
        ["Tipe tanah", "Diam (datar)", "Aktif (datar)", "Diam (β = 25°)", "Aktif (β = 25°)"],
        [
            [v["label"], *[f(float(x)) for x in v["datar"]], *[f(float(x)) for x in v["miring_25"]]]
            for v in d["tabel_7"].values()
        ],
    )
    tabel_8 = _tabel(
        ["Tinggi kepala jembatan (m)", "h_eq (m)"],
        [[f(float(a), 1), f(float(b), 1)] for a, b in d["tabel_8"]],
    )
    tabel_6 = _tabel(
        ["Material", "δ (°)"],
        [
            [v["label"], "-".join(dict.fromkeys(f"{float(x):g}" for x in v["delta_deg"]))]
            for v in d["tabel_6"].values()
        ],
    )
    t9 = d["tabel_9"]
    tabel_9 = (
        _tabel(
            ["Tinggi dinding (m)", "h_eq, jarak 0 m", "h_eq, jarak ≥ 0,3 m"],
            [
                [f(float(a), 1), f(float(b), 1), f(float(c), 1)]
                for (a, b), (_, c) in zip(t9["jarak_0"], t9["jarak_0_3"], strict=True)
            ],
        )
        if t.beban_hidup == "tabel_9"
        else None
    )
    fr = d["faktor_reduksi_kp"]
    tabel_r = (
        _tabel(
            ["φ' \\ δ/φ'", *(f(float(x), 1) for x in fr["rasio_delta_phi"])],
            [[f"{float(p):g}", *(f(float(v), 3) for v in nilai)] for p, nilai in fr["baris"]],
        )
        if t.kp_mode == "grafik"
        else None
    )
    kunci_gempa = {"As", "kh", "kv", "theta_s", "K_AE", "E_AE", "E_A"}
    koef = ", ".join(f"{k} = {f(v, 3)}" for k, v in hasil.koefisien.items() if k not in kunci_gempa)
    gempa = None
    if p.aktif("EAE"):
        c = hasil.koefisien
        a_s, sumber = as_gempa(p)
        gempa = (
            f"Sumber A_s: {LABEL_SUMBER_AS[t.sumber_as]}; A_s = {f(a_s, 3)} ({sumber}). "
            f"k_h = 0,5 A_s = {f(c.get('kh', 0.0), 3)}, k_v = {f(t.kv, 2)}, θ = "
            f"{f(c.get('theta_s', 0.0), 2)}°, "
            + (
                f"bidang galian tanah asli {f(t.geofoam_sudut_deg, 1)}° dari horizontal, i = 0°."
                if geofoam
                else f"β_a = θ dinding − 90° = {f(t.theta_deg - 90.0, 1)}°, "
                f"i = β = {f(t.beta_deg, 1)}°."
            )
        )
        if ae is not None:
            gempa += (
                f" K_AE = {f(c['K_AE'], 3)} (ka = {f(c['ka'], 3)}); E_AE = "
                f"{f(c['E_AE'], 1)} kN/m, E_A = {f(c['E_A'], 1)} kN/m, ΔE_AE = "
                f"{f(ae.total(), 1)} kN/m ({f(ae.total() * t.lebar_m, 0)} kN untuk B) pada "
                f"{f(ae.komponen[0].lengan_m, 2)} m dari dasar; p puncak = "
                f"{f(ae.komponen[0].titik[0][1], 2)} kPa."
            )
        else:
            gempa += " Tekanan tanah gempa tidak dapat dihitung (lihat peringatan)."
    if t.kp_mode == "grafik":
        koef += f" (kp = R x {f(t.kp_grafik, 2)} dari Gambar 2, δ_p = {f(delta_pasif(t), 1)}°)"
    if t.theta_deg != 90 and not geofoam:
        koef += f"; θ Gambar 1 = 180° − θ = {f(180.0 - t.theta_deg, 1)}°"
        koef += f"; resultan aktif {f(sudut_resultan(t), 1)}° di bawah horizontal"
    air = (
        "kering"
        if t.muka_air_m is None
        else f"muka air {f(t.muka_air_m)} m di atas dasar, γ_sat = {f(t.gamma_sat_kn_m3, 1)} kN/m³"
    )
    if geofoam:
        bahan = (
            f"Timbunan geofoam γ_EPS = {angka_gamma(t.geofoam_gamma_kn_m3)} kN/m³ di bawah "
            f"perkerasan {f(t.geofoam_perkerasan_m)} m (γ = "
            f"{f(t.geofoam_gamma_perkerasan_kn_m3, 1)} kN/m³); tanah asli γ_s = "
            f"{angka_gamma(t.gamma_kn_m3)} kN/m³, φ' = δ = {f(t.phi_deg, 1)}°, digali "
            f"{f(t.geofoam_sudut_deg, 1)}° dari horizontal"
        )
    else:
        bahan = (
            f"Urukan γ_s = {angka_gamma(t.gamma_kn_m3)} kN/m³, φ' = {f(t.phi_deg, 1)}°, "
            f"OCR = {f(t.ocr)}, δ = {f(t.delta_deg, 1)}°, β = {f(t.beta_deg, 1)}°, "
            f"θ = {f(t.theta_deg, 1)}°"
        )
    return {
        "ringkasan": (
            f"Dinding H = {f(t.tinggi_m)} m, lebar tinjau B = {f(t.lebar_m)} m; telapak "
            f"{f(t.lebar_kaki_m + t.tebal_dinding_m + t.lebar_tumit_m)} m (kaki "
            f"{f(t.lebar_kaki_m)} m, dinding {f(t.tebal_dinding_m)} m di dasar, tumit "
            f"{f(t.lebar_tumit_m)} m), tebal {f(t.tebal_telapak_m)} m. {bahan}; {air}. "
            f"Metode lateral: {LABEL_METODE_LATERAL[t.metode_lateral]}. Beban tambahan merata "
            f"q_s = {f(t.qs_kpa, 1)} kPa; beban hidup: {LABEL_BEBAN_HIDUP_TANAH[t.beban_hidup]} "
            f"(h_eq = {f(hasil.heq_m)} m). Tanah pasif setinggi {f(t.tinggi_pasif_m)} m, "
            f"c = {f(t.c_pasif_kpa, 1)} kPa. Koefisien: {koef}."
        ),
        "peringatan": hasil.peringatan,
        "rekap": rekap,
        "geometri": "tanah_geometri.svg",
        "figur": figur,
        "tabel_7": tabel_7,
        "tabel_8": tabel_8,
        "tabel_6": tabel_6,
        "tabel_9": tabel_9,
        "tabel_r": tabel_r,
        "gempa": gempa,
        "geofoam": geofoam,
        "catatan": [h.label + ": " + h.catatan for h in terpakai if h.catatan],
    }


def _gempa(paket: Paket, gambar: dict[str, bytes]) -> dict[str, Any] | None:
    p = paket.proyek
    if not (p.aktif("EQ") or p.aktif("EQK")):
        return None
    from core.seismic import rasio_ortogonal

    g = p.gempa
    mode = (
        "Ekspansi arah"
        if mode_hitung(p)
        else "Mode analisis response spectrum"
        if g.mode_analisis == "response_spectrum"
        else "Mode analisis static equivalent"
    )
    mode += (
        " dengan ekspansi 4 tanda per sumbu dominan (8 kombinasi per sudut)"
        if g.ekspansi_tanda
        else " tanpa ekspansi tanda (2 kombinasi per sudut)"
    )
    target = _tabel(
        ["Target", "R", "1/R", "Rasio ortogonal", "Pengali R konstr.", "Beban permanen", "ASD"],
        [
            [
                t.nama,
                f"{t.R:g}",
                f"{t.faktor_gempa:.4f}",
                f"{rasio_ortogonal(g, t):g}",
                f"{t.pengali_r_konstruksi:g}",
                ", ".join(sorted(p.permanen_target(t))),
                "ya" if t.untuk_asd else "-",
            ]
            for t in g.target_aktif
        ],
    )
    hasil: dict[str, Any] = {
        "ringkasan": (
            f"{mode}. Sudut serang {', '.join(f'{s:g}' for s in g.sudut_deg)} "
            f"derajat. Aturan ortogonal 100 % / {g.rasio_ortogonal:.0%}."
        ),
        "target": target,
        "eqv": p.aktif("EQV"),
        "asd": bool(p.opsi_kombinasi.menyala("ASD_EQ")),
        "konstruksi": p.aktif("EQK"),
        "vertikal_konstruksi": p.aktif("EQKZ"),
        "spektrum": None,
    }
    sp = g.spektrum
    if sp.aktif:
        from core.loads.spektrum import KelasSitusSpesifik, parameter_spektrum
        from report.spektrum_gambar import png_spektrum

        try:
            par = parameter_spektrum(sp)
        except KelasSitusSpesifik as exc:
            hasil["spektrum"] = {"galat": str(exc)}
            return hasil
        gambar["spektrum.png"] = png_spektrum(sp, lebar_in=9.0, tinggi_in=3.6)
        hasil["spektrum"] = {
            "galat": None,
            "nama": sp.nama_fungsi,
            "parameter": _tabel(
                ["Parameter", "Nilai", "Parameter", "Nilai"],
                [
                    ["Kelas situs", sp.kelas_situs, "Zona gempa", par.zona],
                    [
                        "PGA / Ss / S1",
                        f"{sp.pga:g} / {sp.ss:g} / {sp.s1:g} g",
                        "F_PGA / Fa / Fv",
                        f"{par.f_pga:.3f} / {par.f_a:.3f} / {par.f_v:.3f}",
                    ],
                    ["As", f"{par.a_s:.4f} g", "SDS", f"{par.s_ds:.4f} g"],
                    ["SD1", f"{par.s_d1:.4f} g", "T0 / Ts", f"{par.t_0:.4f} / {par.t_s:.4f} s"],
                ],
            ),
            "gambar": "spektrum.png",
        }
    return hasil


def _matriks_faktor(paket: Paket) -> dict[str, Any]:
    from core.combos import kombinasi_dipakai
    from core.factors import ringkasan_faktor_sh
    from core.label import LABEL_FAKTOR_SH

    p = paket.proyek
    kode_beban = [k for k in sni_data.tipe_beban() if p.aktif(k)]
    baris: list[list[str]] = []
    deviasi: list[int] = []
    catatan: list[str] = []
    for i, dasar in enumerate(kombinasi_dipakai(p)):
        info = sni_data.kombinasi_dasar()[dasar]
        ctx = Konteks(kombinasi=dasar, keadaan_batas=info["keadaan_batas"], ada_beban_hidup=True)
        sel: list[str] = []
        sumber: list[str] = []
        for kode in kode_beban:
            try:
                lc = p.load_cases[kode]
                f = resolve(kode, ctx, p, varian_beban=lc.varian[0] if lc.varian else None)
            except KeyError:
                f = None
            if f is None:
                sel.append("-")
                continue
            sel.append(f"{f.nilai:g}")
            if f.deviasi:
                deviasi.append(i)
                catatan.append(f"{dasar}.{kode} = {f.nilai:g} - {f.alasan or f.catatan}")
            tab = f.sumber.split(" (")[0]
            if tab not in sumber:
                sumber.append(tab)
        baris.append(
            [f"{dasar} - {info['nama']}", info["keadaan_batas"], *sel, "; ".join(sumber[:3])]
        )
    return {
        "kode": kode_beban,
        "tabel": _tabel(
            ["Kombinasi", "Keadaan", *kode_beban, "Rujukan"], baris, deviasi=sorted(set(deviasi))
        ),
        "catatan": list(dict.fromkeys(catatan)),
        "faktor_sh": f"{LABEL_FAKTOR_SH[p.opsi_kombinasi.faktor_sh]}; {ringkasan_faktor_sh(p)}",
    }


def _konstruksi(paket: Paket) -> dict[str, Any] | None:
    from core.combos import kombinasi_dipakai

    p = paket.proyek
    opsi = p.opsi_kombinasi
    if not opsi.tinjau_konstruksi:
        return None
    edisi = opsi.edisi_aashto
    semua = sni_data.kombinasi_dasar()
    kolom = ["DIFF", "U", "CLL", "CEQ", "CLE", "EWK", "WUP", "WE"]
    baris = []
    for kode in ("KA", "KB", "KC", "KD", "KE", "KF"):
        info = semua[kode]
        faktor = {**info["faktor"], **((info.get("faktor_edisi") or {}).get(edisi) or {})}
        baris.append([kode[-1].lower(), "1", *(_f(faktor.get(k), "g", "0") for k in kolom)])
    dipakai = [k for k in kombinasi_dipakai(p) if semua[k].get("kelompok") == "konstruksi_aashto"]
    return {
        "edisi": edisi,
        "tabel_layan": _tabel(
            ["Baris", "DC", *[("WS (EWK)" if k == "EWK" else k) for k in kolom]], baris
        ),
        "dipakai": ", ".join(dipakai) or "-",
        "kuat_bawah": edisi == "2020",
        "beban_aktif": ", ".join(
            k
            for k, i in sni_data.tipe_beban().items()
            if i["kategori"] == "pelaksanaan" and p.aktif(k)
        )
        or "tidak ada",
    }


def _kombinasi(paket: Paket) -> dict[str, Any]:
    hanya_hitung = mode_hitung(paket.proyek)
    baris = []
    deviasi = []
    for i, k in enumerate(paket.hasil.kombinasi):
        if k.ada_deviasi:
            deviasi.append(i)
        baris.append(
            [
                i + 1,
                k.nama,
                k.dasar,
                k.keadaan_batas,
                *([] if hanya_hitung else ["+".join(k.tab_desain)]),
                k.isi(hanya_hitung),
            ]
        )
    rekap = paket.hasil.jumlah_per_dasar
    return {
        "total": str(paket.hasil.jumlah),
        "rincian": ", ".join(f"{k}: {v}" for k, v in rekap.items()),
        "tabel": _tabel(
            [
                "#",
                "Nama",
                "Dasar",
                "Keadaan",
                *([] if hanya_hitung else ["Tab"]),
                "Isi kombinasi",
            ],
            baris,
            deviasi=deviasi,
        ),
    }


def _validasi(paket: Paket) -> dict[str, Any]:
    lap = paket.laporan
    return {
        "ringkas": lap.ringkas(),
        "tabel": _tabel(
            ["Kode", "Tingkat", "Lokasi", "Pesan"],
            [[t.kode, t.tingkat, t.lokasi, t.pesan] for t in lap.temuan],
        )
        if lap.temuan
        else None,
    }


def _lampiran() -> dict[str, Any]:
    d = sni_data.sni()
    tabel = []
    for nama in (
        "tabel_3",
        "tabel_4",
        "tabel_5",
        "tabel_12_13",
        "tabel_10",
        "tabel_21",
        "tabel_22",
        "tabel_32",
    ):
        t = d[nama]
        label = t.get("label", {})
        tabel.append(
            {
                "judul": f"{t['sumber']} - {t['judul']}",
                **_tabel(
                    ["Baris", "Layan", "Ultimit biasa", "Ultimit terkurangi"],
                    [
                        [
                            label.get(k, k),
                            f"{v['layan']:g}",
                            f"{v['ultimit_biasa']:g}",
                            f"{v['ultimit_terkurangi']:g}",
                        ]
                        for k, v in t["nilai"].items()
                    ],
                ),
            }
        )
    tg, eun = d["gamma_TG"], d["gamma_EUN"]
    lain = _tabel(
        ["Simbol", "Nilai", "Rujukan"],
        [
            [
                "gamma_TG",
                f"{tg['ultimit']:g} kekuatan & ekstrem; {tg['layan_tanpa_beban_hidup']:g} layan "
                f"tanpa beban hidup; {tg['layan_dengan_beban_hidup']:g} layan dengan beban hidup",
                tg["sumber"],
            ],
            ["gamma_ES", f"layan {d['gamma_ES']['layan']:g}; ultimit N/A", d["gamma_ES"]["sumber"]],
            [
                "gamma_EUn",
                f"ultimit {eun['ultimit']['gaya']:g} gaya / {eun['ultimit']['deformasi']:g} "
                f"deformasi; layan {eun['layan']['gaya']:g} / {eun['layan']['deformasi']:g}",
                eun["sumber"],
            ],
            [
                "gamma_EQ",
                "; ".join(f"{k} = {v:g}" for k, v in d["gamma_EQ"]["nilai"].items()),
                d["gamma_EQ"]["sumber"],
            ],
        ],
    )
    return {"tabel": tabel, "lain": lain}


def _lampiran_matriks(paket: Paket) -> dict[str, Any] | None:
    if not paket.proyek.opsi_kombinasi.sertakan_matriks_pdf:
        return None
    kolom = urutan_kolom(paket)
    if not kolom:
        return None
    hanya_hitung = mode_hitung(paket.proyek)
    tab = [] if hanya_hitung else ["Tab"]
    faktor = {
        (k.nama, b.load_case): f"{b.faktor:g}" for k in paket.hasil.kombinasi for b in k.baris
    }
    blok = blok_kolom(kolom)
    return {
        "jumlah_lc": str(len(kolom)),
        "blok": [
            {
                "judul": f"Blok {i} dari {len(blok)} - kolom {potongan[0]} sampai {potongan[-1]}",
                **_tabel(
                    ["Kombinasi", "Dasar", *tab, *potongan],
                    [
                        [
                            k.nama,
                            k.dasar,
                            *(["+".join(k.tab_desain)] if tab else []),
                            *[faktor.get((k.nama, lc), "") for lc in potongan],
                        ]
                        for k in paket.hasil.kombinasi
                    ],
                ),
            }
            for i, potongan in enumerate(blok, start=1)
        ],
    }


# ---------------------------------------------------------------------------
def _umum(hanya_hitung: bool) -> dict[str, Any]:
    """Disclaimer dan registry rumus, dipakai semua laporan."""
    return {
        "disclaimer": re.sub(r"\*\*(.+?)\*\*", r"\1", DISCLAIMER),
        "rumus": {
            k: {
                "judul": r.judul,
                "typst": r.typst,
                "pasal": r.pasal,
                "keterangan": r.keterangan_untuk(hanya_hitung),
            }
            for k, r in rumus_mod.SEMUA.items()
        },
    }


def _dari_rekap(baris: list[dict[str, object]]) -> dict[str, Any] | None:
    """Tabel laporan dari baris rekap; None bila kosong."""
    if not baris:
        return None
    return _tabel(
        list(baris[0]),
        [[f"{x:.10g}" if isinstance(x, float) else x for x in r.values()] for r in baris],
    )


def data_lalu_lintas(proyek: Proyek, daftar_pola: list[str]) -> dict[str, Any]:
    """Isi laporan ringkas beban lalu lintas (mode "Hitung beban saja")."""
    from core.loads import lalu_lintas as ll
    from core.loads.alinemen import ke_baris_tabel
    from core.loads.lane_d import fbd, jumlah_lajur_proyek, panjang_ekuivalen, ringkas_alinemen

    g = proyek.geometri
    td = proyek.beban_td
    tabel = ll.seluruh_rekap(proyek, daftar_pola)
    le = panjang_ekuivalen(g.bentang_m, g.tipe)
    truk = sni_data.sni()["beban_truk_t"]
    dekat, jauh = truk["jarak_tengah_belakang_m"]
    segmen = proyek.alinemen.segmen
    masukan = [
        ["Panjang bentang", " + ".join(f"{x:g}" for x in g.bentang_m) + " m"],
        ["Sistem bentang", g.tipe],
        ["Lebar bersih", f"{g.lebar_bersih_m:g} m"],
        ["Lebar terbeban B", f"{td.lebar_terbeban_m or g.lebar_terbeban_m:g} m"],
        ["Lebar trotoar per sisi", f"{g.lebar_trotoar_m:g} m"],
        ["Jumlah lajur rencana", str(jumlah_lajur_proyek(proyek))],
        ["Panjang bentang ekuivalen", f"{le:.3f} m"],
        ["FBD beban lajur D", f"{fbd(le):.1%}"],
        ["Pola pembebanan", f"{len(daftar_pola)} pola ({proyek.pola.mode})"],
    ]
    if segmen:
        masukan.append(["Kecepatan rencana", f"{proyek.beban_tr.kecepatan_kmh:g} km/jam"])
    return {
        "meta": _meta(proyek),
        **_umum(hanya_hitung=True),
        "nominal": ll.CATATAN_NOMINAL,
        "masukan": _tabel(["Data", "Nilai"], masukan),
        "lajur_d": _dari_rekap(tabel["Lajur D"]),
        "gandar": _dari_rekap(tabel["Truk T (gandar)"]),
        "jarak_gandar": (
            f"Jarak gandar depan ke tengah {truk['jarak_depan_tengah_m']:g} m, tengah ke belakang "
            f"{dekat:g} sampai {jauh:g} m. Jarak roda melintang "
            f"{truk['jarak_roda_melintang_m']:g} m. Bidang kontak ditulis melintang x memanjang."
        ),
        "truk_lajur": _dari_rekap(tabel["Truk T (lajur)"]),
        "catatan_truk": ll.CATATAN_TRUK,
        "rem": _dari_rekap(tabel["Rem (TB)"]),
        "alinemen": _dari_rekap(ke_baris_tabel(segmen)),
        "radius": _dari_rekap(ringkas_alinemen(proyek_hitung(proyek)) if segmen else []),
        "sentrifugal": _dari_rekap(tabel["Sentrifugal (TR)"]),
        "tanpa_sentrifugal": (
            "Tidak ada bentang melengkung, sehingga gaya sentrifugal nol."
            if segmen
            else "Alinemen horizontal tidak diisi: jembatan dianggap lurus dan gaya "
            "sentrifugal nol."
        ),
        "pejalan": _dari_rekap(tabel["Pejalan kaki (TP)"]),
        "tanpa_pejalan": ll.keterangan_pejalan(proyek),
        "catatan_pejalan": ll.CATATAN_PEJALAN,
    }


def data_laporan(paket: Paket) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Seluruh isi laporan sebagai data JSON, beserta gambar grafik (nama -> PNG)."""
    gambar: dict[str, bytes] = {}
    data: dict[str, Any] = {
        "hanya_hitung": mode_hitung(paket.proyek),
        "meta": {**_meta(paket.proyek), "jumlah_kombinasi": str(paket.hasil.jumlah)},
        **_umum(mode_hitung(paket.proyek)),
        "data_proyek": _data_proyek(paket),
        "load_case": _load_case(paket),
        "pola": _pola(paket),
        "lalu_lintas": _lalu_lintas(paket),
        "tanah": _tanah(paket, gambar),
        "angin": _angin(paket, gambar),
        "gempa": _gempa(paket, gambar),
        "faktor": _matriks_faktor(paket),
        "konstruksi": _konstruksi(paket),
        "kombinasi": _kombinasi(paket),
        "validasi": _validasi(paket),
        "lampiran": _lampiran(),
        "lampiran_matriks": _lampiran_matriks(paket),
    }
    return data, gambar
