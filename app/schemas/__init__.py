"""Exportação centralizada dos schemas e contratos Pydantic."""
from app.schemas.agenda import AgendaMensalResponse, EventoAgenda
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    UsuarioRegistroRequest,
    UsuarioResponse,
)
from app.schemas.avaliacoes import (
    CertificadoResponse,
    HistoricoAvaliacoesResponse,
    SubmissaoAvaliacaoRequest,
    SubmissaoAvaliacaoResponse,
    TentativaResponse,
)
from app.schemas.dashboard import DashboardResponse, EncontroResumo, ModuloResumo
from app.schemas.materiais import MaterialResponse, TipoMaterial

from app.schemas.usuarios import (
    CadastroViaConviteRequest,
    ConviteCriarRequest,
    ConviteItemImportacao,
    ConviteResponse,
    DecisaoUsuarioRequest,
    EscolaridadeEnum,
    EsqueciSenhaRequest,
    ImportarConvitesRequest,
    ImportarConvitesResponse,
    PerfilUpdateRequest,
    PerfilUsuario,
    RedefinirSenhaRequest,
    StatusConvite,
    StatusUsuario,
    ValidacaoConviteResponse,
)

__all__ = [
    # Auth
    "TokenResponse",
    "LoginRequest",
    "UsuarioRegistroRequest",
    "UsuarioResponse",
    "PerfilUsuario",
    "StatusUsuario",
    "EscolaridadeEnum",
    "StatusConvite",
    "ConviteCriarRequest",
    "ConviteResponse",
    "ConviteItemImportacao",
    "ImportarConvitesRequest",
    "ImportarConvitesResponse",
    "ValidacaoConviteResponse",
    "CadastroViaConviteRequest",
    "EsqueciSenhaRequest",
    "RedefinirSenhaRequest",
    "DecisaoUsuarioRequest",
    "PerfilUpdateRequest",
    # Dashboard
    "ModuloResumo",
    "EncontroResumo",
    "DashboardResponse",
    # Agenda
    "EventoAgenda",
    "AgendaMensalResponse",
    # Materiais
    "TipoMaterial",
    "MaterialResponse",
    # Avaliações & Certificados
    "SubmissaoAvaliacaoRequest",
    "SubmissaoAvaliacaoResponse",
    "CertificadoResponse",
    "TentativaResponse",
    "HistoricoAvaliacoesResponse",
]

