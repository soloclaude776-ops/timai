# Publicar Timai Desktop en Microsoft Store (gratis)

Windows bloquea los programas sin firma. En la Store, Microsoft firma el paquete MSIX: no hay que comprar
ningún certificado y la app se instala sin ese bloqueo.

1. **La cuenta la abre un adulto de la familia**: piden un documento y una selfie. Entrar por
   https://storedeveloper.microsoft.com y elegir **Individual developer** (gratis). Entrando por otro lado puede
   aparecer el registro viejo, que cobra: si pide pagar, no seguir.
   Falta confirmar en esa página que Uruguay esté incluido y cuál es la edad mínima.
2. En Partner Center crear una app nueva y reservar el nombre **Timai Desktop**.
3. En «Identidad del producto» copiar tres datos a `tienda.json`: `Package/Identity/Name` → `nombre`,
   `Package/Identity/Publisher` → `editor`, `PublisherDisplayName` → `editor_visible`.
4. (Ya no hace falta el Windows SDK: `empacar_msix.ps1` usa el empaquetador de Windows.)
5. `..\.venv\Scripts\python.exe tienda.py` → sale `dist\TimaiDesktop.msix`.
6. Subir el .msix, poner capturas, descripción y la política de privacidad (https://timaitec.com/privacidad),
   y explicar el permiso `runFullTrust`: «es una app de escritorio que abre programas a pedido del usuario».
7. Microsoft la revisa. Cuando la apruebe, cambiar el botón de descarga de timaitec.com por el de la Store.

En cada versión nueva hay que subir el número de `version` (el último siempre queda en 0).
