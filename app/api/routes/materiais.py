"""Rotas de consulta a materiais didáticos e conteúdos complementares."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query

from app.api.deps import get_repository
from app.db.repository import BaseRepository
from app.schemas.materiais import MaterialResponse, TipoMaterial

router = APIRouter()


@router.get(
    "",
    response_model=List[MaterialResponse],
    summary="Listar Materiais Didáticos",
    description="Lista os materiais didáticos com suporte a busca textual por título e filtragem por tipo (guia, video ou atividade).",
)
def listar_materiais(
    busca: Optional[str] = Query(
        default=None,
        description="Termo para busca textual no título do material",
        examples=["Hipertensão"],
    ),
    tipo: Optional[TipoMaterial] = Query(
        default=None,
        description="Filtro pelo tipo do recurso educacional (guia, video ou atividade)",
    ),
    repo: BaseRepository = Depends(get_repository),
) -> List[MaterialResponse]:
    return repo.get_materiais(busca=busca, tipo=tipo)
