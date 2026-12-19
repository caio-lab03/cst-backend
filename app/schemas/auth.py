from datetime import datetime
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
    "UsuarioResponse",
    "PerfilUsuario",
    "StatusUsuario",
    "EscolaridadeEnum",
    "StatusConvite",
    "EsqueciSenhaRequest",
    "RedefinirSenhaRequest",
]


