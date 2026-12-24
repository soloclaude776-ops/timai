"""El oído de Timai: espera que digan «Timai» con el reconocedor de voz que ya trae Windows, sin internet.

Lo que se escucha no se guarda ni sale de la PC. Solo si la frase empieza con «Timai» se entrega su audio, para
entender el pedido. Viene apagado: lo prende la persona. Corre en un proceso aparte que se cierra con Timai.
"""

import base64
import logging
import os
import re
import subprocess
import threading
import time

log = logging.getLogger("timai.oido")
SIN_VENTANA = 0x08000000
SEGURO = 0.4      # con voces de prueba, «Timai» da de 0,46 a 0,78 y las demás frases caen en el dictado libre

# Solo comillas simples: va entero en la línea de comandos. El dictado libre compite con «Timai» para que otra frase no lo dispare.
_COMUN = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Speech
$info = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | Where-Object { $_.Culture.Name -like 'es-*' } | Select-Object -First 1
if (-not $info) { 'SIN_IDIOMA'; exit }
"""
_SCRIPT = _COMUN + """
$e = New-Object System.Speech.Recognition.SpeechRecognitionEngine $info
$a = [string][char]0xE1
$nombre = New-Object System.Speech.Recognition.Choices
$nombre.Add([string[]]@('timai', ('tim' + $a + 'i'), 'taimai', ('taim' + $a + 'i')))
$antes = New-Object System.Speech.Recognition.Choices
$antes.Add([string[]]@('hola', 'che', 'oye', 'ey'))
foreach ($resto in 0, 1) {
  $b = New-Object System.Speech.Recognition.GrammarBuilder
  $b.Culture = $info.Culture
  $b.Append((New-Object System.Speech.Recognition.GrammarBuilder $antes), 0, 1)
  $b.Append((New-Object System.Speech.Recognition.SemanticResultKey 'n', $nombre))
  if ($resto) { $b.AppendDictation() }
  $g = New-Object System.Speech.Recognition.Grammar $b
  $g.Name = 'timai' + $resto
  $e.LoadGrammar($g)
}
$otro = New-Object System.Speech.Recognition.DictationGrammar
$otro.Name = 'otro'
$e.LoadGrammar($otro)
$e.EndSilenceTimeout = [TimeSpan]::FromMilliseconds(700)
$e.EndSilenceTimeoutAmbiguous = [TimeSpan]::FromMilliseconds(900)
try { if ($env:TIMAI_WAV) { $e.SetInputToWaveFile($env:TIMAI_WAV) } else { $e.SetInputToDefaultAudioDevice() } } catch { 'SIN_MICROFONO'; exit }
'LISTO'
while ($true) {
  if (-not (Get-Process -Id $env:TIMAI_PID -ErrorAction SilentlyContinue)) { exit }
  try { $r = $e.Recognize([TimeSpan]::FromSeconds(5)) } catch { 'SIN_MICROFONO'; exit }
  if ($r -and $r.Grammar.Name -ne 'otro' -and $r.Audio) {
    $m = New-Object IO.MemoryStream
    $r.Audio.WriteToWaveStream($m)
    $c = [int](100 * $r.Semantics['n'].Confidence)
    'OIDO|' + $c + '|' + $r.Grammar.Name + '|' + [Convert]::ToBase64String($m.ToArray())
  }
  if ($env:TIMAI_WAV -and -not $r) { exit }
}
"""

# Cómo puede escribir «Timai» el que pasa la voz a texto
NOMBRE = re.compile(r"^\W*(?:(?:hola|che|oye|ey|hey|bueno)\W+)?(?:th?[aeiy]+m?\W?m[aeiy]+|tim\W{0,3}a[iy]|time)\b\W*", re.I)


def _powershell(script, **env):
    return subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=SIN_VENTANA,
                            env={**os.environ, "TIMAI_PID": str(os.getpid()), **env})


def disponible():
    """¿Este Windows trae reconocimiento de voz en español?"""
    try:
        p = _powershell(_COMUN + "'SI'")
        return b"SI" in p.communicate(timeout=20)[0].split()
    except (OSError, subprocess.SubprocessError):
        return False


def sin_nombre(texto):
    """«Timai, ¿qué hora es?» → («¿qué hora es?», True). El segundo dice si nombró a Timai."""
    m = NOMBRE.match(texto or "")
    return (texto[m.end():].strip(), True) if m else ((texto or "").strip(), False)


class Oido:
    def __init__(self, al_llamar, al_fallar, **env):
        """al_llamar(audio_wav, solo_el_nombre, seguridad) · al_fallar(motivo). Se llaman desde otro hilo."""
        self.al_llamar, self.al_fallar, self.env = al_llamar, al_fallar, env
        self.prendido, self.escuchando, self._p, self._vuelta = False, False, None, 0

    def prender(self):
        if self.prendido:
            return
        self.prendido = True
        self._vuelta += 1
        threading.Thread(target=self._correr, args=(self._vuelta,), daemon=True, name="oido").start()

    def apagar(self):
        self.prendido = self.escuchando = False
        self._vuelta += 1
        if self._p and self._p.poll() is None:
            self._p.kill()

    def _correr(self, vuelta):
        avisado, fallas = False, 0
        while self.prendido and vuelta == self._vuelta:
            motivo, desde = "", time.time()
            try:
                self._p = p = _powershell(_SCRIPT, **self.env)
                for linea in p.stdout:
                    linea = linea.decode("utf-8", "replace").strip()
                    if vuelta != self._vuelta:
                        break
                    if linea == "LISTO":
                        self.escuchando, avisado = True, False
                    elif linea.startswith("OIDO|"):
                        _, c, cual, audio = linea.split("|", 3)
                        if int(c) >= SEGURO * 100:
                            self.al_llamar(base64.b64decode(audio), cual == "timai0", int(c) / 100)
                    elif linea in ("SIN_MICROFONO", "SIN_IDIOMA"):
                        motivo = linea
                p.kill()
                p.wait()
            except (OSError, ValueError):
                log.exception("Falló el oído")
            self.escuchando = False
            if not self.prendido or vuelta != self._vuelta or self.env.get("TIMAI_WAV"):
                return
            fallas = 0 if time.time() - desde > 60 else fallas + 1
            if motivo == "SIN_IDIOMA" or fallas > 5 and not motivo:
                self.prendido = False
                self.al_fallar(motivo or "NO_ANDA")
                return
            if motivo and not avisado:
                avisado = True
                self.al_fallar(motivo)
            time.sleep(20 if motivo else 3)   # quizá conecten los auriculares: se prueba de nuevo
