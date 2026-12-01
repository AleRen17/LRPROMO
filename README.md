# LR Promo · Sistema de seguimiento de pedidos (prototipo Sprint 1, versión Streamlit)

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
Para empezar de cero, borren la carpeta `datos` y vuelvan a ejecutar.

### Usarla desde el celular

Streamlit muestra al iniciar una línea **Network URL** (por ejemplo `http://192.168.1.20:8501`).
Abran esa dirección en el celular conectado a la misma red wifi. Si no carga, permitan Python
en el Firewall de Windows cuando lo pregunte.

## Usuarios de prueba (clave `1234`)

| Usuario | Rol | Qué puede hacer |
|---|---|---|
| `lilian` | Gerente general | Registrar pedidos, cargar arte, aprobar arte, buscar y reutilizar diseños, aprobar la primera muestra |
| `camilo` | Director de fotografía | Segundo aprobador del arte |
| `asistente` | Asistente de seguimiento | Registrar pedidos y el envío a marcación |
| `manuela` | Control de calidad y embalaje | Recibir el pedido, registrar la primera muestra con fotos y el conteo |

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
├── schema.sql        # Tablas de la base de datos
├── .streamlit/config.toml   # Tema de colores y tipografía de Streamlit
├── static/           # Tipografía Geist incluida (funciona sin internet, licencia OFL)
├── tests/test_criterios.py  # Pruebas automáticas de las reglas de negocio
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
| **HU05** Cargar arte para aprobación | Detalle del pedido → *Aprobación del arte* | `cargar_arte` |
| **HU06** Consultar el arte y sus versiones | Detalle del pedido → *Descargar el PDF del arte* y *Versiones anteriores* | `detalle_pedido`, `leer_archivo` |
| **HU07** Aprobar el arte con doble verificación | Detalle del pedido → *Aprobar arte / Rechazar* | `aprobar_arte`, `rechazar_arte` |
| **HU08** Registrar el envío al taller de marcación | Detalle del pedido → *Registrar envío* (asistente) | `registrar_marcacion` (bloquea si no hay dos aprobaciones) |
| **HU09** Recibir el pedido en control de calidad | Detalle del pedido → *Confirmar recepción* (calidad) | `registrar_recepcion` |
| **HU10** Registrar el control de calidad del pedido | Detalle del pedido → *Control de calidad* | `registrar_muestra`, `registrar_conteo` |
| **HU11** Aprobar la primera muestra | Detalle del pedido → fotos y *Aprobar muestra* / *Rechazar* (gerente) | `decidir_muestra` |
| **HU12** Ver lo que tengo pendiente | Panel de pedidos → bloque *Te esperan* | `pendientes` |
| **HU13** Consultar el historial de un pedido | Detalle del pedido → línea de etapas, documentos e historial | `detalle_pedido` y la tabla `historial` |

### Fuera de este sprint

Aparecen en el modelo verbal de la solución pero no hacen parte del Sprint Backlog: alertas de
atraso, coordinación de recogida y traslado, embalaje y entrega, remisión firmada, factura
electrónica y aviso al cliente, y el administrador de usuarios. Quedan para sprints posteriores.

## Pruebas automáticas

```bash
python -m unittest discover -s tests -v
```

Son 21 pruebas sobre las reglas de negocio más críticas de `logica.py`:

| Historia | Escenarios con prueba automática |
|---|---|
| HU03 Registrar pedido | 1, 2 y 3 (registro exitoso, campos vacíos, orden duplicada) |
| HU04 Consultar diseños anteriores | 1, 2 y 3 |
| HU05 Cargar arte | 1, 2 y 3 |
| HU07 Doble aprobación | 1 a 5, y que solo los aprobadores puedan aprobar |
| HU10 Control de calidad | 1 a 4, y muestra sin fotos |
| HU11 Aprobar la primera muestra | Rechazo de la muestra |

El resto de escenarios (HU01, HU02, HU06, HU08, HU09, HU12, HU13 y el escenario 4 de HU03) se
verifican manualmente en la aplicación.
