from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class StatusCertificacao(str, Enum):
    """Ciclo de vida da solicitação de certificação em 2 instâncias (projeto-isd.md)."""

    AGUARDANDO_APROVACAO = "aguardando_aprovacao"  # aguarda o formador direto (Instrutor/Supervisor)
    AGUARDANDO_VALIDACAO = "aguardando_validacao"  # aprovado pelo formador, aguarda a Coordenação
    EMITIDO = "emitido"  # validado pela Coordenação — certificado real emitido
    RECUSADO = "recusado"


class SubmissaoAvaliacaoRequest(BaseModel):
    """Contrato de entrada para submissão de respostas e avaliação de um módulo."""

    nota: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Nota obtida na avaliação (0 a 100). Se omitida, calculada com base nas respostas submetidas.",
        examples=[85.0],
    )
    respostas: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Dicionário opcional contendo as respostas às questões do módulo (ex: {'q1': 'A', 'q2': 'C'})",
        examples=[{"q1": "A", "q2": "C", "q3": "B"}],
    )


class CertificadoResponse(BaseModel):
    """Contrato de resposta para certificado de conclusão emitido."""

    codigo_validacao: str = Field(..., description="Código hash único e verificável do certificado (SHA-256)")
    titulo: str = Field(..., description="Título da certificação emitida")
    aluno_cpf: str = Field(..., description="CPF do aluno certificado")
    aluno_nome: str = Field(..., description="Nome do aluno certificado")
    data_emissao: datetime = Field(..., description="Data e hora da emissão")
    data_validade: datetime = Field(..., description="Data limite de validade do certificado (24 meses)")
    valido_por_meses: int = Field(default=24, description="Validade expressa em meses")
    link_autenticidade: str = Field(..., description="URL para consulta pública da autenticidade do certificado")


class TentativaResponse(BaseModel):
    """Resumo de uma tentativa de avaliação registrada."""

    numero: int = Field(..., description="Número ordinal da tentativa (1 a 3)")
    nota: float = Field(..., description="Nota alcançada")
    aprovado: bool = Field(..., description="Indicativo se a nota foi >= 70%")
    data_hora: datetime = Field(..., description="Data e hora em que a tentativa foi realizada")


class SolicitacaoCertificacaoResponse(BaseModel):
    """Solicitação de certificação em 2 instâncias: formador aprova, Coordenação valida."""

    id: int = Field(..., description="Identificador da solicitação")
    usuario_id: int = Field(..., description="ID do usuário que concluiu a trilha")
    usuario_nome: str = Field(..., description="Nome do usuário certificando")
    usuario_perfil: str = Field(..., description="Perfil do usuário certificando (instrutor ou facilitador)")
    modulo_id: int = Field(..., description="Módulo que concluiu a trilha")
    modulo_titulo: str = Field(..., description="Título do módulo")
    nota: float = Field(..., description="Nota obtida no módulo culminante")
    status: StatusCertificacao = Field(..., description="Situação atual da solicitação")
    criado_em: datetime = Field(..., description="Momento em que a trilha foi concluída")
    decidido_por_id: Optional[int] = Field(default=None, description="ID de quem tomou a última decisão")
    decidido_em: Optional[datetime] = Field(default=None, description="Momento da última decisão")
    certificado: Optional[CertificadoResponse] = Field(
        default=None, description="Preenchido somente quando o status é 'emitido'"
    )


class DecisaoCertificacaoRequest(BaseModel):
    """Aprovação/validação ou recusa de uma solicitação de certificação pendente."""

    decisao: str = Field(..., description="'aprovar' ou 'recusar'", examples=["aprovar", "recusar"])
    motivo: Optional[str] = Field(default=None)


class SubmissaoAvaliacaoResponse(BaseModel):
    """Contrato de resposta após o processamento da submissão da avaliação."""

    modulo_id: int = Field(..., description="Identificador do módulo avaliado")
    modulo_titulo: str = Field(..., description="Título do módulo")
    tentativa_numero: int = Field(..., description="Número da tentativa realizada (1 a 3)")
    limite_tentativas: int = Field(default=3, description="Limite máximo de tentativas permitido")
    tentativas_restantes: int = Field(..., description="Quantidade de tentativas restantes para o módulo")
    nota_obtida: float = Field(..., description="Nota final da tentativa (0 a 100)")
    nota_minima_aprovacao: float = Field(default=70.0, description="Nota de corte para aprovação (70%)")
    aprovado: bool = Field(..., description="Status de aprovação nesta tentativa")
    concluiu_trilha: bool = Field(..., description="Indica se a conclusão deste módulo finaliza a trilha formativa")
    mensagem: str = Field(..., description="Mensagem de feedback para o aluno")
    certificado: Optional[CertificadoResponse] = Field(
        default=None,
        description="Preenchido apenas em casos legados; a emissão real passa pela solicitação de certificação",
    )
    solicitacao_certificacao: Optional[SolicitacaoCertificacaoResponse] = Field(
        default=None,
        description=(
            "Criada quando a conclusão da trilha é aprovada — o certificado só é emitido após "
            "aprovação do formador direto e validação da Coordenação (projeto-isd.md)."
        ),
    )


class HistoricoAvaliacoesResponse(BaseModel):
    """Histórico consolidado de avaliações de um módulo."""

    modulo_id: int = Field(..., description="Identificador do módulo")
    modulo_titulo: str = Field(..., description="Título do módulo")
    total_tentativas: int = Field(..., description="Total de tentativas já consumidas")
    limite_tentativas: int = Field(default=3, description="Limite máximo permitido")
    bloqueado_para_tentativas: bool = Field(..., description="Se atingiu 3 tentativas sem aprovação, requer liberação")
    maior_nota: Optional[float] = Field(default=None, description="Maior nota alcançada até o momento")
    aprovado: bool = Field(..., description="Se o aluno já obteve aprovação neste módulo")
    tentativas: List[TentativaResponse] = Field(default_factory=list, description="Lista de tentativas registradas")
