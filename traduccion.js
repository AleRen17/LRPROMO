// Traducción al español de los textos que Streamlit trae en inglés (cargador de archivos,
// cámara, calendario, listas desplegables, avisos de conexión, etiquetas de accesibilidad).
// Streamlit no tiene opción de idioma, así que este script cambia esos textos en la página
// cada vez que aparecen. Se carga una sola vez por pestaña desde app.py.
(function () {
  if (window.__lrTraduccion) return;
  window.__lrTraduccion = true;
  document.documentElement.lang = "es";

  const MESES = {January: "enero", February: "febrero", March: "marzo", April: "abril", May: "mayo",
    June: "junio", July: "julio", August: "agosto", September: "septiembre", October: "octubre",
    November: "noviembre", December: "diciembre"};
  const DIAS = {Sunday: "domingo", Monday: "lunes", Tuesday: "martes", Wednesday: "miércoles",
    Thursday: "jueves", Friday: "viernes", Saturday: "sábado"};
  const DIAS_CORTOS = {Su: "Do", Mo: "Lu", Tu: "Ma", We: "Mi", Th: "Ju", Fr: "Vi", Sa: "Sá"};
  // Encabezado del calendario: una letra por día, empezando en domingo
  const LETRAS_EN = ["S", "M", "T", "W", "T", "F", "S"];
  const LETRAS_ES = ["D", "L", "M", "M", "J", "V", "S"];
  const MES_RE = "(January|February|March|April|May|June|July|August|September|October|November|December)";

  // Textos exactos
  const TEXTOS = {
    "Upload": "Subir archivo",
    "Browse files": "Buscar archivos",
    "Drag and drop file here": "Arrastra y suelta el archivo aquí",
    "Drag and drop files here": "Arrastra y suelta los archivos aquí",
    "Take Photo": "Tomar foto",
    "Clear photo": "Borrar foto",
    "Switch camera": "Cambiar de cámara",
    "This app would like to use your camera.": "La app necesita permiso para usar la cámara.",
    "Learn how to allow access.": "Mira cómo darle acceso.",
    "Choose an option": "Selecciona",
    "No results": "Sin resultados",
    "Running...": "Cargando...",
    "Stop": "Detener",
    "Rerun": "Volver a cargar",
    "Connecting": "Conectando",
    "Connection error": "Error de conexión",
    "Please wait...": "Espera un momento...",
    "Skip to main content": "Ir al contenido principal",
    "Press Enter to submit form": "Presiona Enter para enviar",
    "Press Enter to apply": "Presiona Enter para aplicar",
    "Clear all": "Borrar todo",
    "Close": "Cerrar",
    "Copy to clipboard": "Copiar",
    "Download": "Descargar",
    "Remove": "Quitar",
    "Settings": "Configuración",
    "Print": "Imprimir",
    "About": "Acerca de",
    "month": "mes",
    "day": "día",
    "year": "año",
    "Use arrow keys to navigate dates. Enter to select. Escape to close.":
      "Usa las flechas para moverte entre las fechas. Enter para elegir. Escape para cerrar.",
    "yyyy": "aaaa",
  };

  // Etiquetas de accesibilidad y textos de ayuda (aria-label, title, placeholder)
  const ATRIBUTOS = {
    "Choose date": "Elegir fecha",
    "Choose an option": "Selecciona",
    "Decrement": "Disminuir",
    "Increment": "Aumentar",
    "Fullscreen": "Pantalla completa",
    "Close fullscreen": "Salir de pantalla completa",
    "Open": "Abrir",
    "Close": "Cerrar",
    "Show password": "Mostrar clave",
    "Hide password": "Ocultar clave",
    "file upload": "subir archivo",
    "App pages": "Páginas de la app",
    "Clear value": "Borrar",
    "Clear all": "Borrar todo",
    "Remove file": "Quitar archivo",
    "Delete": "Eliminar",
    "Previous month.": "Mes anterior",
    "Next month.": "Mes siguiente",
    "Previous month": "Mes anterior",
    "Next month": "Mes siguiente",
    "Calendar.": "Calendario",
    "Select a date.": "Selecciona una fecha.",
    "Select a date range.": "Selecciona un rango de fechas.",
    "Main menu": "Menú principal",
    "Stop": "Detener",
    "Rerun": "Volver a cargar",
    "yyyy": "aaaa",
    "Add files": "Agregar archivos",
    "Add more files": "Agregar más archivos",
  };

  const mes = (m) => MESES[m] || m;
  const fechaLarga = (t) => t.replace(
    /\b(Sunday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday),?\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})/g,
    (_, d, m, n, a) => `${DIAS[d]} ${Number(n)} de ${mes(m)} de ${a}`).replace(
    /\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})/g,
    (_, m, n, a) => `${Number(n)} de ${mes(m)} de ${a}`);

  // Reglas para textos que llevan datos (tamaños, fechas, contadores)
  const REGLAS = [
    [/^Drag and drop (.+) here$/, () => "Arrastra y suelta el archivo aquí"],
    [/^(.+?) per file$/, (_, t) => `${t} por archivo`],
    [/^Press (.+?) to submit form$/, (_, k) => `Presiona ${k} para enviar`],
    [/^Press (.+?) to apply$/, (_, k) => `Presiona ${k} para aplicar`],
    [/^Selected Date: (.+)$/, (_, f) => `Fecha seleccionada: ${fechaLarga(f)}`],
    [/^Selected date range: (.+)$/, (_, f) => `Rango seleccionado: ${fechaLarga(f)}`],
    [/^Remove (.+)$/, (_, n) => `Quitar ${n}`],
    [/^(\w+) icon$/, () => ""],
    [/^month, (.+)$/, (_, e) => `mes, ${e}`],
    [/^day, (.+)$/, (_, e) => `día, ${e}`],
    [/^year, (.+)$/, (_, e) => `año, ${e}`],
    [/^Choose (.+?)\. It's available\.$/, (_, f) => `Elegir el ${fechaLarga(f)}`],
    [/^Not available\. (.+)$/, (_, f) => `No disponible. ${fechaLarga(f)}`],
    [new RegExp(`^Choose date, ${MES_RE} (\\d{4})$`), (_, m, a) => `Elegir fecha, ${mes(m)} de ${a}`],
    [new RegExp(`^.*\\b${MES_RE}\\b.*\\d{4}.*$`), (t) => fechaLarga(t).replace(/^Today, /, "Hoy, ")
      .replace(/ selected$/, " (seleccionada)").replace(/^Selected /, "Seleccionada ")],
    [/^Month\.?$/, () => "Mes"],
    [/^Year\.?$/, () => "Año"],
    [/^(January|February|March|April|May|June|July|August|September|October|November|December)(\s+\d{4})?$/,
      (_, m, a) => mes(m).charAt(0).toUpperCase() + mes(m).slice(1) + (a || "")],
  ];

  function traducir(texto, tabla) {
    const limpio = texto.trim();
    if (!limpio) return null;
    let nuevo = tabla[limpio];
    if (nuevo === undefined) {
      for (const [regla, cambio] of REGLAS) {
        if (regla.test(limpio)) { nuevo = limpio.replace(regla, cambio); break; }
      }
    }
    if (nuevo === undefined || nuevo === limpio) return null;
    return texto.replace(limpio, nuevo);
  }

  function enCalendario(nodo) {
    const el = nodo.nodeType === 1 ? nodo : nodo.parentElement;
    return el && el.closest && el.closest('[data-baseweb="calendar"], [data-baseweb="datepicker"], [role="dialog"], table[role="grid"]');
  }

  function textoNodo(nodo) {
    const padre = nodo.parentElement;
    if (!padre || padre.closest("script, style, code, pre, textarea")) return;
    // Los íconos de Streamlit son palabras en inglés que la fuente dibuja como ícono: no se tocan
    if (padre.closest('[data-testid="stIconMaterial"], .material-symbols-rounded')) return;
    let nuevo = traducir(nodo.nodeValue, TEXTOS);
    if (nuevo === null && enCalendario(nodo)) {
      const t = nodo.nodeValue.trim();
      if (DIAS_CORTOS[t]) nuevo = nodo.nodeValue.replace(t, DIAS_CORTOS[t]);
      const th = padre.closest("th");
      if (th && th.parentElement) {
        const i = [...th.parentElement.children].indexOf(th);
        if (LETRAS_EN[i] === t) nuevo = nodo.nodeValue.replace(t, LETRAS_ES[i]);
      }
    }
    if (nuevo !== null && nuevo !== nodo.nodeValue) nodo.nodeValue = nuevo;
  }

  function atributos(el) {
    for (const nombre of ["aria-label", "title", "placeholder"]) {
      const valor = el.getAttribute(nombre);
      if (!valor) continue;
      const nuevo = traducir(valor, ATRIBUTOS) ?? traducir(valor, TEXTOS);
      if (nuevo !== null && nuevo !== valor) el.setAttribute(nombre, nuevo);
    }
  }

  function recorrer(raiz) {
    if (raiz.nodeType === 3) { textoNodo(raiz); return; }
    if (raiz.nodeType !== 1) return;
    atributos(raiz);
    raiz.querySelectorAll("[aria-label], [title], [placeholder]").forEach(atributos);
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) textoNodo(w.currentNode);
  }

  recorrer(document.body);
  new MutationObserver((cambios) => {
    for (const c of cambios) {
      if (c.type === "characterData") textoNodo(c.target);
      else if (c.type === "attributes") atributos(c.target);
      else c.addedNodes.forEach(recorrer);
    }
  }).observe(document.body, {
    childList: true, subtree: true, characterData: true,
    attributes: true, attributeFilter: ["aria-label", "title", "placeholder"],
  });
})();
