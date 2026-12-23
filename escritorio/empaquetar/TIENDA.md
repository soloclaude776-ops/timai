# Publicar Timai Desktop en Microsoft Store (gratis)

Windows bloquea los programas sin firma. En la Store, Microsoft firma el paquete MSIX: no hay que comprar
ningún certificado y la app se instala sin ese bloqueo.

Producto: `9P9FJLK5NHVQ` · https://partner.microsoft.com/es-ES/dashboard/products/9P9FJLK5NHVQ/overview

## Cómo está el envío 1

Enviado el 23/12/2026 con el paquete 0.5.0: «En proceso de certificación» (hasta 3 días hábiles). Si la aprueban se publica sola.

- Los revisores entran con una cuenta de prueba cargada en *Información adicional sobre pruebas*. No borrarla ni cambiarle
  la contraseña mientras revisan. La clave de Groq tiene que seguir puesta en `timaitec.com/admin`.
- Cuando la aprueben: cambiar el botón de descarga de timaitec.com por el de la Store.
- En el próximo envío, corregir la descripción: «Notion o Canva» → «Notion o Trello» (Canva todavía no está).
- Si la rechazan: el motivo aparece en la ficha y llega por correo al titular.

## Versiones nuevas

Subir el número en `tienda.json` (el último siempre queda en 0), `version.txt`, `instalador.py` y
`timai_print/__init__.py`, y correr `..\.venv\Scripts\python.exe tienda.py` → sale `dist\TimaiDesktop.msix`.
Las capturas de la ficha están en `capturas\`.
