"""Rotas do motor de avaliações, controle de tentativas e certificação."""
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user_optional, get_repository
from app.db.repository import BaseRepository
from app.schemas.avaliacoes import (
    CertificadoResponse,
    HistoricoAvaliacoesResponse,
    SubmissaoAvaliacaoRequest,
    SubmissaoAvaliacaoResponse,
)
from app.services.avaliacoes import (
    obter_historico_modulo,
    processar_submissao_avaliacao,
)

router = APIRouter()


@router.post(
    "/{modulo_id}/submeter",
    response_model=SubmissaoAvaliacaoResponse,
    summary="Submeter Avaliação de Módulo Educacional",
    description=(
        "Processa a submissão de respostas de um módulo aplicando as regras de negócio do domínio: "
        "controle de no máximo 3 tentativas (HTTP 403 se excedido), corte de 70% para aprovação "
        "e emissão de certificado com hash SHA-256 válido por 24 meses ao concluir a trilha."
    ),
)
def submeter_avaliacao(
    modulo_id: int,
    submissao: SubmissaoAvaliacaoRequest,
    finalizar_trilha: bool = Query(
        default=False,
        description="Se verdadeiro, força a conclusão da trilha formativa neste módulo para demonstrar a emissão do certificado.",
    ),
    current_user: Dict[str, Any] = Depends(get_current_user_optional),
    repo: BaseRepository = Depends(get_repository),
) -> SubmissaoAvaliacaoResponse:
    return processar_submissao_avaliacao(
        repo=repo,
        cpf=current_user["cpf"],
        aluno_nome=current_user["nome"],
        modulo_id=modulo_id,
        submissao=submissao,
        finalizar_trilha=finalizar_trilha,
    )


@router.get(
    "/{modulo_id}/tentativas",
    response_model=HistoricoAvaliacoesResponse,
    summary="Histórico de Tentativas do Módulo",
    description="Consulta quantas tentativas o aluno já realizou no módulo, notas obtidas e status de bloqueio.",
)
def consultar_tentativas(
    modulo_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user_optional),
    repo: BaseRepository = Depends(get_repository),
) -> HistoricoAvaliacoesResponse:
    return obter_historico_modulo(
        repo=repo,
        cpf=current_user["cpf"],
        modulo_id=modulo_id,
    )


@router.post(
    "/{modulo_id}/liberar-tutoria",
    summary="Liberar Tentativas pela Tutoria",
    description="Endpoint administrativo para a tutoria pedagógica desbloquear novas tentativas para um aluno.",
)
def liberar_tentativas_tutoria(
    modulo_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user_optional),
    repo: BaseRepository = Depends(get_repository),
) -> Dict[str, Any]:
    repo.liberar_tentativas_tutoria(cpf=current_user["cpf"], modulo_id=modulo_id)
    return {
        "mensagem": f"Tentativas do módulo {modulo_id} foram liberadas com sucesso pela tutoria para o CPF {current_user['cpf']}.",
        "modulo_id": modulo_id,
        "limite_disponivel": 3,
    }


@router.get(
    "/certificados/{codigo_validacao}",
    response_model=CertificadoResponse,
    summary="Validar Autenticidade de Certificado",
    description="Consulta pública para checar autenticidade e validade de um certificado emitido pelo código hash único.",
)
def validar_certificado(
    codigo_validacao: str,
    repo: BaseRepository = Depends(get_repository),
) -> CertificadoResponse:
    certificado = repo.get_certificado_por_codigo(codigo_validacao)
    if not certificado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Certificado com código de validação '{codigo_validacao}' não foi localizado no sistema.",
        )
    return CertificadoResponse(**certificado)
