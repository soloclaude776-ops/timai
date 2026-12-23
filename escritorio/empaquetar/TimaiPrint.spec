# Empaqueta Timai Desktop con PyInstaller (carpeta con TimaiPrint.exe).
#   ..\.venv\Scripts\python.exe -m PyInstaller TimaiPrint.spec --noconfirm
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

raiz = Path(SPECPATH).parent  # carpeta escritorio
paquete = raiz / "timai_print"

datas = [
    (str(paquete / "web"), "timai_print/web"),
    (str(paquete / "webview"), "timai_print/webview"),   # el navegador: DLL firmada por Microsoft y su licencia
    (str(paquete / "direcciones.json"), "timai_print"),
    (str(paquete / "conectores.json"), "timai_print"),
    # los plugins se cargan desde archivos .py sueltos
    (str(paquete / "plugins" / "incluidos"), "timai_print/plugins/incluidos"),
]
ocultos = (collect_submodules("uvicorn") + collect_submodules("timai_print") + collect_submodules("websockets")
           + collect_submodules("pypdf")
           + ["sounddevice", "PIL.ImageTk", "PIL.ImageGrab"])

a = Analysis(
    [str(raiz / "iniciar.py")],
    pathex=[str(raiz)],
    datas=datas,
    hiddenimports=ocultos,
    excludes=["numpy", "matplotlib", "pytest", "IPython", "PyInstaller", "setuptools", "pip"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TimaiPrint",
    icon=str(paquete / "web" / "icono.ico"),
    console=False,
    upx=False,
    version=str(Path(SPECPATH) / "version.txt"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="TimaiPrint", upx=False)
