# Publicar Timai Desktop en Microsoft Store (gratis)

Windows bloquea los programas sin firma. En la Store, Microsoft firma el paquete MSIX: no hay que comprar
ningún certificado y la app se instala sin ese bloqueo.

Producto: `9P9FJLK5NHVQ` · https://partner.microsoft.com/es-ES/dashboard/products/9P9FJLK5NHVQ/overview

## Cómo está el envío 1 (23/12/2026)

Guardado en el borrador: precio (gratis), propiedades, descripción de la 0.4.0 con 6 capturas, opciones de envío (con la
explicación de `runFullTrust`), paquete 0.4.0 y las respuestas de la clasificación por edades. No se envió.

## Lo que falta (lo hace el titular de la cuenta)

1. **Paquetes** → *browse your files* → `dist\TimaiDesktop.msix` (0.5.0). Tocar *Remove* en el 0.4.0, dejar marcado solo
   *Windows 10/11 Desktop* y guardar.
2. **Clasificación por edades** → marcar la casilla del final (la acepta una persona mayor de edad) y guardar.
3. **Información adicional sobre pruebas** → crear en la app una cuenta solo para los revisores, escribirla ahí y agregar:
   > La app pide cuenta: usar la de prueba de arriba. La IA ya viene incluida con la cuenta, con un tope de mensajes por
   > día. Si se llega al tope, se pueden probar igual las páginas de ejemplo del inicio, Diseño, Código, Proyectos, Tareas
   > y las órdenes fijas (por ejemplo «cuánto es 5 por 5»). La sección Impresora 3D necesita una Bambu Lab A1 en la red.
   Antes de enviar: la clave de Groq tiene que estar puesta en el panel de administrador (`timaitec.com/admin`).
4. **Enviar para certificación.** Cuando la aprueben, cambiar el botón de descarga de timaitec.com por el de la Store.

## Versiones nuevas

Subir el número en `tienda.json` (el último siempre queda en 0), `version.txt`, `instalador.py` y
`timai_print/__init__.py`, y correr `..\.venv\Scripts\python.exe tienda.py` → sale `dist\TimaiDesktop.msix`.
Las capturas de la ficha están en `capturas\`.
