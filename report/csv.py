"""Ekspor CSV (PRD F-11.2 … F-11.4, F-11.6).

Seluruh berkas membawa hash konfigurasi yang sama sehingga rekap, matriks,
daftar load case, dan MCT dari satu kali generate dapat dipasangkan.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from core.combos import Hasil
from core.loads.angin import rekap_angin, rekap_angin_elemen
from core.loads.lalu_lintas import daftar_nilai_csv
from core.loads.lane_d import HasilPola
from core.loads.tanah import LABEL_KOMPONEN, diagram_kedalaman, rekap_tanah
from core.mode import mode_hitung
from core.models import Proyek
from core.validate import LaporanValidasi

#: Kolom yang hanya berarti di MIDAS; tidak ditulis pada mode hitung beban saja.
KOLOM_MIDAS = frozenset({"lctype", "anal", "tab_desain"})


def _tulis(baris: list[dict[str, Any]], kolom: list[str], hanya_hitung: bool = False) -> str:
    if hanya_hitung:
        kolom = [k for k in kolom if k not in KOLOM_MIDAS]
    buf = io.StringIO(newline="")
    penulis = csv.DictWriter(buf, fieldnames=kolom, lineterminator="\r\n", extrasaction="ignore")
    penulis.writeheader()
    penulis.writerows(baris)
    return buf.getvalue()


def rekap_kombinasi(hasil: Hasil) -> str:
    """Satu baris per kombinasi × load case, lengkap dengan rujukan pasal."""
    hash8 = hasil.proyek.hash8
    kolom = [
        "no",
        "nama_kombinasi",
        "kombinasi_dasar",
        "nama_dasar",
        "keadaan_batas",
        "tab_desain",
        "anal",
        "load_case",
        "kode_beban",
        "faktor",
        "sumber_pasal",
        "deviasi",
        "alasan",
        "hash_konfig",
    ]
    baris: list[dict[str, object]] = []
    for i, k in enumerate(hasil.kombinasi, start=1):
        for b in k.baris:
            baris.append(
                {
                    "no": i,
                    "nama_kombinasi": k.nama,
                    "kombinasi_dasar": k.dasar,
                    "nama_dasar": k.nama_dasar,
                    "keadaan_batas": k.keadaan_batas,
                    "tab_desain": "+".join(k.tab_desain),
                    "anal": b.anal,
                    "load_case": b.load_case,
                    "kode_beban": b.kode_beban,
                    "faktor": f"{b.faktor:.4f}",
                    "sumber_pasal": b.sumber,
                    "deviasi": "YA" if b.deviasi else "",
                    "alasan": b.alasan,
                    "hash_konfig": hash8,
                }
            )
    return _tulis(baris, kolom, mode_hitung(hasil.proyek))


def matriks_kombinasi(hasil: Hasil) -> str:
    """Matriks lebar kombinasi × load case, untuk diff antar revisi."""
    nama_lc: list[str] = []
    for k in hasil.kombinasi:
        for b in k.baris:
            if b.load_case not in nama_lc:
                nama_lc.append(b.load_case)
    kolom = ["nama_kombinasi", "kombinasi_dasar", "keadaan_batas", "tab_desain", *nama_lc]
    baris: list[dict[str, object]] = []
    for k in hasil.kombinasi:
        isi: dict[str, object] = {
            "nama_kombinasi": k.nama,
            "kombinasi_dasar": k.dasar,
            "keadaan_batas": k.keadaan_batas,
            "tab_desain": "+".join(k.tab_desain),
        }
        for b in k.baris:
            isi[b.load_case] = f"{b.faktor:.4f}"
        baris.append(isi)
    return _tulis(baris, kolom, mode_hitung(hasil.proyek))


def daftar_load_case(hasil: Hasil, hasil_pola: list[HasilPola] | None = None) -> str:
    """Daftar load case: nama, tipe, deskripsi, pola bentang terbeban, isi beban."""
    beban_per_pola = {h.indeks: h for h in (hasil_pola or [])}
    kolom = [
        "nama",
        "kode_beban",
        "lctype",
        "anal",
        "deskripsi",
        "pola",
        "bentang_terbeban",
        "L_terbeban_m",
        "q_kPa",
        "FBD",
        "isi_beban",
        "hash_konfig",
    ]
    hash8 = hasil.proyek.hash8
    baris: list[dict[str, object]] = []
    for lc in hasil.registry.load_cases:
        h = beban_per_pola.get(lc.indeks) if lc.indeks else None
        isi = ""
        if h is not None and lc.komponen == "BTR":
            isi = f"w = {h.w_btr_per_garis:.4f} kN/m"
        elif h is not None and lc.komponen == "BGT":
            isi = f"P = {h.p_bgt_per_garis:.4f} kN"
        elif h is not None and lc.kode == "TD":
            isi = f"w = {h.w_btr_per_garis:.4f} kN/m; P = {h.p_bgt_per_garis:.4f} kN"
        baris.append(
            {
                "nama": lc.nama,
                "kode_beban": lc.kode,
                "lctype": lc.lctype,
                "anal": lc.anal,
                "deskripsi": lc.deskripsi,
                "pola": lc.pola or "",
                "bentang_terbeban": " ".join(str(b) for b in lc.bentang_terbeban),
                "L_terbeban_m": f"{h.l_terbeban_m:.4f}" if h else "",
                "q_kPa": f"{h.q_kpa:.4f}" if h else "",
                "FBD": f"{h.fbd:.4f}" if h else "",
                "isi_beban": isi,
                "hash_konfig": hash8,
            }
        )
    for c in hasil.registry.perantara:
        baris.append(
            {
                "nama": c.nama,
                "kode_beban": c.kode,
                "lctype": "(combo perantara)",
                "anal": "CB",
                "deskripsi": c.deskripsi,
                "pola": "",
                "bentang_terbeban": "",
                "L_terbeban_m": "",
                "q_kPa": "",
                "FBD": "",
                "isi_beban": " + ".join(f"{a},{n},{f:g}" for a, n, f in c.anggota),
                "hash_konfig": hash8,
            }
        )
    return _tulis(baris, kolom, mode_hitung(hasil.proyek))


def beban_d(hasil_pola: list[HasilPola], proyek: Proyek) -> str:
    """Tabel hasil hitung BTR/BGT per pola (F-9.7)."""
    kolom = [
        "pola",
        "bentang_terbeban",
        "L_terbeban_m",
        "q_kPa",
        "FBD",
        "w_BTR_kN_per_m",
        "P_BGT_kN",
        "n_garis_girder",
        "w_BTR_per_garis",
        "P_BGT_per_garis",
        "TB_lajur_kN",
        "TB_kriteria",
        "n_lajur_searah",
        "faktor_lajur",
        "TB_total_kN",
        "w_TB_per_garis",
        "TR_total_kN",
        "TR_rincian",
        "hash_konfig",
    ]
    baris = [
        {
            "pola": h.pola,
            "bentang_terbeban": " ".join(str(b) for b in h.bentang_terbeban),
            "L_terbeban_m": f"{h.l_terbeban_m:.4f}",
            "q_kPa": f"{h.q_kpa:.4f}",
            "FBD": f"{h.fbd:.4f}",
            "w_BTR_kN_per_m": f"{h.w_btr_kn_per_m:.4f}",
            "P_BGT_kN": f"{h.p_bgt_kn:.4f}",
            "n_garis_girder": h.n_garis_girder,
            "w_BTR_per_garis": f"{h.w_btr_per_garis:.4f}",
            "P_BGT_per_garis": f"{h.p_bgt_per_garis:.4f}",
            "TB_lajur_kN": f"{h.tb_lajur_kn:.4f}",
            "TB_kriteria": h.tb_kriteria,
            "n_lajur_searah": h.n_lajur_rem,
            "faktor_lajur": f"{h.faktor_lajur_rem:g}",
            "TB_total_kN": f"{h.tb_total_kn:.4f}",
            "w_TB_per_garis": f"{h.w_tb_per_garis:.4f}",
            "TR_total_kN": f"{h.tr_total_kn:.4f}",
            # Satu entri per bentang melengkung: "bentang:R_m:TR_kN".
            "TR_rincian": " ".join(
                f"{g.bentang}:{g.r_m:.1f}:{h.tr_bekerja_kn(g):.3f}" for g in h.tr_bentang if g.r_m
            ),
            "hash_konfig": proyek.hash8,
        }
        for h in hasil_pola
    ]
    return _tulis(baris, kolom)


def beban_lalu_lintas(proyek: Proyek, daftar_pola: list[str]) -> str:
    """Beban lalu lintas nominal mode hitung: satu baris per besaran."""
    kolom = ["beban", "kasus", "besaran", "nilai", "satuan", "jenis", "pasal", "hash_konfig"]
    return _tulis(
        [{**r, "hash_konfig": proyek.hash8} for r in daftar_nilai_csv(proyek, daftar_pola)], kolom
    )


def beban_angin(proyek: Proyek) -> str:
    """Besaran beban angin EWS / EWL per sudut serang (Ps.9.6)."""
    kolom = [
        "sudut_deg",
        "V_DZ_kmh",
        "P_D_lateral_MPa",
        "P_D_longitudinal_MPa",
        "k_minimum",
        "EWS_lateral_kN_per_m",
        "EWS_longitudinal_kN_per_m",
        "EWL_lateral_kN_per_m",
        "EWL_longitudinal_kN_per_m",
        "EWK_lateral_kN_per_m",
        "EWK_longitudinal_kN_per_m",
        "H_m",
        "hash_konfig",
    ]
    h = proyek.beban_angin.tinggi_m

    def _ewk(x: object) -> str:
        return f"{x:.4f}" if isinstance(x, (int, float)) else ""

    baris = [
        {
            "sudut_deg": r["Sudut (deg)"],
            "V_DZ_kmh": f"{r['V_DZ (km/jam)']:.3f}",
            "P_D_lateral_MPa": f"{r['P_D lateral (MPa)']:.6f}",
            "P_D_longitudinal_MPa": f"{r['P_D longitudinal (MPa)']:.6f}",
            "k_minimum": (
                f"{r['k minimum']:.4f}" if isinstance(r["k minimum"], float) else r["k minimum"]
            ),
            "EWS_lateral_kN_per_m": f"{r['EWS lateral (kN/m)']:.4f}",
            "EWS_longitudinal_kN_per_m": f"{r['EWS longitudinal (kN/m)']:.4f}",
            "EWL_lateral_kN_per_m": f"{r['EWL lateral (kN/m)']:.4f}",
            "EWL_longitudinal_kN_per_m": f"{r['EWL longitudinal (kN/m)']:.4f}",
            "EWK_lateral_kN_per_m": _ewk(r.get("EWK lateral (kN/m)")),
            "EWK_longitudinal_kN_per_m": _ewk(r.get("EWK longitudinal (kN/m)")),
            "H_m": (
                "penampang"
                if proyek.beban_angin.sumber_tinggi == "penampang"
                else (f"{h:g}" if h else "")
            ),
            "hash_konfig": proyek.hash8,
        }
        for r in rekap_angin(proyek)
    ]
    return _tulis(baris, kolom)


def beban_angin_elemen(proyek: Proyek) -> str:
    """Tinggi bidang angin dan beban EWS lateral sudut 0 per elemen (mode penampang)."""
    kolom = [
        "elemen",
        "bentang",
        "H_I_m",
        "H_J_m",
        "w_I_kN_per_m",
        "w_J_kN_per_m",
        "minimum",
        "sumber_H",
        "H_konstruksi_I_m",
        "H_konstruksi_J_m",
        "EWK_I_kN_per_m",
        "EWK_J_kN_per_m",
        "hash_konfig",
    ]

    def _f(x: object, fmt: str) -> str:
        return format(x, fmt) if isinstance(x, (int, float)) else ""

    baris = [
        {
            "elemen": r["No"],
            "bentang": r.get("Bentang") or "",
            "H_I_m": _f(r.get("H_I (m)"), ".4f"),
            "H_J_m": _f(r.get("H_J (m)"), ".4f"),
            "w_I_kN_per_m": _f(r.get("w_I (kN/m)"), ".4f"),
            "w_J_kN_per_m": _f(r.get("w_J (kN/m)"), ".4f"),
            "minimum": r.get("Minimum", ""),
            "sumber_H": r.get("Sumber H", ""),
            "H_konstruksi_I_m": _f(r.get("H konstruksi I (m)"), ".4f"),
            "H_konstruksi_J_m": _f(r.get("H konstruksi J (m)"), ".4f"),
            "EWK_I_kN_per_m": _f(r.get("EWK_I (kN/m)"), ".4f"),
            "EWK_J_kN_per_m": _f(r.get("EWK_J (kN/m)"), ".4f"),
            "hash_konfig": proyek.hash8,
        }
        for r in rekap_angin_elemen(proyek)
    ]
    return _tulis(baris, kolom)


def tekanan_tanah(proyek: Proyek) -> str:
    """Rekap tekanan tanah per varian x komponen (SNI 1725 Ps.7.4, SNI 2833 Ps.9.6), per m lebar."""
    kolom = [
        "varian",
        "nama_varian",
        "komponen",
        "arah",
        "koefisien",
        "nilai_koefisien",
        "p_atas_kPa",
        "p_bawah_kPa",
        "p_atas_x_B_kN_per_m",
        "p_bawah_x_B_kN_per_m",
        "gaya_kN_per_m",
        "gaya_vertikal_kN_per_m",
        "lengan_m",
        "acuan_lengan",
        "momen_kNm_per_m",
        "gaya_total_kN",
        "faktor_layan",
        "faktor_ultimit_biasa",
        "faktor_ultimit_terkurangi",
        "gaya_ultimit_biasa_kN_per_m",
        "gaya_ultimit_terkurangi_kN_per_m",
        "hash_konfig",
    ]

    def _f(x: object, fmt: str = ".4f") -> str:
        return format(x, fmt) if isinstance(x, (int, float)) else ""

    baris = [
        {
            "varian": r["varian"],
            "nama_varian": r["nama_varian"],
            "komponen": r["komponen"],
            "arah": r["arah"],
            "koefisien": r["simbol_k"],
            "nilai_koefisien": _f(r["k"]),
            "p_atas_kPa": _f(r["p_atas_kpa"]),
            "p_bawah_kPa": _f(r["p_bawah_kpa"]),
            "p_atas_x_B_kN_per_m": _f(r["p_atas_b_kn_m"]),
            "p_bawah_x_B_kN_per_m": _f(r["p_bawah_b_kn_m"]),
            "gaya_kN_per_m": _f(r["gaya_kn_m"]),
            "gaya_vertikal_kN_per_m": _f(r["gaya_v_kn_m"]),
            "lengan_m": _f(r["lengan_m"]),
            "acuan_lengan": r["acuan_lengan"],
            "momen_kNm_per_m": _f(r["momen_kn_m_m"]),
            "gaya_total_kN": _f(r["gaya_total_kn"]),
            "faktor_layan": _f(r["faktor_layan"], ".2f"),
            "faktor_ultimit_biasa": _f(r["faktor_ultimit_biasa"], ".2f"),
            "faktor_ultimit_terkurangi": _f(r["faktor_ultimit_terkurangi"], ".2f"),
            "gaya_ultimit_biasa_kN_per_m": _f(r["gaya_ultimit_biasa_kn_m"]),
            "gaya_ultimit_terkurangi_kN_per_m": _f(r["gaya_ultimit_terkurangi_kn_m"]),
            "hash_konfig": proyek.hash8,
        }
        for r in rekap_tanah(proyek, hanya_aktif=True)
    ]
    return _tulis(baris, kolom)


def tekanan_tanah_diagram(proyek: Proyek) -> str:
    """Tekanan nominal per kedalaman z (m dari permukaan tanah sisi itu) per varian."""
    baris = diagram_kedalaman(proyek, hanya_aktif=True)
    kode = [k for k in LABEL_KOMPONEN if any(f"p_{k}_kpa" in b for b in baris)]
    kolom = ["varian", "z_m", *[f"p_{k}_kPa" for k in kode], "p_total_kPa", "hash_konfig"]
    hasil = [
        {
            "varian": b["varian"],
            "z_m": f"{b['z_m']:.4f}",
            **{f"p_{k}_kPa": f"{b[f'p_{k}_kpa']:.4f}" for k in kode if f"p_{k}_kpa" in b},
            "p_total_kPa": f"{b['p_total_kpa']:.4f}",
            "hash_konfig": proyek.hash8,
        }
        for b in baris
    ]
    return _tulis(hasil, kolom)


def spektrum(proyek: Proyek) -> str:
    """Titik fungsi spektrum SNI 2833 rencana dan saat konstruksi."""
    from core.loads.spektrum import rekap_spektrum

    kolom = [
        "T_detik",
        "Csm_rencana_g",
        "Csm_konstruksi_g",
        "Csm_vertikal_konstruksi_g",
        "hash_konfig",
    ]
    baris = [
        {
            "T_detik": f"{r['T (detik)']:.4f}",
            "Csm_rencana_g": f"{r['C_sm rencana (g)']:.4f}",
            "Csm_konstruksi_g": f"{r['C_sm konstruksi (g)']:.4f}",
            "Csm_vertikal_konstruksi_g": f"{r['C_sm vertikal konstruksi (g)']:.4f}",
            "hash_konfig": proyek.hash8,
        }
        for r in rekap_spektrum(proyek.gempa.spektrum)
    ]
    return _tulis(baris, kolom)


def validasi_csv(laporan: LaporanValidasi, proyek: Proyek) -> str:
    """Hasil validasi sebagai CSV."""
    baris = [
        {
            "kode": t.kode,
            "tingkat": t.tingkat,
            "lokasi": t.lokasi,
            "pesan": t.pesan,
            "hash_konfig": proyek.hash8,
        }
        for t in laporan.temuan
    ]
    return _tulis(baris, ["kode", "tingkat", "lokasi", "pesan", "hash_konfig"])


def audit_csv(proyek: Proyek) -> str:
    """Log audit sebagai CSV (F-11.6)."""
    baris = [
        {
            "waktu": a.waktu.isoformat(timespec="seconds"),
            "aksi": a.aksi,
            "target": a.target,
            "dari": "" if a.dari is None else a.dari,
            "ke": "" if a.ke is None else a.ke,
            "alasan": a.alasan,
            "hash_konfig": proyek.hash8,
        }
        for a in proyek.audit
    ]
    return _tulis(baris, ["waktu", "aksi", "target", "dari", "ke", "alasan", "hash_konfig"])


def audit_json(proyek: Proyek, laporan: LaporanValidasi | None = None) -> str:
    """Log audit sebagai JSON, termasuk ringkasan validasi bila diberikan."""
    data: dict[str, object] = {
        "hash_konfig": proyek.hash8,
        "tool_version": proyek.tool_version,
        "schema_version": proyek.schema_version,
        "proyek": proyek.meta.nama_proyek,
        "revisi": proyek.meta.revisi,
        "audit": [
            {
                "waktu": a.waktu.isoformat(timespec="seconds"),
                "aksi": a.aksi,
                "target": a.target,
                "dari": a.dari,
                "ke": a.ke,
                "alasan": a.alasan,
            }
            for a in proyek.audit
        ],
    }
    if laporan is not None:
        data["validasi"] = [
            {"kode": t.kode, "tingkat": t.tingkat, "lokasi": t.lokasi, "pesan": t.pesan}
            for t in laporan.temuan
        ]
    return json.dumps(data, indent=2, ensure_ascii=False)
