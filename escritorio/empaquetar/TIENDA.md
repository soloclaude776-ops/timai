# Publicar Timai Desktop en Microsoft Store (gratis)

Windows bloquea los programas sin firma. En la Store, Microsoft firma el paquete MSIX: no hay que comprar
ningún certificado y la app se instala sin ese bloqueo.

Producto: `9P9FJLK5NHVQ` · https://partner.microsoft.com/es-ES/dashboard/products/9P9FJLK5NHVQ/overview

## Cómo está

- Envío 3 (0.9.60) aprobado el 30/12/2026. Envío 4 (0.9.70) aprobado el 31/12/2026 en menos de media hora.
- Los revisores entran con una cuenta de prueba cargada en *Información adicional sobre pruebas*. No borrarla ni cambiarle
  la contraseña mientras revisan. La clave de Groq tiene que seguir puesta en `timaitec.com/admin`.
- Un paquete nuevo cada unas 10 versiones, siempre después de las pruebas grandes.

## Subirlo sin arrastrar

La ventana de Playwright acepta el .msix entero (los otros navegadores cortan en 10 MB). El usuario inicia sesión ahí y después:
Paquetes → `input[name=fileuploader]` con `dist\TimaiDesktop.msix` → esperar la versión → Guardar; Descripciones → Español →
`#releaseNotes` → Guardar; al final, «Enviar para certificación». Nunca «Eliminar envío».

## Versiones nuevas

Subir el número en `tienda.json` (el último siempre queda en 0), `version.txt`, `instalador.py` y
`timai_print/__init__.py`, y correr `..\.venv\Scripts\python.exe tienda.py` → sale `dist\TimaiDesktop.msix`.
Las capturas de la ficha están en `capturas\`.
