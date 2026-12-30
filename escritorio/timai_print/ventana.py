"""Abre la interfaz completa como ventana propia (Edge en modo app) o en el navegador."""

import os
import shutil
import subprocess
import webbrowser

from .config import CARPETA


def buscar_edge():
    candidatos = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        shutil.which("msedge") or "",
    ]
    return next((c for c in candidatos if c and os.path.exists(c)), None)


def abrir_ventana(url):
    edge = buscar_edge()
    if edge:
        subprocess.Popen([edge, f"--app={url}", f"--user-data-dir={CARPETA / 'ventana'}",
                          "--window-size=1280,860", "--no-first-run", "--disable-features=Translate,msSpeechRecognitionServiceUseCetoService,CalculateNativeWinOcclusion",
                          # tapada por otra ventana tiene que seguir escuchando y hablando
                          "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding"])
    else:
        webbrowser.open(url)
