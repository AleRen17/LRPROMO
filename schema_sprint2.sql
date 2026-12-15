-- Tablas del Sprint 2 (HU14 a HU20). Se ejecuta también sobre la base del Sprint 1:
-- por eso usa IF NOT EXISTS y no borra nada.

-- HU14 y HU19: correos que el sistema "envía" (en el prototipo quedan registrados aquí,
-- no salen a internet)
CREATE TABLE IF NOT EXISTS correos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER REFERENCES pedidos(id),
    destinatario TEXT NOT NULL,
    asunto TEXT NOT NULL,
    cuerpo TEXT NOT NULL,
    enviado_por INTEGER REFERENCES usuarios(id),
    enviado_en TEXT NOT NULL
);

-- HU16: compra o fabricación del producto, con su proveedor o taller y la alerta de seguimiento
CREATE TABLE IF NOT EXISTS abastecimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    modalidad TEXT NOT NULL,             -- Compra a proveedor | Fabricación en taller
    proveedor TEXT NOT NULL,
    descripcion TEXT,
    dias_entrega INTEGER NOT NULL,       -- días hábiles
    fecha_esperada TEXT NOT NULL,
    registrado_por INTEGER NOT NULL REFERENCES usuarios(id),
    registrado_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alertas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    abastecimiento_id INTEGER NOT NULL REFERENCES abastecimientos(id),
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    fecha_alerta TEXT NOT NULL,          -- se activa ese día
    estado TEXT NOT NULL,                -- Abierta | Cerrada
    respuesta TEXT,
    atendida_por INTEGER REFERENCES usuarios(id),
    atendida_en TEXT
);

-- HU17: recogida en el taller por el transportador de confianza
CREATE TABLE IF NOT EXISTS recogidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    transportador_id INTEGER NOT NULL REFERENCES usuarios(id),
    lugar TEXT NOT NULL,
    fecha TEXT NOT NULL,
    programada_por INTEGER NOT NULL REFERENCES usuarios(id),
    programada_en TEXT NOT NULL,
    confirmada_en TEXT
);

-- HU18: remisión de entrega (el id es el número consecutivo)
CREATE TABLE IF NOT EXISTS remisiones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL UNIQUE REFERENCES pedidos(id),
    unidades INTEGER NOT NULL,
    direccion TEXT NOT NULL,
    generada_por INTEGER NOT NULL REFERENCES usuarios(id),
    generada_en TEXT NOT NULL,
    embalado_por INTEGER REFERENCES usuarios(id),
    embalado_en TEXT
);

-- HU19: soporte de entrega (foto de la remisión firmada o guía de transporte)
CREATE TABLE IF NOT EXISTS entregas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL UNIQUE REFERENCES pedidos(id),
    archivo TEXT NOT NULL,
    nombre_original TEXT NOT NULL,
    con_novedad INTEGER NOT NULL DEFAULT 0,
    observacion TEXT,
    transportadora TEXT,
    guia TEXT,
    registrada_por INTEGER NOT NULL REFERENCES usuarios(id),
    registrada_en TEXT NOT NULL,
    correo_enviado INTEGER NOT NULL DEFAULT 0
);

-- HU20: factura del pedido cumplido (una sola por pedido)
CREATE TABLE IF NOT EXISTS facturas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL UNIQUE REFERENCES pedidos(id),
    subtotal INTEGER NOT NULL,
    iva INTEGER NOT NULL,
    total INTEGER NOT NULL,
    generada_por INTEGER NOT NULL REFERENCES usuarios(id),
    generada_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS factura_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    factura_id INTEGER NOT NULL REFERENCES facturas(id),
    producto TEXT NOT NULL,
    cantidad INTEGER NOT NULL,
    valor_unitario INTEGER NOT NULL
);
