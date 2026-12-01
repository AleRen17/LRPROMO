"""
Piezas visuales en HTML que Streamlit no trae por defecto: la línea de etapas,
la doble aprobación, los chips de estado, el historial y la portada del ingreso.
Los estilos están en estilo.css.
"""
from html import escape as e

from logica import ETAPAS, codigo_pedido


def estado(texto):
    clase = "ok" if texto in ("Aprobado", "Muestra aprobada") else \
        "no" if texto in ("Rechazado", "Muestra rechazada") else "espera"
    return f'<span class="estado estado-{clase}">{e(texto)}</span>'


def titulo_seccion(titulo, chip=""):
    return f'<div class="seccion-cabeza"><h2>{e(titulo)}</h2>{chip}</div>'


def linea_mini(etapa):
    actual = ETAPAS.index(etapa)
    puntos = "".join(
        f'<li class="{"hecha" if i < actual else "actual" if i == actual else ""}" title="{e(x)}"></li>'
        for i, x in enumerate(ETAPAS))
    return f'<ol class="linea-mini" aria-label="Etapa {actual + 1} de {len(ETAPAS)}: {e(etapa)}">{puntos}</ol>'


def fila_pedido(p):
    return f"""
    <div class="pedido-fila">
      <span class="pedido-nombre"><strong>{codigo_pedido(p['id'])}</strong>{e(p['cliente'])}</span>
      <span class="pedido-meta"><span>OC {e(p['numero_oc'])}</span><span>Entrega {e(p['fecha_entrega'])}</span></span>
      <span class="pedido-etapa">{linea_mini(p['etapa'])}<span>{e(p['etapa'])}</span></span>
    </div>"""


def bloque_pendientes(pend):
    filas = []
    for a in pend["artes"]:
        filas.append(("punto", f"Aprobar el arte de {codigo_pedido(a['pedido_id'])}, {a['cliente']}", estado(a["estado"])))
    for a in pend["rechazados"]:
        filas.append(("x", f"Cargar nueva versión del arte de {codigo_pedido(a['pedido_id'])}, {a['cliente']}",
                      f'<span class="pendientes-motivo">{e(a["motivo_rechazo"])}</span>'))
    for m in pend["muestras"]:
        filas.append(("punto", f"Revisar la primera muestra de {codigo_pedido(m['pedido_id'])}, {m['cliente']}",
                      f'<span class="pendientes-motivo">Registrada {e(m["registrada_en"])}</span>'))
    for m in pend["muestras_rechazadas"]:
        filas.append(("x", f"Devolver al taller la muestra de {codigo_pedido(m['pedido_id'])}, {m['cliente']}",
                      f'<span class="pendientes-motivo">{e(m["motivo_rechazo"])}</span>'))
    if not filas:
        return ""
    items = "".join(
        f'<li>{"<span class=marca-x>×</span>" if marca == "x" else "<span class=punto-espera></span>"}'
        f'<span>{e(texto)}</span>{extra}</li>' for marca, texto, extra in filas)
    return f'<section class="bloque-carbon"><h2>Te esperan</h2><ul class="pendientes">{items}</ul></section>'


def titular_pedido(p):
    return f"""
    <div class="titular titular-pedido">
      <h1>{e(p['cliente'])}</h1>
      <dl class="ficha">
        <div><dt>Pedido</dt><dd>{codigo_pedido(p['id'])}</dd></div>
        <div><dt>Orden de compra</dt><dd>{e(p['numero_oc'])}</dd></div>
        <div><dt>Entrega</dt><dd>{e(p['fecha_entrega'])}</dd></div>
        <div><dt>Tipo</dt><dd>{e(p['tipo_entrega'])}</dd></div>
      </dl>
    </div>"""


def recorrido_pedido(etapa):
    actual = ETAPAS.index(etapa)
    nodos = []
    for i, x in enumerate(ETAPAS):
        clase = "hecha" if i < actual else "actual" if i == actual else "pendiente"
        marca = "✓" if clase == "hecha" else ""
        nodos.append(f'<li class="{clase}"><span class="nodo">{marca}</span><span class="nodo-texto">{e(x)}</span></li>')
    return f"""
    <section class="bloque-cobalto">
      <p class="bloque-titulo">Va en <strong>{e(etapa.lower())}</strong></p>
      <ol class="recorrido-pedido">{''.join(nodos)}</ol>
    </section>"""


def ficha_arte(a):
    reutilizado = ". Reutilizado de un pedido anterior" if a["reutilizado_de"] else ""
    return f"""
    <div class="arte-ficha">
      <div class="arte-pdf"><span class="arte-pdf-icono">PDF</span>
        <span>Versión {a['version']}<small>{e(a['nombre_original'])}</small></span></div>
      <dl class="arte-datos">
        <div><dt>Técnica</dt><dd>{e(a['tecnica'])}</dd></div>
        <div><dt>Pantone</dt><dd>{e(a['pantone'])}</dd></div>
        <div><dt>Cargado por</dt><dd>{e(a['cargado_por_nombre'])}, {e(a['cargado_en'])}{reutilizado}</dd></div>
      </dl>
    </div>"""


def doble_aprobacion(a):
    """Dos casillas conectadas que se llenan con cada aprobación y desembocan en marcación."""
    decisiones = a["decisiones"]
    if a["estado"] == "Rechazado":
        casillas = decisiones[-2:]
    else:
        vigentes = [d for d in decisiones if d["decision"] == "Aprobado" and not d["anulada"]]
        casillas = vigentes + [None] * (2 - len(vigentes))
    html = []
    for i, c in enumerate(casillas, 1):
        if c is None:
            ayuda = "Una persona distinta a la primera" if i == 2 else "Gerente o director de fotografía"
            html.append(f'<li class="casilla vacia"><span class="nodo"></span><span><strong>Aprobación {i}</strong>'
                        f'<small>{ayuda}</small></span></li>')
        elif c["decision"] == "Rechazado":
            html.append(f'<li class="casilla rechazo"><span class="nodo">×</span><span><strong>Rechazado por '
                        f'{e(c["nombre"])}</strong><small>{e(c["fecha"])}. {e(c["motivo"] or "")}</small></span></li>')
        else:
            clase, nota = ("anulada", ". Anulada por el rechazo") if c["anulada"] else ("firmada", "")
            html.append(f'<li class="casilla {clase}"><span class="nodo">✓</span><span><strong>{e(c["nombre"])}'
                        f'</strong><small>{e(c["fecha"])}{nota}</small></span></li>')
    abierto = a["estado"] == "Aprobado"
    html.append(f'<li class="casilla destino {"abierto" if abierto else ""}"><span class="nodo"></span>'
                f'<span><strong>Marcación</strong><small>{"Habilitada" if abierto else "Bloqueada hasta tener las dos"}'
                f'</small></span></li>')
    return f'<ol class="doble-aprobacion">{"".join(html)}</ol>'


def conteo(p):
    def v(x):
        return "—" if x is None else x
    return f"""
    <dl class="conteo">
      <div><dt>Recibidas</dt><dd>{v(p['unidades_recibidas'])}</dd></div>
      <div><dt>Buenas</dt><dd>{v(p['unidades_buenas'])}</dd></div>
      <div><dt>Defectuosas</dt><dd>{v(p['unidades_defectuosas'])}</dd></div>
    </dl>"""


def datos_pedido(p, items):
    productos = "".join(f'<li><span>{e(i["producto"])}</span><strong>{i["cantidad"]:,}</strong></li>'.replace(",", ".")
                        for i in items)
    return f"""
    <h2>Datos del pedido</h2>
    <dl class="datos">
      <div><dt>NIT</dt><dd>{e(p['nit'])}</dd></div>
      <div><dt>Contacto</dt><dd>{e(p['contacto_nombre'])}<br>{e(p['contacto_telefono'])}<br>{e(p['contacto_correo'])}</dd></div>
      <div><dt>Pago</dt><dd>{e(p['condiciones_pago'])}</dd></div>
      <div><dt>Dirección</dt><dd>{e(p['direccion_entrega'])}</dd></div>
    </dl>
    <h3>Productos</h3>
    <ul class="lista-productos">{productos}</ul>"""


def historial(registros):
    filas = "".join(
        f'<li><time>{e(h["fecha"])}</time><p><strong>{e(h["nombre"])}</strong> '
        f'{e(h["accion"][:1].lower() + h["accion"][1:])}</p></li>' for h in registros)
    return f'<h2>Historial</h2><ol class="historial">{filas}</ol>'


def aviso(tipo, texto):
    if tipo == "error":
        return f'<div class="franja franja-error" role="alert"><span class="marca-x">×</span>{e(texto)}</div>'
    return f'<div class="franja franja-ok" role="status">{e(texto)}</div>'


def logo():
    return '<div class="logo"><span class="logo-cuadro">LR</span><span>lrpromo</span></div>'


def portada_login():
    return """
    <figure class="recorrido" aria-label="Recorrido de un pedido: orden de compra, arte aprobado por dos personas, marcación, control de calidad y entrega">
      <span class="chip" style="--x:10%; --y:23%; --i:0">Orden de compra</span>
      <span class="chip" style="--x:30%; --y:77%; --i:1"><span class="chip-ok">✓</span>Arte 2 de 2</span>
      <span class="chip" style="--x:50%; --y:23%; --i:2">Marcación</span>
      <span class="chip" style="--x:70%; --y:77%; --i:3">Control de calidad</span>
      <span class="chip" style="--x:90%; --y:23%; --i:4">Entrega</span>
    </figure>"""


def texto_login():
    return """
    <div class="login-texto">
      <h1>Cada pedido, de la orden de compra a la entrega.</h1>
      <p>Quién hizo cada paso y cuándo, en un solo lugar. Sin perseguir confirmaciones por WhatsApp.</p>
    </div>"""


def usuarios_demo():
    return """
    <div class="demo">
      <p>Usuarios de prueba, todos con clave <code>1234</code></p>
      <dl>
        <dt><code>lilian</code></dt><dd>Gerente general</dd>
        <dt><code>camilo</code></dt><dd>Director de fotografía, segundo aprobador</dd>
        <dt><code>asistente</code></dt><dd>Asistente de seguimiento</dd>
        <dt><code>manuela</code></dt><dd>Control de calidad y embalaje</dd>
      </dl>
    </div>"""


def palabra_gigante():
    return '<p class="palabra-gigante" aria-hidden="true">lrpromo</p>'
