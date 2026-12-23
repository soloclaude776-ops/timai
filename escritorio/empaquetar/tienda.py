"""Arma el paquete de Timai Desktop para Microsoft Store:  ..\\.venv\\Scripts\\python.exe tienda.py

La Store firma el paquete con la firma de Microsoft: es la forma gratis de que Windows no lo bloquee.
1. Empaqueta la app con PyInstaller en build\\tienda\\
2. Le agrega los íconos y el AppxManifest.xml con los datos de tienda.json
3. Con empacar_msix.ps1 (usa el empaquetador de Windows) crea dist\\TimaiDesktop.msix para subir a Partner Center

Pasos para publicar: TIENDA.md
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "build" / "tienda"
PAQUETE = SALIDA / "TimaiPrint"
ICONO = AQUI.parent.parent / "relay" / "static" / "icono-512.png"

MANIFIESTO = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap desktop rescap">
  <Identity Name="{nombre}" Publisher="{editor}" Version="{version}" ProcessorArchitecture="x64"/>
  <Properties>
    <DisplayName>Timai Desktop</DisplayName>
    <PublisherDisplayName>{editor_visible}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0"/>
  </Dependencies>
  <Resources><Resource Language="es"/></Resources>
  <Applications>
    <Application Id="TimaiDesktop" Executable="TimaiPrint.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Timai Desktop" Description="Chat con IA, código, diseño y tareas programadas para tu PC"
        BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png"/>
      <Extensions>
        <desktop:Extension Category="windows.startupTask" Executable="TimaiPrint.exe" EntryPoint="Windows.FullTrustApplication">
          <desktop:StartupTask TaskId="TimaiAlInicio" Enabled="false" DisplayName="Timai Desktop"/>
        </desktop:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <Capability Name="internetClient"/>
    <Capability Name="privateNetworkClientServer"/>
    <rescap:Capability Name="runFullTrust"/>
    <DeviceCapability Name="microphone"/>
  </Capabilities>
</Package>
"""


def main():
    datos = json.loads((AQUI / "tienda.json").read_text(encoding="utf-8"))
    subprocess.run([sys.executable, "-m", "PyInstaller", "TimaiPrint.spec", "--noconfirm", "--log-level", "WARN",
                    "--distpath", str(SALIDA), "--workpath", str(AQUI / "build" / "tienda-tmp")], cwd=AQUI, check=True)
    fotos = PAQUETE / "Assets"
    fotos.mkdir(exist_ok=True)
    with Image.open(ICONO) as im:
        for nombre, lado in (("StoreLogo", 50), ("Square44x44Logo", 44), ("Square150x150Logo", 150)):
            im.convert("RGBA").resize((lado, lado), Image.LANCZOS).save(fotos / f"{nombre}.png")
    (PAQUETE / "AppxManifest.xml").write_text(
        MANIFIESTO.format(**{k: escape(v, {'"': "&quot;"}) for k, v in datos.items()}), encoding="utf-8")
    print("carpeta lista:", PAQUETE)
    msix = AQUI / "dist" / "TimaiDesktop.msix"
    msix.parent.mkdir(exist_ok=True)
    msix.unlink(missing_ok=True)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(AQUI / "empacar_msix.ps1"),
                    "-Carpeta", str(PAQUETE), "-Salida", str(msix)], check=True)
    print(f"listo: {msix} ({msix.stat().st_size / 1e6:.1f} MB)")
    if datos["nombre"].startswith("PENDIENTE"):
        print("OJO: falta poner en tienda.json los datos que da Partner Center; así la Store lo rechaza.")


if __name__ == "__main__":
    main()
