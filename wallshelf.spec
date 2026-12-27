# PyInstaller recipe for the portable Windows program. Run under MSYS2 UCRT64: pyinstaller wallshelf.spec
a = Analysis(
    ["wallshelf.py"],
    datas=[("data/io.github.haloman363.Wallshelf.svg", "data")],
    hooksconfig={"gi": {"module-versions": {"Gtk": "4.0"}, "icons": ["Adwaita"], "themes": ["Adwaita"], "languages": []}},
)
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name="Wallshelf-x86_64", console=False,
          icon="data/wallshelf.ico")
