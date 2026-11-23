"""Rotas para consulta e atualização do perfil do usuário autenticado."""
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, get_repository
from app.db.repository import BaseRepository, _clean_cpf
from app.schemas.usuarios import (
    PerfilUpdateRequest,
    PerfilUsuario,
    UsuarioResponse,
)

router = APIRouter()


@router.get(
    "",
    response_model=UsuarioResponse,
    summary="Consultar Perfil do Usuário Autenticado",
    description="Retorna os dados completos de cadastro e vínculos hierárquicos do usuário logado.",
)
def obter_perfil(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> UsuarioResponse:
    return UsuarioResponse(**current_user)


@router.patch(
    "",
    response_model=UsuarioResponse,
    summary="Atualizar Perfil do Usuário",
    description=(
        "Permite ao usuário atualizar seus dados de contato e credenciais (telefone, senha e complementares). "
        "Apenas usuários com perfil de Gestor possuem autorização para alterar Nome e CPF."
    ),
)
def atualizar_perfil(
    dados: PerfilUpdateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> UsuarioResponse:
    user_perfil = current_user.get("perfil")
    perfil_str = user_perfil.value if hasattr(user_perfil, "value") else str(user_perfil).lower()
    if "." in perfil_str:
        perfil_str = perfil_str.split(".")[-1]
    is_gestor = perfil_str == PerfilUsuario.GESTOR.value


    # Validação de alteração restrita de Nome e CPF
    if (dados.nome is not None and dados.nome != current_user["nome"]) or (
        dados.cpf is not None and _clean_cpf(dados.cpf) != current_user["cpf"]
    ):
        if not is_gestor:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Apenas usuários com perfil de Gestor têm permissão para alterar Nome e CPF cadastrados.",
            )

    update_dict = dados.model_dump(exclude_unset=True)
    atualizado = repo.update_usuario_perfil(current_user["id"], update_dict)
    if not atualizado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")

    return UsuarioResponse(**atualizado)
