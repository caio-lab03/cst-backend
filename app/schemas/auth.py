from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class TokenResponse(BaseModel):
    """Contrato de resposta para autenticação com token JWT."""

    access_token: str = Field(..., description="Token de acesso JWT")
    token_type: str = Field(default="bearer", description="Tipo do token (ex: bearer)")


class LoginRequest(BaseModel):
    """Contrato de requisição de login por e-mail e senha."""

    email: str = Field(
        ...,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        description="E-mail cadastrado do usuário",
        examples=["carlos.silva@saude.gov.br"],
    )
    senha: str = Field(
        ...,
        min_length=6,
        description="Senha de acesso do usuário",
    )


class UsuarioRegistroRequest(BaseModel):
    """Contrato de requisição para cadastro de novo usuário."""

    cpf: str = Field(
        ...,
        min_length=11,
        max_length=14,
        description="CPF do usuário (com ou sem pontuação)",
        examples=["12345678900"],
    )
    nome: str = Field(
        ...,
        min_length=2,
        max_length=120,
        description="Nome completo do profissional de saúde",
        examples=["Ana Clara Souza"],
    )
    email: str = Field(
        ...,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        description="Endereço de e-mail institucional ou pessoal",
        examples=["ana.souza@saude.gov.br"],
    )
    senha: str = Field(
        ...,
        min_length=6,
        description="Senha de acesso (mínimo de 6 caracteres)",
        examples=["SenhaForte#2026"],
    )
    profissao: Optional[str] = Field(
        default="Profissional de Saúde",
        description="Profissão ou especialidade do usuário",
        examples=["Enfermeira da Família", "Médico Generalista"],
    )


from app.schemas.usuarios import (
    EscolaridadeEnum,
    EsqueciSenhaRequest,
    PerfilUsuario,
    RedefinirSenhaRequest,
    StatusConvite,
    StatusUsuario,
    UsuarioResponse,
)

__all__ = [
    "TokenResponse",
    "LoginRequest",
    "UsuarioRegistroRequest",
    "UsuarioResponse",
    "PerfilUsuario",
    "StatusUsuario",
    "EscolaridadeEnum",
    "StatusConvite",
    "EsqueciSenhaRequest",
    "RedefinirSenhaRequest",
]


