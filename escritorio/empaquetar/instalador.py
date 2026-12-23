"""Instalador de Timai Desktop para Windows (sin permisos de administrador).

Instala en %LOCALAPPDATA%\\Programs\\Timai Print, crea accesos directos (escritorio y menú Inicio),
opcionalmente lo abre al iniciar Windows y lo registra en «Agregar o quitar programas».

    TimaiPrint-Instalador.exe                  instalar (con ventana)
    TimaiPrint-Instalador.exe --silencioso     instalar sin preguntar
    "Desinstalar Timai Desktop.exe" --desinstalar
    --destino CARPETA --sin-accesos            (para pruebas)
"""

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
import winreg
import zipfile
from pathlib import Path
from tkinter import ttk

NOMBRE = "Timai Desktop"
NOMBRE_VIEJO = "Timai Print"  # hasta la 0.1.0; carpeta y .exe lo conservan para actualizar encima
VERSION = "0.2.0"
EXE = "TimaiPrint.exe"
CLAVE_REG = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\TimaiPrint"
DESTINO = Path(os.environ["LOCALAPPDATA"]) / "Programs" / NOMBRE_VIEJO
CARBON, CREMA, TENUE, ACENTO = "#1c1f22", "#f4f3ef", "#9a9fa3", "#2dd4bf"


def recurso(nombre):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / nombre


def carpeta_especial(nombre):
    """Escritorio, menú Inicio e Inicio automático del usuario (vía PowerShell, respeta OneDrive)."""
    ruta = subprocess.run(["powershell", "-NoProfile", "-Command", f"[Environment]::GetFolderPath('{nombre}')"],
                          capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
    return Path(ruta)


def crear_acceso(lnk: Path, destino: Path, icono: Path, args=""):
    lnk.parent.mkdir(parents=True, exist_ok=True)
    ps = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:T_LNK); $s.TargetPath = $env:T_DEST; "
          "$s.Arguments = $env:T_ARGS; $s.WorkingDirectory = $env:T_DIR; $s.IconLocation = $env:T_ICO; "
          "$s.Description = 'Timai Desktop - tu asistente en la PC'; $s.Save()")
    env = {**os.environ, "T_LNK": str(lnk), "T_DEST": str(destino), "T_ARGS": args, "T_DIR": str(destino.parent),
           "T_ICO": str(icono)}
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, creationflags=0x08000000, check=False)


def destino_de(lnk: Path) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command",
                           "(New-Object -ComObject WScript.Shell).CreateShortcut($env:T_LNK).TargetPath"],
                          env={**os.environ, "T_LNK": str(lnk)}, capture_output=True, text=True,
                          creationflags=0x08000000).stdout.strip()


def quitar_version_vieja(destino: Path):
    """Saca los accesos «Timai Print» de la versión anterior, solo si abren la app instalada acá."""
    for carpeta in ("Desktop", "Programs", "Startup"):
        lnk = carpeta_especial(carpeta) / f"{NOMBRE_VIEJO}.lnk"
        if lnk.exists() and destino_de(lnk).lower() == str(destino / "app" / EXE).lower():
            lnk.unlink()
    (destino / f"Desinstalar {NOMBRE_VIEJO}.exe").unlink(missing_ok=True)


def cerrar_app_abierta():
    """Si Timai está abierto, le pide que se cierre (y si no responde, lo termina)."""
    try:
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765/api/salir", data=b"", method="POST"),
                               timeout=3).read()
        time.sleep(1.5)
    except Exception:
        pass
    subprocess.run(["taskkill", "/IM", EXE, "/F"], capture_output=True, creationflags=0x08000000)
    time.sleep(0.5)


def instalar(destino: Path, accesos=True, al_inicio=True, progreso=lambda f, t: None):
    progreso(0.02, "Cerrando Timai si estaba abierto…")
    cerrar_app_abierta()
    progreso(0.05, "Copiando archivos…")
    app = destino / "app"
    if app.exists():
        shutil.rmtree(app, ignore_errors=True)
    app.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(recurso("payload.zip")) as z:
        miembros = z.infolist()
        for i, m in enumerate(miembros):
            z.extract(m, app)
            if i % 25 == 0:
                progreso(0.05 + 0.8 * i / len(miembros), "Copiando archivos…")
    ejecutable = app / EXE
    icono = app / "_internal" / "timai_print" / "web" / "icono.ico"
    desinstalador = destino / f"Desinstalar {NOMBRE}.exe"
    if getattr(sys, "frozen", False):
        shutil.copy2(sys.executable, desinstalador)

    if accesos:
        progreso(0.88, "Creando accesos directos…")
        quitar_version_vieja(destino)
        crear_acceso(carpeta_especial("Desktop") / f"{NOMBRE}.lnk", ejecutable, icono)
        crear_acceso(carpeta_especial("Programs") / f"{NOMBRE}.lnk", ejecutable, icono)
        inicio = carpeta_especial("Startup") / f"{NOMBRE}.lnk"
        if al_inicio:
            crear_acceso(inicio, ejecutable, icono, "--sin-ventana")
        elif inicio.exists():
            inicio.unlink()
        progreso(0.94, "Registrando en Windows…")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE_REG) as k:
            for nombre, valor in (("DisplayName", NOMBRE), ("DisplayVersion", VERSION), ("Publisher", "Timai"),
                                  ("DisplayIcon", str(icono)), ("InstallLocation", str(destino)),
                                  ("UninstallString", f'"{desinstalador}" --desinstalar')):
                winreg.SetValueEx(k, nombre, 0, winreg.REG_SZ, valor)
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
            tam = sum(f.stat().st_size for f in app.rglob("*") if f.is_file()) // 1024
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, tam)
    progreso(1.0, "¡Listo!")
    return ejecutable


def desinstalar():
    cerrar_app_abierta()
    for carpeta in ("Desktop", "Programs", "Startup"):
        lnk = carpeta_especial(carpeta) / f"{NOMBRE}.lnk"
        if lnk.exists():
            lnk.unlink()
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, CLAVE_REG)
    except OSError:
        pass
    # La carpeta se borra cuando este programa termina (no puede borrarse a sí mismo mientras corre).
    subprocess.Popen(f'cmd /c timeout /t 2 /nobreak >nul & rmdir /s /q "{DESTINO}"', shell=True,
                     creationflags=0x08000000)


# ====================================================================== ventana
class Ventana:
    def __init__(self, modo):
        self.modo = modo
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.r = r = tk.Tk()
        r.title(f"{'Desinstalar' if modo == 'desinstalar' else 'Instalar'} {NOMBRE}")
        r.configure(bg=CARBON)
        r.resizable(False, False)
        try:
            r.iconbitmap(str(recurso("icono.ico")))
        except tk.TclError:
            pass
        esc = r.winfo_fpixels("1i") / 96
        ancho, alto = int(460 * esc), int(330 * esc)
        r.geometry(f"{ancho}x{alto}+{(r.winfo_screenwidth() - ancho) // 2}+{(r.winfo_screenheight() - alto) // 3}")

        try:  # PNG nativo de Tk (sin librerías extra: el instalador queda más liviano)
            self.logo = tk.PhotoImage(file=str(recurso("icono-192.png"))).subsample(2 if esc < 1.75 else 1)
            tk.Label(r, image=self.logo, bg=CARBON).pack(pady=(int(26 * esc), int(10 * esc)))
        except Exception:
            tk.Label(r, text="t.", bg=CARBON, fg=CREMA, font=("Segoe UI", 30, "bold")).pack(pady=20)
        tk.Label(r, text=NOMBRE, bg=CARBON, fg=CREMA, font=("Segoe UI", 18, "bold")).pack()
        texto = ("Se va a desinstalar Timai Desktop de esta PC.\nTu cuenta y tus datos en la nube no se borran."
                 if modo == "desinstalar" else
                 "Tu asistente en la PC, también para tu impresora 3D.\nSe instala solo para tu usuario, sin permisos de administrador.")
        self.estado = tk.Label(r, text=texto, bg=CARBON, fg=TENUE, font=("Segoe UI", 10), justify="center")
        self.estado.pack(pady=(int(6 * esc), int(12 * esc)))

        estilo = ttk.Style(r)
        estilo.theme_use("clam")
        estilo.configure("T.Horizontal.TProgressbar", troughcolor="#2b2f33", background=ACENTO, bordercolor=CARBON,
                         lightcolor=ACENTO, darkcolor=ACENTO, thickness=int(6 * esc))
        self.barra = ttk.Progressbar(r, style="T.Horizontal.TProgressbar", maximum=1.0, length=int(320 * esc))

        self.al_inicio = tk.BooleanVar(value=True)
        if modo == "instalar":
            tk.Checkbutton(r, text="Abrir Timai Desktop al prender la PC", variable=self.al_inicio, bg=CARBON,
                           fg=CREMA, selectcolor=CARBON, activebackground=CARBON, activeforeground=CREMA,
                           font=("Segoe UI", 10), bd=0, highlightthickness=0).pack()
        self.boton = tk.Button(r, text="Desinstalar" if modo == "desinstalar" else "Instalar", command=self.empezar,
                               bg=ACENTO, fg=CARBON, activebackground="#5eead4", relief="flat", bd=0,
                               font=("Segoe UI", 11, "bold"), padx=int(28 * esc), pady=int(8 * esc), cursor="hand2")
        self.boton.pack(pady=(int(16 * esc), 0))

    def correr(self):
        self.r.mainloop()

    def _progreso(self, fraccion, texto):
        self.r.after(0, lambda: (self.barra.configure(value=fraccion), self.estado.configure(text=texto)))

    def empezar(self):
        self.boton.pack_forget()
        self.barra.pack(pady=(int(10 * self.r.winfo_fpixels("1i") / 96), 0))

        def trabajo():
            try:
                if self.modo == "desinstalar":
                    self._progreso(0.5, "Desinstalando…")
                    desinstalar()
                    self._progreso(1.0, "Timai Desktop se desinstaló. ¡Hasta pronto!")
                    self.r.after(1800, self.r.destroy)
                else:
                    exe = instalar(DESTINO, True, self.al_inicio.get(), self._progreso)
                    self.r.after(0, lambda: self._final(exe))
            except Exception as e:
                self._progreso(0, f"No se pudo completar: {e}")
        threading.Thread(target=trabajo, daemon=True).start()

    def _final(self, exe):
        self.estado.configure(text="¡Timai Desktop quedó instalado!\nEncontralo en el escritorio y en el menú Inicio.")
        tk.Button(self.r, text="Abrir Timai Desktop", bg=ACENTO, fg=CARBON, relief="flat", bd=0,
                  font=("Segoe UI", 11, "bold"), padx=24, pady=8, cursor="hand2",
                  command=lambda: (subprocess.Popen([str(exe)], cwd=str(exe.parent)), self.r.destroy())).pack(pady=12)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--desinstalar", action="store_true")
    p.add_argument("--silencioso", action="store_true")
    p.add_argument("--destino")
    p.add_argument("--sin-accesos", action="store_true")
    a = p.parse_args()
    if a.destino:  # modo prueba
        exe = instalar(Path(a.destino), accesos=not a.sin_accesos, al_inicio=False,
                       progreso=lambda f, t: print(f"{int(f * 100):3d}% {t}"))
        print("instalado en", exe)
        return
    if a.silencioso:
        instalar(DESTINO, True, True)
        return
    Ventana("desinstalar" if a.desinstalar else "instalar").correr()


if __name__ == "__main__":
    main()
