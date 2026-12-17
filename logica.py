"""
Lógica de negocio del sistema de seguimiento de pedidos de LR Promo.

Aquí están todas las reglas de las historias de usuario, sin nada de interfaz.
La interfaz (app.py, en Streamlit) solo llama a estas funciones y muestra el resultado.
Así las reglas se pueden probar solas (tests/test_criterios.py).

Cuando una regla no se cumple, la función lanza ErrorNegocio con un mensaje para el usuario.
"""

import io
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import hashlib
import hmac

# ---------------------------------------------------------------------------
# Constantes del negocio
# ---------------------------------------------------------------------------

ROLES = {
    "gerente": "Gerente general",
    "aprobador": "Director de fotografía (aprobador del arte)",
    "asistente": "Asistente de seguimiento",
    "calidad": "Control de calidad y embalaje",
    "transportador": "Transportador de confianza",
    "admin": "Administrador del sistema",
}
APROBADORES_ARTE = {"gerente", "aprobador"}

ETAPA_GESTION = "Gestión del pedido"
ETAPA_ARTE = "Aprobación del arte"
ETAPA_MARCACION = "En marcación"
ETAPA_RECOGIDA = "Recogida y traslado"
ETAPA_CALIDAD = "Control de calidad"
ETAPA_EMBALAJE = "Embalaje"
ETAPA_LISTO = "Listo para entrega / En transportador"
ETAPA_CUMPLIDO = "Cumplido"
ETAPA_FACTURADO = "Facturado"
ETAPAS = [ETAPA_GESTION, ETAPA_ARTE, ETAPA_MARCACION, ETAPA_RECOGIDA, ETAPA_CALIDAD,
          ETAPA_EMBALAJE, ETAPA_LISTO, ETAPA_CUMPLIDO, ETAPA_FACTURADO]

ARTE_PENDIENTE = "Pendiente de aprobación"
ARTE_UNA = "1 de 2 aprobaciones"
ARTE_APROBADO = "Aprobado"
ARTE_RECHAZADO = "Rechazado"

MUESTRA_PENDIENTE = "Pendiente de aprobación de gerencia"
MUESTRA_APROBADA = "Muestra aprobada"
MUESTRA_RECHAZADA = "Muestra rechazada"

CONDICIONES_PAGO = ["Contado", "30 días", "60 días"]
ENTREGA_AREA = "Área metropolitana"
TIPOS_ENTREGA = [ENTREGA_AREA, "Nacional"]
TECNICAS = ["Tampografía", "Serigrafía", "Grabado láser", "Bordado",
            "Placa metálica", "Marquilla tejida", "Sublimación"]
# HEIC (fotos de iPhone) no se acepta: el navegador y Streamlit no la pueden mostrar.
# En el iPhone: Ajustes > Cámara > Formatos > "Más compatible" para que tome JPG.
EXT_FOTOS = {"jpg", "jpeg", "png", "webp"}
EXT_SOPORTE = EXT_FOTOS | {"pdf"}
CLAVE_MINIMA = 8
MODALIDADES = ["Compra a proveedor", "Fabricación en taller"]
IVA = 0.19

CAMPOS_OBLIGATORIOS = {
    "cliente_nombre": "Nombre del cliente",
    "cliente_nit": "NIT del cliente",
    "contacto_nombre": "Nombre del contacto",
    "contacto_telefono": "Teléfono del contacto",
    "contacto_correo": "Correo del contacto",
    "fecha_entrega": "Fecha de entrega",
    "condiciones_pago": "Condiciones de pago",
    "tipo_entrega": "Tipo de entrega",
    "direccion_entrega": "Dirección de entrega",
}


def generate_password_hash(clave):
    """Guarda la clave cifrada (PBKDF2 con sal aleatoria), nunca en texto plano."""
    sal = os.urandom(16).hex()
    cifrada = hashlib.pbkdf2_hmac("sha256", clave.encode(), sal.encode(), 200_000).hex()
    return f"{sal}${cifrada}"


def check_password_hash(guardada, clave):
    sal, cifrada = guardada.split("$", 1)
    intento = hashlib.pbkdf2_hmac("sha256", clave.encode(), sal.encode(), 200_000).hex()
    return hmac.compare_digest(intento, cifrada)


class ErrorNegocio(Exception):
    """Una regla del negocio no se cumplió. El mensaje se muestra tal cual al usuario."""


# ---------------------------------------------------------------------------
# Configuración y base de datos
# ---------------------------------------------------------------------------

CARPETA_PROYECTO = os.path.dirname(os.path.abspath(__file__))
# En Railway (u otro servidor) se puede guardar todo en un volumen: LRPROMO_DATOS=/data
CARPETA_DATOS = os.environ.get("LRPROMO_DATOS") or os.path.join(CARPETA_PROYECTO, "datos")
CONFIG = {
    "base_datos": os.path.join(CARPETA_DATOS, "lrpromo.db"),
    "archivos": os.path.join(CARPETA_DATOS, "archivos"),
}


def configurar(carpeta):
    """Cambia la carpeta donde se guardan la base de datos y los archivos (se usa en las pruebas)."""
    CONFIG["base_datos"] = os.path.join(carpeta, "lrpromo.db")
    CONFIG["archivos"] = os.path.join(carpeta, "archivos")


@contextmanager
def conexion():
    con = sqlite3.connect(CONFIG["base_datos"])
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def preparar_base_datos(reiniciar=False, empresas_prueba=False):
    """Crea la base de datos con los datos de demostración si todavía no existe.
    Si ya existe (por ejemplo, la del Sprint 1), le agrega lo del Sprint 2 sin borrar nada.
    empresas_prueba=True (lo usa la app) carga las 5 empresas de prueba de datos_demo.py;
    sin él (lo usan las pruebas) solo se carga el cliente mínimo de demostración."""
    os.makedirs(CONFIG["archivos"], exist_ok=True)
    nueva = reiniciar or not os.path.exists(CONFIG["base_datos"])
    with conexion() as con:
        if nueva:
            with open(os.path.join(CARPETA_PROYECTO, "schema.sql"), encoding="utf8") as f:
                con.executescript(f.read())
        _migrar_sprint2(con)
        if nueva:
            if empresas_prueba:
                _usuarios_demo(con)
            else:
                _cargar_datos_demo(con)
        _usuarios_sprint2(con)
    if nueva and empresas_prueba:
        import datos_demo
        datos_demo.cargar()


def _migrar_sprint2(con):
    """Columnas y tablas del Sprint 2. Se puede correr muchas veces sin dañar nada."""
    columnas = {f["name"] for f in con.execute("PRAGMA table_info(usuarios)")}
    if "correo" not in columnas:
        con.execute("ALTER TABLE usuarios ADD COLUMN correo TEXT")
    if "debe_cambiar_clave" not in columnas:
        con.execute("ALTER TABLE usuarios ADD COLUMN debe_cambiar_clave INTEGER NOT NULL DEFAULT 0")
    con.execute("UPDATE pedidos SET etapa = ? WHERE etapa = 'En despacho'", (ETAPA_LISTO,))
    # Las entregas "Local" ahora se llaman "Área metropolitana"
    con.execute("UPDATE pedidos SET tipo_entrega = ? WHERE tipo_entrega = 'Local'", (ENTREGA_AREA,))
    con.execute("UPDATE artes SET tecnica = 'Serigrafía' WHERE tecnica = 'Serigrafía (screen)'")
    with open(os.path.join(CARPETA_PROYECTO, "schema_sprint2.sql"), encoding="utf8") as f:
        con.executescript(f.read())


def _usuarios_sprint2(con):
    """Usuarios de prueba nuevos del Sprint 2 (clave 1234), si todavía no están."""
    for usuario, nombre, rol in [("admin", "Administrador", "admin"),
                                 ("pacho", "Pacho (Transportador)", "transportador")]:
        if con.execute("SELECT 1 FROM usuarios WHERE usuario = ?", (usuario,)).fetchone() is None:
            con.execute("INSERT INTO usuarios (usuario, nombre, clave_hash, rol) VALUES (?,?,?,?)",
                        (usuario, nombre, generate_password_hash("1234"), rol))


def _usuarios_demo(con):
    """Usuarios de prueba del Sprint 1 (clave 1234)."""
    usuarios = [
        ("lilian", "Lilian (Gerente)", "gerente"),
        ("camilo", "Camilo (Director de fotografía)", "aprobador"),
        ("asistente", "Sofía (Asistente)", "asistente"),
        ("manuela", "Manuela (Control de calidad)", "calidad"),
    ]
    for usuario, nombre, rol in usuarios:
        con.execute("INSERT INTO usuarios (usuario, nombre, clave_hash, rol) VALUES (?,?,?,?)",
                    (usuario, nombre, generate_password_hash("1234"), rol))


def _cargar_datos_demo(con):
    """Usuarios de prueba y un pedido antiguo con un arte aprobado (para HU04). Lo usan las pruebas."""
    _usuarios_demo(con)
    con.execute("INSERT INTO clientes (nombre, nit) VALUES ('Fondo de Empleados Demo', '900111222-3')")
    con.execute("INSERT INTO clientes (nombre, nit) VALUES ('Clínica Demo', '900333444-5')")
    con.execute(
        """INSERT INTO pedidos (cliente_id, numero_oc, contacto_nombre, contacto_telefono,
           contacto_correo, fecha_entrega, condiciones_pago, tipo_entrega, direccion_entrega,
           etapa, creado_por, creado_en)
           VALUES (1,'OC-2025-118','Tatiana Gómez','3001234567','compras@fondodemo.co',
           '2025-09-15','30 días','Área metropolitana','Calle 10 # 20-30, Medellín','Facturado',3,
           '2025-08-20 09:00')""")
    con.execute("INSERT INTO items_pedido (pedido_id, producto, cantidad) "
                "VALUES (1,'Llaveros metálicos aniversario 5 años',800)")
    archivo = "demo_llavero.pdf"
    with open(os.path.join(CONFIG["archivos"], archivo), "wb") as f:
        f.write(pdf_simple("Arte llavero - Fondo de Empleados Demo - Pantone 286 C"))
    con.execute(
        """INSERT INTO artes (pedido_id, version, archivo, nombre_original, tecnica, pantone,
           estado, cargado_por, cargado_en)
           VALUES (1,1,?,'arte_llavero.pdf','Grabado láser','286 C','Aprobado',1,'2025-08-21 10:00')""",
        (archivo,))
    con.execute("INSERT INTO aprobaciones (arte_id, usuario_id, decision, fecha) VALUES "
                "(1,1,'Aprobado','2025-08-21 11:00'), (1,2,'Aprobado','2025-08-21 15:30')")
    con.execute("INSERT INTO historial (pedido_id, usuario_id, accion, fecha) "
                "VALUES (1,3,'Registró el pedido','2025-08-20 09:00')")


def pdf_simple(texto):
    """PDF de una página con una línea de texto (solo para los datos de demostración)."""
    contenido = f"BT /F1 14 Tf 60 750 Td ({texto}) Tj ET".encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(contenido)).encode() + b" >>\nstream\n" + contenido + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida, posiciones = b"%PDF-1.4\n", []
    for i, obj in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posiciones)
    salida += (f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
               f"startxref\n{xref}\n%%EOF\n").encode()
    return salida


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def codigo_pedido(pedido_id):
    return f"LR-{pedido_id:04d}"


def _historial(con, pedido_id, usuario, accion):
    con.execute("INSERT INTO historial (pedido_id, usuario_id, accion, fecha) VALUES (?,?,?,?)",
                (pedido_id, usuario["id"], accion, ahora()))


def _exigir_rol(usuario, *roles):
    if usuario["rol"] not in roles:
        raise ErrorNegocio("Tu rol no tiene permiso para realizar esta acción.")


def es_imagen_valida(contenido):
    """True si los bytes son de verdad una imagen que se puede mostrar (no basta la extensión)."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(contenido)) as imagen:
            imagen.verify()
        return True
    except Exception:
        return False


def _guardar_archivo(contenido, nombre, extensiones):
    extension = nombre.rsplit(".", 1)[-1].lower() if "." in (nombre or "") else ""
    if extension not in extensiones or not contenido:
        return None
    if extension in EXT_FOTOS and not es_imagen_valida(contenido):
        return None
    if extension == "pdf" and not contenido.startswith(b"%PDF"):
        return None
    guardado = f"{uuid.uuid4().hex}.{extension}"
    with open(os.path.join(CONFIG["archivos"], guardado), "wb") as f:
        f.write(contenido)
    return guardado


def _es_foto(contenido, nombre):
    extension = (nombre or "").rsplit(".", 1)[-1].lower() if "." in (nombre or "") else ""
    return extension in EXT_FOTOS and bool(contenido) and es_imagen_valida(contenido)


def leer_archivo(nombre):
    with open(os.path.join(CONFIG["archivos"], nombre), "rb") as f:
        return f.read()


def hoy():
    """Fecha de hoy. Las pruebas la reemplazan para simular el paso de los días."""
    return date.today()


def sumar_dias_habiles(fecha, dias):
    """Suma días hábiles (lunes a viernes) a una fecha."""
    if isinstance(fecha, str):
        fecha = date.fromisoformat(fecha)
    while dias > 0:
        fecha += timedelta(days=1)
        if fecha.weekday() < 5:
            dias -= 1
    return fecha


def _a_fecha(valor):
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor or "")[:10])
    except ValueError:
        return None


def _arte_actual(con, pedido_id):
    return con.execute("SELECT * FROM artes WHERE pedido_id = ? ORDER BY version DESC LIMIT 1",
                       (pedido_id,)).fetchone()


def _aprobaciones_vigentes(con, arte_id):
    return con.execute("SELECT * FROM aprobaciones WHERE arte_id = ? AND decision = 'Aprobado' "
                       "AND anulada = 0", (arte_id,)).fetchall()


def _muestra_actual(con, pedido_id):
    return con.execute("SELECT * FROM muestras WHERE pedido_id = ? ORDER BY id DESC LIMIT 1",
                       (pedido_id,)).fetchone()


def _pedido(con, pedido_id):
    p = con.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if p is None:
        raise ErrorNegocio("El pedido no existe.")
    return p


# ---------------------------------------------------------------------------
# Inicio de sesión
# ---------------------------------------------------------------------------

def autenticar(usuario, clave):
    with conexion() as con:
        u = con.execute("SELECT * FROM usuarios WHERE usuario = ? AND activo = 1",
                        ((usuario or "").strip().lower(),)).fetchone()
    if u and check_password_hash(u["clave_hash"], clave or ""):
        return dict(u)
    raise ErrorNegocio("Usuario o clave incorrectos.")


# ---------------------------------------------------------------------------
# HU03 Registrar pedido
# ---------------------------------------------------------------------------

def registrar_pedido(usuario, datos, productos, arte=None):
    """datos: dict con los CAMPOS_OBLIGATORIOS. El número de la orden de compra no se digita:
    el sistema lo genera consecutivo (OC-AAAA-NNNN) al guardar el pedido.
    productos: lista de (producto, cantidad).
    arte (opcional): (contenido_pdf, nombre_pdf, tecnica, pantone). Cargar el arte es un paso
    del pedido (corrección de la revisión con la monitora), por eso se puede hacer al registrarlo.
    Devuelve el id del pedido creado."""
    _exigir_rol(usuario, "asistente", "gerente")
    if arte is not None:
        _exigir_rol(usuario, "gerente")
    v = {k: str(datos.get(k) or "").strip() for k in CAMPOS_OBLIGATORIOS}
    faltan = [nombre for campo, nombre in CAMPOS_OBLIGATORIOS.items() if not v[campo]]
    errores = []
    if v["contacto_correo"] and "@" not in v["contacto_correo"]:
        errores.append("El correo del contacto no es válido.")

    items = []
    for i, (producto, cantidad) in enumerate(productos, 1):
        producto = (producto or "").strip()
        cantidad = int(cantidad or 0)
        if not producto and not cantidad:
            continue
        if not producto or cantidad <= 0:
            errores.append(f"La fila de producto {i} necesita el producto y una cantidad mayor a cero.")
        else:
            items.append((producto, cantidad))
    if not items and not errores:
        faltan.append("Al menos un producto con su cantidad")
    if faltan:
        errores.insert(0, "Faltan campos obligatorios: " + ", ".join(faltan) + ".")
    if errores:
        raise ErrorNegocio(" ".join(errores))

    with conexion() as con:
        cliente = con.execute("SELECT * FROM clientes WHERE nit = ?", (v["cliente_nit"],)).fetchone()
        if cliente:
            cliente_id = cliente["id"]
        else:
            cliente_id = con.execute("INSERT INTO clientes (nombre, nit) VALUES (?,?)",
                                     (v["cliente_nombre"], v["cliente_nit"])).lastrowid
        v["numero_oc"] = _siguiente_oc(con)
        pedido_id = con.execute(
            """INSERT INTO pedidos (cliente_id, numero_oc, contacto_nombre, contacto_telefono,
               contacto_correo, fecha_entrega, condiciones_pago, tipo_entrega, direccion_entrega,
               etapa, creado_por, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (cliente_id, v["numero_oc"], v["contacto_nombre"], v["contacto_telefono"],
             v["contacto_correo"], v["fecha_entrega"], v["condiciones_pago"], v["tipo_entrega"],
             v["direccion_entrega"], ETAPA_GESTION, usuario["id"], ahora())).lastrowid
        con.executemany("INSERT INTO items_pedido (pedido_id, producto, cantidad) VALUES (?,?,?)",
                        [(pedido_id, p, c) for p, c in items])
        _historial(con, pedido_id, usuario, f"Registró el pedido con la orden de compra {v['numero_oc']}")
        if arte is not None:
            # Si el arte está incompleto, se lanza el error y no se guarda nada (ni el pedido).
            _insertar_arte(con, usuario, pedido_id, None, *arte)
    return pedido_id


def _siguiente_oc(con):
    """Número de orden de compra consecutivo por año: OC-2026-0001, OC-2026-0002, ...
    Lo genera el sistema para que no se repita ni dependa de lo que alguien digite."""
    prefijo = f"OC-{ahora()[:4]}-"
    ultimo = con.execute(
        "SELECT MAX(CAST(SUBSTR(numero_oc, ?) AS INTEGER)) FROM pedidos WHERE numero_oc LIKE ?",
        (len(prefijo) + 1, prefijo + "%")).fetchone()[0]
    return f"{prefijo}{(ultimo or 0) + 1:04d}"


# ---------------------------------------------------------------------------
# HU05 Cargar arte para aprobación
# ---------------------------------------------------------------------------

def cargar_arte(usuario, pedido_id, contenido_pdf, nombre_pdf, tecnica, pantone):
    _exigir_rol(usuario, "gerente")
    with conexion() as con:
        pedido = _pedido(con, pedido_id)
        if pedido["etapa"] not in (ETAPA_GESTION, ETAPA_ARTE):
            raise ErrorNegocio("Solo se puede cargar el arte mientras el pedido está en gestión "
                               "o en aprobación del arte.")
        actual = _arte_actual(con, pedido_id)
        if actual and actual["estado"] != ARTE_RECHAZADO:
            raise ErrorNegocio("El pedido ya tiene un arte en revisión o aprobado. "
                               "Solo se carga una nueva versión cuando el arte es rechazado.")
        version = _insertar_arte(con, usuario, pedido_id, actual, contenido_pdf, nombre_pdf, tecnica, pantone)
    return f"Arte versión {version} guardado y enviado a los aprobadores."


def faltantes_arte(contenido_pdf, tecnica, pantone):
    """Lo que le falta a un arte para poder guardarse (lista vacía si está completo)."""
    faltan = []
    if not contenido_pdf:
        faltan.append("el archivo PDF del arte")
    if not (pantone or "").strip():
        faltan.append("el código Pantone")
    if not (tecnica or "").strip():
        faltan.append("la técnica de marcación")
    return faltan


def _insertar_arte(con, usuario, pedido_id, actual, contenido_pdf, nombre_pdf, tecnica, pantone):
    faltan = faltantes_arte(contenido_pdf, tecnica, pantone)
    if faltan:
        raise ErrorNegocio("No se guardó el arte. Falta " + ", ".join(faltan) + ".")
    guardado = _guardar_archivo(contenido_pdf, nombre_pdf, {"pdf"})
    if not guardado:
        raise ErrorNegocio("No se guardó el arte. El archivo debe ser un PDF.")
    version = actual["version"] + 1 if actual else 1
    con.execute(
        """INSERT INTO artes (pedido_id, version, archivo, nombre_original, tecnica, pantone,
           estado, cargado_por, cargado_en) VALUES (?,?,?,?,?,?,?,?,?)""",
        (pedido_id, version, guardado, nombre_pdf, tecnica, pantone.strip(), ARTE_PENDIENTE,
         usuario["id"], ahora()))
    con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPA_ARTE, pedido_id))
    _historial(con, pedido_id, usuario,
               f"Cargó el arte versión {version} ({tecnica}, Pantone {pantone.strip()})")
    return version


# ---------------------------------------------------------------------------
# HU07 Aprobar el arte con doble verificación
# ---------------------------------------------------------------------------

def aprobar_arte(usuario, arte_id):
    _exigir_rol(usuario, *APROBADORES_ARTE)
    with conexion() as con:
        arte = con.execute("SELECT * FROM artes WHERE id = ?", (arte_id,)).fetchone()
        if arte is None or arte["id"] != _arte_actual(con, arte["pedido_id"])["id"]:
            raise ErrorNegocio("Esta no es la versión vigente del arte.")
        if arte["estado"] not in (ARTE_PENDIENTE, ARTE_UNA):
            raise ErrorNegocio(f"El arte está \"{arte['estado']}\" y no se puede aprobar.")
        vigentes = _aprobaciones_vigentes(con, arte_id)
        if any(a["usuario_id"] == usuario["id"] for a in vigentes):
            raise ErrorNegocio("Ya aprobaste esta versión del arte. "
                               "Se requiere la aprobación de una persona distinta.")
        con.execute("INSERT INTO aprobaciones (arte_id, usuario_id, decision, fecha) VALUES (?,?,?,?)",
                    (arte_id, usuario["id"], "Aprobado", ahora()))
        total = len(vigentes) + 1
        estado = ARTE_APROBADO if total >= 2 else ARTE_UNA
        con.execute("UPDATE artes SET estado = ? WHERE id = ?", (estado, arte_id))
        _historial(con, arte["pedido_id"], usuario,
                   f"Aprobó el arte versión {arte['version']} (aprobación {total} de 2)")
    if estado == ARTE_APROBADO:
        return "Arte aprobado por dos personas. Ya se puede registrar el envío al taller de marcación."
    return "Aprobación registrada (1 de 2). Falta la aprobación de otra persona."


def rechazar_arte(usuario, arte_id, motivo):
    _exigir_rol(usuario, *APROBADORES_ARTE)
    motivo = (motivo or "").strip()
    with conexion() as con:
        arte = con.execute("SELECT * FROM artes WHERE id = ?", (arte_id,)).fetchone()
        if arte is None or arte["id"] != _arte_actual(con, arte["pedido_id"])["id"] or \
                arte["estado"] not in (ARTE_PENDIENTE, ARTE_UNA):
            raise ErrorNegocio("Solo se puede rechazar la versión vigente mientras está en aprobación.")
        if not motivo:
            raise ErrorNegocio("Escribe el motivo del rechazo.")
        con.execute("UPDATE aprobaciones SET anulada = 1 WHERE arte_id = ? AND decision = 'Aprobado'",
                    (arte_id,))
        con.execute("INSERT INTO aprobaciones (arte_id, usuario_id, decision, motivo, fecha) "
                    "VALUES (?,?,?,?,?)", (arte_id, usuario["id"], "Rechazado", motivo, ahora()))
        con.execute("UPDATE artes SET estado = ?, motivo_rechazo = ? WHERE id = ?",
                    (ARTE_RECHAZADO, motivo, arte_id))
        _historial(con, arte["pedido_id"], usuario, f"Rechazó el arte versión {arte['version']}: {motivo}")
    return "Arte rechazado. Se avisó a la gerente para que cargue una nueva versión."


# HU08 Registrar el envío a marcación: aquí se hace cumplir el bloqueo de HU07
def registrar_marcacion(usuario, pedido_id, taller, fecha_prometida):
    _exigir_rol(usuario, "asistente")
    with conexion() as con:
        _pedido(con, pedido_id)
        actual = _arte_actual(con, pedido_id)
        if actual is None or actual["estado"] != ARTE_APROBADO:
            if actual is None:
                detalle = "el pedido no tiene arte cargado"
            else:
                faltan = 2 - len(_aprobaciones_vigentes(con, actual["id"]))
                detalle = f"el arte está \"{actual['estado']}\" y le faltan {faltan} aprobación(es)"
            raise ErrorNegocio(f"No se puede registrar el envío a marcación: {detalle}.")
        taller = (taller or "").strip()
        if not taller or not fecha_prometida:
            raise ErrorNegocio("Indica el taller de marcación y la fecha prometida de entrega.")
        con.execute("UPDATE pedidos SET etapa = ?, taller_marcacion = ?, fecha_prometida_marcacion = ? "
                    "WHERE id = ?", (ETAPA_MARCACION, taller, str(fecha_prometida), pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Registró el envío al taller {taller} (entrega prometida {fecha_prometida})")
    return "Envío a marcación registrado."


# ---------------------------------------------------------------------------
# HU04 Consultar diseños anteriores del cliente
# ---------------------------------------------------------------------------

def buscar_disenos(texto):
    """Devuelve una lista de clientes; cada uno con sus diseños aprobados y los pedidos
    que pueden recibir un arte (en gestión, o con el arte rechazado)."""
    texto = (texto or "").strip()
    if not texto:
        return []
    resultado = []
    with conexion() as con:
        clientes = con.execute("SELECT * FROM clientes WHERE nombre LIKE ? OR nit LIKE ? ORDER BY nombre",
                               (f"%{texto}%", f"%{texto}%")).fetchall()
        for c in clientes:
            disenos = con.execute(
                """SELECT a.*, p.numero_oc, p.id AS pedido_id,
                          (SELECT GROUP_CONCAT(producto, ', ') FROM items_pedido i
                           WHERE i.pedido_id = p.id) AS productos
                   FROM artes a JOIN pedidos p ON p.id = a.pedido_id
                   WHERE p.cliente_id = ? AND a.estado = ? ORDER BY a.cargado_en DESC""",
                (c["id"], ARTE_APROBADO)).fetchall()
            destinos = [dict(p) for p in con.execute(
                "SELECT * FROM pedidos WHERE cliente_id = ? AND etapa IN (?, ?)",
                (c["id"], ETAPA_GESTION, ETAPA_ARTE)).fetchall()
                if _arte_actual(con, p["id"]) is None
                or _arte_actual(con, p["id"])["estado"] == ARTE_RECHAZADO]
            resultado.append({"cliente": dict(c), "disenos": [dict(d) for d in disenos],
                              "destinos": destinos})
    return resultado


def reutilizar_diseno(usuario, arte_id, pedido_id):
    _exigir_rol(usuario, "gerente")
    with conexion() as con:
        origen = con.execute("SELECT * FROM artes WHERE id = ?", (arte_id,)).fetchone()
        if origen is None:
            raise ErrorNegocio("El diseño no existe.")
        if not pedido_id:
            raise ErrorNegocio("Selecciona el pedido en el que quieres reutilizar el diseño.")
        pedido = _pedido(con, pedido_id)
        actual = _arte_actual(con, pedido_id)
        if pedido["etapa"] not in (ETAPA_GESTION, ETAPA_ARTE) or (actual and actual["estado"] != ARTE_RECHAZADO):
            raise ErrorNegocio("Ese pedido ya tiene un arte en revisión o aprobado.")
        version = actual["version"] + 1 if actual else 1
        copia = _guardar_archivo(leer_archivo(origen["archivo"]), origen["archivo"], {"pdf"})
        con.execute(
            """INSERT INTO artes (pedido_id, version, archivo, nombre_original, tecnica, pantone,
               estado, reutilizado_de, cargado_por, cargado_en) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (pedido_id, version, copia, origen["nombre_original"], origen["tecnica"],
             origen["pantone"], ARTE_PENDIENTE, origen["id"], usuario["id"], ahora()))
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPA_ARTE, pedido_id))
        _historial(con, pedido_id, usuario, f"Reutilizó el diseño del pedido "
                                            f"{codigo_pedido(origen['pedido_id'])} como arte versión {version}")
    return "Diseño copiado al pedido. Queda pendiente de aprobación por dos personas."


# ---------------------------------------------------------------------------
# HU09 Recibir el pedido y HU10 Registrar el control de calidad
# ---------------------------------------------------------------------------

def registrar_recepcion(usuario, pedido_id, unidades):
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        etapa = _pedido(con, pedido_id)["etapa"]
        if etapa not in (ETAPA_MARCACION, ETAPA_RECOGIDA):
            raise ErrorNegocio("Solo se puede recibir un pedido que está en el taller de marcación "
                               "o en recogida y traslado.")
        recogida = _recogida_actual(con, pedido_id)
        if etapa == ETAPA_RECOGIDA and recogida and not recogida["confirmada_en"]:
            raise ErrorNegocio("El transportador todavía no ha confirmado que recogió el pedido en el taller.")
        if not unidades or int(unidades) <= 0:
            raise ErrorNegocio("Ingresa las unidades recibidas (un número mayor a cero).")
        con.execute("UPDATE pedidos SET etapa = ?, unidades_recibidas = ? WHERE id = ?",
                    (ETAPA_CALIDAD, int(unidades), pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Recibió el pedido en control de calidad ({int(unidades)} unidades)")
    return "Recepción registrada. Ya puedes registrar la primera muestra."


def registrar_muestra(usuario, pedido_id, fotos, observaciones=""):
    """fotos: lista de (contenido_bytes, nombre_archivo)."""
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        if _pedido(con, pedido_id)["etapa"] != ETAPA_CALIDAD:
            raise ErrorNegocio("El pedido debe estar en la etapa de control de calidad.")
        actual = _muestra_actual(con, pedido_id)
        if actual and actual["estado"] != MUESTRA_RECHAZADA:
            raise ErrorNegocio("Ya hay una primera muestra registrada para este pedido.")
        if not fotos:
            raise ErrorNegocio("Adjunta al menos una foto de la primera muestra.")
        malas = [n for c, n in fotos if not _es_foto(c, n)]
        if malas:
            raise ErrorNegocio(f"No se guardó la muestra. Estos archivos no son fotos JPG, PNG o WEBP "
                               f"válidas: {', '.join(malas)}. Si la foto es de iPhone (HEIC), cambia en "
                               "Ajustes > Cámara > Formatos a \"Más compatible\" o envíala como JPG.")
        guardadas = [_guardar_archivo(c, n, EXT_FOTOS) for c, n in fotos]
        muestra_id = con.execute(
            "INSERT INTO muestras (pedido_id, estado, observaciones, registrada_por, registrada_en) "
            "VALUES (?,?,?,?,?)", (pedido_id, MUESTRA_PENDIENTE, (observaciones or "").strip(),
                                   usuario["id"], ahora())).lastrowid
        con.executemany("INSERT INTO fotos_muestra (muestra_id, archivo) VALUES (?,?)",
                        [(muestra_id, f) for f in guardadas])
        _historial(con, pedido_id, usuario, f"Registró la primera muestra con {len(guardadas)} foto(s)")
    return "Primera muestra registrada. Se avisó a la gerente para su aprobación."


def registrar_conteo(usuario, pedido_id, buenas, defectuosas):
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        pedido = _pedido(con, pedido_id)
        if pedido["etapa"] != ETAPA_CALIDAD:
            raise ErrorNegocio("El pedido debe estar en la etapa de control de calidad.")
        muestra = _muestra_actual(con, pedido_id)
        if muestra is None or muestra["estado"] != MUESTRA_APROBADA:
            raise ErrorNegocio("No se puede registrar el conteo: falta la aprobación de la primera "
                               "muestra por la gerente.")
        buenas, defectuosas = int(buenas or 0), int(defectuosas or 0)
        recibidas = pedido["unidades_recibidas"]
        if buenas < 0 or defectuosas < 0 or buenas + defectuosas != recibidas:
            raise ErrorNegocio(f"La suma de unidades buenas y defectuosas ({buenas + defectuosas}) no "
                               f"coincide con las unidades recibidas ({recibidas}). Diferencia: "
                               f"{recibidas - buenas - defectuosas}. No se guardó el conteo.")
        con.execute("UPDATE pedidos SET unidades_buenas = ?, unidades_defectuosas = ?, etapa = ? "
                    "WHERE id = ?", (buenas, defectuosas, ETAPA_EMBALAJE, pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Registró el conteo: {buenas} buenas y {defectuosas} defectuosas")
    return "Conteo guardado. El pedido pasó a embalaje."


# HU11 Aprobar la primera muestra
def decidir_muestra(usuario, muestra_id, aprobar, motivo=""):
    _exigir_rol(usuario, "gerente")
    with conexion() as con:
        muestra = con.execute("SELECT * FROM muestras WHERE id = ?", (muestra_id,)).fetchone()
        if muestra is None or muestra["estado"] != MUESTRA_PENDIENTE:
            raise ErrorNegocio("Esta muestra ya fue revisada.")
        if aprobar:
            con.execute("UPDATE muestras SET estado = ?, revisada_por = ?, revisada_en = ? WHERE id = ?",
                        (MUESTRA_APROBADA, usuario["id"], ahora(), muestra_id))
            _historial(con, muestra["pedido_id"], usuario, "Aprobó la primera muestra")
            return "Muestra aprobada. Control de calidad ya puede registrar las cantidades."
        motivo = (motivo or "").strip()
        if not motivo:
            raise ErrorNegocio("Escribe el motivo del rechazo de la muestra.")
        con.execute("UPDATE muestras SET estado = ?, motivo_rechazo = ?, revisada_por = ?, "
                    "revisada_en = ? WHERE id = ?",
                    (MUESTRA_RECHAZADA, motivo, usuario["id"], ahora(), muestra_id))
        _historial(con, muestra["pedido_id"], usuario, f"Rechazó la primera muestra: {motivo}")
    return "Muestra rechazada. Se avisó al asistente para gestionar la devolución al taller."


# ===========================================================================
# SPRINT 2
# ===========================================================================

# ---------------------------------------------------------------------------
# HU14 Gestionar usuarios y credenciales de acceso
# El administrador solo asigna uno de los roles que ya existen (ROLES). Lo que cada rol
# puede hacer sigue definido en un solo lugar (HU02), para no duplicar esa historia.
# ---------------------------------------------------------------------------

def _usuario_libre(con, base):
    base = "".join(ch for ch in base.lower() if ch.isalnum() or ch in "._") or "usuario"
    nombre, n = base, 1
    while con.execute("SELECT 1 FROM usuarios WHERE usuario = ?", (nombre,)).fetchone():
        n += 1
        nombre = f"{base}{n}"
    return nombre


def crear_usuario(admin, nombre, correo, rol):
    """Crea el usuario activo con una clave inicial aleatoria y le "envía" las credenciales.
    Devuelve (mensaje, usuario, clave_inicial)."""
    _exigir_rol(admin, "admin")
    nombre, correo = (nombre or "").strip(), (correo or "").strip().lower()
    faltan = [d for d, v in (("el nombre", nombre), ("el correo", correo), ("el rol", rol)) if not v]
    if faltan:
        raise ErrorNegocio("No se creó el usuario. Falta " + ", ".join(faltan) + ".")
    if "@" not in correo or "." not in correo.split("@")[-1]:
        raise ErrorNegocio("No se creó el usuario. El correo no es válido.")
    if rol not in ROLES:
        raise ErrorNegocio("No se creó el usuario. El rol no existe.")
    clave = secrets.token_urlsafe(8)[:10]
    with conexion() as con:
        if con.execute("SELECT 1 FROM usuarios WHERE correo = ?", (correo,)).fetchone():
            raise ErrorNegocio("Ya existe un usuario con ese correo.")
        usuario = _usuario_libre(con, correo.split("@")[0])
        con.execute("INSERT INTO usuarios (usuario, nombre, clave_hash, rol, correo, debe_cambiar_clave) "
                    "VALUES (?,?,?,?,?,1)", (usuario, nombre, generate_password_hash(clave), rol, correo))
        _correo(con, None, correo, "Tu acceso al sistema de seguimiento de LR Promo",
                f"Hola {nombre}. Tu usuario es {usuario} y tu clave inicial es {clave}. "
                f"Rol: {ROLES[rol]}. Al entrar el sistema te pedirá cambiar la clave.", admin)
    return (f"Usuario {usuario} creado con el rol {ROLES[rol]}. Las credenciales iniciales se "
            f"enviaron a {correo}.", usuario, clave)


def cambiar_estado_usuario(admin, usuario_id, activo):
    """Desactiva (o reactiva) un usuario. Su historial en los pedidos no se toca."""
    _exigir_rol(admin, "admin")
    if int(usuario_id) == admin["id"] and not activo:
        raise ErrorNegocio("No puedes desactivar tu propio usuario.")
    with conexion() as con:
        u = con.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
        if u is None:
            raise ErrorNegocio("El usuario no existe.")
        con.execute("UPDATE usuarios SET activo = ? WHERE id = ?", (1 if activo else 0, usuario_id))
    if activo:
        return f"Usuario {u['usuario']} activado. Ya puede ingresar."
    return f"Usuario {u['usuario']} desactivado. Ya no puede ingresar; su historial en los pedidos se conserva."


def listar_usuarios():
    with conexion() as con:
        return [dict(u) for u in con.execute(
            "SELECT id, usuario, nombre, rol, correo, activo, debe_cambiar_clave FROM usuarios "
            "ORDER BY activo DESC, nombre").fetchall()]


def transportadores():
    with conexion() as con:
        return [dict(u) for u in con.execute(
            "SELECT id, nombre FROM usuarios WHERE rol = 'transportador' AND activo = 1 ORDER BY nombre")]


def cambiar_clave(usuario, actual, nueva, repetida):
    """Cada integrante cambia su propia clave. Si algo falla, dice exactamente qué."""
    actual, nueva, repetida = actual or "", nueva or "", repetida or ""
    with conexion() as con:
        u = con.execute("SELECT * FROM usuarios WHERE id = ? AND activo = 1", (usuario["id"],)).fetchone()
        if u is None:
            raise ErrorNegocio("Tu usuario no está activo.")
        errores = []
        if not check_password_hash(u["clave_hash"], actual):
            errores.append("La clave actual no es correcta.")
        if nueva != repetida:
            errores.append("Las dos copias de la nueva clave no coinciden.")
        if len(nueva) < CLAVE_MINIMA:
            errores.append(f"La nueva clave debe tener al menos {CLAVE_MINIMA} caracteres.")
        elif nueva == actual:
            errores.append("La nueva clave debe ser distinta de la actual.")
        if errores:
            raise ErrorNegocio("No se cambió la clave. " + " ".join(errores))
        con.execute("UPDATE usuarios SET clave_hash = ?, debe_cambiar_clave = 0 WHERE id = ?",
                    (generate_password_hash(nueva), usuario["id"]))
    return "Clave cambiada. Ingresa de nuevo con tu nueva clave."


def _correo(con, pedido_id, destinatario, asunto, cuerpo, usuario):
    """En el prototipo el correo no sale a internet: queda registrado como enviado."""
    con.execute("INSERT INTO correos (pedido_id, destinatario, asunto, cuerpo, enviado_por, enviado_en) "
                "VALUES (?,?,?,?,?,?)", (pedido_id, destinatario, asunto, cuerpo,
                                         usuario["id"] if usuario else None, ahora()))


def correo_valido(correo):
    correo = (correo or "").strip()
    return "@" in correo and "." in correo.split("@")[-1] and " " not in correo


# ---------------------------------------------------------------------------
# HU15 Corregir los datos de un pedido
# ---------------------------------------------------------------------------

CAMPOS_EDITABLES = {
    "contacto_nombre": "nombre del contacto",
    "contacto_telefono": "teléfono del contacto",
    "contacto_correo": "correo del contacto",
    "fecha_entrega": "fecha de entrega",
    "condiciones_pago": "condiciones de pago",
    "tipo_entrega": "tipo de entrega",
    "direccion_entrega": "dirección de entrega",
}
# Desde que el pedido sale al taller, el taller trabaja sobre esa cantidad y esa orden
ETAPAS_PRODUCCION = ETAPAS[ETAPAS.index(ETAPA_MARCACION):]
ETAPAS_CERRADAS = (ETAPA_CUMPLIDO, ETAPA_FACTURADO)


def editar_pedido(usuario, pedido_id, cambios, cantidades=None):
    """cambios: dict con algunos CAMPOS_EDITABLES. cantidades: dict item_id -> nueva cantidad."""
    _exigir_rol(usuario, "asistente")
    cantidades = {int(k): v for k, v in (cantidades or {}).items()}
    with conexion() as con:
        p = _pedido(con, pedido_id)
        if p["etapa"] in ETAPAS_CERRADAS:
            raise ErrorNegocio(f"El pedido ya está \"{p['etapa']}\": sus datos no se pueden modificar.")
        nuevos, errores = {}, []
        for campo, valor in cambios.items():
            if campo not in CAMPOS_EDITABLES:
                continue
            valor = str(valor or "").strip()
            if valor == str(p[campo] or ""):
                continue
            if not valor:
                errores.append(f"El {CAMPOS_EDITABLES[campo]} no puede quedar vacío.")
            elif campo == "contacto_correo" and not correo_valido(valor):
                errores.append("El correo del contacto no es válido.")
            else:
                nuevos[campo] = valor
        items = {i["id"]: i for i in con.execute("SELECT * FROM items_pedido WHERE pedido_id = ?", (pedido_id,))}
        nuevas_cantidades = {}
        for item_id, cantidad in cantidades.items():
            if item_id not in items or cantidad is None or int(cantidad) == items[item_id]["cantidad"]:
                continue
            if p["etapa"] in ETAPAS_PRODUCCION:
                raise ErrorNegocio("No se puede modificar la cantidad: el pedido ya está "
                                   f"\"{p['etapa']}\" y el taller ya está trabajando sobre esa cantidad.")
            if int(cantidad) <= 0:
                errores.append("La cantidad debe ser mayor a cero.")
            else:
                nuevas_cantidades[item_id] = int(cantidad)
        if errores:
            raise ErrorNegocio("No se guardaron los cambios. " + " ".join(errores))
        if not nuevos and not nuevas_cantidades:
            raise ErrorNegocio("No hay cambios para guardar.")
        for campo, valor in nuevos.items():
            con.execute(f"UPDATE pedidos SET {campo} = ? WHERE id = ?", (valor, pedido_id))
            _historial(con, pedido_id, usuario,
                       f"Corrigió el {CAMPOS_EDITABLES[campo]}: antes \"{p[campo]}\", ahora \"{valor}\"")
        for item_id, cantidad in nuevas_cantidades.items():
            con.execute("UPDATE items_pedido SET cantidad = ? WHERE id = ?", (cantidad, item_id))
            _historial(con, pedido_id, usuario, f"Corrigió la cantidad de {items[item_id]['producto']}: "
                                                f"antes {items[item_id]['cantidad']}, ahora {cantidad}")
    mensaje = "Cambios guardados y registrados en el historial."
    if "fecha_entrega" in nuevos:
        fecha = _a_fecha(nuevos["fecha_entrega"])
        mensaje += (" Con la nueva fecha el pedido queda atrasado." if fecha and fecha < hoy()
                    else " Con la nueva fecha el pedido está a tiempo.")
    return mensaje


def esta_atrasado(pedido, alertas_escaladas=0):
    """Atrasado si pasó la fecha de entrega sin cumplirse, o si tiene una alerta de
    proveedor sin atender por más de un día hábil (HU16)."""
    if pedido["etapa"] in ETAPAS_CERRADAS:
        return False
    fecha = _a_fecha(pedido["fecha_entrega"])
    return bool((fecha and fecha < hoy()) or alertas_escaladas)


# ---------------------------------------------------------------------------
# HU16 Gestionar abastecimiento, producción y alertas de proveedores
# ---------------------------------------------------------------------------

def registrar_abastecimiento(usuario, pedido_id, modalidad, proveedor, dias_entrega, descripcion=""):
    _exigir_rol(usuario, "asistente")
    proveedor, descripcion = (proveedor or "").strip(), (descripcion or "").strip()
    faltan = []
    if not modalidad:
        faltan.append("la modalidad (compra o fabricación)")
    if not proveedor:
        faltan.append("el proveedor o taller")
    if dias_entrega in (None, ""):
        faltan.append("el tiempo de entrega")
    if faltan:
        raise ErrorNegocio("No se guardó el registro. Falta " + ", ".join(faltan) + ".")
    if modalidad not in MODALIDADES:
        raise ErrorNegocio("La modalidad debe ser compra a proveedor o fabricación en taller.")
    if int(dias_entrega) <= 0:
        raise ErrorNegocio("El tiempo de entrega debe ser de al menos un día hábil.")
    with conexion() as con:
        p = _pedido(con, pedido_id)
        if p["etapa"] not in (ETAPA_GESTION, ETAPA_ARTE, ETAPA_MARCACION):
            raise ErrorNegocio("El abastecimiento se registra antes de que el pedido llegue a control de calidad.")
        fecha = sumar_dias_habiles(hoy(), int(dias_entrega))
        aid = con.execute(
            """INSERT INTO abastecimientos (pedido_id, modalidad, proveedor, descripcion, dias_entrega,
               fecha_esperada, registrado_por, registrado_en) VALUES (?,?,?,?,?,?,?,?)""",
            (pedido_id, modalidad, proveedor, descripcion, int(dias_entrega), fecha.isoformat(),
             usuario["id"], ahora())).lastrowid
        con.execute("INSERT INTO alertas (abastecimiento_id, pedido_id, fecha_alerta, estado) VALUES (?,?,?,?)",
                    (aid, pedido_id, fecha.isoformat(), "Abierta"))
        que = f" ({descripcion})" if descripcion else ""
        _historial(con, pedido_id, usuario, f"Registró {modalidad.lower()}{que} con {proveedor}, "
                                            f"{int(dias_entrega)} días hábiles. Fecha esperada {fecha.isoformat()}")
    return f"Registro guardado. Fecha esperada: {fecha.isoformat()}. La alerta de seguimiento quedó programada."


def estado_alerta(alerta):
    """Programada (todavía no llega la fecha), Activa (llegó la fecha), Escalada (pasó un día
    hábil sin respuesta) o Cerrada."""
    if alerta["estado"] == "Cerrada":
        return "Cerrada"
    fecha = _a_fecha(alerta["fecha_alerta"])
    if hoy() < fecha:
        return "Programada"
    if hoy() > sumar_dias_habiles(fecha, 1):
        return "Escalada"
    return "Activa"


def atender_alerta(usuario, alerta_id, cumplio, nueva_fecha=None, respuesta=""):
    """Registra la respuesta del proveedor: cumplió (cierra la alerta) o nueva fecha (la reprograma)."""
    _exigir_rol(usuario, "asistente")
    respuesta = (respuesta or "").strip()
    with conexion() as con:
        a = con.execute("""SELECT al.*, ab.proveedor FROM alertas al
                           JOIN abastecimientos ab ON ab.id = al.abastecimiento_id WHERE al.id = ?""",
                        (alerta_id,)).fetchone()
        if a is None or a["estado"] == "Cerrada":
            raise ErrorNegocio("Esta alerta ya fue cerrada.")
        if cumplio:
            con.execute("UPDATE alertas SET estado = 'Cerrada', respuesta = ?, atendida_por = ?, atendida_en = ? "
                        "WHERE id = ?", (respuesta or "Cumplió", usuario["id"], ahora(), alerta_id))
            _historial(con, a["pedido_id"], usuario, f"Cerró la alerta de {a['proveedor']}: cumplió la entrega")
            return "Alerta cerrada: el proveedor cumplió."
        fecha = _a_fecha(nueva_fecha)
        if fecha is None:
            raise ErrorNegocio("Indica la nueva fecha prometida por el proveedor.")
        if fecha <= hoy():
            raise ErrorNegocio("La nueva fecha prometida debe ser posterior a hoy.")
        con.execute("UPDATE alertas SET fecha_alerta = ?, respuesta = ?, atendida_por = ?, atendida_en = ? "
                    "WHERE id = ?", (fecha.isoformat(), respuesta or "Nueva fecha prometida",
                                     usuario["id"], ahora(), alerta_id))
        con.execute("UPDATE abastecimientos SET fecha_esperada = ? WHERE id = ?",
                    (fecha.isoformat(), a["abastecimiento_id"]))
        _historial(con, a["pedido_id"], usuario,
                   f"Reprogramó la alerta de {a['proveedor']} para el {fecha.isoformat()}")
    return f"Alerta reprogramada para el {fecha.isoformat()}."


def _alertas(con, pedido_id=None):
    sql = """SELECT al.*, ab.proveedor, ab.modalidad, ab.descripcion, p.fecha_entrega, c.nombre AS cliente,
                    u.nombre AS atendida_por_nombre
             FROM alertas al JOIN abastecimientos ab ON ab.id = al.abastecimiento_id
             JOIN pedidos p ON p.id = al.pedido_id JOIN clientes c ON c.id = p.cliente_id
             LEFT JOIN usuarios u ON u.id = al.atendida_por"""
    filas = con.execute(sql + (" WHERE al.pedido_id = ?" if pedido_id else "") + " ORDER BY al.id",
                        (pedido_id,) if pedido_id else ()).fetchall()
    resultado = []
    for f in filas:
        d = dict(f)
        d["vigencia"] = estado_alerta(d)
        resultado.append(d)
    return resultado


# ---------------------------------------------------------------------------
# HU17 Coordinar recogida y traslado desde el taller
# ---------------------------------------------------------------------------

def _recogida_actual(con, pedido_id):
    return con.execute("SELECT * FROM recogidas WHERE pedido_id = ? ORDER BY id DESC LIMIT 1",
                       (pedido_id,)).fetchone()


def programar_recogida(usuario, pedido_id, transportador_id, lugar, fecha):
    _exigir_rol(usuario, "asistente")
    lugar = (lugar or "").strip()
    faltan = [d for d, v in (("el transportador", transportador_id), ("el lugar de recogida", lugar),
                             ("la fecha de recogida", fecha)) if not v]
    if faltan:
        raise ErrorNegocio("No se programó la recogida. Falta " + ", ".join(faltan) + ".")
    with conexion() as con:
        p = _pedido(con, pedido_id)
        if p["etapa"] != ETAPA_MARCACION:
            raise ErrorNegocio(f"No se programó la recogida: el pedido está en \"{p['etapa']}\" y todavía "
                               "no está listo para recogerse. Debe estar en marcación.")
        t = con.execute("SELECT * FROM usuarios WHERE id = ? AND rol = 'transportador' AND activo = 1",
                        (transportador_id,)).fetchone()
        if t is None:
            raise ErrorNegocio("No se programó la recogida: el transportador no existe o está inactivo.")
        con.execute("INSERT INTO recogidas (pedido_id, transportador_id, lugar, fecha, programada_por, "
                    "programada_en) VALUES (?,?,?,?,?,?)",
                    (pedido_id, t["id"], lugar, str(fecha), usuario["id"], ahora()))
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPA_RECOGIDA, pedido_id))
        _historial(con, pedido_id, usuario, f"Programó la recogida con {t['nombre']} en {lugar} para el {fecha}")
    return f"Recogida programada. {t['nombre']} la ve en sus pendientes."


def confirmar_recogida(usuario, pedido_id):
    _exigir_rol(usuario, "transportador")
    with conexion() as con:
        p = _pedido(con, pedido_id)
        r = _recogida_actual(con, pedido_id)
        if r is None or p["etapa"] != ETAPA_RECOGIDA:
            raise ErrorNegocio("Este pedido no tiene una recogida programada.")
        if r["transportador_id"] != usuario["id"]:
            raise ErrorNegocio("Esta recogida está asignada a otro transportador.")
        if r["confirmada_en"]:
            raise ErrorNegocio("La recogida ya fue confirmada.")
        con.execute("UPDATE recogidas SET confirmada_en = ? WHERE id = ?", (ahora(), r["id"]))
        _historial(con, pedido_id, usuario, f"Confirmó que recogió el pedido en {r['lugar']}")
    return "Recogida confirmada. El pedido va en camino a control de calidad."


# ---------------------------------------------------------------------------
# HU18 Generar remisión y rótulos de despacho
# ---------------------------------------------------------------------------

def codigo_remision(numero):
    return f"REM-{numero:04d}"


def generar_remision(usuario, pedido_id):
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        p = _pedido(con, pedido_id)
        faltan = []
        if not (p["direccion_entrega"] or "").strip():
            faltan.append("la dirección de entrega")
        if p["unidades_buenas"] is None:
            faltan.append("el conteo de unidades buenas en control de calidad")
        if faltan:
            raise ErrorNegocio("No se generó la remisión. Falta " + " y ".join(faltan) + ".")
        if p["etapa"] != ETAPA_EMBALAJE:
            raise ErrorNegocio("La remisión se genera cuando el pedido está en embalaje.")
        existente = con.execute("SELECT id FROM remisiones WHERE pedido_id = ?", (pedido_id,)).fetchone()
        if existente:
            raise ErrorNegocio(f"El pedido ya tiene la remisión {codigo_remision(existente['id'])}.")
        numero = con.execute("INSERT INTO remisiones (pedido_id, unidades, direccion, generada_por, generada_en) "
                             "VALUES (?,?,?,?,?)", (pedido_id, p["unidades_buenas"], p["direccion_entrega"],
                                                    usuario["id"], ahora())).lastrowid
        _historial(con, pedido_id, usuario, f"Generó la remisión {codigo_remision(numero)} y los rótulos "
                                            f"({p['unidades_buenas']} unidades)")
    return f"Remisión {codigo_remision(numero)} y rótulos listos para imprimir."


def confirmar_embalaje(usuario, pedido_id):
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        p = _pedido(con, pedido_id)
        r = con.execute("SELECT * FROM remisiones WHERE pedido_id = ?", (pedido_id,)).fetchone()
        if r is None:
            raise ErrorNegocio("Primero genera la remisión y los rótulos.")
        if p["etapa"] != ETAPA_EMBALAJE:
            raise ErrorNegocio("El pedido ya fue confirmado como embalado.")
        con.execute("UPDATE remisiones SET embalado_por = ?, embalado_en = ? WHERE id = ?",
                    (usuario["id"], ahora(), r["id"]))
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPA_LISTO, pedido_id))
        _historial(con, pedido_id, usuario, "Confirmó que el pedido quedó embalado y listo para entrega")
    return "Pedido listo para entrega. Se avisó al asistente para coordinar el despacho."


def _datos_documento(con, pedido_id):
    p = con.execute("""SELECT p.*, c.nombre AS cliente, c.nit FROM pedidos p
                       JOIN clientes c ON c.id = p.cliente_id WHERE p.id = ?""", (pedido_id,)).fetchone()
    items = con.execute("SELECT * FROM items_pedido WHERE pedido_id = ?", (pedido_id,)).fetchall()
    return p, items


def _productos_texto(items):
    return ", ".join(i["producto"] for i in items)


def remision_pdf(pedido_id):
    with conexion() as con:
        r = con.execute("""SELECT r.*, u.nombre FROM remisiones r JOIN usuarios u ON u.id = r.generada_por
                           WHERE r.pedido_id = ?""", (pedido_id,)).fetchone()
        if r is None:
            raise ErrorNegocio("El pedido no tiene remisión.")
        p, items = _datos_documento(con, pedido_id)
    lineas = [("LR PROMO S.A.S.", 18), (f"Remisión de entrega {codigo_remision(r['id'])}", 14), ("", 10),
              (f"Fecha: {r['generada_en']}", 11), (f"Pedido: {codigo_pedido(pedido_id)}", 11),
              (f"Cliente: {p['cliente']}  NIT {p['nit']}", 11),
              (f"Orden de compra: {p['numero_oc']}", 11),
              (f"Contacto: {p['contacto_nombre']}  Tel. {p['contacto_telefono']}", 11),
              (f"Dirección de entrega: {r['direccion']}", 11), ("", 10),
              (f"Producto: {_productos_texto(items)}", 11), (f"Unidades entregadas: {r['unidades']}", 13),
              ("", 10), ("", 10), ("Recibí a satisfacción:", 11), ("", 10),
              ("Nombre: ______________________________   Firma: __________________", 11),
              ("Fecha y hora: _________________________", 11)]
    return pdf_documento([lineas])


def rotulos_pdf(pedido_id, cantidad=4):
    with conexion() as con:
        r = con.execute("SELECT * FROM remisiones WHERE pedido_id = ?", (pedido_id,)).fetchone()
        if r is None:
            raise ErrorNegocio("El pedido no tiene remisión.")
        p, items = _datos_documento(con, pedido_id)
    rotulo = [("LR PROMO S.A.S.  -  ROTULO DE DESPACHO", 12),
              (f"Para: {p['cliente']}", 14), (f"Dirección: {r['direccion']}", 11),
              (f"Contacto: {p['contacto_nombre']}  Tel. {p['contacto_telefono']}", 11),
              (f"Orden de compra: {p['numero_oc']}   Remisión: {codigo_remision(r['id'])}", 11),
              (f"Contenido: {_productos_texto(items)}", 10), ("Caja ____ de ____", 11),
              ("-" * 95, 9)]
    return pdf_documento([rotulo * cantidad])


# ---------------------------------------------------------------------------
# HU19 Registrar entrega con soporte y notificar al cliente
# ---------------------------------------------------------------------------

def registrar_entrega(usuario, pedido_id, contenido, nombre, con_novedad=False, observacion="",
                      transportadora="", guia=""):
    _exigir_rol(usuario, "transportador", "asistente")
    observacion = (observacion or "").strip()
    with conexion() as con:
        p = _pedido(con, pedido_id)
        if p["etapa"] != ETAPA_LISTO:
            raise ErrorNegocio("Solo se registra la entrega de un pedido que está listo para entrega.")
        if not contenido:
            raise ErrorNegocio("No se confirmó la entrega: adjunta la foto de la remisión firmada o de la "
                               "guía de transporte. Sin soporte no se puede cobrar el pedido.")
        if con_novedad and not observacion:
            raise ErrorNegocio("Escribe la observación de la novedad (qué faltó o qué pasó en la entrega).")
        guardado = _guardar_archivo(contenido, nombre, EXT_SOPORTE)
        if not guardado:
            raise ErrorNegocio("El soporte debe ser una foto JPG, PNG o WEBP, o un PDF.")
        correo_ok = correo_valido(p["contacto_correo"])
        con.execute(
            """INSERT INTO entregas (pedido_id, archivo, nombre_original, con_novedad, observacion,
               transportadora, guia, registrada_por, registrada_en, correo_enviado)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (pedido_id, guardado, nombre, 1 if con_novedad else 0, observacion, (transportadora or "").strip(),
             (guia or "").strip(), usuario["id"], ahora(), 1 if correo_ok else 0))
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPA_CUMPLIDO, pedido_id))
        _historial(con, pedido_id, usuario, "Registró la entrega con soporte" +
                   (f". Entrega con novedad: {observacion}" if con_novedad else ""))
        if correo_ok:
            envio = ""
            if p["tipo_entrega"] == "Nacional" and (transportadora or guia):
                envio = f" Transportadora: {transportadora or '-'}, guía {guia or '-'}."
            _correo(con, pedido_id, p["contacto_correo"], f"Tu pedido de la orden de compra {p['numero_oc']} ha sido cumplido",
                    f"Hola {p['contacto_nombre']}. Tu pedido de la orden de compra {p['numero_oc']} fue "
                    f"entregado el {ahora()[:10]} (fecha pactada {p['fecha_entrega']}). Adjuntamos la foto "
                    f"de la remisión firmada.{envio} Gracias por tu compra. LR Promo.", usuario)
            _historial(con, pedido_id, usuario, f"El sistema envió el aviso de entrega a {p['contacto_correo']}")
    partes = ["Entrega registrada. El pedido quedó \"Cumplido\"."]
    partes.append(f"Se envió el aviso al cliente ({p['contacto_correo']})." if correo_ok else
                  "No se envió el aviso: el pedido no tiene un correo válido. Se avisó al asistente.")
    if con_novedad:
        partes.append("La novedad quedó registrada y se alertó a la gerente antes de facturar.")
    return " ".join(partes)


# ---------------------------------------------------------------------------
# HU20 Generar factura electrónica del pedido cumplido
# (en el prototipo es un documento interno con número consecutivo; no se transmite a la DIAN)
# ---------------------------------------------------------------------------

def codigo_factura(numero):
    return f"FE-{numero:04d}"


def lineas_factura(pedido_id):
    """Productos y cantidades entregadas que van en la factura."""
    with conexion() as con:
        p = _pedido(con, pedido_id)
        items = [dict(i) for i in con.execute("SELECT * FROM items_pedido WHERE pedido_id = ?", (pedido_id,))]
    if len(items) == 1 and p["unidades_buenas"] is not None:
        items[0]["cantidad"] = p["unidades_buenas"]   # se facturan las unidades buenas entregadas
    return items


def generar_factura(usuario, pedido_id, valores):
    """valores: dict item_id -> valor unitario (pesos, sin IVA)."""
    _exigir_rol(usuario, "gerente")
    with conexion() as con:
        p = _pedido(con, pedido_id)
        f = con.execute("""SELECT f.*, u.nombre FROM facturas f JOIN usuarios u ON u.id = f.generada_por
                           WHERE f.pedido_id = ?""", (pedido_id,)).fetchone()
        if f:
            raise ErrorNegocio(f"El pedido ya está \"Facturado\" con la factura {codigo_factura(f['id'])} del "
                               f"{f['generada_en']}, generada por {f['nombre']}. No se emite una segunda factura.")
        if con.execute("SELECT 1 FROM entregas WHERE pedido_id = ?", (pedido_id,)).fetchone() is None:
            raise ErrorNegocio("No se generó la factura: falta el soporte de entrega obligatorio "
                               "(foto de la remisión firmada o de la guía de transporte).")
        if p["etapa"] != ETAPA_CUMPLIDO:
            raise ErrorNegocio("Solo se factura un pedido cumplido.")
    items = lineas_factura(pedido_id)
    valores = {int(k): v for k, v in (valores or {}).items()}
    faltan = [i["producto"] for i in items if not valores.get(i["id"]) or int(valores[i["id"]]) <= 0]
    if faltan:
        raise ErrorNegocio("No se generó la factura. Falta el valor unitario de: " + ", ".join(faltan) + ".")
    subtotal = sum(i["cantidad"] * int(valores[i["id"]]) for i in items)
    iva = round(subtotal * IVA)
    with conexion() as con:
        numero = con.execute("INSERT INTO facturas (pedido_id, subtotal, iva, total, generada_por, generada_en) "
                             "VALUES (?,?,?,?,?,?)", (pedido_id, subtotal, iva, subtotal + iva,
                                                      usuario["id"], ahora())).lastrowid
        con.executemany("INSERT INTO factura_items (factura_id, producto, cantidad, valor_unitario) VALUES (?,?,?,?)",
                        [(numero, i["producto"], i["cantidad"], int(valores[i["id"]])) for i in items])
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPA_FACTURADO, pedido_id))
        _historial(con, pedido_id, usuario, f"Generó la factura {codigo_factura(numero)} por {pesos(subtotal + iva)}")
    return f"Factura {codigo_factura(numero)} generada por {pesos(subtotal + iva)} y guardada en el pedido."


def pesos(valor):
    return "$" + f"{int(valor):,}".replace(",", ".")


def factura_pdf(pedido_id):
    with conexion() as con:
        f = con.execute("""SELECT f.*, u.nombre FROM facturas f JOIN usuarios u ON u.id = f.generada_por
                           WHERE f.pedido_id = ?""", (pedido_id,)).fetchone()
        if f is None:
            raise ErrorNegocio("El pedido no tiene factura.")
        lineas_items = con.execute("SELECT * FROM factura_items WHERE factura_id = ?", (f["id"],)).fetchall()
        p, _ = _datos_documento(con, pedido_id)
    lineas = [("LR PROMO S.A.S.", 18), (f"Factura electrónica de venta {codigo_factura(f['id'])}", 14),
              ("Documento del prototipo: no transmitido a la DIAN", 9), ("", 10),
              (f"Fecha: {f['generada_en']}   Generada por: {f['nombre']}", 11),
              (f"Cliente: {p['cliente']}  NIT {p['nit']}", 11), (f"Orden de compra: {p['numero_oc']}", 11),
              (f"Pedido: {codigo_pedido(pedido_id)}   Pago: {p['condiciones_pago']}", 11), ("", 10)]
    for i in lineas_items:
        lineas.append((f"{i['producto']}: {i['cantidad']} x {pesos(i['valor_unitario'])} = "
                       f"{pesos(i['cantidad'] * i['valor_unitario'])}", 11))
    lineas += [("", 10), (f"Subtotal: {pesos(f['subtotal'])}", 11), (f"IVA 19%: {pesos(f['iva'])}", 11),
               (f"Total: {pesos(f['total'])}", 14)]
    return pdf_documento([lineas])


# ---------------------------------------------------------------------------
# PDF de varias líneas (remisión, rótulos y factura) sin librerías externas
# ---------------------------------------------------------------------------

def _texto_pdf(texto):
    texto = str(texto).encode("latin-1", "replace").decode("latin-1")
    return texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_documento(paginas):
    """paginas: lista de páginas; cada página es una lista de (texto, tamaño). Si una página no
    cabe, sigue en la siguiente."""
    partidas = []
    for lineas in paginas:
        actual, y = [], 750
        for texto, tam in lineas:
            alto = tam + 7
            if y - alto < 50:
                partidas.append(actual)
                actual, y = [], 750
            actual.append((texto, tam, y))
            y -= alto
        partidas.append(actual)
    n = len(partidas)
    objetos = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [" + " ".join(f"{3 + 2 * i} 0 R" for i in range(n)).encode()
               + b"] /Count " + str(n).encode() + b" >>"]
    fuente = 3 + 2 * n
    for i, lineas in enumerate(partidas):
        contenido = "".join(f"BT /F1 {tam} Tf 50 {y} Td ({_texto_pdf(t)}) Tj ET\n"
                            for t, tam, y in lineas).encode("latin-1")
        objetos.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
                       f"/Resources << /Font << /F1 {fuente} 0 R >> >> >>".encode())
        objetos.append(b"<< /Length " + str(len(contenido)).encode() + b" >>\nstream\n" + contenido
                       + b"\nendstream")
    objetos.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    salida, posiciones = b"%PDF-1.4\n", []
    for i, obj in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{q:010d} 00000 n \n".encode() for q in posiciones)
    salida += (f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
               f"startxref\n{xref}\n%%EOF\n").encode()
    return salida


# ---------------------------------------------------------------------------
# Consultas para las pantallas
# ---------------------------------------------------------------------------

def pedidos_en_curso():
    """Pedidos sin facturar. Cada uno dice si está atrasado (se recalcula en cada consulta, HU15 y HU16)."""
    with conexion() as con:
        pedidos = [dict(p) for p in con.execute(
            """SELECT p.*, c.nombre AS cliente FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
               WHERE p.etapa != 'Facturado' ORDER BY p.fecha_entrega""").fetchall()]
        escaladas = {}
        for a in _alertas(con):
            if a["vigencia"] == "Escalada":
                escaladas[a["pedido_id"]] = escaladas.get(a["pedido_id"], 0) + 1
    for p in pedidos:
        p["alertas_escaladas"] = escaladas.get(p["id"], 0)
        p["atrasado"] = esta_atrasado(p, p["alertas_escaladas"])
    return pedidos


def pendientes(usuario):
    """Lo que cada rol tiene por hacer (los avisos del sistema)."""
    r = {"artes": [], "rechazados": [], "muestras": [], "muestras_rechazadas": [],
         "alertas": [], "escaladas": [], "por_despachar": [], "sin_correo": [], "recogidas": [],
         "por_entregar": [], "por_recibir": [], "por_embalar": [], "novedades": [], "por_facturar": []}
    base = """FROM {t} x JOIN pedidos p ON p.id = x.pedido_id JOIN clientes c ON c.id = p.cliente_id"""
    with conexion() as con:
        if usuario["rol"] in APROBADORES_ARTE:
            r["artes"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="artes") + """
                 WHERE x.estado IN (?, ?)
                   AND x.version = (SELECT MAX(version) FROM artes y WHERE y.pedido_id = x.pedido_id)
                   AND NOT EXISTS (SELECT 1 FROM aprobaciones ap WHERE ap.arte_id = x.id
                                   AND ap.usuario_id = ? AND ap.anulada = 0)""",
                (ARTE_PENDIENTE, ARTE_UNA, usuario["id"])).fetchall()
        if usuario["rol"] == "gerente":
            r["rechazados"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="artes") + """
                 WHERE x.estado = ?
                   AND x.version = (SELECT MAX(version) FROM artes y WHERE y.pedido_id = x.pedido_id)""",
                (ARTE_RECHAZADO,)).fetchall()
            r["muestras"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="muestras") + " WHERE x.estado = ?",
                (MUESTRA_PENDIENTE,)).fetchall()
        if usuario["rol"] == "asistente":
            r["muestras_rechazadas"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="muestras") + """
                 WHERE x.estado = ?
                   AND x.id = (SELECT MAX(id) FROM muestras y WHERE y.pedido_id = x.pedido_id)""",
                (MUESTRA_RECHAZADA,)).fetchall()
        alertas = _alertas(con)
        if usuario["rol"] == "asistente":
            r["alertas"] = [a for a in alertas if a["vigencia"] in ("Activa", "Escalada")]
            r["por_despachar"] = _pedidos_en(con, ETAPA_LISTO)
            r["sin_correo"] = con.execute(
                "SELECT x.*, c.nombre AS cliente, p.contacto_correo " + base.format(t="entregas") +
                " WHERE x.correo_enviado = 0 AND p.etapa = ?", (ETAPA_CUMPLIDO,)).fetchall()
        if usuario["rol"] == "gerente":
            r["escaladas"] = [a for a in alertas if a["vigencia"] == "Escalada"]
            r["novedades"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="entregas") +
                " WHERE x.con_novedad = 1 AND p.etapa = ?", (ETAPA_CUMPLIDO,)).fetchall()
            r["por_facturar"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="entregas") +
                " WHERE x.con_novedad = 0 AND p.etapa = ?", (ETAPA_CUMPLIDO,)).fetchall()
        if usuario["rol"] == "transportador":
            r["recogidas"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="recogidas") +
                " WHERE x.transportador_id = ? AND x.confirmada_en IS NULL AND p.etapa = ?",
                (usuario["id"], ETAPA_RECOGIDA)).fetchall()
            r["por_entregar"] = _pedidos_en(con, ETAPA_LISTO)
        if usuario["rol"] == "calidad":
            r["por_recibir"] = con.execute(
                "SELECT x.*, c.nombre AS cliente " + base.format(t="recogidas") +
                " WHERE x.confirmada_en IS NOT NULL AND p.etapa = ?", (ETAPA_RECOGIDA,)).fetchall()
            r["por_embalar"] = _pedidos_en(con, ETAPA_EMBALAJE)
    return {k: [dict(f) for f in v] for k, v in r.items()}


def _pedidos_en(con, etapa):
    return con.execute("""SELECT p.*, p.id AS pedido_id, c.nombre AS cliente FROM pedidos p
                          JOIN clientes c ON c.id = p.cliente_id WHERE p.etapa = ? ORDER BY p.fecha_entrega""",
                       (etapa,)).fetchall()


def detalle_pedido(pedido_id):
    """Todo lo que muestra la pantalla de detalle de un pedido."""
    with conexion() as con:
        pedido = con.execute("""SELECT p.*, c.nombre AS cliente, c.nit FROM pedidos p
                                JOIN clientes c ON c.id = p.cliente_id WHERE p.id = ?""",
                             (pedido_id,)).fetchone()
        if pedido is None:
            raise ErrorNegocio("El pedido no existe.")
        artes = [dict(a) for a in con.execute(
            """SELECT a.*, u.nombre AS cargado_por_nombre FROM artes a
               JOIN usuarios u ON u.id = a.cargado_por WHERE a.pedido_id = ? ORDER BY a.version DESC""",
            (pedido_id,)).fetchall()]
        for a in artes:
            a["decisiones"] = [dict(d) for d in con.execute(
                """SELECT ap.*, u.nombre FROM aprobaciones ap JOIN usuarios u ON u.id = ap.usuario_id
                   WHERE ap.arte_id = ? ORDER BY ap.id""", (a["id"],)).fetchall()]
        muestras = [dict(m) for m in con.execute(
            """SELECT m.*, u.nombre AS registrada_por_nombre, r.nombre AS revisada_por_nombre
               FROM muestras m JOIN usuarios u ON u.id = m.registrada_por
               LEFT JOIN usuarios r ON r.id = m.revisada_por
               WHERE m.pedido_id = ? ORDER BY m.id DESC""", (pedido_id,)).fetchall()]
        for m in muestras:
            m["fotos"] = [f["archivo"] for f in con.execute(
                "SELECT archivo FROM fotos_muestra WHERE muestra_id = ?", (m["id"],)).fetchall()]
        def una(sql):
            fila = con.execute(sql, (pedido_id,)).fetchone()
            return dict(fila) if fila else None

        alertas = _alertas(con, pedido_id)
        pedido = dict(pedido)
        pedido["alertas_escaladas"] = sum(1 for a in alertas if a["vigencia"] == "Escalada")
        pedido["atrasado"] = esta_atrasado(pedido, pedido["alertas_escaladas"])
        return {
            "abastecimientos": [dict(a) for a in con.execute(
                """SELECT a.*, u.nombre AS registrado_por_nombre FROM abastecimientos a
                   JOIN usuarios u ON u.id = a.registrado_por WHERE a.pedido_id = ? ORDER BY a.id""",
                (pedido_id,)).fetchall()],
            "alertas": alertas,
            "recogida": una("""SELECT r.*, t.nombre AS transportador, u.nombre AS programada_por_nombre
                               FROM recogidas r JOIN usuarios t ON t.id = r.transportador_id
                               JOIN usuarios u ON u.id = r.programada_por
                               WHERE r.pedido_id = ? ORDER BY r.id DESC LIMIT 1"""),
            "remision": una("""SELECT r.*, u.nombre AS generada_por_nombre, e.nombre AS embalado_por_nombre
                               FROM remisiones r JOIN usuarios u ON u.id = r.generada_por
                               LEFT JOIN usuarios e ON e.id = r.embalado_por WHERE r.pedido_id = ?"""),
            "entrega": una("""SELECT x.*, u.nombre AS registrada_por_nombre FROM entregas x
                              JOIN usuarios u ON u.id = x.registrada_por WHERE x.pedido_id = ?"""),
            "factura": una("""SELECT f.*, u.nombre AS generada_por_nombre FROM facturas f
                              JOIN usuarios u ON u.id = f.generada_por WHERE f.pedido_id = ?"""),
            "correos": [dict(c) for c in con.execute(
                "SELECT * FROM correos WHERE pedido_id = ? ORDER BY id DESC", (pedido_id,)).fetchall()],
            "pedido": pedido,
            "items": [dict(i) for i in con.execute(
                "SELECT * FROM items_pedido WHERE pedido_id = ?", (pedido_id,)).fetchall()],
            "artes": artes,
            "arte": artes[0] if artes else None,
            "muestras": muestras,
            "muestra": muestras[0] if muestras else None,
            "historial": [dict(h) for h in con.execute(
                """SELECT h.*, u.nombre FROM historial h JOIN usuarios u ON u.id = h.usuario_id
                   WHERE h.pedido_id = ? ORDER BY h.id DESC""", (pedido_id,)).fetchall()],
        }
