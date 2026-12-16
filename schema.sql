-- Base de datos del sistema de seguimiento de pedidos de LR Promo (Sprint 1).
-- Las tablas del Sprint 2 están en schema_sprint2.sql.

DROP TABLE IF EXISTS factura_items;
DROP TABLE IF EXISTS facturas;
DROP TABLE IF EXISTS entregas;
DROP TABLE IF EXISTS remisiones;
DROP TABLE IF EXISTS recogidas;
DROP TABLE IF EXISTS alertas;
DROP TABLE IF EXISTS abastecimientos;
DROP TABLE IF EXISTS correos;
DROP TABLE IF EXISTS historial;
DROP TABLE IF EXISTS fotos_muestra;
DROP TABLE IF EXISTS muestras;
DROP TABLE IF EXISTS aprobaciones;
DROP TABLE IF EXISTS artes;
DROP TABLE IF EXISTS items_pedido;
DROP TABLE IF EXISTS pedidos;
DROP TABLE IF EXISTS clientes;
DROP TABLE IF EXISTS usuarios;

CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario TEXT UNIQUE NOT NULL,
    nombre TEXT NOT NULL,
    clave_hash TEXT NOT NULL,
    -- gerente | aprobador | asistente | calidad | transportador | admin
    rol TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1,
    correo TEXT,
    debe_cambiar_clave INTEGER NOT NULL DEFAULT 0   -- 1 mientras use la clave inicial (HU14)
);

CREATE TABLE clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    nit TEXT UNIQUE NOT NULL
);

CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    numero_oc TEXT NOT NULL,
    contacto_nombre TEXT NOT NULL,
    contacto_telefono TEXT NOT NULL,
    contacto_correo TEXT NOT NULL,
    fecha_entrega TEXT NOT NULL,
    condiciones_pago TEXT NOT NULL,
    tipo_entrega TEXT NOT NULL,          -- Área metropolitana | Nacional
    direccion_entrega TEXT NOT NULL,
    etapa TEXT NOT NULL,
    taller_marcacion TEXT,
    fecha_prometida_marcacion TEXT,
    unidades_recibidas INTEGER,
    unidades_buenas INTEGER,
    unidades_defectuosas INTEGER,
    creado_por INTEGER NOT NULL REFERENCES usuarios(id),
    creado_en TEXT NOT NULL,
    UNIQUE (cliente_id, numero_oc)
);

CREATE TABLE items_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    producto TEXT NOT NULL,
    cantidad INTEGER NOT NULL
);

-- Cada vez que se carga un arte para un pedido se crea una nueva versión
CREATE TABLE artes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    version INTEGER NOT NULL,
    archivo TEXT NOT NULL,               -- nombre del PDF guardado en /uploads
    nombre_original TEXT NOT NULL,
    tecnica TEXT NOT NULL,
    pantone TEXT NOT NULL,
    -- Pendiente de aprobación | 1 de 2 aprobaciones | Aprobado | Rechazado
    estado TEXT NOT NULL,
    motivo_rechazo TEXT,
    reutilizado_de INTEGER REFERENCES artes(id),
    cargado_por INTEGER NOT NULL REFERENCES usuarios(id),
    cargado_en TEXT NOT NULL
);

CREATE TABLE aprobaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    arte_id INTEGER NOT NULL REFERENCES artes(id),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    decision TEXT NOT NULL,              -- Aprobado | Rechazado
    motivo TEXT,
    anulada INTEGER NOT NULL DEFAULT 0,  -- 1 cuando un rechazo anula la aprobación
    fecha TEXT NOT NULL
);

CREATE TABLE muestras (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    -- Pendiente de aprobación de gerencia | Muestra aprobada | Muestra rechazada
    estado TEXT NOT NULL,
    observaciones TEXT,
    motivo_rechazo TEXT,
    registrada_por INTEGER NOT NULL REFERENCES usuarios(id),
    registrada_en TEXT NOT NULL,
    revisada_por INTEGER REFERENCES usuarios(id),
    revisada_en TEXT
);

CREATE TABLE fotos_muestra (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    muestra_id INTEGER NOT NULL REFERENCES muestras(id),
    archivo TEXT NOT NULL
);

-- Trazabilidad: quién hizo qué y cuándo en cada pedido
CREATE TABLE historial (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    accion TEXT NOT NULL,
    fecha TEXT NOT NULL
);
