# Timai Print — servidor relay + app del celular

Un solo servicio hace todo:
- **Relay**: la app de la PC se conecta saliendo hacia acá por WebSocket (`/ws/equipo`), así el cliente
  no toca el router. Los celulares se conectan a `/ws/app`.
- **Cuentas**: registro e inicio de sesión (contraseñas con scrypt). Cada PC se vincula a una cuenta y
  todos los celulares de esa cuenta la ven.
- **App del celular (PWA)**: la página principal (`/`). Se instala desde el navegador (Android: menú →
  «Instalar»; iPhone: Compartir → «Agregar a inicio»). Tiene notificaciones push.
- **Cobro manual**: `/admin` (solo la cuenta de `ADMIN_EMAIL`).

## Probar en tu PC
```powershell
cd timai_print\relay
.\.venv\Scripts\python.exe -m uvicorn app.principal:app --port 8800
```
Abrí http://127.0.0.1:8800. Sin `DATABASE_URL` usa SQLite (`relay.db`).

## Subir a Render (gratis)
1. **Base de datos que no se borra**: creá un Postgres gratis en https://neon.tech (o Supabase) y copiá la
   «connection string» (`postgresql://…`). El Postgres gratis de Render se borra a los 30 días.
2. **Código en GitHub**: subí la carpeta `timai_print` (sin `.venv`) a un repositorio.
3. En Render: New → Blueprint → elegí el repo (usa `render.yaml`) y completá:
   - `DATABASE_URL` = la connection string de Neon
   - `ADMIN_EMAIL` = tu email (esa cuenta ve el panel `/admin`)
4. Cuando termine, la dirección es algo como `https://timai-print.onrender.com`.
5. En la app de la PC: ⚙ Configuración → **Cuenta** → poné esa dirección, tu email y contraseña → Entrar.

**Ojo con el plan gratis de Render:** si no recibe visitas por 15 minutos se duerme, y despertarlo tarda
cerca de un minuto. La app de la PC lo despierta cada 10 minutos para que no se duerma.

## Cobro
- Arranca en **beta gratis**: todo usuario registrado usa todo.
- En `/admin`: cargá precio, datos bancarios y tu WhatsApp → «Modo pago».
- Quien no tenga el pago al día ve los datos para transferir y el botón «Enviar comprobante por
  WhatsApp» (mensaje ya escrito con su email). Vos tocás «Marcar pagado» (+30 días).
- 3 días antes del vencimiento se le manda una notificación push y ve un aviso en la app.
