"""
Pruebas automáticas de los criterios de aceptación del Sprint 1.
Cada prueba corresponde a un escenario (Dado que / cuando / entonces) del Sprint Backlog.

Ejecutar desde la carpeta del proyecto:   python -m unittest -v
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import logica as L  # noqa: E402
from logica import ErrorNegocio  # noqa: E402

DATOS = {
    "cliente_nombre": "Clínica Demo", "cliente_nit": "900333444-5",
    "contacto_nombre": "Laura Ruiz", "contacto_telefono": "3105556677",
    "contacto_correo": "compras@clinicademo.co",
    "fecha_entrega": "2026-12-15", "condiciones_pago": "30 días", "tipo_entrega": "Área metropolitana",
    "direccion_entrega": "Carrera 50 # 10-20, Medellín",
}
PRODUCTOS = [("Tulas de algodón crudo", 500)]


def _png():
    """Una imagen PNG real de 4x4 píxeles (el sistema ya no acepta archivos que solo dicen ser imágenes)."""
    import io
    from PIL import Image
    salida = io.BytesIO()
    Image.new("RGB", (4, 4), "blue").save(salida, "PNG")
    return salida.getvalue()


PNG = _png()


class Base(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.mkdtemp()
        L.configurar(self.carpeta)
        L.preparar_base_datos()
        self.u = {n: L.autenticar(n, "1234") for n in ("lilian", "camilo", "asistente", "manuela")}

    def tearDown(self):
        shutil.rmtree(self.carpeta, ignore_errors=True)

    def consulta(self, sql, args=()):
        with L.conexion() as con:
            return [dict(f) for f in con.execute(sql, args).fetchall()]

    def pedido(self, **cambios):
        return L.registrar_pedido(self.u["asistente"], dict(DATOS, **cambios), PRODUCTOS)

    def arte(self, pid):
        return L.detalle_pedido(pid)["arte"]

    def con_arte(self):
        pid = self.pedido()
        L.cargar_arte(self.u["lilian"], pid, L.pdf_simple("arte"), "arte.pdf", "Tampografía", "286 C")
        return pid, self.arte(pid)["id"]


class HU03RegistrarPedido(Base):
    def test_1_registro_exitoso(self):
        pid = self.pedido()
        p = L.detalle_pedido(pid)
        self.assertEqual(p["pedido"]["etapa"], "Gestión del pedido")
        self.assertEqual(len(p["historial"]), 1, "Debe quedar quién creó el pedido y cuándo")

    def test_2_campos_obligatorios_vacios(self):
        with self.assertRaises(ErrorNegocio) as e:
            self.pedido(contacto_correo="", fecha_entrega="")
        self.assertIn("Correo del contacto", str(e.exception))
        self.assertIn("Fecha de entrega", str(e.exception))
        self.assertEqual(len(L.pedidos_en_curso()), 0)

    def test_3_numero_de_orden_generado_por_el_sistema(self):
        """El número de la orden de compra no se digita: se genera consecutivo y nunca se repite,
        aunque alguien intente enviar uno."""
        anio = L.ahora()[:4]
        primero = L.detalle_pedido(self.pedido())["pedido"]["numero_oc"]
        segundo = L.detalle_pedido(self.pedido(numero_oc="OC-DIGITADA"))["pedido"]["numero_oc"]
        self.assertEqual((primero, segundo), (f"OC-{anio}-0001", f"OC-{anio}-0002"))
        self.assertEqual(len(L.pedidos_en_curso()), 2)


class HU04ConsultarDisenos(Base):
    def test_1_busqueda_con_resultados(self):
        r = L.buscar_disenos("900111222")
        self.assertEqual(r[0]["disenos"][0]["productos"], "Llaveros metálicos aniversario 5 años")
        self.assertEqual(r[0]["disenos"][0]["tecnica"], "Grabado láser")

    def test_2_cliente_sin_disenos(self):
        r = L.buscar_disenos("Clínica")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["disenos"], [])

    def test_3_reutilizar_diseno_sin_aprobaciones(self):
        pid = self.pedido(cliente_nombre="Fondo de Empleados Demo", cliente_nit="900111222-3")
        L.reutilizar_diseno(self.u["lilian"], 1, pid)
        a = self.arte(pid)
        self.assertEqual((a["estado"], a["reutilizado_de"], a["pantone"]), ("Pendiente de aprobación", 1, "286 C"))
        self.assertEqual(a["decisiones"], [])


class HU05CargarArte(Base):
    def test_1_carga_exitosa(self):
        pid, _ = self.con_arte()
        a = self.arte(pid)
        self.assertEqual((a["version"], a["estado"]), (1, "Pendiente de aprobación"))
        self.assertEqual(L.detalle_pedido(pid)["pedido"]["etapa"], "Aprobación del arte")

    def test_2_informacion_incompleta(self):
        pid = self.pedido()
        with self.assertRaisesRegex(ErrorNegocio, "código Pantone"):
            L.cargar_arte(self.u["lilian"], pid, L.pdf_simple("x"), "a.pdf", "Tampografía", "")
        with self.assertRaisesRegex(ErrorNegocio, "archivo PDF"):
            L.cargar_arte(self.u["lilian"], pid, None, "", "Tampografía", "286 C")
        self.assertIsNone(self.arte(pid))

    def test_3_nueva_version_despues_de_rechazo(self):
        pid, aid = self.con_arte()
        L.rechazar_arte(self.u["camilo"], aid, "Logo pixelado")
        L.cargar_arte(self.u["lilian"], pid, L.pdf_simple("v2"), "v2.pdf", "Tampografía", "286 C")
        artes = L.detalle_pedido(pid)["artes"]
        self.assertEqual((artes[0]["version"], artes[0]["estado"]), (2, "Pendiente de aprobación"))
        self.assertEqual((artes[1]["estado"], artes[1]["motivo_rechazo"]), ("Rechazado", "Logo pixelado"))


class HU07DobleAprobacion(Base):
    def test_1_primera_aprobacion(self):
        pid, aid = self.con_arte()
        L.aprobar_arte(self.u["lilian"], aid)
        self.assertEqual(self.arte(pid)["estado"], "1 de 2 aprobaciones")

    def test_2_segunda_aprobacion_por_otra_persona(self):
        pid, aid = self.con_arte()
        L.aprobar_arte(self.u["lilian"], aid)
        L.aprobar_arte(self.u["camilo"], aid)
        a = self.arte(pid)
        self.assertEqual(a["estado"], "Aprobado")
        self.assertEqual(len(a["decisiones"]), 2)

    def test_3_aprobacion_repetida_por_la_misma_persona(self):
        pid, aid = self.con_arte()
        L.aprobar_arte(self.u["lilian"], aid)
        with self.assertRaisesRegex(ErrorNegocio, "persona distinta"):
            L.aprobar_arte(self.u["lilian"], aid)
        self.assertEqual(self.arte(pid)["estado"], "1 de 2 aprobaciones")

    def test_4_rechazo_del_arte(self):
        pid, aid = self.con_arte()
        L.aprobar_arte(self.u["lilian"], aid)
        L.rechazar_arte(self.u["camilo"], aid, "Pantone equivocado")
        self.assertEqual(self.arte(pid)["estado"], "Rechazado")
        vigentes = self.consulta("SELECT * FROM aprobaciones WHERE arte_id = ? AND decision = 'Aprobado' "
                                 "AND anulada = 0", (aid,))
        self.assertEqual(vigentes, [], "El rechazo debe anular las aprobaciones de esa versión")

    def test_5_bloqueo_del_envio_a_marcacion(self):
        pid, aid = self.con_arte()
        L.aprobar_arte(self.u["lilian"], aid)
        with self.assertRaisesRegex(ErrorNegocio, "faltan 1 aprobación"):
            L.registrar_marcacion(self.u["asistente"], pid, "Tampografía Robledo", "2026-12-01")
        self.assertEqual(L.detalle_pedido(pid)["pedido"]["etapa"], "Aprobación del arte")
        L.aprobar_arte(self.u["camilo"], aid)
        L.registrar_marcacion(self.u["asistente"], pid, "Tampografía Robledo", "2026-12-01")
        self.assertEqual(L.detalle_pedido(pid)["pedido"]["etapa"], "En marcación")

    def test_solo_los_aprobadores_pueden_aprobar(self):
        pid, aid = self.con_arte()
        with self.assertRaisesRegex(ErrorNegocio, "permiso"):
            L.aprobar_arte(self.u["asistente"], aid)
        self.assertEqual(self.arte(pid)["estado"], "Pendiente de aprobación")


class HU10ControlDeCalidad(Base):
    def preparar(self):
        pid, aid = self.con_arte()
        L.aprobar_arte(self.u["lilian"], aid)
        L.aprobar_arte(self.u["camilo"], aid)
        L.registrar_marcacion(self.u["asistente"], pid, "Taller láser", "2026-12-01")
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        return pid

    def con_muestra(self, aprobar=None):
        pid = self.preparar()
        L.registrar_muestra(self.u["manuela"], pid, [(PNG, "muestra.png")])
        mid = L.detalle_pedido(pid)["muestra"]["id"]
        if aprobar:
            L.decidir_muestra(self.u["lilian"], mid, True)
        return pid, mid

    def test_1_registro_de_la_primera_muestra(self):
        pid, _ = self.con_muestra()
        m = L.detalle_pedido(pid)["muestra"]
        self.assertEqual(m["estado"], "Pendiente de aprobación de gerencia")
        self.assertEqual(len(m["fotos"]), 1)

    def test_1b_muestra_sin_fotos(self):
        pid = self.preparar()
        with self.assertRaisesRegex(ErrorNegocio, "al menos una foto"):
            L.registrar_muestra(self.u["manuela"], pid, [])

    def test_2_conteo_sin_muestra_aprobada(self):
        pid, _ = self.con_muestra()
        with self.assertRaisesRegex(ErrorNegocio, "falta la aprobación de la primera muestra"):
            L.registrar_conteo(self.u["manuela"], pid, 495, 5)
        self.assertIsNone(L.detalle_pedido(pid)["pedido"]["unidades_buenas"])

    def test_3_registro_de_cantidades(self):
        pid, _ = self.con_muestra(aprobar=True)
        L.registrar_conteo(self.u["manuela"], pid, 495, 5)
        p = L.detalle_pedido(pid)["pedido"]
        self.assertEqual((p["unidades_buenas"], p["unidades_defectuosas"], p["etapa"]), (495, 5, "Embalaje"))

    def test_4_cantidades_que_no_coinciden(self):
        pid, _ = self.con_muestra(aprobar=True)
        with self.assertRaisesRegex(ErrorNegocio, "Diferencia: 5"):
            L.registrar_conteo(self.u["manuela"], pid, 490, 5)
        self.assertEqual(L.detalle_pedido(pid)["pedido"]["etapa"], "Control de calidad")

    def test_hu11_rechazo_de_la_muestra(self):
        pid, mid = self.con_muestra()
        L.decidir_muestra(self.u["lilian"], mid, False, "Marca corrida")
        m = L.detalle_pedido(pid)["muestra"]
        self.assertEqual((m["estado"], m["motivo_rechazo"]), ("Muestra rechazada", "Marca corrida"))
        self.assertEqual(L.pendientes(self.u["asistente"])["muestras_rechazadas"][0]["motivo_rechazo"],
                         "Marca corrida")


if __name__ == "__main__":
    unittest.main()
