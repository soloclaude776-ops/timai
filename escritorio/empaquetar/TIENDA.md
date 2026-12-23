# Publicar Timai Desktop en Microsoft Store (gratis)

Windows bloquea los programas sin firma. En la Store, Microsoft firma el paquete MSIX: no hay que comprar
ningún certificado y la app se instala sin ese bloqueo.

Producto: `9P9FJLK5NHVQ` · https://partner.microsoft.com/es-ES/dashboard/products/9P9FJLK5NHVQ/overview

## Cómo está el envío 1 (23/12/2026)

Listo y guardado en el borrador: precio (gratis), propiedades (Productividad, privacidad, usa IA generativa,
tiene pagos fuera de la Store), descripción en español con 6 capturas y opciones de envío.

## Lo que falta (lo hace el titular de la cuenta)

1. **Paquetes** → arrastrar `dist\TimaiDesktop.msix`, dejar marcado solo *Windows 10/11 Desktop* y guardar.
   Si pide explicar `runFullTrust`:
   > Es una app de escritorio de Windows. Necesita runFullTrust para mostrar la paleta flotante, abrir programas y
   > carpetas cuando el usuario lo pide, usar el atajo Ctrl + Alt + T y hablar con la impresora 3D en la red local.
2. **Clasificación por edades** → «Todos los demás tipos de aplicaciones» y contestar lo que pregunte.
   Comparte el nombre y el email del editor con IARC. Tener en cuenta: la IA genera texto, el usuario crea una cuenta
   con email, no hay chat entre usuarios, ni violencia, ni apuestas, ni ubicación compartida.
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
