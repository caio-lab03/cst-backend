"""Schema em SQLAlchemy Core — espelha migrations/0001_schema.sql.

Core (não ORM completo) porque toda a camada de repositório já trabalha com
dict puro (ver BaseRepository/InMemoryMockRepository) — Table + select()
devolve linhas via `.mappings()` como dict, sem precisar reescrever
routes/ ou services/ para um modelo de objetos novo.
"""
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    func,
)

from app.core.config import settings

metadata = MetaData()

usuarios = Table(
    "usuarios",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("cpf", String(11), nullable=False, unique=True),
    Column("nome", String(120), nullable=False),
    Column("email", String(255), nullable=False, unique=True),
    Column("senha_hash", String(255), nullable=False),
    Column("perfil", String(20), nullable=False),
    Column("etapa_instrutor", String(20), nullable=True),
    Column("status", String(20), nullable=False, server_default="pendente"),
    Column("curso_id", Integer, nullable=True),
    Column("responsavel_id", BigInteger, ForeignKey("usuarios.id"), nullable=True),
    Column("telefone", String(20), nullable=True),
    Column("data_nascimento", Date, nullable=True),
    Column("instituicao", String(255), nullable=True),
    Column("formacao", String(255), nullable=True),
    Column("municipio_uf", String(100), nullable=True),
    Column("estado", String(2), nullable=True),
    Column("tempo_graduacao_anos", Integer, nullable=True),
    Column("tempo_experiencia_infantil_anos", Integer, nullable=True),
    Column("escolaridade", String(20), nullable=True),
    Column("qual_graduacao", String(255), nullable=True),
    Column("aceitou_termo_lgpd", Boolean, nullable=False, server_default="false"),
    Column("profissao", String(255), nullable=True),
    Column("criado_em", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint(
        "perfil IN ('gestor','coordenador','secretario','supervisor','instrutor','facilitador')",
        name="usuarios_perfil_check",
    ),
    CheckConstraint("etapa_instrutor IN ('formacao','formador')", name="usuarios_etapa_instrutor_check"),
    CheckConstraint("status IN ('pendente','ativo','recusado','desativado')", name="usuarios_status_check"),
)

modulos = Table(
    "modulos",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("titulo", String(255), nullable=False),
    Column("descricao", Text, nullable=True),
    Column("carga_horaria_horas", Integer, nullable=True),
    Column("ordem", Integer, nullable=True),
    Column("conclui_trilha", Boolean, nullable=False, server_default="false"),
)

progresso_usuario_modulo = Table(
    "progresso_usuario_modulo",
    metadata,
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True),
    Column("modulo_id", Integer, ForeignKey("modulos.id", ondelete="CASCADE"), primary_key=True),
    Column("percentual", Integer, nullable=False, server_default="0"),
)

convites = Table(
    "convites",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("token", String(64), nullable=False, unique=True),
    Column("nome", String(120), nullable=False),
    Column("email", String(255), nullable=False),
    Column("cpf", String(11), nullable=False),
    Column("perfil", String(20), nullable=False),
    Column("curso_id", Integer, nullable=True),
    Column("responsavel_id", BigInteger, ForeignKey("usuarios.id"), nullable=True),
    Column("criado_por_id", BigInteger, ForeignKey("usuarios.id"), nullable=True),
    Column("estado", String(2), nullable=True),
    Column("status", String(20), nullable=False, server_default="enviado"),
    Column("criado_em", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("expira_em", DateTime(timezone=True), nullable=False),
    CheckConstraint("perfil IN ('instrutor','facilitador')", name="convites_perfil_check"),
    CheckConstraint(
        "status IN ('enviado','aberto','usado','expirado','cancelado')", name="convites_status_check"
    ),
)

password_reset_tokens = Table(
    "password_reset_tokens",
    metadata,
    Column("token", String(128), primary_key=True),
    Column("email", String(255), nullable=False),
    Column("expira_em", DateTime(timezone=True), nullable=False),
    Column("usado", Boolean, nullable=False, server_default="false"),
)

eventos_agenda = Table(
    "eventos_agenda",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("titulo", String(255), nullable=False),
    Column("descricao", Text, nullable=True),
    Column("data_inicio", DateTime(timezone=True), nullable=False),
    Column("data_fim", DateTime(timezone=True), nullable=False),
    Column("tipo", String(50), nullable=False),
    Column("link_acesso", Text, nullable=True),
)

materiais = Table(
    "materiais",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("titulo", String(255), nullable=False),
    Column("tipo", String(20), nullable=False),
    Column("url_acesso", Text, nullable=False),
    Column("data_publicacao", DateTime(timezone=True), nullable=False),
    Column("modulo_associado_id", Integer, ForeignKey("modulos.id"), nullable=True),
    CheckConstraint("tipo IN ('guia','video','atividade')", name="materiais_tipo_check"),
)

tentativas = Table(
    "tentativas",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
    Column("modulo_id", Integer, ForeignKey("modulos.id"), nullable=False),
    Column("numero", Integer, nullable=False),
    Column("nota", Numeric(5, 1), nullable=False),
    Column("aprovado", Boolean, nullable=False),
    Column("data_hora", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("usuario_id", "modulo_id", "numero", name="tentativas_usuario_modulo_numero_key"),
)

certificados = Table(
    "certificados",
    metadata,
    Column("codigo_validacao", String(32), primary_key=True),
    Column("titulo", String(255), nullable=False),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("data_emissao", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("data_validade", DateTime(timezone=True), nullable=False),
    Column("valido_por_meses", Integer, nullable=False, server_default="24"),
)

solicitacoes_certificacao = Table(
    "solicitacoes_certificacao",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("responsavel_id", BigInteger, ForeignKey("usuarios.id"), nullable=True),
    Column("modulo_id", Integer, ForeignKey("modulos.id"), nullable=False),
    Column("nota", Numeric(5, 1), nullable=False),
    Column("status", String(20), nullable=False, server_default="aguardando_aprovacao"),
    Column("criado_em", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("decidido_por_id", BigInteger, ForeignKey("usuarios.id"), nullable=True),
    Column("decidido_em", DateTime(timezone=True), nullable=True),
    Column("codigo_validacao", String(32), ForeignKey("certificados.codigo_validacao"), nullable=True),
    CheckConstraint(
        "status IN ('aguardando_aprovacao','aguardando_validacao','emitido','recusado')",
        name="solicitacoes_certificacao_status_check",
    ),
)

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},  # falha rápido em vez de travar a rota se a rede/porta estiver bloqueada
)
