"""Injeção de dependências do FastAPI.

Fornece instâncias desacopladas do repositório e serviços de autenticação.
Quando o banco de dados PostgreSQL/Supabase for entregue, apenas a função
get_repository precisará ser alterada, mantendo as rotas intactas.
"""
from typing import Any, Dict, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.repository import BaseRepository, in_memory_repository, postgres_repository

# Esquema de autenticação OAuth2 com Bearer Token
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login",
    auto_error=False,
)


def get_repository() -> BaseRepository:
    """Provedor de dependência para a camada de repositório de dados.

    USE_MOCK_REPOSITORY=true no .env troca para o mock em memória (útil para
    testar localmente sem acesso de rede ao Postgres). Padrão: PostgresRepository
    (Supabase). test_api.py sempre sobrescreve via app.dependency_overrides.
    """
    return in_memory_repository if settings.USE_MOCK_REPOSITORY else postgres_repository


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    repo: BaseRepository = Depends(get_repository),
) -> Dict[str, Any]:
    """Valida o token JWT e retorna o usuário autenticado atual.

    Lança HTTP 401 caso o token não seja fornecido ou seja inválido.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais inválidas ou token expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    email = payload.get("sub")
    if not email:
        raise credentials_exception

    user = repo.get_user_by_email(str(email))
    if user is None:
        raise credentials_exception

    return user


def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme),
    repo: BaseRepository = Depends(get_repository),
) -> Dict[str, Any]:
    """Retorna o usuário autenticado se o token for fornecido.

    Caso o token não seja fornecido, retorna automaticamente o usuário de teste
    padrão (CPF 12345678900) para viabilizar testes instantâneos no Swagger UI
    sem fricção de login prévio.
    """
    if token:
        payload = decode_access_token(token)
        if payload and (email := payload.get("sub")):
            user = repo.get_user_by_email(str(email))
            if user:
                return user

    # Fallback para o usuário de teste padrão
    default_user = repo.get_user_by_email("carlos.silva@saude.gov.br")
    if default_user:
        return default_user

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Usuário padrão não encontrado no repositório.",
    )


def require_roles(allowed_roles: list) -> Any:
    """Verificador de autorização baseado em perfis (RBAC)."""
    def role_checker(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        user_role = current_user.get("perfil")
        # Converte para string/enum compatível
        role_vals = [r.value if hasattr(r, "value") else str(r) for r in allowed_roles]
        user_val = user_role.value if hasattr(user_role, "value") else str(user_role)
        if user_val not in role_vals and user_val != "gestor":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acesso negado: o perfil '{user_val}' não possui permissão para esta funcionalidade.",
            )
        return current_user

    return role_checker

