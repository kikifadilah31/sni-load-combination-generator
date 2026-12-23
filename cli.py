"""Antarmuka baris perintah SNI-MCT Generator.

Menjalankan pipeline yang sama persis dengan antarmuka ``loadcomb-ui``, tanpa
antarmuka sama sekali. Dipakai juga oleh uji golden.

    uv run python cli.py generate proyek.sniproj.json --out dist/
    uv run python cli.py baru --out proyek.sniproj.json
    uv run python cli.py estimasi proyek.sniproj.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core.combos import estimasi_jumlah
from core.models import Proyek
from core.pipeline import jalankan


def _muat(path: Path) -> Proyek:
    return Proyek.from_json(path.read_text(encoding="utf-8"))


def perintah_baru(args: argparse.Namespace) -> int:
    """Tulis berkas proyek default sebagai titik awal."""
    proyek = Proyek()
    if args.nama:
        proyek.meta.nama_proyek = args.nama
    keluar = Path(args.out)
    keluar.parent.mkdir(parents=True, exist_ok=True)
    keluar.write_text(proyek.to_json(), encoding="utf-8")
    print(f"Proyek baru ditulis ke {keluar} (hash {proyek.hash8})")
    return 0


def perintah_estimasi(args: argparse.Namespace) -> int:
    """Tampilkan perkiraan jumlah kombinasi tanpa membangun apa pun."""
    proyek = _muat(Path(args.proyek))
    rekap = estimasi_jumlah(proyek)
    total = rekap.pop("TOTAL")
    print(f"Proyek : {proyek.meta.nama_proyek} (hash {proyek.hash8})")
    for kode, n in rekap.items():
        print(f"  {kode:<5s} {n:>6d}")
    print(f"  {'TOTAL':<5s} {total:>6d}")
    ambang = proyek.opsi_kombinasi.ambang_peringatan
    if total > ambang:
        print(f"\nPERINGATAN: melebihi ambang {ambang} kombinasi.")
    return 0


def perintah_generate(args: argparse.Namespace) -> int:
    """Jalankan pipeline penuh dan tulis seluruh keluaran."""
    proyek = _muat(Path(args.proyek))
    if args.deterministik:
        proyek.opsi_kombinasi.sertakan_timestamp = False

    paket = jalankan(proyek, sertakan_pdf=not args.tanpa_pdf)
    lap = paket.laporan

    print(f"Proyek : {proyek.meta.nama_proyek}")
    print(f"Hash   : {paket.hash8}")
    print(f"Pola   : {len(paket.hasil.daftar_pola)} | Kombinasi: {paket.hasil.jumlah}")
    print(f"Rincian: {paket.hasil.jumlah_per_dasar}")
    print(f"Validasi: {lap.ringkas()}")
    for t in lap.temuan:
        if t.tingkat != "info" or args.verbose:
            print(f"  [{t.tingkat}] {t.kode} {t.pesan}")

    if not lap.lolos:
        print("\nGENERATE DIBATALKAN: perbaiki seluruh error di atas.", file=sys.stderr)
        return 1

    keluar = Path(args.out)
    keluar.mkdir(parents=True, exist_ok=True)
    for nama, isi in paket.berkas.items():
        data = isi.encode("utf-8") if isinstance(isi, str) else isi
        (keluar / nama).write_bytes(data)
        print(f"  {nama:<40s} {len(data):>10,} byte")
    print(f"\n{len(paket.berkas)} berkas ditulis ke {keluar.resolve()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sni-mct",
        description="Beban dan kombinasi jembatan SNI 1725:2016, dengan MCT MIDAS Civil NX",
    )
    sub = parser.add_subparsers(dest="perintah", required=True)

    p_baru = sub.add_parser("baru", help="buat berkas proyek default")
    p_baru.add_argument("--out", default="proyek.sniproj.json")
    p_baru.add_argument("--nama", default="", help="nama proyek")
    p_baru.set_defaults(fungsi=perintah_baru)

    p_est = sub.add_parser("estimasi", help="perkirakan jumlah kombinasi")
    p_est.add_argument("proyek")
    p_est.set_defaults(fungsi=perintah_estimasi)

    p_gen = sub.add_parser("generate", help="hasilkan CSV, PDF, log audit, dan MCT sesuai mode")
    p_gen.add_argument("proyek")
    p_gen.add_argument("--out", default="dist", help="folder keluaran")
    p_gen.add_argument("--tanpa-pdf", action="store_true", help="lewati laporan PDF")
    p_gen.add_argument(
        "--deterministik",
        action="store_true",
        help="matikan stempel waktu di header MCT agar keluaran byte-identik",
    )
    p_gen.add_argument("-v", "--verbose", action="store_true", help="tampilkan temuan info")
    p_gen.set_defaults(fungsi=perintah_generate)

    args = parser.parse_args(argv)
    hasil: int = args.fungsi(args)
    return hasil


if __name__ == "__main__":
    raise SystemExit(main())
