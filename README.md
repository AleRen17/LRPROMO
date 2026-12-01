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
| `lilian` | Gerente general | Cargar arte, aprobar arte, buscar y reutilizar diseños, aprobar la primera muestra |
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
├── tests/test_criterios.py  # Una prueba por cada criterio de aceptación
├── ejemplos/         # Un PDF de arte y una foto para probar las cargas
└── datos/            # Se crea al ejecutar: base de datos y archivos subidos
```

La separación es a propósito: **`logica.py` no sabe nada de Streamlit**. Cada regla
(por ejemplo, "no se puede enviar a marcación sin dos aprobaciones") está en una función
que lanza `ErrorNegocio` si no se cumple. `app.py` solo llama esas funciones y muestra el
mensaje. Así las pruebas verifican las reglas sin abrir el navegador.

## Historias implementadas

| Historia | Dónde está en la app | Función en `logica.py` |
|---|---|---|
| **HU09** Registrar pedido | Menú *Registrar pedido* (asistente) | `registrar_pedido` |
| **HU02** Consultar diseños anteriores | Menú *Diseños anteriores* (gerente) | `buscar_disenos`, `reutilizar_diseno` |
| **HU03** Cargar arte para aprobación | Detalle del pedido → *Aprobación del arte* | `cargar_arte` |
| **HU04** Aprobar el arte con doble verificación | Detalle del pedido → *Aprobar arte / Rechazar* | `aprobar_arte`, `rechazar_arte`, `registrar_marcacion` |
| **HU05** Registrar el control de calidad | Detalle del pedido → *Control de calidad* | `registrar_recepcion`, `registrar_muestra`, `registrar_conteo` |

También van versiones mínimas de **HU10** (`decidir_muestra`), **HU11** (panel y bloque
"Te esperan") y el escenario 2 de **HU13** (registrar el envío a marcación).

## Pruebas automáticas de los criterios de aceptación

```bash
python -m unittest discover -s tests -v
```

21 pruebas, una por cada escenario Dado que / Cuando / Entonces del Sprint Backlog.

## Guion sugerido para la sustentación

1. Entrar como `asistente` → *Registrar pedido* → enviar vacío (dice qué falta) → llenar y registrar.
2. Repetir con el mismo NIT y número de OC → avisa que la orden ya existe.
3. Como `lilian` → *Abrir* el pedido → cargar el PDF de `ejemplos/` con técnica y Pantone → *Aprobar arte* (queda 1 de 2). Volver a aprobar → pide una persona distinta.
4. Como `asistente` → intentar *Registrar envío* → el sistema lo bloquea.
5. Como `camilo` → *Aprobar arte* → queda Aprobado. Ahora el asistente sí puede registrar el envío.
6. En el celular, como `manuela` → confirmar recepción → tomar la foto con la cámara → intentar el conteo (bloqueado hasta que la gerente apruebe).
7. Como `lilian` → aprobar la muestra → como `manuela` registrar buenas y defectuosas (deben sumar lo recibido).
8. Como `lilian` → *Diseños anteriores* → buscar "Fondo" → reutilizar el diseño en un pedido nuevo de ese cliente.

## Diferencias con la versión en Flask

- Todo es Python: no hay plantillas HTML que mantener, salvo las piezas de `componentes.py`.
- Cada vez que alguien hace clic, Streamlit vuelve a ejecutar `app.py` de arriba a abajo. Por eso
  la sesión (quién inició sesión, qué pedido está abierto) se guarda en `st.session_state`.
- Si recargan la página del navegador (F5) se cierra la sesión: es normal en Streamlit.
