"""Antarmuka SNI-MCT Generator berbasis NiceGUI (jendela native lewat pywebview, atau peramban).

Antarmuka ini hanya lapisan tampilan: seluruh perhitungan memakai ``core`` dan
``report``.
"""

import os
from pathlib import Path

# Penyimpanan persisten NiceGUI (tema, berkas terakhir) dibaca saat ``nicegui``
# diimpor dan bawaannya ``.nicegui`` di folder kerja - artinya folder itu akan
# muncul di mana pun aplikasi dijalankan. Arahkan ke folder per pengguna; tetap
# dapat ditimpa lewat variabel lingkungan yang sama.
os.environ.setdefault("NICEGUI_STORAGE_PATH", str(Path.home() / ".sni-mct"))
