# Por qué Windows bloquea Timai Print y cómo se arregla

En la PC del dueño, Windows tiene activado **Control inteligente de aplicaciones**
(*Smart App Control*). Ese sistema bloquea **todo programa que no esté firmado digitalmente**
por un emisor reconocido y que Microsoft todavía no conozca. No deja «Ejecutar de todas formas».
Lo confirma el registro de Windows (`CodeIntegrity`, eventos 3033/3077) al abrir `TimaiPrint.exe`.

No es un virus ni un problema del código: es la **falta de firma**. La única solución real es firmar
el instalador y la app. Opciones, de más barata a más cara:

| Opción | Costo aprox. | Qué hay que hacer | Pasa Smart App Control |
|---|---|---|---|
| **Microsoft Store** | Gratis (cuenta de desarrollador individual) | Publicar la app en la Store; Microsoft la firma | Sí |
| **Azure Artifact Signing** (ex Trusted Signing) | ~USD 10/mes | Verificar identidad en Azure; se firma con un comando | Sí |
| **Certificado OV** (Certum, Sectigo, SSL.com) | USD 70–250/año | Comprar el certificado, validar identidad, firmar con `signtool` | Sí |

Mientras tanto, en **tu** PC podés probar desactivando el control:
Seguridad de Windows → Control de aplicaciones y navegador → Control inteligente de aplicaciones →
Desactivado. **Ojo:** una vez desactivado, Windows no deja volver a activarlo sin reinstalar.
No es una solución para los clientes.

## Cuando tengas el certificado
`construir.py` ya firma solo la app y el instalador si encuentra:

- `TIMAI_CERT_PFX` (ruta al .pfx) y `TIMAI_CERT_CLAVE`, con `signtool` (Windows SDK) instalado, o
- `TIMAI_FIRMA_CMD`: el comando de firma de Azure, con `{archivo}` donde va la ruta del .exe.

Después: `..\.venv\Scripts\python.exe construir.py` y subir `web/descargas/TimaiPrint-Instalador.exe`.
