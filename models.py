from flask_sqlalchemy import SQLAlchemy
from datetime import datetime,timedelta
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import pytz
from sqlalchemy import event


db = SQLAlchemy()

usuario_lotizaciones = db.Table(
    "usuario_lotizaciones",
    db.Column("usuario_id", db.Integer,
              db.ForeignKey("usuarios.id", ondelete="CASCADE"),
              primary_key=True),
    db.Column("lotizacion_id", db.Integer,
              db.ForeignKey("lotizaciones.id", ondelete="CASCADE"),
              primary_key=True))



# ---------------- CLIENTE ----------------
class Cliente(db.Model):
    __tablename__ = "clientes"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100), nullable=False)
    dni = db.Column(db.String(20), unique=True, nullable=False)
    telefono = db.Column(db.String(20))
    correo = db.Column(db.String(150)) 
    estado_civil = db.Column(db.String(50), default="No registrada")
    ocupacion = db.Column(db.String(100), default="No registrada")
    ciudad = db.Column(db.String(50))
    provincia = db.Column(db.String(100), nullable=True)
    departamento = db.Column(db.String(100), nullable=True)
    direccion = db.Column(db.String(200))
    dni_frontal = db.Column(db.String(200), nullable=True)
    dni_reverso = db.Column(db.String(200), nullable=True)
    

    # Relación con compras y separaciones
    compras = db.relationship("Compra", backref="cliente", lazy=True, cascade="all, delete-orphan")
    separaciones = db.relationship("Separacion", backref="cliente", lazy=True, cascade="all, delete-orphan")
    historial = db.relationship("Historial", backref="cliente", lazy=True, cascade="all, delete-orphan")


# ---------------- LOTE ----------------
class Lote(db.Model):
    __tablename__ = "lotes"

    id = db.Column(db.Integer, primary_key=True)
    manzana = db.Column(db.String(10), nullable=False)
    numero  = db.Column(db.String(10), nullable=False)
    area    = db.Column(db.Float, nullable=False)
    estado  = db.Column(db.String(20), nullable=False, default="disponible")
    lindero_frente = db.Column(db.Text, nullable=True)
    lindero_derecha = db.Column(db.Text, nullable=True)
    lindero_izquierda = db.Column(db.Text, nullable=True)
    lindero_fondo = db.Column(db.Text, nullable=True)
    perimetro = db.Column(db.Float, nullable=True)

    # (tus relaciones existentes)
    compra        = db.relationship("Compra", backref="lote", uselist=False)
    separaciones  = db.relationship("Separacion", backref="lote", lazy=True, cascade="all, delete-orphan")
    historial     = db.relationship("Historial", backref="lote", lazy=True, cascade="all, delete-orphan")
    vouchers = db.relationship("Voucher", back_populates="lote", lazy=True)

    lotizacion_id = db.Column(db.Integer, db.ForeignKey("lotizaciones.id"), nullable=False)

    # ✅ NUEVO: el par (lotizacion_id, manzana, numero) debe ser único
    __table_args__ = (
        db.UniqueConstraint("lotizacion_id", "manzana", "numero",
                            name="uq_lote_lotizacion_manzana_numero"),
    )

# ---------------- COMPRA ----------------
def hora_local_peru():
    return datetime.utcnow() - timedelta(hours=5)

def hora_lima():
    return datetime.now(pytz.timezone("America/Lima"))

class Compra(db.Model):
    __tablename__ = "compras"

    
    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=False)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"))  # 👈 Nuevo campo

    forma_pago = db.Column(db.String(20), nullable=False)  # contado o credito
    precio = db.Column(db.Float, nullable=False)
    inicial = db.Column(db.Float, default=0)
    cuotas_total = db.Column(db.Integer, default=0)
    cuota_monto = db.Column(db.Float, default=0)
    fecha_compra = db.Column(db.DateTime, default=hora_local_peru)
    boucher_inicial = db.Column(db.String(200))
    anulada = db.Column(db.Boolean, default=False)
    interes = db.Column(db.Float, default=0)  # porcentaje de interés aplicado al crédito
    acta_entrega = db.Column(db.String(200), nullable=True)   # ruta archivo PDF/JPG
    entregado = db.Column(db.Boolean, default=False)   
    comentario = db.Column(db.Text)
    escritura = db.Column(db.String(200))
    otros_documentos = db.Column(db.Text)
    cancelado = db.Column(db.Boolean, default=False)
    fecha_cancelacion = db.Column(db.DateTime)
      

    # Relación con cuotas y pagos
    cuotas = db.relationship("Cuota", backref="compra", lazy=True, cascade="all, delete-orphan")
    pagos = db.relationship("Pago", backref="compra", lazy=True, cascade="all, delete-orphan")
    usuario = db.relationship("Usuario", backref="compras") 

    def verificar_cancelacion(self):
        """
        Verifica si la compra está completamente pagada y actualiza el estado
        """
        if self.forma_pago == "contado":
            # Al contado siempre está cancelado desde el inicio
            self.cancelado = True
            if not self.fecha_cancelacion:
                self.fecha_cancelacion = self.fecha_compra
            return True
        
        elif self.forma_pago == "credito":
            # Verificar si todas las cuotas están pagadas
            if self.cuotas_total > 0:
                cuotas_pagadas = sum(1 for cuota in self.cuotas if cuota.pagada)
                if cuotas_pagadas == self.cuotas_total:
                    self.cancelado = True
                    if not self.fecha_cancelacion:
                        from datetime import datetime
                        import pytz
                        lima = pytz.timezone("America/Lima")
                        self.fecha_cancelacion = datetime.now(lima)
                    return True
                else:
                    self.cancelado = False
                    return False
        
        return False


# ---------------- CUOTA ----------------
class Cuota(db.Model):
    __tablename__ = "cuotas"

    id = db.Column(db.Integer, primary_key=True)
    compra_id = db.Column(db.Integer, db.ForeignKey("compras.id"), nullable=False)

    numero = db.Column(db.Integer, nullable=False)
    monto = db.Column(db.Float, nullable=False)
    fecha_vencimiento = db.Column(db.DateTime, nullable=False)

    pagada = db.Column(db.Boolean, default=False)
    pago_id = db.Column(db.Integer, db.ForeignKey("pagos.id"), nullable=True)


# ---------------- PAGO ----------------
class Pago(db.Model):
    __tablename__ = "pagos"

    id = db.Column(db.Integer, primary_key=True)
    compra_id = db.Column(db.Integer, db.ForeignKey("compras.id"), nullable=False)

    monto = db.Column(db.Float, nullable=False)
    fecha_pago = db.Column(db.DateTime, default=datetime.utcnow)
    boucher = db.Column(db.String(200))

    # Relación inversa con cuotas (1 cuota → 1 pago)
    cuota = db.relationship("Cuota", backref="pago", uselist=False)


# ---------------- SEPARACIÓN ----------------
class Separacion(db.Model):
    __tablename__ = "separaciones"

    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=False)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"))  # 👈 Nuevo campo
    usuario = db.relationship("Usuario")  # Para acceder al objeto User

    monto = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    boucher = db.Column(db.String(200))
    activa = db.Column(db.Boolean, default=True)

class ActividadUsuario(db.Model):
    __tablename__ = "actividad_usuario"

    id = db.Column(db.BigInteger, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    fecha = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    proyecto = db.Column(db.String(200))
    detalle = db.Column(db.Text, nullable=False)

    __table_args__ = (
        db.Index("actividad_usuario_reciente_idx", usuario_id, id.desc()),
    )

# ---------------- HISTORIAL ----------------
class Historial(db.Model):
    __tablename__ = "historial"

    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=False)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"), nullable=False)

    tipo = db.Column(db.String(50), nullable=False)
    detalle = db.Column(db.String(200))
    datos_operacion = db.Column(db.JSON, nullable=True)
    fecha = db.Column(db.DateTime, default=lambda: datetime.now(pytz.timezone("America/Lima")))

class Lotizacion(db.Model):
    __tablename__ = "lotizaciones"
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False, unique=True)
    distrito = db.Column(db.String(100), nullable=True)
    provincia = db.Column(db.String(100), nullable=True)
    departamento = db.Column(db.String(100), nullable=True)
    acta_empresa = db.Column(db.String(200), nullable=True)
    acta_ruc = db.Column(db.String(11), nullable=True)
    acta_domicilio = db.Column(db.String(250), nullable=True)
    acta_representante = db.Column(db.String(200), nullable=True)
    acta_cargo = db.Column(db.String(100), nullable=True)
    acta_dni_representante = db.Column(db.String(8), nullable=True)
    acta_logo = db.Column(db.LargeBinary, nullable=True)
    acta_membrete = db.Column(db.LargeBinary, nullable=True)
    acta_margenes = db.Column(db.JSON, nullable=True)
     # Configuración del plano de la lotización
    plano_imagen = db.Column(db.LargeBinary, nullable=True)
    plano_pdf = db.Column(db.LargeBinary, nullable=True)
    plano_config = db.Column(db.JSON, nullable=True)
    plano_nombre = db.Column(db.String(200), nullable=True)

    lotes = db.relationship("Lote", backref="lotizacion", lazy=True)

class Voucher(db.Model):
    __tablename__ = "vouchers"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    banco = db.Column(db.String(100), nullable=False)
    nombres = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100), nullable=False)
    monto = db.Column(db.Float, nullable=False)
    proyecto = db.Column(db.String(100))
    fecha_registro = db.Column(db.DateTime, default=lambda: datetime.now(pytz.timezone("America/Lima")))
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"))
    lotizacion_id = db.Column(db.Integer, db.ForeignKey("lotizaciones.id"))
    tipo_pago = db.Column(db.String(20))
    numero_cuota = db.Column(db.Integer, nullable=True)

    # Relación con usuario que registró el voucher
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)
    usuario = db.relationship("Usuario", backref="vouchers")
    lote = db.relationship("Lote", back_populates="vouchers")



@event.listens_for(Voucher, 'before_insert')
@event.listens_for(Voucher, 'before_update')
def sincronizar_proyecto(mapper, connection, target):
    if target.lote_id:
        lote = db.session.query(Lote).filter_by(id=target.lote_id).first()
        if lote:
            target.lotizacion_id = lote.lotizacion_id
            if lote.lotizacion:
                target.proyecto = lote.lotizacion.nombre






class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.String(20), nullable=False, default="user")
    activo = db.Column(db.Boolean, default=True)
    ultimo_login = db.Column(db.DateTime, nullable=True)
    novedades_version_vista = db.Column(db.String(40), nullable=True)
    lotizaciones = db.relationship(
    "Lotizacion",
    secondary=usuario_lotizaciones,
    backref=db.backref("usuarios_autorizados", lazy="dynamic"),
    lazy="select")


    def set_password(self, password):
        """Encripta y guarda la contraseña"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Valida la contraseña ingresada contra la encriptada"""
        return check_password_hash(self.password_hash, password)
    
    def puede_acceder_lotizacion(self, lotizacion_id):
        """Valida si el usuario puede entrar a una lotización."""
        if self.rol == "superadmin":
            return True

        try:
            lotizacion_id = int(lotizacion_id)
        except (TypeError, ValueError):
            return False

        return any(
            lot.id == lotizacion_id
            for lot in self.lotizaciones
        )
    

# ---------------- DOCUMENTO ----------------
class Documento(db.Model):
    __tablename__ = "documentos"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    ruta = db.Column(db.String(500), nullable=False)
    tipo = db.Column(db.String(50))
    fecha_subida = db.Column(db.DateTime, default=lambda: datetime.now(pytz.timezone("America/Lima")))

    lotizacion_id = db.Column(db.Integer, db.ForeignKey("lotizaciones.id"), nullable=True)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"), nullable=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)
    proyecto_archivo_id = db.Column(db.Integer,db.ForeignKey("proyectos_archivo.id"),nullable=True,index=True)
    nombre_cliente_libre = db.Column(db.String(200),nullable=True)

    lotizacion = db.relationship("Lotizacion", backref="documentos")
    lote = db.relationship("Lote", backref="documentos")
    cliente = db.relationship("Cliente", backref="documentos")
    usuario = db.relationship("Usuario", backref="documentos")
    proyecto_archivo = db.relationship("ProyectoArchivo",back_populates="documentos")


class ProyectoArchivo(db.Model):
    __tablename__ = "proyectos_archivo"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), unique=True, nullable=False)
    ubicacion = db.Column(db.String(200))
    descripcion = db.Column(db.Text)
    fecha_creacion = db.Column(db.DateTime, default=hora_local_peru, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)

    usuario = db.relationship("Usuario")
    documentos = db.relationship("Documento", back_populates="proyecto_archivo")
    

# ---------------- TRANSFERENCIAS DE TITULAR ----------------
class TransferenciaTitular(db.Model):
    __tablename__ = "transferencias_titular"

    id = db.Column(db.Integer, primary_key=True)

    compra_id = db.Column(
        db.Integer,
        db.ForeignKey("compras.id", ondelete="SET NULL"),
        nullable=True
    )

    lote_id = db.Column(
        db.Integer,
        db.ForeignKey("lotes.id", ondelete="RESTRICT"),
        nullable=False
    )

    cliente_anterior_id = db.Column(
        db.Integer,
        db.ForeignKey("clientes.id", ondelete="RESTRICT"),
        nullable=False
    )

    cliente_nuevo_id = db.Column(
        db.Integer,
        db.ForeignKey("clientes.id", ondelete="RESTRICT"),
        nullable=False
    )

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True
    )

    fecha = db.Column(
        db.DateTime,
        nullable=False,
        default=hora_local_peru
    )

    motivo = db.Column(db.Text, nullable=False)

    # Copias de los datos al momento de la transferencia.
    datos_cliente_anterior = db.Column(
        db.JSON,
        nullable=False,
        default=dict,
        server_default=db.text("'{}'")
    )

    datos_cliente_nuevo = db.Column(
        db.JSON,
        nullable=False,
        default=dict,
        server_default=db.text("'{}'")
    )

    datos_compra = db.Column(
        db.JSON,
        nullable=False,
        default=dict,
        server_default=db.text("'{}'")
    )

    compra = db.relationship(
        "Compra",
        foreign_keys=[compra_id]
    )

    lote = db.relationship(
        "Lote",
        foreign_keys=[lote_id]
    )

    cliente_anterior = db.relationship(
        "Cliente",
        foreign_keys=[cliente_anterior_id]
    )

    cliente_nuevo = db.relationship(
        "Cliente",
        foreign_keys=[cliente_nuevo_id]
    )

    usuario = db.relationship(
        "Usuario",
        foreign_keys=[usuario_id]
    )

    __table_args__ = (
        db.CheckConstraint(
            "cliente_anterior_id <> cliente_nuevo_id",
            name="ck_transferencia_titulares_distintos"
        ),
        db.CheckConstraint(
            "length(trim(motivo)) > 0",
            name="ck_transferencia_motivo"
        ),
        db.Index(
            "ix_transferencia_lote_fecha",
            "lote_id",
            "fecha",
            "id"
        ),
        db.Index(
            "ix_transferencia_cliente_anterior",
            "cliente_anterior_id"
        ),
        db.Index(
            "ix_transferencia_cliente_nuevo",
            "cliente_nuevo_id"
        ),
        db.Index(
            "ix_transferencia_compra",
            "compra_id"
        ),
    )
    