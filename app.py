"""
Sistema de seguimiento de pedidos - LR Promo SAS
Prototipo del Sprint 1 en Streamlit (Ingeniería de Software, Equipo 2.5)

Ejecutar:   streamlit run app.py

Este archivo solo arma las pantallas. Las reglas de negocio están en logica.py
y las piezas visuales en HTML en componentes.py.
"""
from pathlib import Path

import streamlit as st

import componentes as C
import logica as L
from logica import ErrorNegocio, codigo_pedido

FILAS_PRODUCTOS = 5

st.set_page_config(page_title="LR Promo | Seguimiento de pedidos", page_icon="🟦", layout="wide")
L.preparar_base_datos(empresas_prueba=True)
st.html(f"<style>{Path(__file__).with_name('estilo.css').read_text(encoding='utf8')}</style>")
# Streamlit no tiene opción de idioma: este script pasa al español sus textos en inglés
# (cargador de archivos, cámara, calendario, avisos). Ver traduccion.js.
st.html(f"<script>{Path(__file__).with_name('traduccion.js').read_text(encoding='utf8')}</script>",
        unsafe_allow_javascript=True)


# ---------------------------------------------------------------------------
# Utilidades de interfaz
# ---------------------------------------------------------------------------

def usuario():
    return st.session_state.get("usuario")


def ejecutar(zona, funcion, *args):
    """Ejecuta una acción de logica.py y guarda el resultado como aviso para mostrarlo
    en la zona de la pantalla donde se hizo la acción. Devuelve True si salió bien."""
    try:
        mensaje = funcion(*args)
        st.session_state["aviso"] = {"zona": zona, "tipo": "ok", "texto": mensaje}
        return True
    except ErrorNegocio as error:
        st.session_state["aviso"] = {"zona": zona, "tipo": "error", "texto": str(error)}
        return False


def mostrar_aviso(zona):
    aviso = st.session_state.get("aviso")
    if aviso and aviso["zona"] == zona:
        st.html(C.aviso(aviso["tipo"], aviso["texto"]))
        del st.session_state["aviso"]


def html(contenido):
    st.html(contenido)


def mostrar_fotos(archivos, ancho=150):
    """Muestra las fotos guardadas. Si alguna no se puede abrir (por ejemplo, una foto HEIC
    subida antes del arreglo), avisa en vez de romper toda la página del pedido."""
    buenas, malas = [], 0
    for archivo in archivos:
        try:
            contenido = L.leer_archivo(archivo)
        except OSError:
            malas += 1
            continue
        if L.es_imagen_valida(contenido):
            buenas.append(contenido)
        else:
            malas += 1
    if buenas:
        st.image(buenas, width=ancho)
    if malas:
        st.caption(f"{malas} archivo(s) no se pueden mostrar porque no son imágenes JPG, PNG o WEBP.")


def abrir_pedido(pedido_id):
    st.session_state["pedido_id"] = pedido_id
    st.switch_page(PAGINA_DETALLE)


def barra_usuario():
    u = usuario()
    izquierda, derecha = st.columns([3, 2], vertical_alignment="center")
    with izquierda:
        html(C.logo())
    with derecha:
        texto, boton = st.columns([3, 1], vertical_alignment="center")
        texto.html(f'<p class="sesion"><strong>{u["nombre"]}</strong><span>{L.ROLES[u["rol"]]}</span></p>')
        if boton.button("Salir", type="tertiary", key="salir"):
            st.session_state.clear()
            st.rerun()


# ---------------------------------------------------------------------------
# Ingreso
# ---------------------------------------------------------------------------

def pagina_ingreso():
    html(C.logo())
    html(C.portada_login())
    texto, formulario = st.columns([1.3, 1], gap="large")
    with texto:
        html(C.texto_login())
    with formulario:
        mostrar_aviso("ingreso")
        with st.container(key="seccion_ingreso"), st.form("ingreso", border=False):
            nombre = st.text_input("Usuario", autocomplete="username")
            clave = st.text_input("Clave", type="password", autocomplete="current-password")
            if st.form_submit_button("Ingresar", type="primary", use_container_width=True):
                try:
                    st.session_state["usuario"] = L.autenticar(nombre, clave)
                    if st.session_state["usuario"]["debe_cambiar_clave"]:
                        st.session_state["aviso"] = {"zona": "clave", "tipo": "error",
                                                     "texto": "Estás usando la clave inicial. Cámbiala para continuar."}
                    st.rerun()
                except ErrorNegocio as error:
                    st.session_state["aviso"] = {"zona": "ingreso", "tipo": "error", "texto": str(error)}
                    st.rerun()
        html(C.usuarios_demo())
    html(C.palabra_gigante())


# ---------------------------------------------------------------------------
# Panel de pedidos (HU12: lo que tengo pendiente)
# ---------------------------------------------------------------------------

def pagina_panel():
    barra_usuario()
    pedidos = L.pedidos_en_curso()
    cantidad = f"{len(pedidos)} {'pedido' if len(pedidos) == 1 else 'pedidos'} sin facturar"
    html(f'<div class="titular"><h1>Pedidos en curso</h1><p class="titular-dato">{cantidad}</p></div>')
    mostrar_aviso("panel")

    bloque = C.bloque_pendientes(L.pendientes(usuario()))
    if bloque:
        html(bloque)

    if not pedidos:
        st.write("No hay pedidos en curso.")
        if usuario()["rol"] in ("asistente", "gerente"):
            if st.button("Registrar el primer pedido", type="primary"):
                st.switch_page(PAGINA_NUEVO)
        return

    with st.container(key="lista_pedidos"):
        for p in pedidos:
            fila, accion = st.columns([6, 1], vertical_alignment="center")
            fila.html(C.fila_pedido(p))
            if accion.button("Abrir", key=f"abrir_{p['id']}", use_container_width=True):
                abrir_pedido(p["id"])


# ---------------------------------------------------------------------------
# HU03 Registrar pedido
# ---------------------------------------------------------------------------

def grupo(titulo, ayuda):
    izquierda, derecha = st.columns([1, 2], gap="large")
    izquierda.html(f'<h2 class="grupo-titulo">{titulo}</h2><p class="grupo-ayuda">{ayuda}</p>')
    return derecha


def pagina_nuevo():
    barra_usuario()
    html('<div class="titular"><h1>Registrar pedido</h1><p class="titular-dato">Con los datos de la '
         'orden de compra que confirmó el cliente. Todos los campos son obligatorios.</p></div>')

    with st.form("nuevo_pedido", border=False):
        d = {}
        with grupo("Cliente y contacto", "Si el NIT ya existe, el pedido se asocia a ese cliente. "
                                         "El correo recibe el aviso de entrega."):
            a, b = st.columns(2)
            d["cliente_nombre"] = a.text_input("Nombre del cliente")
            d["cliente_nit"] = b.text_input("NIT")
            d["contacto_nombre"] = a.text_input("Nombre del contacto")
            d["contacto_telefono"] = b.text_input("Teléfono")
            d["contacto_correo"] = st.text_input("Correo")
        st.divider()
        with grupo("Orden de compra", "El número de la orden de compra lo genera el sistema al registrar "
                                      "el pedido, consecutivo y sin repetirse."):
            a, b = st.columns(2)
            fecha = a.date_input("Fecha de entrega", value=None, format="DD/MM/YYYY")
            d["fecha_entrega"] = fecha.isoformat() if fecha else ""
            d["condiciones_pago"] = b.selectbox("Condiciones de pago", L.CONDICIONES_PAGO, index=None,
                                                placeholder="Selecciona")
            d["tipo_entrega"] = a.selectbox("Tipo de entrega", L.TIPOS_ENTREGA, index=None, placeholder="Selecciona")
            d["direccion_entrega"] = b.text_input("Dirección de entrega")
        st.divider()
        with grupo("Productos", f"Hasta {FILAS_PRODUCTOS} referencias. Deja vacías las filas que no uses."):
            filas = []
            for i in range(1, FILAS_PRODUCTOS + 1):
                a, b = st.columns([3, 1])
                filas.append((a.text_input(f"Producto {i}"),
                              b.number_input("Cantidad", min_value=0, step=1, value=None, key=f"cantidad_{i}")))
        arte_pdf = tecnica = pantone = None
        if usuario()["rol"] == "gerente":
            st.divider()
            with grupo("Arte del pedido", "Opcional. Si ya tienes el arte, adjunta el PDF con su técnica y "
                                          "Pantone y queda pendiente de la doble aprobación. Si no, déjalo "
                                          "vacío y cárgalo después desde el pedido."):
                arte_pdf = st.file_uploader("Arte en PDF", type=["pdf"], key="arte_nuevo")
                a, b = st.columns(2)
                tecnica = a.selectbox("Técnica de marcación", L.TECNICAS, index=None, placeholder="Selecciona")
                pantone = b.text_input("Código Pantone")
        st.divider()
        mostrar_aviso("nuevo")  # junto al botón, que es donde está la persona al enviar
        _, boton = st.columns([3, 1])
        enviado = boton.form_submit_button("Registrar pedido", type="primary", use_container_width=True)

    if enviado:
        productos = [(producto, cantidad or 0) for producto, cantidad in filas]
        try:
            # El arte es opcional: solo se guarda si está completo (PDF, técnica y Pantone).
            # Si quedó a medias, el pedido se registra igual, sin arte, y se avisa qué faltó.
            arte, nota_arte = None, ""
            contenido = arte_pdf.getvalue() if arte_pdf else None
            if contenido or tecnica or (pantone or "").strip():
                faltan = L.faltantes_arte(contenido, tecnica, pantone)
                if faltan:
                    nota_arte = (" El arte no se guardó porque faltó " + ", ".join(faltan) +
                                 ". Puedes cargarlo desde el pedido.")
                else:
                    arte = (contenido, arte_pdf.name, tecnica, pantone)
            try:
                pedido_id = L.registrar_pedido(usuario(), d, productos, arte)
            except ErrorNegocio as error:
                if arte is None or not str(error).startswith("No se guardó el arte"):
                    raise
                arte, nota_arte = None, f" {error} Puedes cargarlo desde el pedido."
                pedido_id = L.registrar_pedido(usuario(), d, productos, None)
            etapa = L.ETAPA_ARTE if arte else L.ETAPA_GESTION
            st.session_state["aviso"] = {"zona": "detalle", "tipo": "ok",
                                         "texto": f"Pedido {codigo_pedido(pedido_id)} registrado con la orden de "
                                                  f"compra {L.detalle_pedido(pedido_id)['pedido']['numero_oc']} "
                                                  f"en la etapa \"{etapa}\".{nota_arte}"}
            abrir_pedido(pedido_id)
        except ErrorNegocio as error:
            st.session_state["aviso"] = {"zona": "nuevo", "tipo": "error", "texto": str(error)}
            st.rerun()


# ---------------------------------------------------------------------------
# Detalle del pedido: HU05 a HU11 y HU13
# ---------------------------------------------------------------------------

def pagina_detalle():
    barra_usuario()
    pedido_id = st.session_state.get("pedido_id")
    if not pedido_id:
        st.switch_page(PAGINA_PANEL)
    if st.button("‹ Pedidos en curso", type="tertiary"):
        st.switch_page(PAGINA_PANEL)

    try:
        info = L.detalle_pedido(pedido_id)
    except ErrorNegocio:
        st.switch_page(PAGINA_PANEL)
    p, arte, muestra = info["pedido"], info["arte"], info["muestra"]
    rol, i_etapa = usuario()["rol"], L.ETAPAS.index(info["pedido"]["etapa"])

    html(C.titular_pedido(p))
    mostrar_aviso("detalle")
    html(C.recorrido_pedido(p["etapa"]))

    principal, lateral = st.columns([2.1, 1], gap="medium")
    with principal:
        seccion_arte(p, arte, info["artes"], rol, i_etapa)
        seccion_abastecimiento(p, info, rol)
        seccion_marcacion(p, rol, i_etapa)
        seccion_recogida(p, info["recogida"], rol)
        seccion_calidad(p, arte, muestra, rol, i_etapa, info["recogida"])
        seccion_despacho(p, info, rol)
    with lateral:
        with st.container(key="seccion_datos"):
            html(C.datos_pedido(p, info["items"]))
            if rol == "asistente" and p["etapa"] not in L.ETAPAS_CERRADAS:
                corregir_pedido(p, info["items"])
        if info["correos"]:
            with st.container(key="seccion_correos"):
                html(C.correos(info["correos"]))
        with st.container(key="seccion_historial"):
            html(C.historial(info["historial"]))


def seccion_arte(p, arte, artes, rol, i_etapa):
    u = usuario()
    with st.container(key="seccion_arte"):
        html(C.titulo_seccion("Aprobación del arte", C.estado(arte["estado"]) if arte else ""))
        mostrar_aviso("arte")
        if arte:
            html(C.ficha_arte(arte))
            st.download_button("Descargar el PDF del arte", L.leer_archivo(arte["archivo"]),
                               file_name=arte["nombre_original"], mime="application/pdf", key="pdf_actual")
            html(C.doble_aprobacion(arte))

            if rol in L.APROBADORES_ARTE and arte["estado"] in (L.ARTE_PENDIENTE, L.ARTE_UNA):
                aprobar, motivo, rechazar = st.columns([1.2, 3, 1], vertical_alignment="bottom")
                if aprobar.button("Aprobar arte", type="primary", use_container_width=True):
                    ejecutar("arte", L.aprobar_arte, u, arte["id"])
                    st.rerun()
                texto = motivo.text_input("Motivo del rechazo", key="motivo_arte")
                if rechazar.button("Rechazar", use_container_width=True):
                    ejecutar("arte", L.rechazar_arte, u, arte["id"], texto)
                    st.rerun()
                if any(d["usuario_id"] == u["id"] and d["decision"] == "Aprobado" and not d["anulada"]
                       for d in arte["decisiones"]):
                    st.caption("Ya aprobaste esta versión. Falta la aprobación de otra persona.")
        else:
            st.caption("Este pedido todavía no tiene arte.")

        if rol == "gerente" and i_etapa <= 1 and (not arte or arte["estado"] == L.ARTE_RECHAZADO):
            st.divider()
            html(f'<h3 class="subtitulo">{"Cargar versión " + str(arte["version"] + 1) if arte else "Cargar arte"}</h3>')
            with st.form("cargar_arte", border=False, clear_on_submit=True):
                archivo = st.file_uploader("Arte en PDF", type=["pdf"])
                a, b = st.columns(2)
                tecnica = a.selectbox("Técnica de marcación", L.TECNICAS, index=None, placeholder="Selecciona")
                pantone = b.text_input("Código Pantone")
                buscar, _, cargar = st.columns([1.4, 0.6, 1.4])
                enviado = cargar.form_submit_button("Cargar y enviar a aprobación", type="primary",
                                                    use_container_width=True)
                ir_disenos = buscar.form_submit_button("Buscar diseños anteriores", use_container_width=True)
            if enviado:
                ejecutar("arte", L.cargar_arte, u, p["id"], archivo.getvalue() if archivo else None,
                         archivo.name if archivo else "", tecnica, pantone)
                st.rerun()
            if ir_disenos:
                st.session_state["busqueda"] = p["nit"]
                st.switch_page(PAGINA_DISENOS)

        if len(artes) > 1:
            with st.expander(f"Versiones anteriores ({len(artes) - 1})"):
                for a in artes[1:]:
                    col, boton = st.columns([3, 1], vertical_alignment="center")
                    col.html(f"Versión {a['version']} {C.estado(a['estado'])} "
                             f"<span class='nota'>{a['motivo_rechazo'] or ''}</span>")
                    boton.download_button("PDF", L.leer_archivo(a["archivo"]), file_name=a["nombre_original"],
                                          mime="application/pdf", key=f"pdf_{a['id']}")


def seccion_marcacion(p, rol, i_etapa):
    with st.container(key="seccion_marcacion"):
        html(C.titulo_seccion("Envío al taller de marcación"))
        mostrar_aviso("marcacion")
        if p["taller_marcacion"]:
            html(f'<p class="dato-grande">{p["taller_marcacion"]}</p>'
                 f'<p class="nota">Entrega prometida el {p["fecha_prometida_marcacion"]}</p>')
        elif rol == "asistente" and i_etapa <= 1:
            with st.form("marcacion", border=False):
                a, b = st.columns(2)
                taller = a.text_input("Taller de marcación")
                fecha = b.date_input("Fecha prometida", value=None, format="DD/MM/YYYY")
                boton, nota = st.columns([1, 2.5], vertical_alignment="center")
                enviado = boton.form_submit_button("Registrar envío", type="primary", use_container_width=True)
                nota.caption("Solo se registra con el arte aprobado por dos personas.")
            if enviado:
                ejecutar("marcacion", L.registrar_marcacion, usuario(), p["id"], taller,
                         fecha.isoformat() if fecha else "")
                st.rerun()
        else:
            st.caption("El asistente de seguimiento lo registra cuando el arte esté aprobado.")


def seccion_calidad(p, arte, muestra, rol, i_etapa, recogida=None):
    u = usuario()
    with st.container(key="seccion_calidad"):
        html(C.titulo_seccion("Control de calidad", C.estado(muestra["estado"]) if muestra else ""))
        mostrar_aviso("calidad")

        puede_recibir = p["etapa"] == L.ETAPA_MARCACION or (
            p["etapa"] == L.ETAPA_RECOGIDA and recogida and recogida["confirmada_en"])
        if puede_recibir:
            if rol == "calidad":
                with st.form("recepcion", border=False):
                    a, b = st.columns([2, 1], vertical_alignment="bottom")
                    unidades = a.number_input("Unidades recibidas del taller", min_value=0, step=1, value=None)
                    enviado = b.form_submit_button("Confirmar recepción", type="primary", use_container_width=True)
                if enviado:
                    ejecutar("calidad", L.registrar_recepcion, u, p["id"], unidades)
                    st.rerun()
            else:
                st.caption("El pedido está en el taller de marcación o en camino a control de calidad.")
        elif p["etapa"] == L.ETAPA_RECOGIDA:
            st.caption("Se habilita cuando el transportador confirme que recogió el pedido.")
        elif i_etapa < 2:
            st.caption("Se habilita cuando el pedido vuelva del taller de marcación.")

        if p["unidades_recibidas"]:
            html(C.conteo(p))

        if muestra:
            html('<h3 class="subtitulo">Primera muestra</h3>')
            revisada = (f" Revisada por {muestra['revisada_por_nombre']}, {muestra['revisada_en']}."
                        if muestra["revisada_por_nombre"] else "")
            st.caption(f"Registrada por {muestra['registrada_por_nombre']}, {muestra['registrada_en']}.{revisada}")
            if muestra["observaciones"]:
                st.write(muestra["observaciones"])
            if muestra["motivo_rechazo"]:
                html(C.aviso("error", muestra["motivo_rechazo"]))
            mostrar_fotos(muestra["fotos"])

            if rol == "gerente" and muestra["estado"] == L.MUESTRA_PENDIENTE:
                aprobar, motivo, rechazar = st.columns([1.2, 3, 1], vertical_alignment="bottom")
                if aprobar.button("Aprobar muestra", type="primary", use_container_width=True):
                    ejecutar("calidad", L.decidir_muestra, u, muestra["id"], True)
                    st.rerun()
                texto = motivo.text_input("Motivo del rechazo", key="motivo_muestra")
                if rechazar.button("Rechazar", key="rechazar_muestra", use_container_width=True):
                    ejecutar("calidad", L.decidir_muestra, u, muestra["id"], False, texto)
                    st.rerun()

        if rol == "calidad" and p["etapa"] == "Control de calidad":
            if not muestra or muestra["estado"] == L.MUESTRA_RECHAZADA:
                st.divider()
                html('<h3 class="subtitulo">Registrar primera muestra</h3>')
                with st.form("muestra", border=False, clear_on_submit=True):
                    fotos = st.file_uploader("Fotos de la muestra (JPG, PNG o WEBP)", type=sorted(L.EXT_FOTOS),
                                             accept_multiple_files=True,
                                             help="Las fotos HEIC del iPhone no se pueden ver en el navegador. "
                                                  "En el iPhone: Ajustes > Cámara > Formatos > Más compatible.")
                    with st.expander("Tomar la foto con la cámara"):
                        camara = st.camera_input("Cámara", label_visibility="collapsed")
                    observaciones = st.text_input("Observaciones, si hay")
                    enviado = st.form_submit_button("Enviar a la gerente", type="primary")
                if enviado:
                    lista = [(f.getvalue(), f.name) for f in (fotos or [])]
                    if camara:
                        lista.append((camara.getvalue(), "camara.jpg"))
                    ejecutar("calidad", L.registrar_muestra, u, p["id"], lista, observaciones)
                    st.rerun()

            st.divider()
            html('<h3 class="subtitulo">Registrar cantidades</h3>')
            # El conteo queda bloqueado hasta que la gerente apruebe la primera muestra (HU10 y HU11)
            bloqueado = not muestra or muestra["estado"] != L.MUESTRA_APROBADA
            with st.form("conteo", border=False):
                a, b = st.columns(2)
                buenas = a.number_input("Unidades buenas", min_value=0, step=1, value=None, disabled=bloqueado)
                defectuosas = b.number_input("Unidades defectuosas", min_value=0, step=1, value=None,
                                             disabled=bloqueado)
                boton, nota = st.columns([1, 2.5], vertical_alignment="center")
                enviado = boton.form_submit_button("Guardar conteo", type="primary", use_container_width=True,
                                                   disabled=bloqueado)
                if bloqueado:
                    nota.caption("Bloqueado: se habilita cuando la gerente aprueba la primera muestra.")
                else:
                    nota.caption(f"Deben sumar {p['unidades_recibidas']}.")
            if enviado and not bloqueado:
                ejecutar("calidad", L.registrar_conteo, u, p["id"], buenas, defectuosas)
                st.rerun()


# ---------------------------------------------------------------------------
# HU15 Corregir los datos de un pedido
# ---------------------------------------------------------------------------

def corregir_pedido(p, items):
    mostrar_aviso("correccion")
    with st.expander("Corregir datos del pedido"):
        en_produccion = p["etapa"] in L.ETAPAS_PRODUCCION
        with st.form("corregir", border=False):
            cambios = {
                "contacto_nombre": st.text_input("Nombre del contacto", p["contacto_nombre"]),
                "contacto_telefono": st.text_input("Teléfono", p["contacto_telefono"]),
                "contacto_correo": st.text_input("Correo", p["contacto_correo"]),
                "direccion_entrega": st.text_input("Dirección de entrega", p["direccion_entrega"]),
            }
            fecha = st.date_input("Fecha de entrega", L._a_fecha(p["fecha_entrega"]), format="DD/MM/YYYY")
            cambios["fecha_entrega"] = fecha.isoformat() if fecha else ""
            cambios["condiciones_pago"] = st.selectbox(
                "Condiciones de pago", L.CONDICIONES_PAGO,
                index=L.CONDICIONES_PAGO.index(p["condiciones_pago"]) if p["condiciones_pago"] in L.CONDICIONES_PAGO else 0)
            cambios["tipo_entrega"] = st.selectbox(
                "Tipo de entrega", L.TIPOS_ENTREGA,
                index=L.TIPOS_ENTREGA.index(p["tipo_entrega"]) if p["tipo_entrega"] in L.TIPOS_ENTREGA else 0)
            cantidades = {}
            for i in items:
                cantidades[i["id"]] = st.number_input(f"Cantidad de {i['producto']}", min_value=1, step=1,
                                                      value=i["cantidad"], disabled=en_produccion,
                                                      key=f"cantidad_item_{i['id']}")
            if en_produccion:
                st.caption("La cantidad no se puede cambiar: el taller ya está trabajando sobre ella.")
            enviado = st.form_submit_button("Guardar cambios", type="primary", use_container_width=True)
        if enviado:
            ejecutar("correccion", L.editar_pedido, usuario(), p["id"], cambios,
                     {} if en_produccion else cantidades)
            st.rerun()


# ---------------------------------------------------------------------------
# HU16 Abastecimiento, producción y alertas de proveedores
# ---------------------------------------------------------------------------

def seccion_abastecimiento(p, info, rol):
    abastecimientos, alertas = info["abastecimientos"], info["alertas"]
    puede_registrar = rol == "asistente" and p["etapa"] in (L.ETAPA_GESTION, L.ETAPA_ARTE, L.ETAPA_MARCACION)
    if not abastecimientos and not puede_registrar:
        return
    with st.container(key="seccion_abastecimiento"):
        html(C.titulo_seccion("Abastecimiento y proveedores"))
        mostrar_aviso("abastecimiento")
        if abastecimientos:
            html(C.abastecimientos(abastecimientos, alertas))
        for a in alertas:
            if rol == "asistente" and a["vigencia"] in ("Activa", "Escalada"):
                with st.form(f"alerta_{a['id']}", border=False):
                    st.caption(f"Alerta de {a['proveedor']}: registra la respuesta del proveedor o taller.")
                    texto, fecha = st.columns([2, 1])
                    respuesta = texto.text_input("Respuesta", key=f"resp_{a['id']}")
                    nueva = fecha.date_input("Nueva fecha prometida", value=None, format="DD/MM/YYYY",
                                             key=f"fecha_{a['id']}")
                    cumplio_col, reprogramar_col = st.columns(2)
                    cumplio = cumplio_col.form_submit_button("Cumplió, cerrar alerta", type="primary",
                                                             use_container_width=True)
                    reprogramar = reprogramar_col.form_submit_button("Reprogramar", use_container_width=True)
                if cumplio or reprogramar:
                    ejecutar("abastecimiento", L.atender_alerta, usuario(), a["id"], bool(cumplio),
                             nueva.isoformat() if nueva else None, respuesta)
                    st.rerun()
        if puede_registrar:
            with st.expander("Registrar compra o fabricación"):
                with st.form("abastecimiento", border=False, clear_on_submit=True):
                    a, b = st.columns(2)
                    modalidad = a.selectbox("Modalidad", L.MODALIDADES, index=None, placeholder="Selecciona")
                    proveedor = b.text_input("Proveedor o taller")
                    descripcion = a.text_input("Qué se compra o fabrica")
                    dias = b.number_input("Tiempo de entrega (días hábiles)", min_value=0, step=1, value=None)
                    enviado = st.form_submit_button("Guardar y programar alerta", type="primary")
                if enviado:
                    ejecutar("abastecimiento", L.registrar_abastecimiento, usuario(), p["id"], modalidad,
                             proveedor, dias, descripcion)
                    st.rerun()


# ---------------------------------------------------------------------------
# HU17 Recogida y traslado desde el taller
# ---------------------------------------------------------------------------

def seccion_recogida(p, recogida, rol):
    if not recogida and p["etapa"] != L.ETAPA_MARCACION:
        return
    with st.container(key="seccion_recogida"):
        html(C.titulo_seccion("Recogida y traslado",
                              C.estado("Recogido" if recogida and recogida["confirmada_en"] else
                                       "Programada" if recogida else "")
                              if recogida else ""))
        mostrar_aviso("recogida")
        if recogida:
            html(C.recogida(recogida))
            if (rol == "transportador" and not recogida["confirmada_en"] and p["etapa"] == L.ETAPA_RECOGIDA
                    and recogida["transportador_id"] == usuario()["id"]):
                if st.button("Confirmar que recogí el pedido", type="primary"):
                    ejecutar("recogida", L.confirmar_recogida, usuario(), p["id"])
                    st.rerun()
        elif rol == "asistente":
            transportadores = L.transportadores()
            opciones = {t["nombre"]: t["id"] for t in transportadores}
            with st.form("recogida", border=False):
                a, b, c = st.columns([1.2, 1.5, 1])
                elegido = a.selectbox("Transportador", list(opciones), index=None, placeholder="Selecciona")
                lugar = b.text_input("Lugar de recogida")
                fecha = c.date_input("Fecha", value=None, format="DD/MM/YYYY")
                enviado = st.form_submit_button("Programar recogida", type="primary")
            if enviado:
                ejecutar("recogida", L.programar_recogida, usuario(), p["id"], opciones.get(elegido), lugar,
                         fecha.isoformat() if fecha else "")
                st.rerun()
        else:
            st.caption("El asistente programa la recogida cuando el taller avise que terminó.")


# ---------------------------------------------------------------------------
# HU18 Remisión y rótulos, HU19 Entrega con soporte, HU20 Factura
# ---------------------------------------------------------------------------

def seccion_despacho(p, info, rol):
    remision, entrega, factura = info["remision"], info["entrega"], info["factura"]
    etapa = p["etapa"]
    if L.ETAPAS.index(etapa) < L.ETAPAS.index(L.ETAPA_EMBALAJE):
        return
    with st.container(key="seccion_despacho"):
        html(C.titulo_seccion("Despacho, entrega y factura", C.estado(etapa)))
        mostrar_aviso("despacho")

        # HU18
        html('<h3 class="subtitulo">Remisión y rótulos</h3>')
        if remision:
            html(C.remision(remision))
            a, b = st.columns(2)
            a.download_button("Descargar remisión (PDF)", L.remision_pdf(p["id"]), key="pdf_remision",
                              file_name=f"{L.codigo_remision(remision['id'])}.pdf", mime="application/pdf",
                              use_container_width=True)
            b.download_button("Descargar rótulos (PDF)", L.rotulos_pdf(p["id"]), key="pdf_rotulos",
                              file_name=f"rotulos_{L.codigo_remision(remision['id'])}.pdf", mime="application/pdf",
                              use_container_width=True)
            if rol == "calidad" and etapa == L.ETAPA_EMBALAJE:
                if st.button("Confirmar que el pedido quedó embalado", type="primary"):
                    ejecutar("despacho", L.confirmar_embalaje, usuario(), p["id"])
                    st.rerun()
        elif rol == "calidad":
            if st.button("Generar remisión y rótulos", type="primary"):
                ejecutar("despacho", L.generar_remision, usuario(), p["id"])
                st.rerun()
        else:
            st.caption("Control de calidad genera la remisión cuando el pedido está embalándose.")

        # HU19
        if L.ETAPAS.index(etapa) >= L.ETAPAS.index(L.ETAPA_LISTO):
            st.divider()
            html('<h3 class="subtitulo">Entrega</h3>')
            if entrega:
                html(C.entrega(entrega))
                if entrega["nombre_original"].lower().endswith(".pdf"):
                    st.download_button("Descargar soporte de entrega", L.leer_archivo(entrega["archivo"]),
                                       file_name=entrega["nombre_original"], key="soporte_pdf")
                else:
                    mostrar_fotos([entrega["archivo"]], ancho=260)
            elif rol in ("transportador", "asistente"):
                with st.form("entrega", border=False, clear_on_submit=True):
                    soporte = st.file_uploader("Foto de la remisión firmada o de la guía (obligatoria)",
                                               type=sorted(L.EXT_SOPORTE))
                    with st.expander("Tomar la foto con la cámara"):
                        camara = st.camera_input("Cámara", label_visibility="collapsed", key="camara_entrega")
                    transportadora = guia = ""
                    if p["tipo_entrega"] == "Nacional":
                        a, b = st.columns(2)
                        transportadora = a.text_input("Transportadora")
                        guia = b.text_input("Número de guía")
                    novedad = st.checkbox("Entrega con novedad")
                    observacion = st.text_input("Observación de la novedad")
                    enviado = st.form_submit_button("Confirmar entrega", type="primary")
                if enviado:
                    contenido, nombre = (soporte.getvalue(), soporte.name) if soporte else \
                        (camara.getvalue(), "remision_firmada.jpg") if camara else (None, "")
                    ejecutar("despacho", L.registrar_entrega, usuario(), p["id"], contenido, nombre, novedad,
                             observacion, transportadora, guia)
                    st.rerun()
            else:
                st.caption("El transportador carga la foto de la remisión firmada al entregar.")

        # HU20
        if entrega or factura:
            st.divider()
            html('<h3 class="subtitulo">Factura</h3>')
            if factura:
                html(C.factura(factura))
                st.download_button("Descargar factura (PDF)", L.factura_pdf(p["id"]), key="pdf_factura",
                                   file_name=f"{L.codigo_factura(factura['id'])}.pdf", mime="application/pdf")
            elif rol == "gerente":
                if entrega and entrega["con_novedad"]:
                    html(C.aviso("error", f"Entrega con novedad: {entrega['observacion']}. Revísala antes de facturar."))
                lineas = L.lineas_factura(p["id"])
                with st.form("factura", border=False):
                    valores = {}
                    for i in lineas:
                        valores[i["id"]] = st.number_input(
                            f"Valor unitario de {i['producto']} ({i['cantidad']} unidades entregadas), sin IVA",
                            min_value=0, step=100, value=None, key=f"valor_{i['id']}")
                    enviado = st.form_submit_button("Generar factura", type="primary")
                if enviado:
                    ejecutar("despacho", L.generar_factura, usuario(), p["id"], valores)
                    st.rerun()
            else:
                st.caption("La gerente genera la factura del pedido cumplido.")


# ---------------------------------------------------------------------------
# HU14 Usuarios (administrador) y cambio de clave (cada integrante)
# ---------------------------------------------------------------------------

def pagina_usuarios():
    barra_usuario()
    html('<div class="titular"><h1>Usuarios</h1><p class="titular-dato">Crea los usuarios con su rol y '
         'desactívalos cuando salgan del equipo. Su historial en los pedidos se conserva.</p></div>')
    mostrar_aviso("usuarios")
    credenciales = st.session_state.pop("credenciales", None)
    if credenciales:
        html(C.aviso("ok", f"Correo enviado (simulado en el prototipo) con usuario {credenciales[0]} "
                           f"y clave inicial {credenciales[1]}."))

    with st.container(key="seccion_nuevo_usuario"):
        html(C.titulo_seccion("Nuevo usuario"))
        with st.form("nuevo_usuario", border=False, clear_on_submit=True):
            a, b, c = st.columns([1.3, 1.5, 1.2])
            nombre = a.text_input("Nombre")
            correo = b.text_input("Correo")
            rol = c.selectbox("Rol", list(L.ROLES), format_func=L.ROLES.get, index=None, placeholder="Selecciona")
            enviado = st.form_submit_button("Crear y enviar credenciales", type="primary")
        if enviado:
            try:
                mensaje, nuevo, clave = L.crear_usuario(usuario(), nombre, correo, rol)
                st.session_state["aviso"] = {"zona": "usuarios", "tipo": "ok", "texto": mensaje}
                st.session_state["credenciales"] = (nuevo, clave)
            except ErrorNegocio as error:
                st.session_state["aviso"] = {"zona": "usuarios", "tipo": "error", "texto": str(error)}
            st.rerun()

    with st.container(key="lista_usuarios"):
        html(C.titulo_seccion("Equipo"))
        for u in L.listar_usuarios():
            fila, accion = st.columns([5, 1.3], vertical_alignment="center")
            fila.html(C.fila_usuario(u, L.ROLES.get(u["rol"], u["rol"])))
            if u["id"] != usuario()["id"]:
                texto = "Desactivar" if u["activo"] else "Activar"
                if accion.button(texto, key=f"estado_{u['id']}", use_container_width=True):
                    ejecutar("usuarios", L.cambiar_estado_usuario, usuario(), u["id"], not u["activo"])
                    st.rerun()


def pagina_clave():
    barra_usuario()
    html(f'<div class="titular"><h1>Cambiar mi clave</h1><p class="titular-dato">Mínimo {L.CLAVE_MINIMA} '
         'caracteres. Después de cambiarla vuelves a ingresar con la nueva.</p></div>')
    mostrar_aviso("clave")
    with st.container(key="seccion_clave"), st.form("clave", border=False):
        actual = st.text_input("Clave actual", type="password", autocomplete="current-password")
        nueva = st.text_input("Nueva clave", type="password", autocomplete="new-password")
        repetida = st.text_input("Repite la nueva clave", type="password", autocomplete="new-password")
        enviado = st.form_submit_button("Cambiar clave", type="primary")
    if enviado:
        try:
            mensaje = L.cambiar_clave(usuario(), actual, nueva, repetida)
            st.session_state.clear()
            st.session_state["aviso"] = {"zona": "ingreso", "tipo": "ok", "texto": mensaje}
        except ErrorNegocio as error:
            st.session_state["aviso"] = {"zona": "clave", "tipo": "error", "texto": str(error)}
        st.rerun()


# ---------------------------------------------------------------------------
# HU04 Consultar diseños anteriores del cliente
# ---------------------------------------------------------------------------

def pagina_disenos():
    barra_usuario()
    html('<div class="titular"><h1>Diseños anteriores</h1><p class="titular-dato">Busca un cliente para '
         'reutilizar un arte que ya aprobó. La copia vuelve a pasar por las dos aprobaciones.</p></div>')
    mostrar_aviso("disenos")

    with st.form("buscar", border=False):
        campo, boton = st.columns([5, 1], vertical_alignment="bottom")
        texto = campo.text_input("Nombre o NIT del cliente", value=st.session_state.get("busqueda", ""),
                                 )
        if boton.form_submit_button("Buscar", type="primary", use_container_width=True):
            st.session_state["busqueda"] = texto

    busqueda = st.session_state.get("busqueda", "")
    if not busqueda:
        return
    resultados = L.buscar_disenos(busqueda)
    if not resultados:
        st.html(C.aviso("error", f"Ningún cliente coincide con «{busqueda}». Revisa el nombre o prueba con el NIT."))
        return

    for r in resultados:
        c = r["cliente"]
        with st.container(key=f"seccion_cliente_{c['id']}"):
            html(C.titulo_seccion(c["nombre"], f'<span class="nota">NIT {c["nit"]}</span>'))
            if not r["disenos"]:
                st.write("Este cliente no tiene diseños aprobados.")
                for destino in r["destinos"]:
                    if st.button(f"Cargar arte nuevo en {codigo_pedido(destino['id'])}", key=f"ir_{destino['id']}"):
                        abrir_pedido(destino["id"])
                continue
            for d in r["disenos"]:
                info, accion = st.columns([1.4, 1], vertical_alignment="center", gap="medium")
                info.html(f"""
                    <div class="arte-pdf"><span class="arte-pdf-icono">PDF</span>
                      <span>{d['productos']}<small>{codigo_pedido(d['pedido_id'])}, {d['numero_oc']},
                      {d['cargado_en'][:10]}. {d['tecnica']}, Pantone {d['pantone']}</small></span></div>""")
                info.download_button("Descargar PDF", L.leer_archivo(d["archivo"]), file_name=d["nombre_original"],
                                     mime="application/pdf", key=f"pdf_diseno_{d['id']}")
                if r["destinos"]:
                    opciones = {f"{codigo_pedido(x['id'])}, {x['numero_oc']}": x["id"] for x in r["destinos"]}
                    elegido = accion.selectbox("Usar en el pedido", list(opciones), key=f"destino_{d['id']}")
                    if accion.button("Reutilizar", type="primary", key=f"reusar_{d['id']}"):
                        destino = opciones[elegido]
                        if ejecutar("arte", L.reutilizar_diseno, usuario(), d["id"], destino):
                            abrir_pedido(destino)
                        st.session_state["aviso"]["zona"] = "disenos"
                        st.rerun()
                else:
                    accion.caption("Ningún pedido de este cliente está esperando arte.")


# ---------------------------------------------------------------------------
# Navegación según el rol
# ---------------------------------------------------------------------------

PAGINA_PANEL = st.Page(pagina_panel, title="Pedidos", url_path="pedidos", default=True)
PAGINA_NUEVO = st.Page(pagina_nuevo, title="Registrar pedido", url_path="nuevo")
PAGINA_DETALLE = st.Page(pagina_detalle, title="Pedido", url_path="pedido", visibility="hidden")
PAGINA_DISENOS = st.Page(pagina_disenos, title="Diseños anteriores", url_path="disenos")
PAGINA_USUARIOS = st.Page(pagina_usuarios, title="Usuarios", url_path="usuarios")
PAGINA_CLAVE = st.Page(pagina_clave, title="Mi clave", url_path="clave")

if usuario() is None:
    st.navigation([st.Page(pagina_ingreso, title="Ingresar")], position="hidden").run()
elif usuario()["debe_cambiar_clave"]:
    # HU14: con la clave inicial solo se puede ir a cambiarla
    st.navigation([PAGINA_CLAVE], position="hidden").run()
else:
    rol = usuario()["rol"]
    paginas = [PAGINA_PANEL]
    if rol in ("asistente", "gerente"):
        paginas.append(PAGINA_NUEVO)
    if rol == "gerente":
        paginas.append(PAGINA_DISENOS)
    if rol == "admin":
        paginas.append(PAGINA_USUARIOS)
    paginas += [PAGINA_CLAVE, PAGINA_DETALLE]
    st.navigation(paginas, position="top").run()
