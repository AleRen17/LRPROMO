"""
Pruebas automáticas de los criterios de aceptación del Sprint 2 (HU14 a HU20),
del arreglo de la subida de imágenes y de la corrección "cargar el arte dentro del pedido".

Ejecutar desde la carpeta del proyecto:   python -m unittest -v
"""
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_criterios import PNG, Base  # noqa: E402

import logica as L  # noqa: E402
from logica import ErrorNegocio  # noqa: E402

LUNES = date(2026, 12, 14)


class Sprint2(Base):
    def setUp(self):
        super().setUp()
        self.u["admin"] = L.autenticar("admin", "1234")
        self.u["pacho"] = L.autenticar("pacho", "1234")
        self._hoy = L.hoy
        L.hoy = lambda: LUNES

    def tearDown(self):
        L.hoy = self._hoy
        super().tearDown()

    def etapa(self, pid):
        return L.detalle_pedido(pid)["pedido"]["etapa"]

    def en_marcacion(self, **datos):
        pid = self.pedido(**datos)
        L.cargar_arte(self.u["lilian"], pid, L.pdf_simple("arte"), "arte.pdf", "Tampografía", "286 C")
        aid = self.arte(pid)["id"]
        L.aprobar_arte(self.u["lilian"], aid)
        L.aprobar_arte(self.u["camilo"], aid)
        L.registrar_marcacion(self.u["asistente"], pid, "Tampografía Robledo", "2026-12-20")
        return pid

    def en_embalaje(self, **datos):
        pid = self.en_marcacion(**datos)
        L.programar_recogida(self.u["asistente"], pid, self.u["pacho"]["id"], "Taller Robledo", "2026-12-18")
        L.confirmar_recogida(self.u["pacho"], pid)
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        L.registrar_muestra(self.u["manuela"], pid, [(PNG, "muestra.png")])
        L.decidir_muestra(self.u["lilian"], L.detalle_pedido(pid)["muestra"]["id"], True)
        L.registrar_conteo(self.u["manuela"], pid, 492, 8)
        return pid

    def listo(self, **datos):
        pid = self.en_embalaje(**datos)
        L.generar_remision(self.u["manuela"], pid)
        L.confirmar_embalaje(self.u["manuela"], pid)
        return pid

    def cumplido(self, **datos):
        pid = self.listo(**datos)
        L.registrar_entrega(self.u["pacho"], pid, PNG, "remision_firmada.png")
        return pid


class BugSubidaDeImagenes(Sprint2):
    def test_archivo_que_no_es_imagen_se_rechaza_sin_romper(self):
        pid = self.en_marcacion()
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        with self.assertRaisesRegex(ErrorNegocio, "no son fotos"):
            L.registrar_muestra(self.u["manuela"], pid, [(b"no soy una imagen", "foto.jpg")])
        self.assertIsNone(L.detalle_pedido(pid)["muestra"])

    def test_heic_se_rechaza_con_un_mensaje_claro(self):
        pid = self.en_marcacion()
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        with self.assertRaisesRegex(ErrorNegocio, "HEIC"):
            L.registrar_muestra(self.u["manuela"], pid, [(PNG, "IMG_0001.HEIC")])

    def test_extension_en_mayusculas_de_celular_se_acepta(self):
        pid = self.en_marcacion()
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        L.registrar_muestra(self.u["manuela"], pid, [(PNG, "IMG_0001.PNG")])
        foto = L.detalle_pedido(pid)["muestra"]["fotos"][0]
        self.assertTrue(L.es_imagen_valida(L.leer_archivo(foto)))

    def test_config_de_streamlit_permite_subir_desde_otra_direccion(self):
        ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".streamlit", "config.toml")
        with open(ruta, encoding="utf8") as f:
            texto = f.read()
        self.assertIn("enableXsrfProtection = false", texto)
        self.assertIn("enableCORS = false", texto)


class CorreccionArteDentroDelPedido(Sprint2):
    def test_la_gerente_registra_el_pedido_con_su_arte(self):
        pid = L.registrar_pedido(self.u["lilian"], dict(self.datos()), [("Bolígrafos", 1000)],
                                 arte=(L.pdf_simple("logo"), "logo.pdf", "Tampografía", "286 C"))
        self.assertEqual(self.etapa(pid), "Aprobación del arte")
        self.assertEqual(self.arte(pid)["estado"], "Pendiente de aprobación")

    def test_arte_incompleto_no_registra_nada(self):
        with self.assertRaisesRegex(ErrorNegocio, "código Pantone"):
            L.registrar_pedido(self.u["lilian"], dict(self.datos()), [("Bolígrafos", 1000)],
                               arte=(L.pdf_simple("logo"), "logo.pdf", "Tampografía", ""))
        self.assertEqual(L.pedidos_en_curso(), [])

    def datos(self):
        from test_criterios import DATOS
        return DATOS


class HU14Usuarios(Sprint2):
    def test_1_creacion_de_usuario_y_rol(self):
        msg, usuario, clave = L.crear_usuario(self.u["admin"], "Sara Gómez", "sara@lrpromo.co", "asistente")
        self.assertIn("credenciales iniciales se enviaron", msg)
        u = L.autenticar(usuario, clave)
        self.assertEqual((u["rol"], u["activo"], u["debe_cambiar_clave"]), ("asistente", 1, 1))
        correo = self.consulta("SELECT * FROM correos WHERE destinatario = 'sara@lrpromo.co'")
        self.assertIn(clave, correo[0]["cuerpo"])

    def test_1b_solo_el_administrador_crea_usuarios(self):
        with self.assertRaisesRegex(ErrorNegocio, "permiso"):
            L.crear_usuario(self.u["lilian"], "X", "x@lrpromo.co", "asistente")

    def test_2_desactivacion_conserva_trazabilidad(self):
        pid = self.pedido()
        L.cambiar_estado_usuario(self.u["admin"], self.u["asistente"]["id"], False)
        with self.assertRaisesRegex(ErrorNegocio, "Usuario o clave incorrectos"):
            L.autenticar("asistente", "1234")
        historial = L.detalle_pedido(pid)["historial"]
        self.assertEqual(historial[-1]["nombre"], "Sofía (Asistente)")

    def test_3_cambio_de_clave_exitoso(self):
        msg = L.cambiar_clave(self.u["manuela"], "1234", "nuevaClave9", "nuevaClave9")
        self.assertIn("Ingresa de nuevo", msg)
        with self.assertRaises(ErrorNegocio):
            L.autenticar("manuela", "1234")
        self.assertEqual(L.autenticar("manuela", "nuevaClave9")["debe_cambiar_clave"], 0)
        guardada = self.consulta("SELECT clave_hash FROM usuarios WHERE usuario = 'manuela'")[0]["clave_hash"]
        self.assertNotIn("nuevaClave9", guardada)

    def test_4_validaciones_de_clave(self):
        with self.assertRaisesRegex(ErrorNegocio, "clave actual no es correcta"):
            L.cambiar_clave(self.u["manuela"], "mala", "nuevaClave9", "nuevaClave9")
        with self.assertRaisesRegex(ErrorNegocio, "no coinciden"):
            L.cambiar_clave(self.u["manuela"], "1234", "nuevaClave9", "otraClave99")
        with self.assertRaisesRegex(ErrorNegocio, "al menos 8 caracteres"):
            L.cambiar_clave(self.u["manuela"], "1234", "corta", "corta")
        L.autenticar("manuela", "1234")


class HU15CorregirPedido(Sprint2):
    def test_1_correccion_registrada_en_historial(self):
        pid = self.pedido()
        L.editar_pedido(self.u["asistente"], pid, {"contacto_telefono": "3000000000"})
        p = L.detalle_pedido(pid)
        self.assertEqual(p["pedido"]["contacto_telefono"], "3000000000")
        self.assertIn('antes "3105556677"', p["historial"][0]["accion"])
        self.assertEqual(p["historial"][0]["nombre"], "Sofía (Asistente)")

    def test_2_bloqueo_de_cantidad_en_produccion(self):
        pid = self.en_marcacion()
        item = L.detalle_pedido(pid)["items"][0]
        with self.assertRaisesRegex(ErrorNegocio, "taller ya está trabajando"):
            L.editar_pedido(self.u["asistente"], pid, {}, {item["id"]: 600})
        self.assertEqual(L.detalle_pedido(pid)["items"][0]["cantidad"], 500)

    def test_3_fecha_de_entrega_y_atraso(self):
        pid = self.pedido(fecha_entrega="2026-12-01")
        self.assertTrue(L.pedidos_en_curso()[0]["atrasado"])
        msg = L.editar_pedido(self.u["asistente"], pid, {"fecha_entrega": "2026-12-30"})
        self.assertIn("a tiempo", msg)
        self.assertFalse(L.pedidos_en_curso()[0]["atrasado"])


class HU16Abastecimiento(Sprint2):
    def test_1_registro_calcula_fecha_y_programa_alerta(self):
        pid = self.pedido()
        msg = L.registrar_abastecimiento(self.u["asistente"], pid, "Fabricación en taller", "Taller de maquila", 5)
        self.assertIn("2026-12-21", msg)  # lunes 14 + 5 días hábiles
        alerta = L.detalle_pedido(pid)["alertas"][0]
        self.assertEqual((alerta["fecha_alerta"], alerta["vigencia"]), ("2026-12-21", "Programada"))
        with self.assertRaisesRegex(ErrorNegocio, "proveedor o taller"):
            L.registrar_abastecimiento(self.u["asistente"], pid, "Compra a proveedor", "", 3)

    def test_2_atencion_de_alerta(self):
        pid = self.pedido()
        L.registrar_abastecimiento(self.u["asistente"], pid, "Compra a proveedor", "Litografía", 1)
        L.hoy = lambda: date(2026, 12, 15)
        alerta = L.pendientes(self.u["asistente"])["alertas"][0]
        self.assertEqual(alerta["vigencia"], "Activa")
        L.atender_alerta(self.u["asistente"], alerta["id"], False, "2026-12-18", "Se retrasó el cartón")
        a = L.detalle_pedido(pid)["alertas"][0]
        self.assertEqual((a["fecha_alerta"], a["vigencia"], a["atendida_por_nombre"]),
                         ("2026-12-18", "Programada", "Sofía (Asistente)"))
        L.atender_alerta(self.u["asistente"], alerta["id"], True)
        self.assertEqual(L.detalle_pedido(pid)["alertas"][0]["vigencia"], "Cerrada")

    def test_3_escalamiento_por_alerta_sin_atender(self):
        pid = self.pedido(fecha_entrega="2027-01-30")
        L.registrar_abastecimiento(self.u["asistente"], pid, "Compra a proveedor", "Litografía", 1)
        L.hoy = lambda: date(2026, 12, 16)  # la alerta se activó el 15 y pasó un día hábil
        self.assertFalse(L.pedidos_en_curso()[0]["atrasado"])
        L.hoy = lambda: date(2026, 12, 17)
        self.assertTrue(L.pedidos_en_curso()[0]["atrasado"])
        self.assertEqual(len(L.pendientes(self.u["lilian"])["escaladas"]), 1)


class HU17Recogida(Sprint2):
    def test_1_programacion_de_la_recogida(self):
        pid = self.en_marcacion()
        L.programar_recogida(self.u["asistente"], pid, self.u["pacho"]["id"], "Taller Robledo", "2026-12-18")
        self.assertEqual(self.etapa(pid), "Recogida y traslado")
        self.assertEqual(L.pendientes(self.u["pacho"])["recogidas"][0]["pedido_id"], pid)

    def test_2_datos_incompletos_o_pedido_no_listo(self):
        pid = self.en_marcacion()
        with self.assertRaisesRegex(ErrorNegocio, "el lugar de recogida"):
            L.programar_recogida(self.u["asistente"], pid, self.u["pacho"]["id"], "", "2026-12-18")
        otro = self.pedido()
        with self.assertRaisesRegex(ErrorNegocio, "no está listo para recogerse"):
            L.programar_recogida(self.u["asistente"], otro, self.u["pacho"]["id"], "Robledo", "2026-12-18")

    def test_3_confirmacion_de_la_recogida(self):
        pid = self.en_marcacion()
        L.programar_recogida(self.u["asistente"], pid, self.u["pacho"]["id"], "Taller Robledo", "2026-12-18")
        with self.assertRaisesRegex(ErrorNegocio, "no ha confirmado"):
            L.registrar_recepcion(self.u["manuela"], pid, 500)
        L.confirmar_recogida(self.u["pacho"], pid)
        r = L.detalle_pedido(pid)["recogida"]
        self.assertIsNotNone(r["confirmada_en"])
        self.assertIn("Confirmó que recogió", L.detalle_pedido(pid)["historial"][0]["accion"])
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        self.assertEqual(self.etapa(pid), "Control de calidad")


class HU18Remision(Sprint2):
    def test_1_generacion_de_remision_y_rotulos(self):
        pid = self.en_embalaje()
        msg = L.generar_remision(self.u["manuela"], pid)
        self.assertIn("REM-0001", msg)
        r = L.detalle_pedido(pid)["remision"]
        self.assertEqual((r["unidades"], r["direccion"]), (492, "Carrera 50 # 10-20, Medellín"))
        self.assertTrue(L.remision_pdf(pid).startswith(b"%PDF"))
        oc = L.detalle_pedido(pid)["pedido"]["numero_oc"]
        self.assertIn(oc.encode(), L.rotulos_pdf(pid))

    def test_2_informacion_incompleta(self):
        pid = self.en_marcacion()
        L.registrar_recepcion(self.u["manuela"], pid, 500)
        with self.assertRaisesRegex(ErrorNegocio, "conteo de unidades buenas"):
            L.generar_remision(self.u["manuela"], pid)
        self.assertIsNone(L.detalle_pedido(pid)["remision"])

    def test_3_confirmacion_de_embalaje(self):
        pid = self.listo()
        self.assertEqual(self.etapa(pid), "Listo para entrega / En transportador")
        self.assertEqual(L.pendientes(self.u["asistente"])["por_despachar"][0]["id"], pid)


class HU19Entrega(Sprint2):
    def test_1_soporte_obligatorio(self):
        pid = self.listo()
        with self.assertRaisesRegex(ErrorNegocio, "adjunta la foto"):
            L.registrar_entrega(self.u["pacho"], pid, None, "")
        self.assertEqual(self.etapa(pid), "Listo para entrega / En transportador")
        L.registrar_entrega(self.u["pacho"], pid, PNG, "remision_firmada.png")
        e = L.detalle_pedido(pid)["entrega"]
        self.assertEqual((self.etapa(pid), e["registrada_por_nombre"]), ("Cumplido", "Pacho (Transportador)"))

    def test_2_entrega_con_novedad(self):
        pid = self.listo()
        L.registrar_entrega(self.u["pacho"], pid, PNG, "r.png", True, "Llegaron dos cajas menos")
        self.assertEqual(L.pendientes(self.u["lilian"])["novedades"][0]["observacion"], "Llegaron dos cajas menos")

    def test_3_notificacion_por_correo(self):
        pid = self.listo()
        L.registrar_entrega(self.u["pacho"], pid, PNG, "r.png")
        correo = L.detalle_pedido(pid)["correos"][0]
        self.assertEqual(correo["destinatario"], "compras@clinicademo.co")
        self.assertIn(L.detalle_pedido(pid)["pedido"]["numero_oc"], correo["cuerpo"])

    def test_3b_sin_correo_avisa_al_asistente(self):
        pid = self.listo()
        with L.conexion() as con:
            con.execute("UPDATE pedidos SET contacto_correo = 'sin correo' WHERE id = ?", (pid,))
        msg = L.registrar_entrega(self.u["pacho"], pid, PNG, "r.png")
        self.assertIn("Se avisó al asistente", msg)
        self.assertEqual(len(L.pendientes(self.u["asistente"])["sin_correo"]), 1)


class HU20Factura(Sprint2):
    def valores(self, pid):
        return {i["id"]: 2500 for i in L.detalle_pedido(pid)["items"]}

    def test_1_generacion_de_factura(self):
        pid = self.cumplido()
        msg = L.generar_factura(self.u["lilian"], pid, self.valores(pid))
        f = L.detalle_pedido(pid)["factura"]
        self.assertEqual((f["subtotal"], f["iva"], f["total"]), (492 * 2500, 233700, 1463700))
        self.assertIn("FE-0001", msg)
        self.assertEqual(self.etapa(pid), "Facturado")
        self.assertTrue(L.factura_pdf(pid).startswith(b"%PDF"))

    def test_2_bloqueo_sin_soporte(self):
        pid = self.listo()
        with self.assertRaisesRegex(ErrorNegocio, "falta el soporte de entrega"):
            L.generar_factura(self.u["lilian"], pid, self.valores(pid))

    def test_3_prevencion_de_doble_facturacion(self):
        pid = self.cumplido()
        L.generar_factura(self.u["lilian"], pid, self.valores(pid))
        with self.assertRaisesRegex(ErrorNegocio, "ya está \"Facturado\" con la factura FE-0001"):
            L.generar_factura(self.u["lilian"], pid, self.valores(pid))
        self.assertEqual(len(self.consulta("SELECT * FROM facturas")), 1)


class MigracionBaseSprint1(Sprint2):
    def test_la_base_existente_se_actualiza_sin_perder_datos(self):
        pid = self.pedido()
        oc = L.detalle_pedido(pid)["pedido"]["numero_oc"]
        L.preparar_base_datos()  # segunda vez: no debe borrar nada
        self.assertEqual(L.detalle_pedido(pid)["pedido"]["numero_oc"], oc)
        self.assertEqual(L.autenticar("admin", "1234")["rol"], "admin")


if __name__ == "__main__":
    unittest.main()


class EmpresasPrueba(unittest.TestCase):
    """Base de datos de prueba para la demostración y Railway: 5 empresas en distintas etapas."""

    def test_cinco_empresas_en_distintas_etapas(self):
        import shutil
        import tempfile
        carpeta = tempfile.mkdtemp()
        try:
            L.configurar(carpeta)
            L.preparar_base_datos(empresas_prueba=True)
            with L.conexion() as con:
                self.assertEqual(con.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], 5)
                etapas = {f[0] for f in con.execute("SELECT etapa FROM pedidos")}
                self.assertGreaterEqual(len(etapas), 8)
                self.assertEqual(con.execute("SELECT COUNT(*) FROM pedidos WHERE tipo_entrega = 'Local'")
                                 .fetchone()[0], 0)
            muestra = [p for p in L.pedidos_en_curso() if p["etapa"] == L.ETAPA_CALIDAD][0]
            self.assertEqual(L.detalle_pedido(muestra["id"])["muestra"]["estado"], L.MUESTRA_PENDIENTE)
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)
