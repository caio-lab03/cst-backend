"""Rotas do motor de avaliações, controle de tentativas, tutoria e certificação."""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_current_user_optional, get_repository
from app.api.routes.usuarios import _PERFIS_VISAO_GLOBAL, _obter_ids_no_escopo, _val
from app.db.repository import BaseRepository
from app.schemas.avaliacoes import (
    CertificadoResponse,
    DecisaoCertificacaoRequest,
    HistoricoAvaliacoesResponse,
    SolicitacaoCertificacaoResponse,
    SubmissaoAvaliacaoRequest,
    SubmissaoAvaliacaoResponse,
)
from app.services.avaliacoes import (
    decidir_solicitacao_certificacao,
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
        "e, ao concluir a trilha, abertura de solicitação de certificação (aprovação do formador "
        "direto + validação da Coordenação — o certificado só é emitido depois disso)."
    ),
)
def submeter_avaliacao(
    modulo_id: int,
    submissao: SubmissaoAvaliacaoRequest,
    finalizar_trilha: bool = Query(
        default=False,
        description="Se verdadeiro, força a conclusão da trilha formativa neste módulo para demonstrar a abertura da solicitação de certificação.",
    ),
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> SubmissaoAvaliacaoResponse:
    return processar_submissao_avaliacao(
        repo=repo,
        usuario=current_user,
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
    "/{modulo_id}/liberar-tutoria/{usuario_id}",
    summary="Liberar Tentativas pela Tutoria",
    description=(
        "Desbloqueia novas tentativas de um aluno sob tutoria. Restrito ao formador direto "
        "(Instrutor/Supervisor responsável) ou a Gestor/Coordenador/Secretário."
    ),
)
def liberar_tentativas_tutoria(
    modulo_id: int,
    usuario_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> Dict[str, Any]:
    alvo = repo.get_user_by_id(usuario_id)
    if not alvo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")

    decisor_perfil = _val(current_user.get("perfil", ""))
    if decisor_perfil not in _PERFIS_VISAO_GLOBAL and alvo.get("responsavel_id") != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão para liberar tentativas deste usuário.",
        )

    repo.liberar_tentativas_tutoria(cpf=alvo["cpf"], modulo_id=modulo_id)
    return {
        "mensagem": f"Tentativas do módulo {modulo_id} foram liberadas com sucesso pela tutoria para {alvo['nome']}.",
        "modulo_id": modulo_id,
        "usuario_id": usuario_id,
        "limite_disponivel": 3,
    }


@router.get(
    "/certificacoes/minhas",
    response_model=List[SolicitacaoCertificacaoResponse],
    summary="Minhas Solicitações de Certificação",
    description="Lista as solicitações de certificação do próprio usuário autenticado, com o status atual.",
)
def listar_minhas_solicitacoes(
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> List[SolicitacaoCertificacaoResponse]:
    solicitacoes = repo.list_solicitacoes_certificacao(filtro_ids=[current_user["id"]])
    return [SolicitacaoCertificacaoResponse(**s) for s in solicitacoes]


@router.get(
    "/certificacoes/pendentes",
    response_model=List[SolicitacaoCertificacaoResponse],
    summary="Solicitações de Certificação Pendentes no Escopo",
    description=(
        "Lista solicitações de certificação aguardando decisão dentro do escopo hierárquico do "
        "usuário logado (formador direto vê 'aguardando_aprovacao'; Gestor/Coordenador/Secretário "
        "veem ambas as etapas)."
    ),
)
def listar_solicitacoes_pendentes(
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> List[SolicitacaoCertificacaoResponse]:
    escopo_ids = _obter_ids_no_escopo(current_user, repo)
    todas = repo.list_solicitacoes_certificacao(filtro_ids=escopo_ids)
    pendentes = [s for s in todas if s["status"] in ("aguardando_aprovacao", "aguardando_validacao")]
    return [SolicitacaoCertificacaoResponse(**s) for s in pendentes]


@router.post(
    "/certificacoes/{solicitacao_id}/decisao",
    response_model=SolicitacaoCertificacaoResponse,
    summary="Decidir Solicitação de Certificação",
    description=(
        "Aprova ou recusa uma solicitação de certificação na etapa em que ela estiver: o formador "
        "direto decide a 1ª instância (aguardando_aprovacao); a Coordenação decide a 2ª instância "
        "(aguardando_validacao) — só aí o certificado é de fato emitido."
    ),
)
def decidir_certificacao(
    solicitacao_id: int,
    dados: DecisaoCertificacaoRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> SolicitacaoCertificacaoResponse:
    acao = dados.decisao.strip().lower()
    if acao not in ("aprovar", "recusar"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Decisão inválida. Utilize 'aprovar' ou 'recusar'.")
    return decidir_solicitacao_certificacao(
        repo=repo,
        solicitacao_id=solicitacao_id,
        decisor=current_user,
        aprovado=(acao == "aprovar"),
    )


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
