# Deja el inicio automático de Timai Print apuntando a la versión que funciona (Python oficial + scripts).
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$inicio = Join-Path ([Environment]::GetFolderPath("Startup")) "Timai Print.lnk"
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut($inicio)
$lnk.TargetPath = Join-Path $aqui ".venv\Scripts\pythonw.exe"
$lnk.Arguments = "`"$(Join-Path $aqui 'iniciar.py')`" --sin-ventana"
$lnk.WorkingDirectory = $aqui
$lnk.IconLocation = Join-Path $aqui "timai_print\web\icono.ico"
$lnk.Save()
Set-Content -Path (Join-Path $aqui "arreglar_inicio.listo.txt") -Value "$($lnk.TargetPath) $($lnk.Arguments)"
