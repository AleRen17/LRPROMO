"""
Lógica de negocio del sistema de seguimiento de pedidos de LR Promo.

Aquí están todas las reglas de las historias de usuario, sin nada de interfaz.
La interfaz (app.py, en Streamlit) solo llama a estas funciones y muestra el resultado.
Así las reglas se pueden probar solas (tests/test_criterios.py).

Cuando una regla no se cumple, la función lanza ErrorNegocio con un mensaje para el usuario.
"""

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime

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
}
APROBADORES_ARTE = {"gerente", "aprobador"}

ETAPAS = [
    "Gestión del pedido",
    "Aprobación del arte",
    "En marcación",
    "Control de calidad",
    "Embalaje",
    "En despacho",
    "Cumplido",
    "Facturado",
]

ARTE_PENDIENTE = "Pendiente de aprobación"
ARTE_UNA = "1 de 2 aprobaciones"
ARTE_APROBADO = "Aprobado"
ARTE_RECHAZADO = "Rechazado"

MUESTRA_PENDIENTE = "Pendiente de aprobación de gerencia"
MUESTRA_APROBADA = "Muestra aprobada"
MUESTRA_RECHAZADA = "Muestra rechazada"

CONDICIONES_PAGO = ["Contado", "30 días", "60 días"]
TIPOS_ENTREGA = ["Local", "Nacional"]
TECNICAS = ["Tampografía", "Serigrafía (screen)", "Grabado láser", "Bordado",
            "Placa metálica", "Marquilla tejida", "Sublimación"]
EXT_FOTOS = {"jpg", "jpeg", "png", "webp", "heic"}

CAMPOS_OBLIGATORIOS = {
    "cliente_nombre": "Nombre del cliente",
    "cliente_nit": "NIT del cliente",
    "contacto_nombre": "Nombre del contacto",
    "contacto_telefono": "Teléfono del contacto",
    "contacto_correo": "Correo del contacto",
    "numero_oc": "Número de la orden de compra",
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
CONFIG = {
    "base_datos": os.path.join(CARPETA_PROYECTO, "datos", "lrpromo.db"),
    "archivos": os.path.join(CARPETA_PROYECTO, "datos", "archivos"),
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


def preparar_base_datos(reiniciar=False):
    """Crea la base de datos con los datos de demostración si todavía no existe."""
    os.makedirs(CONFIG["archivos"], exist_ok=True)
    if os.path.exists(CONFIG["base_datos"]) and not reiniciar:
        return
    with open(os.path.join(CARPETA_PROYECTO, "schema.sql"), encoding="utf8") as f:
        esquema = f.read()
    with conexion() as con:
        con.executescript(esquema)
        _cargar_datos_demo(con)


def _cargar_datos_demo(con):
    """Usuarios de prueba (clave 1234) y un pedido antiguo con un arte aprobado (para HU02)."""
    usuarios = [
        ("lilian", "Lilian (Gerente)", "gerente"),
        ("camilo", "Camilo (Director de fotografía)", "aprobador"),
        ("asistente", "Sofía (Asistente)", "asistente"),
        ("manuela", "Manuela (Control de calidad)", "calidad"),
    ]
    for usuario, nombre, rol in usuarios:
        con.execute("INSERT INTO usuarios (usuario, nombre, clave_hash, rol) VALUES (?,?,?,?)",
                    (usuario, nombre, generate_password_hash("1234"), rol))
    con.execute("INSERT INTO clientes (nombre, nit) VALUES ('Fondo de Empleados Demo', '900111222-3')")
    con.execute("INSERT INTO clientes (nombre, nit) VALUES ('Clínica Demo', '900333444-5')")
    con.execute(
        """INSERT INTO pedidos (cliente_id, numero_oc, contacto_nombre, contacto_telefono,
           contacto_correo, fecha_entrega, condiciones_pago, tipo_entrega, direccion_entrega,
           etapa, creado_por, creado_en)
           VALUES (1,'OC-2025-118','Tatiana Gómez','3001234567','compras@fondodemo.co',
           '2025-09-15','30 días','Local','Calle 10 # 20-30, Medellín','Facturado',3,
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


def _guardar_archivo(contenido, nombre, extensiones):
    extension = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    if extension not in extensiones:
        return None
    guardado = f"{uuid.uuid4().hex}.{extension}"
    with open(os.path.join(CONFIG["archivos"], guardado), "wb") as f:
        f.write(contenido)
    return guardado


def leer_archivo(nombre):
    with open(os.path.join(CONFIG["archivos"], nombre), "rb") as f:
        return f.read()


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
# HU09 Registrar pedido
# ---------------------------------------------------------------------------

def registrar_pedido(usuario, datos, productos):
    """datos: dict con los CAMPOS_OBLIGATORIOS. productos: lista de (producto, cantidad).
    Devuelve el id del pedido creado."""
    _exigir_rol(usuario, "asistente", "gerente")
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
            existente = con.execute("SELECT id FROM pedidos WHERE cliente_id = ? AND numero_oc = ?",
                                    (cliente["id"], v["numero_oc"])).fetchone()
            if existente:
                raise ErrorNegocio(f"La orden de compra {v['numero_oc']} ya fue registrada para este "
                                   f"cliente en el pedido {codigo_pedido(existente['id'])}. "
                                   "No se creó un duplicado.")
            cliente_id = cliente["id"]
        else:
            cliente_id = con.execute("INSERT INTO clientes (nombre, nit) VALUES (?,?)",
                                     (v["cliente_nombre"], v["cliente_nit"])).lastrowid
        pedido_id = con.execute(
            """INSERT INTO pedidos (cliente_id, numero_oc, contacto_nombre, contacto_telefono,
               contacto_correo, fecha_entrega, condiciones_pago, tipo_entrega, direccion_entrega,
               etapa, creado_por, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (cliente_id, v["numero_oc"], v["contacto_nombre"], v["contacto_telefono"],
             v["contacto_correo"], v["fecha_entrega"], v["condiciones_pago"], v["tipo_entrega"],
             v["direccion_entrega"], ETAPAS[0], usuario["id"], ahora())).lastrowid
        con.executemany("INSERT INTO items_pedido (pedido_id, producto, cantidad) VALUES (?,?,?)",
                        [(pedido_id, p, c) for p, c in items])
        _historial(con, pedido_id, usuario, f"Registró el pedido (OC {v['numero_oc']})")
    return pedido_id


# ---------------------------------------------------------------------------
# HU03 Cargar arte para aprobación
# ---------------------------------------------------------------------------

def cargar_arte(usuario, pedido_id, contenido_pdf, nombre_pdf, tecnica, pantone):
    _exigir_rol(usuario, "gerente")
    with conexion() as con:
        pedido = _pedido(con, pedido_id)
        if pedido["etapa"] not in ETAPAS[:2]:
            raise ErrorNegocio("Solo se puede cargar el arte mientras el pedido está en gestión "
                               "o en aprobación del arte.")
        actual = _arte_actual(con, pedido_id)
        if actual and actual["estado"] != ARTE_RECHAZADO:
            raise ErrorNegocio("El pedido ya tiene un arte en revisión o aprobado. "
                               "Solo se carga una nueva versión cuando el arte es rechazado.")
        faltan = []
        if not contenido_pdf:
            faltan.append("el archivo PDF del arte")
        if not (pantone or "").strip():
            faltan.append("el código Pantone")
        if not (tecnica or "").strip():
            faltan.append("la técnica de marcación")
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
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPAS[1], pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Cargó el arte versión {version} ({tecnica}, Pantone {pantone.strip()})")
    return f"Arte versión {version} guardado y enviado a los aprobadores."


# ---------------------------------------------------------------------------
# HU04 Aprobar el arte con doble verificación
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


# Envío a marcación (HU13, escenario 2): aquí se hace cumplir el bloqueo de HU04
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
                    "WHERE id = ?", (ETAPAS[2], taller, str(fecha_prometida), pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Registró el envío al taller {taller} (entrega prometida {fecha_prometida})")
    return "Envío a marcación registrado."


# ---------------------------------------------------------------------------
# HU02 Consultar diseños anteriores del cliente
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
                (c["id"], ETAPAS[0], ETAPAS[1])).fetchall()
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
        if pedido["etapa"] not in ETAPAS[:2] or (actual and actual["estado"] != ARTE_RECHAZADO):
            raise ErrorNegocio("Ese pedido ya tiene un arte en revisión o aprobado.")
        version = actual["version"] + 1 if actual else 1
        copia = _guardar_archivo(leer_archivo(origen["archivo"]), origen["archivo"], {"pdf"})
        con.execute(
            """INSERT INTO artes (pedido_id, version, archivo, nombre_original, tecnica, pantone,
               estado, reutilizado_de, cargado_por, cargado_en) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (pedido_id, version, copia, origen["nombre_original"], origen["tecnica"],
             origen["pantone"], ARTE_PENDIENTE, origen["id"], usuario["id"], ahora()))
        con.execute("UPDATE pedidos SET etapa = ? WHERE id = ?", (ETAPAS[1], pedido_id))
        _historial(con, pedido_id, usuario, f"Reutilizó el diseño del pedido "
                                            f"{codigo_pedido(origen['pedido_id'])} como arte versión {version}")
    return "Diseño copiado al pedido. Queda pendiente de aprobación por dos personas."


# ---------------------------------------------------------------------------
# HU05 Registrar el control de calidad  (+ recepción del pedido, HU14 escenario 3)
# ---------------------------------------------------------------------------

def registrar_recepcion(usuario, pedido_id, unidades):
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        if _pedido(con, pedido_id)["etapa"] != ETAPAS[2]:
            raise ErrorNegocio("Solo se puede recibir un pedido que está en marcación.")
        if not unidades or int(unidades) <= 0:
            raise ErrorNegocio("Ingresa las unidades recibidas (un número mayor a cero).")
        con.execute("UPDATE pedidos SET etapa = ?, unidades_recibidas = ? WHERE id = ?",
                    (ETAPAS[3], int(unidades), pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Recibió el pedido en control de calidad ({int(unidades)} unidades)")
    return "Recepción registrada. Ya puedes registrar la primera muestra."


def registrar_muestra(usuario, pedido_id, fotos, observaciones=""):
    """fotos: lista de (contenido_bytes, nombre_archivo)."""
    _exigir_rol(usuario, "calidad")
    with conexion() as con:
        if _pedido(con, pedido_id)["etapa"] != ETAPAS[3]:
            raise ErrorNegocio("El pedido debe estar en la etapa de control de calidad.")
        actual = _muestra_actual(con, pedido_id)
        if actual and actual["estado"] != MUESTRA_RECHAZADA:
            raise ErrorNegocio("Ya hay una primera muestra registrada para este pedido.")
        if not fotos:
            raise ErrorNegocio("Adjunta al menos una foto de la primera muestra.")
        guardadas = [_guardar_archivo(c, n, EXT_FOTOS) for c, n in fotos]
        if None in guardadas:
            raise ErrorNegocio("Las fotos deben ser imágenes JPG, PNG, WEBP o HEIC.")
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
        if pedido["etapa"] != ETAPAS[3]:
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
                    "WHERE id = ?", (buenas, defectuosas, ETAPAS[4], pedido_id))
        _historial(con, pedido_id, usuario,
                   f"Registró el conteo: {buenas} buenas y {defectuosas} defectuosas")
    return "Conteo guardado. El pedido pasó a embalaje."


# HU10 Aprobar la primera muestra (versión mínima)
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


# ---------------------------------------------------------------------------
# Consultas para las pantallas
# ---------------------------------------------------------------------------

def pedidos_en_curso():
    with conexion() as con:
        return [dict(p) for p in con.execute(
            """SELECT p.*, c.nombre AS cliente FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
               WHERE p.etapa != 'Facturado' ORDER BY p.fecha_entrega""").fetchall()]


def pendientes(usuario):
    """Lo que cada rol tiene por hacer (los avisos del sistema)."""
    r = {"artes": [], "rechazados": [], "muestras": [], "muestras_rechazadas": []}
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
    return {k: [dict(f) for f in v] for k, v in r.items()}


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
        return {
            "pedido": dict(pedido),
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
