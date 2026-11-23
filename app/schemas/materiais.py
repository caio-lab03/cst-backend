from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class TipoMaterial(str, Enum):
    """Tipos de materiais educacionais suportados na plataforma."""

    GUIA = "guia"
    VIDEO = "video"
    ATIVIDADE = "atividade"


class MaterialResponse(BaseModel):
    """Contrato de resposta para exibição de materiais didáticos."""

    id: int = Field(..., description="Identificador único do material")
    titulo: str = Field(..., description="Título do material didático")
    tipo: TipoMaterial = Field(..., description="Tipo do material (guia, video ou atividade)")
    url_acesso: str = Field(..., description="URL de acesso ou download do material")
    data_publicacao: datetime = Field(..., description="Data e hora de publicação do material")
    modulo_associado_id: Optional[int] = Field(default=None, description="Identificador do módulo relacionado, se houver")
