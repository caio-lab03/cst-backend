from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class EventoAgenda(BaseModel):
    """Contrato representando um evento no calendário/agenda do aluno."""

    id: int = Field(..., description="Identificador único do evento")
    titulo: str = Field(..., description="Título do evento")
    descricao: Optional[str] = Field(default=None, description="Descrição detalhada do evento")
    data_inicio: datetime = Field(..., description="Data e hora de início do evento")
    data_fim: datetime = Field(..., description="Data e hora de término do evento")
    tipo: str = Field(..., description="Tipo ou categoria do evento (ex: aula, mentoria, prova, entrega)")


class AgendaMensalResponse(BaseModel):
    """Contrato de resposta da visualização de agenda mensal."""

    mes: int = Field(..., ge=1, le=12, description="Mês de referência (1-12)")
    ano: int = Field(..., ge=2000, description="Ano de referência")
    eventos: List[EventoAgenda] = Field(default_factory=list, description="Lista de eventos agendados para o mês")
