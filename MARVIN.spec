# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all


ctk_datas, ctk_binaries, ctk_hiddenimports = collect_all(
    "customtkinter"
)


# As extensoes sao carregadas a partir dos arquivos .py
# (extension_loader.py), entao vao como dados, nao compiladas.
#
# NUNCA empacotar config.json: ele pode ter caminhos e tokens
# locais e o instalador e distribuido para outras pessoas.
def extension_datas():
    raiz = Path("extensions")
    itens = []

    for arquivo in sorted(raiz.rglob("*")):
        if not arquivo.is_file():
            continue

        if "__pycache__" in arquivo.parts:
            continue

        if arquivo.name in ("config.json", ".goe_test_command", "teste.py"):
            continue

        if arquivo.suffix not in (".py", ".md") and arquivo.name != "config.example.json":
            continue

        itens.append((str(arquivo), str(arquivo.parent)))

    return itens


# Modulos da biblioteca padrao usados so pelas extensoes.
# Como elas nao passam pela analise do PyInstaller, precisam
# ser declarados aqui.
extension_hiddenimports = [
    "csv",
    "queue",
    "sqlite3",
    "urllib.parse",
    "urllib.request",
    "marvin.config",
    "marvin.theme",
    "marvin.ui.branding",
    "marvin.ui.window_position",
    "marvin.ui.trocar_skin",
    # extensao manual (janela e editor)
    "json",
    "unicodedata",
    "tkinter.filedialog",
    "tkinter.messagebox",
    "PIL.Image",
    "PIL.ImageGrab",
    "PIL.ImageTk",
    # usado pelo ImageTk para achar o Tk (o PyInstaller as vezes nao ve)
    "PIL._tkinter_finder",
]


a = Analysis(
    ["run_marvin.py"],

    pathex=[],

    binaries=ctk_binaries,

    # assets/app (icones) e assets/skins (skins que vem com o app).
    # Skins pessoais ficam em %USERPROFILE%\.marvin\skins e NUNCA
    # entram no instalador.
    datas=ctk_datas + [
        ("assets", "assets"),
    ] + extension_datas(),

    hiddenimports=ctk_hiddenimports + extension_hiddenimports,

    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],

    noarchive=False,
    optimize=0,
)


pyz = PYZ(
    a.pure
)


exe = EXE(
    pyz,
    a.scripts,

    [],

    exclude_binaries=True,

    name="MARVIN",

    icon="assets/app/marvin.ico",
    version="installer/version_info.txt",

    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,

    console=False,

    disable_windowed_traceback=False,
    argv_emulation=False,
)


coll = COLLECT(
    exe,
    a.binaries,
    a.datas,

    strip=False,
    upx=True,

    name="MARVIN",
)
