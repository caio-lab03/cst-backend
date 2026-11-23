"""Rotas da agenda e calendário de encontros educacionais."""
from fastapi import APIRouter, Depends, Query

from app.api.deps import get_repository
from app.db.repository import BaseRepository
from app.schemas.agenda import AgendaMensalResponse

router = APIRouter()


@router.get(
    "",
    response_model=AgendaMensalResponse,
    summary="Listar Eventos da Agenda Mensal",
    description="Retorna os eventos, aulas síncronas, mentorias e provas agendadas no mês e ano selecionados.",
)
def listar_agenda_mensal(
    mes: int = Query(..., ge=1, le=12, description="Mês de referência (1 a 12)", examples=[10]),
    ano: int = Query(..., ge=2000, description="Ano de referência (ex: 2026)", examples=[2026]),
    repo: BaseRepository = Depends(get_repository),
) -> AgendaMensalResponse:
    eventos = repo.get_eventos_agenda(mes=mes, ano=ano)
    return AgendaMensalResponse(
        mes=mes,
        ano=ano,
        eventos=eventos,
    )
