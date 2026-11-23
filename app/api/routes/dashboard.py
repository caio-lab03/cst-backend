"""Rotas da tela inicial e dashboard do aluno."""
from typing import Any, Dict, List
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user_optional, get_repository
from app.db.repository import BaseRepository
from app.schemas.dashboard import DashboardResponse, ModuloResumo

router = APIRouter()


@router.get(
    "",
    response_model=DashboardResponse,
    summary="Resumo do Dashboard",
    description="Retorna os indicadores consolidados do aluno: módulo em andamento, próximo encontro agendado, progresso geral e pendências.",
)
def obter_dashboard(
    current_user: Dict[str, Any] = Depends(get_current_user_optional),
    repo: BaseRepository = Depends(get_repository),
) -> DashboardResponse:
    return repo.get_dashboard(cpf=current_user["cpf"])


@router.get(
    "/modulos",
    response_model=List[ModuloResumo],
    summary="Listar Módulos da Trilha Formativa",
    description="Retorna todos os módulos da trilha formativa com o percentual de progresso do aluno em cada um.",
)
def listar_modulos(
    current_user: Dict[str, Any] = Depends(get_current_user_optional),
    repo: BaseRepository = Depends(get_repository),
) -> List[ModuloResumo]:
    return repo.get_modulos(cpf=current_user["cpf"])
