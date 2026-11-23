from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ModuloResumo(BaseModel):
    """Resumo simplificado de um módulo educacional."""

    id: int = Field(..., description="Identificador único do módulo")
    titulo: str = Field(..., description="Título do módulo")
    progresso_percentual: int = Field(..., ge=0, le=100, description="Percentual de conclusão do módulo (0-100)")


class EncontroResumo(BaseModel):
    """Resumo de um encontro ou aula agendada."""

    id: int = Field(..., description="Identificador único do encontro")
    titulo: str = Field(..., description="Título do encontro ou aula")
    data_hora: datetime = Field(..., description="Data e hora agendada para o encontro")
    link_acesso: Optional[str] = Field(default=None, description="Link de acesso para a transmissão/sala virtual")


class DashboardResponse(BaseModel):
    """Contrato da resposta consolidada para a tela inicial / dashboard."""

    modulo_em_andamento: Optional[ModuloResumo] = Field(default=None, description="Módulo educacional que está sendo cursado")
    proximo_encontro: Optional[EncontroResumo] = Field(default=None, description="Próximo encontro agendado")
    progresso_geral_percentual: int = Field(..., ge=0, le=100, description="Progresso geral do aluno no curso (0-100)")
    total_pendencias: int = Field(..., ge=0, description="Quantidade total de atividades ou pendências")
    materiais_recentes: List[Dict[str, Any]] = Field(default_factory=list, description="Lista de materiais didáticos recentemente acessados ou disponibilizados")
