# Crea el acceso directo "Timai Desktop" en el escritorio (versión de desarrollo, sin instalador).
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$escritorio = [Environment]::GetFolderPath("Desktop")
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path $escritorio "Timai Desktop.lnk"))
$lnk.TargetPath = Join-Path $aqui ".venv\Scripts\pythonw.exe"
$lnk.Arguments = "`"$(Join-Path $aqui 'iniciar.py')`""
$lnk.WorkingDirectory = $aqui
$ico = Join-Path $aqui "timai_print\web\icono.ico"
if (Test-Path $ico) { $lnk.IconLocation = $ico }
$lnk.Description = "Timai Desktop - asistente para tu PC y tu impresora 3D"
$lnk.Save()
Write-Output "Acceso directo creado en $escritorio"
