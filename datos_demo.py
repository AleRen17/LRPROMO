"""
Datos de prueba del prototipo: 5 empresas con pedidos en distintas etapas del proceso.

Los pedidos se crean llamando las mismas funciones de logica.py que usa la app (registrar,
cargar arte, aprobar, marcación, recogida, muestra, conteo, remisión, entrega y factura),
así cumplen todas las reglas y el historial de cada pedido queda completo.
Las fechas se calculan hacia atrás desde el día en que se crea la base.

Se cargan solos la primera vez que se abre la app (cuando no existe la base de datos).
Para volver a empezar con estos datos:

    python datos_demo.py            # borra la base y la vuelve a crear con las 5 empresas
"""
import io
import os
import shutil
from datetime import date, datetime, time, timedelta

import logica as L

AREA = L.ENTREGA_AREA


# ---------------------------------------------------------------------------
# Reloj simulado: cada paso queda con su fecha y hora en el historial
# ---------------------------------------------------------------------------

class Reloj:
    def __init__(self):
        self.base = date.today()
        self._ahora, self._hoy = L.ahora, L.hoy

    def en(self, dias_atras, hora="09:00"):
        """Mueve el reloj a hace `dias_atras` días, a la hora indicada."""
        h, m = (int(x) for x in hora.split(":"))
        momento = datetime.combine(self.base - timedelta(days=dias_atras), time(h, m))
        L.ahora = lambda: momento.strftime("%Y-%m-%d %H:%M")
        L.hoy = lambda: momento.date()

    def dia(self, dias):
        """Fecha (texto ISO) a `dias` días de hoy; negativo es en el pasado."""
        return (self.base + timedelta(days=dias)).isoformat()

    def restaurar(self):
        L.ahora, L.hoy = self._ahora, self._hoy


# ---------------------------------------------------------------------------
# Archivos de ejemplo (arte en PDF y fotos)
# ---------------------------------------------------------------------------

def arte_pdf(cliente, producto, tecnica, pantone, version=1):
    return L.pdf_documento([[
        ("LR PROMO S.A.S.  -  ARTE PARA APROBACION", 16), ("", 10),
        (f"Cliente: {cliente}", 13), (f"Producto: {producto}", 12),
        (f"Técnica de marcación: {tecnica}", 12), (f"Pantone: {pantone}", 12),
        (f"Versión del arte: {version}", 12), ("", 10),
        ("[ Logo del cliente centrado, 4 cm de ancho ]", 12), ("", 10),
        ("Datos de prueba del prototipo", 9),
    ]])


def foto(texto, color):
    """Imagen JPG real (el sistema verifica que las fotos se puedan abrir)."""
    from PIL import Image, ImageDraw
    imagen = Image.new("RGB", (640, 480), color)
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle([40, 40, 600, 440], outline="white", width=6)
    for i, linea in enumerate(texto.split("\n")):
        dibujo.text((70, 70 + 30 * i), linea, fill="white")
    salida = io.BytesIO()
    imagen.save(salida, "JPEG", quality=85)
    return salida.getvalue()


# ---------------------------------------------------------------------------
# Las 5 empresas
# ---------------------------------------------------------------------------

EMPRESAS = {
    "fondo": {"cliente_nombre": "Fondo de Empleados Andino", "cliente_nit": "900111222-3",
              "contacto_nombre": "Tatiana Gómez", "contacto_telefono": "3001234567",
              "contacto_correo": "compras@fondoandino.co", "condiciones_pago": "30 días",
              "tipo_entrega": AREA, "direccion_entrega": "Calle 10 # 43-20, Medellín"},
    "clinica": {"cliente_nombre": "Clínica Santa Helena", "cliente_nit": "900333444-5",
                "contacto_nombre": "Laura Ruiz", "contacto_telefono": "3105556677",
                "contacto_correo": "mercadeo@clinicasantahelena.co", "condiciones_pago": "60 días",
                "tipo_entrega": AREA, "direccion_entrega": "Carrera 48 # 19-60, Envigado"},
    "constructora": {"cliente_nombre": "Constructora Horizonte Verde S.A.S.", "cliente_nit": "901222333-1",
                     "contacto_nombre": "Andrés Mejía", "contacto_telefono": "3157778899",
                     "contacto_correo": "andres.mejia@horizonteverde.co", "condiciones_pago": "Contado",
                     "tipo_entrega": "Nacional", "direccion_entrega": "Avenida 5 Norte # 23-15, Cali"},
    "universidad": {"cliente_nombre": "Corporación Universitaria del Aburrá", "cliente_nit": "890444555-7",
                    "contacto_nombre": "Paula Restrepo", "contacto_telefono": "3014445566",
                    "contacto_correo": "bienestar@uniaburra.edu.co", "condiciones_pago": "30 días",
                    "tipo_entrega": AREA, "direccion_entrega": "Calle 67 # 53-108, Itagüí"},
    "cooperativa": {"cliente_nombre": "Cooperativa Cafetera La Montaña", "cliente_nit": "800555666-2",
                    "contacto_nombre": "Jorge Ospina", "contacto_telefono": "3128889900",
                    "contacto_correo": "comunicaciones@coolamontana.co", "condiciones_pago": "Contado",
                    "tipo_entrega": "Nacional", "direccion_entrega": "Carrera 23 # 25-40, Manizales"},
}


def cargar():
    """Crea los pedidos de prueba. Se llama una vez, sobre la base recién creada."""
    reloj = Reloj()
    try:
        _cargar(reloj)
    finally:
        reloj.restaurar()
    _ordenar_numeros_oc()


def _ordenar_numeros_oc():
    """Los pedidos de prueba se arman por empresa y no en orden de fecha. Para que el consecutivo
    de las órdenes de compra quede en el orden en que se registraron, se renumeran por fecha."""
    with L.conexion() as con:
        pedidos = con.execute("SELECT id, numero_oc, creado_en FROM pedidos ORDER BY creado_en, id").fetchall()
        cambios, contador = {}, {}
        for p in pedidos:
            anio = p["creado_en"][:4]
            contador[anio] = contador.get(anio, 0) + 1
            cambios[p["id"]] = (p["numero_oc"], f"OC-{anio}-{contador[anio]:04d}")
        con.execute("UPDATE pedidos SET numero_oc = 'tmp-' || id")
        for pid, (antes, nuevo) in cambios.items():
            con.execute("UPDATE pedidos SET numero_oc = ? WHERE id = ?", (nuevo, pid))
            con.execute("UPDATE historial SET accion = REPLACE(accion, ?, ?) WHERE pedido_id = ?",
                        (antes, nuevo, pid))
            con.execute("UPDATE correos SET asunto = REPLACE(asunto, ?, ?), cuerpo = REPLACE(cuerpo, ?, ?) "
                        "WHERE pedido_id = ?", (antes, nuevo, antes, nuevo, pid))


def _cargar(r):
    u = {n: L.autenticar(n, "1234") for n in ("lilian", "camilo", "asistente", "manuela", "pacho")}
    gerente, aprobador, asistente, calidad, pacho = (u[n] for n in ("lilian", "camilo", "asistente",
                                                                     "manuela", "pacho"))

    def pedido(empresa, productos, entrega_en_dias, quien=asistente, arte=None, **cambios):
        # El número de la orden de compra lo genera el sistema (OC-AAAA-NNNN)
        datos = dict(EMPRESAS[empresa], fecha_entrega=r.dia(entrega_en_dias), **cambios)
        return L.registrar_pedido(quien, datos, productos, arte)

    def con_arte(pid, empresa, producto, tecnica, pantone):
        L.cargar_arte(gerente, pid, arte_pdf(EMPRESAS[empresa]["cliente_nombre"], producto, tecnica, pantone),
                      f"arte_{empresa}.pdf", tecnica, pantone)

    def aprobar_ambos(pid, dias_atras):
        aid = L.detalle_pedido(pid)["arte"]["id"]
        r.en(dias_atras, "11:00")
        L.aprobar_arte(gerente, aid)
        r.en(dias_atras, "15:30")
        L.aprobar_arte(aprobador, aid)

    def hasta_calidad(pid, dias_atras, unidades, taller, lugar):
        """Marcación, recogida confirmada y recepción en control de calidad."""
        r.en(dias_atras, "08:30")
        L.registrar_marcacion(asistente, pid, taller, r.dia(-dias_atras + 5))
        r.en(dias_atras - 4, "09:00")
        L.programar_recogida(asistente, pid, pacho["id"], lugar, r.dia(-dias_atras + 5))
        r.en(dias_atras - 5, "10:15")
        L.confirmar_recogida(pacho, pid)
        r.en(dias_atras - 5, "14:00")
        L.registrar_recepcion(calidad, pid, unidades)

    def muestra(pid, dias_atras, texto, color, aprobar=True):
        r.en(dias_atras, "15:00")
        L.registrar_muestra(calidad, pid, [(foto(texto, color), "muestra.jpg")],
                            "Marcación centrada, color conforme al Pantone.")
        if aprobar:
            r.en(dias_atras, "17:00")
            L.decidir_muestra(gerente, L.detalle_pedido(pid)["muestra"]["id"], True)

    def hasta_listo(pid, dias_atras, buenas, defectuosas):
        r.en(dias_atras, "09:30")
        L.registrar_conteo(calidad, pid, buenas, defectuosas)
        r.en(dias_atras, "11:00")
        L.generar_remision(calidad, pid)
        r.en(dias_atras, "16:00")
        L.confirmar_embalaje(calidad, pid)

    # 1. Fondo de Empleados Andino -------------------------------------------------
    # Pedido antiguo ya facturado (su arte aprobado sirve para "Diseños anteriores")
    r.en(40, "09:00")
    p = pedido("fondo", [("Llaveros metálicos aniversario 5 años", 800)], -20)
    r.en(39, "10:00")
    con_arte(p, "fondo", "Llaveros metálicos", "Grabado láser", "286 C")
    aprobar_ambos(p, 39)
    hasta_calidad(p, 37, 800, "Grabados Láser Itagüí", "Grabados Láser Itagüí, Calle 50 # 41-12")
    muestra(p, 32, "Muestra llavero\nFondo de Empleados Andino", "#2F4FFC")
    hasta_listo(p, 31, 796, 4)
    r.en(29, "15:20")
    L.registrar_entrega(pacho, p, foto("Remisión firmada\nFondo de Empleados Andino", "#55606E"),
                        "remision_firmada.jpg")
    r.en(27, "10:00")
    L.generar_factura(gerente, p, {i["id"]: 9500 for i in L.lineas_factura(p)})
    # Pedido nuevo en gestión, esperando el arte (se puede reutilizar el diseño anterior)
    r.en(1, "16:40")
    pedido("fondo", [("Llaveros metálicos fin de año", 600),
                                    ("Bolsas ecológicas", 600)], 25)

    # 2. Clínica Santa Helena ------------------------------------------------------
    # Arte con 1 de 2 aprobaciones: falta Camilo
    r.en(3, "09:15")
    p = pedido("clinica", [("Termos de acero 500 ml", 300)], 20, quien=gerente,
               arte=(arte_pdf("Clínica Santa Helena", "Termos de acero", "Grabado láser", "3005 C"),
                     "arte_termos.pdf", "Grabado láser", "3005 C"))
    r.en(2, "10:30")
    L.aprobar_arte(gerente, L.detalle_pedido(p)["arte"]["id"])
    # Pedido cumplido, esperando la factura
    r.en(25, "09:00")
    p = pedido("clinica", [("Tulas de algodón crudo", 500)], -2)
    r.en(24, "10:00")
    con_arte(p, "clinica", "Tulas de algodón", "Serigrafía", "Process Blue C")
    aprobar_ambos(p, 24)
    hasta_calidad(p, 22, 500, "Serigrafía El Poblado", "Serigrafía El Poblado, Carrera 43A # 9-50")
    muestra(p, 16, "Muestra tula\nClínica Santa Helena", "#2E7D6B")
    hasta_listo(p, 15, 500, 0)
    r.en(3, "11:45")
    L.registrar_entrega(pacho, p, foto("Remisión firmada\nClínica Santa Helena", "#55606E"),
                        "remision_firmada.jpg", True, "El cliente recibió 498; 2 tulas quedan pendientes.")

    # 3. Constructora Horizonte Verde ---------------------------------------------
    # En el taller de marcación, con una compra a proveedor y su alerta activa
    r.en(12, "08:45")
    p = pedido("constructora", [("Gorras bordadas", 250), ("Chalecos reflectivos", 250)], 18)
    r.en(11, "09:30")
    L.registrar_abastecimiento(asistente, p, "Compra a proveedor", "Textiles del Valle", 8,
                               "Chalecos reflectivos sin marcar")
    r.en(10, "10:00")
    con_arte(p, "constructora", "Gorras y chalecos", "Bordado", "356 C")
    aprobar_ambos(p, 9)
    r.en(7, "08:30")
    L.registrar_marcacion(asistente, p, "Bordados La Estrella", r.dia(4))

    # 4. Corporación Universitaria del Aburrá -------------------------------------
    # En control de calidad: muestra registrada, pendiente de la gerente (conteo bloqueado)
    r.en(14, "09:00")
    p = pedido("universidad", [("Cuadernos argollados con logo", 400)], 9)
    r.en(13, "11:00")
    con_arte(p, "universidad", "Cuadernos argollados", "Tampografía", "7621 C")
    aprobar_ambos(p, 13)
    hasta_calidad(p, 11, 400, "Tampografía Robledo", "Tampografía Robledo, Calle 65 # 80-15")
    muestra(p, 1, "Muestra cuaderno\nCorporación Universitaria del Aburrá", "#8C2A2A", aprobar=False)
    # Segundo pedido: recogida programada en el taller, esperando que Pacho la confirme
    r.en(9, "10:00")
    p = pedido("universidad", [("Mugs de cerámica", 200)], 12)
    r.en(8, "09:00")
    con_arte(p, "universidad", "Mugs de cerámica", "Sublimación", "7621 C")
    aprobar_ambos(p, 8)
    r.en(6, "08:30")
    L.registrar_marcacion(asistente, p, "Sublimados Bello", r.dia(-1))
    r.en(1, "09:00")
    L.programar_recogida(asistente, p, pacho["id"], "Sublimados Bello, Carrera 50 # 44-10", r.dia(1))

    # 5. Cooperativa Cafetera La Montaña ------------------------------------------
    # Listo para entrega (nacional), con remisión y rótulos generados
    r.en(20, "09:00")
    p = pedido("cooperativa", [("Bolsas de café 250 g estampadas", 1000)], 3)
    r.en(19, "10:00")
    con_arte(p, "cooperativa", "Bolsas de café", "Serigrafía", "7533 C")
    aprobar_ambos(p, 19)
    hasta_calidad(p, 17, 1000, "Serigrafía El Poblado", "Serigrafía El Poblado, Carrera 43A # 9-50")
    muestra(p, 10, "Muestra bolsa de café\nCooperativa La Montaña", "#6B4E2E")
    hasta_listo(p, 9, 985, 15)
    # Segundo pedido: el arte fue rechazado y la gerente debe cargar una nueva versión
    r.en(5, "14:00")
    p = pedido("cooperativa", [("Camisetas tipo polo bordadas", 150)], 22)
    r.en(4, "09:00")
    con_arte(p, "cooperativa", "Camisetas polo", "Bordado", "7533 C")
    r.en(4, "16:10")
    L.rechazar_arte(aprobador, L.detalle_pedido(p)["arte"]["id"],
                    "El logo quedó con el verde antiguo; usar el manual de marca 2026.")


if __name__ == "__main__":
    if os.path.exists(L.CONFIG["base_datos"]):
        os.remove(L.CONFIG["base_datos"])
    shutil.rmtree(L.CONFIG["archivos"], ignore_errors=True)
    L.preparar_base_datos(empresas_prueba=True)
    print(f"Base de datos lista en {L.CONFIG['base_datos']}")
    for p in L.pedidos_en_curso():
        print(f"  {L.codigo_pedido(p['id'])}  {p['cliente']:<40} {p['etapa']}")
