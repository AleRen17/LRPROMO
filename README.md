# LR Promo · Sistema de seguimiento de pedidos (prototipo Sprints 1 y 2, versión Streamlit)

Aplicación web hecha **solo en Python** con [Streamlit](https://streamlit.io) y base de datos
**SQLite**. Funciona en el computador y en el celular, sin instalar nada en el celular.

## Cómo ejecutarla

Requisito: Python 3.10 o superior.

```bash
# 1. Entrar a la carpeta del proyecto
cd lrpromo_streamlit

# 2. (Recomendado) crear un entorno virtual
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac / Linux

# 3. Instalar Streamlit
pip install -r requirements.txt

# 4. Ejecutar
streamlit run app.py
```

Se abre sola en el navegador (o vayan a **http://localhost:8501**).

La primera vez se crea la base de datos `datos/lrpromo.db` con los usuarios de prueba.
Si ya tenían la base del Sprint 1, al ejecutar se le agregan solas las tablas del Sprint 2
(`schema_sprint2.sql`) y los usuarios `admin` y `pacho`, sin borrar los pedidos.
Para empezar de cero, borren la carpeta `datos` y vuelvan a ejecutar.

### Usarla desde el celular

Streamlit muestra al iniciar una línea **Network URL** (por ejemplo `http://192.168.1.20:8501`).
Abran esa dirección en el celular conectado a la misma red wifi. Si no carga, permitan Python
en el Firewall de Windows cuando lo pregunte.

> **Fotos desde el celular.** El botón de cámara del navegador solo funciona con HTTPS o en
> `localhost`; por la Network URL usen *Subir archivo* y elijan la foto de la galería. Las fotos
> HEIC del iPhone no se aceptan porque el navegador no las puede mostrar: en el iPhone,
> *Ajustes > Cámara > Formatos > Más compatible* hace que tome JPG.

### Error 403 al subir archivos (corregido)

Antes, al subir un PDF o una foto aparecía `AxiosError: Request failed with status code 403`.
Streamlit protege la subida con una cookie (XSRF) y rechazaba el archivo cuando la cookie no
llegaba, por ejemplo con la app abierta dentro de otra página, por un túnel o con el navegador
bloqueando cookies. En `.streamlit/config.toml` quedaron `enableXsrfProtection = false` y
`enableCORS = false`. Para un prototipo está bien; en producción se pondría detrás de HTTPS.

## Usuarios de prueba (clave `1234`)

| Usuario | Rol | Qué puede hacer |
|---|---|---|
| `lilian` | Gerente general | Registrar pedidos con su arte, aprobar arte, buscar y reutilizar diseños, aprobar la primera muestra, generar la factura |
| `camilo` | Director de fotografía | Segundo aprobador del arte |
| `asistente` | Asistente de seguimiento | Registrar y corregir pedidos, registrar compras o fabricación y atender sus alertas, el envío a marcación y la recogida |
| `manuela` | Control de calidad y embalaje | Recibir el pedido, registrar la primera muestra con fotos y el conteo, generar remisión y rótulos, confirmar el embalaje |
| `pacho` | Transportador de confianza | Confirmar la recogida en el taller y registrar la entrega con la foto de la remisión firmada |
| `admin` | Administrador del sistema | Crear usuarios con su rol, desactivarlos y reactivarlos |

Todos pueden cambiar su clave en *Mi clave* (mínimo 8 caracteres). Los usuarios que crea el
administrador reciben una clave inicial y deben cambiarla al entrar por primera vez.

Ya viene un cliente con un diseño anterior aprobado (**Fondo de Empleados Demo**, NIT 900111222-3).

> Para probar la doble aprobación con dos personas a la vez, abran la app en dos navegadores
> distintos (o uno normal y otro en ventana privada), o en el computador y el celular.

## Cómo está organizado

```
lrpromo_streamlit/
├── app.py            # Pantallas en Streamlit (no tiene reglas de negocio)
├── logica.py         # TODAS las reglas de las historias de usuario + base de datos
├── componentes.py    # Piezas visuales en HTML: línea de etapas, doble aprobación, historial
├── estilo.css        # Diseño (papel caqui, carbón y cobalto, sin sombras)
├── schema.sql        # Tablas de la base de datos (Sprint 1)
├── schema_sprint2.sql # Tablas nuevas del Sprint 2 (se agregan sin borrar datos)
├── .streamlit/config.toml   # Tema de colores y tipografía de Streamlit
├── static/           # Tipografía Geist incluida (funciona sin internet, licencia OFL)
├── tests/            # Pruebas automáticas de las reglas de negocio (Sprint 1 y Sprint 2)
├── ejemplos/         # Un PDF de arte y una foto para probar las cargas
└── datos/            # Se crea al ejecutar: base de datos y archivos subidos
```

La separación es a propósito: **`logica.py` no sabe nada de Streamlit**. Cada regla
(por ejemplo, "no se puede enviar a marcación sin dos aprobaciones") está en una función
que lanza `ErrorNegocio` si no se cumple. `app.py` solo llama esas funciones y muestra el
mensaje. Así las pruebas verifican las reglas sin abrir el navegador.

## Historias implementadas (Sprint Backlog)

La numeración es la del **Sprint Backlog** (hoja "Sprint Backlog (Sprint 1)" del Product Backlog).
Son 13 historias con 44 escenarios de aceptación.

| Historia | Dónde está en la app | Dónde está la regla |
|---|---|---|
| **HU01** Iniciar sesión en el sistema | Pantalla de ingreso y botón *Salir* | `autenticar`; claves cifradas con PBKDF2 (`generate_password_hash`) |
| **HU02** Trabajar solo con las acciones de mi rol | Menú y formularios según rol y etapa del pedido | Navegación al final de `app.py` y `_exigir_rol` |
| **HU03** Registrar pedido | Menú *Registrar pedido* (asistente) | `registrar_pedido` (incluye empresa nueva o existente por NIT y orden de compra duplicada) |
| **HU04** Consultar diseños anteriores | Menú *Diseños anteriores* (gerente) | `buscar_disenos`, `reutilizar_diseno` |
| **HU05** Cargar arte para aprobación | *Registrar pedido* → *Arte del pedido* (gerente), o detalle del pedido → *Aprobación del arte* | `cargar_arte`, `registrar_pedido(..., arte=...)` |
| **HU06** Consultar el arte y sus versiones | Detalle del pedido → *Descargar el PDF del arte* y *Versiones anteriores* | `detalle_pedido`, `leer_archivo` |
| **HU07** Aprobar el arte con doble verificación | Detalle del pedido → *Aprobar arte / Rechazar* | `aprobar_arte`, `rechazar_arte` |
| **HU08** Registrar el envío al taller de marcación | Detalle del pedido → *Registrar envío* (asistente) | `registrar_marcacion` (bloquea si no hay dos aprobaciones) |
| **HU09** Recibir el pedido en control de calidad | Detalle del pedido → *Confirmar recepción* (calidad) | `registrar_recepcion` |
| **HU10** Registrar el control de calidad del pedido | Detalle del pedido → *Control de calidad* | `registrar_muestra`, `registrar_conteo` |
| **HU11** Aprobar la primera muestra | Detalle del pedido → fotos y *Aprobar muestra* / *Rechazar* (gerente) | `decidir_muestra` |
| **HU12** Ver lo que tengo pendiente | Panel de pedidos → bloque *Te esperan* | `pendientes` |
| **HU13** Consultar el historial de un pedido | Detalle del pedido → línea de etapas, documentos e historial | `detalle_pedido` y la tabla `historial` |

Desde la revisión con la monitora, cargar el arte es un paso del pedido y no una acción
aislada: la gerente puede adjuntarlo en el mismo formulario de *Registrar pedido* (si el arte
está incompleto no se guarda nada) y sigue pasando por la doble aprobación.

## Historias del Sprint 2

Numeración de la hoja "Sprint Backlog (Sprint 2)" del Product Backlog Sprint 2 Final.

| Historia | Dónde está en la app | Dónde está la regla |
|---|---|---|
| **HU14** Gestionar usuarios y credenciales de acceso | Menú *Usuarios* (administrador) y *Mi clave* (todos) | `crear_usuario`, `cambiar_estado_usuario`, `cambiar_clave`. El administrador solo asigna los roles que ya existen; lo que puede hacer cada rol sigue definido una sola vez (HU02) |
| **HU15** Corregir los datos de un pedido | Detalle del pedido → *Corregir datos del pedido* (asistente) | `editar_pedido` (cantidad bloqueada desde marcación) y `esta_atrasado` |
| **HU16** Abastecimiento, producción y alertas de proveedores | Detalle del pedido → *Abastecimiento y proveedores* | `registrar_abastecimiento`, `atender_alerta`, `estado_alerta` (días hábiles) |
| **HU17** Coordinar recogida y traslado desde el taller | Detalle del pedido → *Recogida y traslado* | `programar_recogida`, `confirmar_recogida` |
| **HU18** Generar remisión y rótulos de despacho | Detalle del pedido → *Despacho* (calidad) | `generar_remision`, `remision_pdf`, `rotulos_pdf`, `confirmar_embalaje` |
| **HU19** Registrar entrega con soporte y notificar al cliente | Detalle del pedido → *Entrega* (transportador) | `registrar_entrega` |
| **HU20** Generar factura electrónica del pedido cumplido | Detalle del pedido → *Factura* (gerente) | `generar_factura`, `factura_pdf` |

Dos partes son simuladas porque es un prototipo:

- **Correos** (credenciales de HU14 y aviso de entrega de HU19): no salen a internet. Quedan
  registrados en la tabla `correos` y se ven en el pedido, en *Correos enviados*.
- **Factura electrónica** (HU20): es un PDF interno con número consecutivo (`FE-0001`), subtotal,
  IVA del 19 % y total. No se transmite a la DIAN.
