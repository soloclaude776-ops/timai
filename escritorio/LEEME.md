# Timai Desktop — asistente para la PC y la impresora 3D

## Abrirla
Doble clic en el acceso directo del escritorio («Timai Desktop», o «Timai Print» si es el viejo). Se abre una ventana propia (Edge en modo app).
Si cerrás la ventana, la app sigue vigilando la impresora en segundo plano; volvés a abrirla con el
mismo acceso directo. Para cerrarla del todo: ⚙ Configuración → «Cerrar Timai Desktop del todo».

## Asistente para la PC (sirve sin impresora)
- «abrí la calculadora», «abrí YouTube», «abrí descargas»
- «recordame en 10 minutos…», «alarma a las 7:30», «mis recordatorios» (suenan con Timai abierto)
- «buscá en Google…», «buscá en YouTube…», «buscá el archivo tarea»
- «¿qué hora es?», «¿qué clima hace?» (la ciudad se elige en Configuración), «¿cuánto es 25 por 4?»
- Preguntas libres: hace falta Groq o el modelo propio como cerebro.

Solo abre y busca: no borra ni cambia archivos. Desde el celular no se pueden abrir programas ni ver archivos de la PC.

## Timai flotante (siempre arriba)
Al abrir la app aparece **Timai**, un robotito que queda arriba de todas las ventanas (abajo a la derecha):
- Su cara muestra el estado: dormido (sin impresora), sonriendo (lista), trabajando con la barra de
  progreso en la panza, en pausa, feliz y saltando cuando termina, ojos en X si falló.
- Abajo dice el progreso y el tiempo que falta («42% · 1 h 15 m»).
- Globitos con los avisos, y «¿La saco?» con botones **Sí / No / En 10 min**.
- Arrastralo con el mouse para moverlo (recuerda dónde lo dejaste). Pasá el mouse por encima para ver el detalle.
- **Clic**: abre la app completa. **Clic derecho**: ¿cómo va?, pausar, reanudar, luz, esconder 1 hora, cerrar.

## Usarlo por voz
1. Abrí la ventana de Timai Desktop (clic en el robotito) y tocá **Manos libres** arriba a la derecha.
   La primera vez Edge pide permiso para el micrófono: tocá **Permitir**.
2. Decí **«Timai, ¿cómo va?»**, «Timai, pausá», «Timai, seguí», «Timai, cancelá» (te pide confirmar),
   «Timai, ¿qué colores tengo?», «Timai, buscá un soporte para auriculares», «Timai, prendé la luz».
   Si decís solo «Timai», contesta «¿Sí?» y espera la orden.
3. Cuando termina una pieza, Timai te pregunta en voz alta «¿la saco?»: respondé «sí», «no» o «en 10 minutos».
- También podés tocar el **micrófono** al lado del chat para decir una sola orden.
- Desde el robotito: clic derecho → «Hablarle a Timai (manos libres)».
- La ventana tiene que quedar abierta (puede estar minimizada) para escuchar.

**Groq (opcional):** en Configuración → Groq pegá tu clave (gratis en console.groq.com/keys).
Con eso podés elegir **Voz → Whisper de Groq** (entiende mejor el acento) y **Cerebro → Groq**
(charla libre, no solo órdenes fijas). Sin clave, todo funciona igual con la voz del navegador.

## Preparar la impresora (Bambu Lab A1 / A1 Combo)
En la pantalla de la impresora, Ajustes → **WLAN**:
1. Anotá la **IP** y el **código de acceso** (8 caracteres).
2. Activá **LAN Only** y **LAN Mode Liveview** (para la cámara).
3. Si tu firmware tiene **Developer Mode**, activalo: sin eso, los firmwares nuevos solo dejan leer
   el estado pero no mandar órdenes (imprimir, pausar, cancelar).

## Conectar
⚙ Configuración → «Buscar impresoras en la red» (o escribí la IP) → código de acceso → «Guardar».
El número de serie se completa solo. El código se guarda cifrado con tu usuario de Windows en
`%APPDATA%\TimaiPrint\config.json`.

## Qué hace hoy
- Estado, progreso, capa, temperaturas, tiempo restante (MQTT por TLS, puerto 8883).
- Cámara en vivo (puerto 6000), solo mientras la mirás.
- Imprimir: elegís un `.gcode.3mf` laminado → se sube por FTPS (puerto 990) → arranca. Asigna los
  filamentos del archivo a las bandejas del AMS por tipo y color.
- Pausar / reanudar / cancelar / luz.
- Colores del AMS.
- Buscar modelos en MakerWorld desde el chat («buscá un organizador de cables»).
- Aviso de firmware nuevo (solo avisa; nunca actualiza solo).
- «¿La saco? sí / no / en X minutos» al terminar una pieza.

## Cerebro intercambiable
⚙ Configuración → Cerebro:
- **Comandos fijos**: sin IA.
- **Mi modelo Timai**: usa `modelo\servidor.py` (http://127.0.0.1:11435). Arrancalo con
  `modelo\chat_con_modelo_propio.bat` o `python servidor.py`. Si no responde, la app usa los comandos fijos.

El código está en `timai_print/cerebro/`: un cerebro nuevo es una clase con `interpretar(texto, contexto)`.

## Plugins
`timai_print/plugins/incluidos/` (o `%APPDATA%\TimaiPrint\plugins\` para los tuyos). Vienen: robot de
retiro (simulado), cámara ESP32-CAM y lentes con IA. Se activan en Configuración.

## Archivos
- `iniciar.py` — arranque · `timai_print/nucleo.py` — orquesta todo
- `timai_print/impresora/` — MQTT (`bambu.py`), FTP (`ftp.py`), cámara (`camara.py`), búsqueda (`descubrir.py`)
- `timai_print/web/` — interfaz · Log: `%APPDATA%\TimaiPrint\timai_print.log`
