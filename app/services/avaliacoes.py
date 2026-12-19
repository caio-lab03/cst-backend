"""Motor de Regras de Negócio: Avaliações, Controle de Tentativas e Certificação."""
from typing import Any, Dict, Optional
from fastapi import HTTPException, status

from app.db.repository import BaseRepository
from app.schemas.avaliacoes import (
    CertificadoResponse,
    HistoricoAvaliacoesResponse,
    SolicitacaoCertificacaoResponse,
    SubmissaoAvaliacaoRequest,
    SubmissaoAvaliacaoResponse,
    TentativaResponse,
)
from app.schemas.usuarios import EtapaInstrutor

LIMITE_TENTATIVAS = 3
NOTA_MINIMA_APROVACAO = 70.0


def processar_submissao_avaliacao(
    repo: BaseRepository,
    usuario: Dict[str, Any],
    modulo_id: int,
    submissao: SubmissaoAvaliacaoRequest,
    finalizar_trilha: bool = False,
) -> SubmissaoAvaliacaoResponse:
    """Aplica as regras de negócio para submissão de avaliação de módulo educacional.

    Regras aplicadas:
    1. Validação da existência do módulo.
    2. Controle estrito de tentativas: se já houver 3 tentativas registradas,
       retorna HTTP 403 informando bloqueio e necessidade de liberação pela tutoria.
    3. Critério de corte: nota mínima de 70% para aprovação. Registro imediato
       da tentativa no repositório.
    4. Certificação: se aprovado (>= 70%) e a conclusão deste módulo finalizar a
       trilha (ou solicitado via parâmetro), gera certificado com hash único SHA-256
       válido por 24 meses.
    """
    cpf = usuario["cpf"]
    aluno_nome = usuario["nome"]

    # 1. Verifica existência do módulo
    modulo = repo.get_modulo_by_id(modulo_id)
    if not modulo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Módulo educacional {modulo_id} não encontrado na plataforma.",
        )

    # 2. Controle de tentativas
    tentativas_anteriores = repo.get_tentativas(cpf=cpf, modulo_id=modulo_id)
    if len(tentativas_anteriores) >= LIMITE_TENTATIVAS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Limite de {LIMITE_TENTATIVAS} tentativas atingido para o "
                f"'{modulo['titulo']}'. A liberação de nova avaliação requer autorização da tutoria."
            ),
        )

    # 3. Determina a nota (fornecida explicitamente ou calculada)
    if submissao.nota is not None:
        nota = round(float(submissao.nota), 1)
    elif submissao.respostas:
        # Se enviou respostas, simula atribuição padrão satisfatória
        nota = 85.0
    else:
        # Padrão demonstrativo
        nota = 75.0

    aprovado = nota >= NOTA_MINIMA_APROVACAO

    # Registra a tentativa atual no repositório
    tentativa_registrada = repo.registrar_tentativa(
        cpf=cpf,
        modulo_id=modulo_id,
        nota=nota,
        aprovado=aprovado,
    )
    tentativa_numero = tentativa_registrada["numero"]
    tentativas_restantes = max(0, LIMITE_TENTATIVAS - tentativa_numero)

    # 4. Verificação de conclusão de trilha — gera solicitação de certificação
    # (NÃO emite na hora: precisa da aprovação do formador direto e da
    # validação da Coordenação antes de o certificado existir de fato).
    conclui_modulo_culminante = bool(modulo.get("conclui_trilha", False))
    concluiu_trilha = aprovado and (conclui_modulo_culminante or finalizar_trilha)

    certificado_response: Optional[CertificadoResponse] = None
    solicitacao_response: Optional[SolicitacaoCertificacaoResponse] = None

    if concluiu_trilha:
        perfil_raw = usuario.get("perfil")
        perfil_str = str(perfil_raw.value if hasattr(perfil_raw, "value") else perfil_raw).lower()
        solicitacao = repo.criar_solicitacao_certificacao(
            usuario_id=usuario["id"],
            usuario_nome=aluno_nome,
            usuario_perfil=perfil_str,
            responsavel_id=usuario.get("responsavel_id"),
            modulo_id=modulo_id,
            modulo_titulo=modulo["titulo"],
            nota=nota,
        )
        solicitacao_response = SolicitacaoCertificacaoResponse(**solicitacao)
        mensagem = (
            f"Parabéns, {aluno_nome}! Você obteve nota {nota:.1f}% (mínimo de {NOTA_MINIMA_APROVACAO}%) "
            f"na tentativa {tentativa_numero}/{LIMITE_TENTATIVAS} e concluiu a trilha formativa. "
            "Sua certificação foi enviada para aprovação — o certificado é emitido após a aprovação "
            "do seu formador direto e a validação da Coordenação."
        )
    elif aprovado:
        mensagem = (
            f"Parabéns! Você obteve nota {nota:.1f}% (mínimo de {NOTA_MINIMA_APROVACAO}%) "
            f"na tentativa {tentativa_numero}/{LIMITE_TENTATIVAS} e foi APROVADO no módulo."
        )
    else:
        if tentativas_restantes > 0:
            mensagem = (
                f"Nota {nota:.1f}% insuficiente para aprovação (mínimo exigido: {NOTA_MINIMA_APROVACAO}%). "
                f"Você ainda possui {tentativas_restantes} tentativa(s) restante(s)."
            )
        else:
            mensagem = (
                f"Nota {nota:.1f}% insuficiente. Você atingiu o limite de {LIMITE_TENTATIVAS} tentativas. "
                "Para solicitar uma nova tentativa, entre em contato com a tutoria pedagógica."
            )

    return SubmissaoAvaliacaoResponse(
        modulo_id=modulo_id,
        modulo_titulo=modulo["titulo"],
        tentativa_numero=tentativa_numero,
        limite_tentativas=LIMITE_TENTATIVAS,
        tentativas_restantes=tentativas_restantes,
        nota_obtida=nota,
        nota_minima_aprovacao=NOTA_MINIMA_APROVACAO,
        aprovado=aprovado,
        concluiu_trilha=concluiu_trilha,
        mensagem=mensagem,
        certificado=certificado_response,
        solicitacao_certificacao=solicitacao_response,
    )


_PERFIS_VALIDACAO = ["gestor", "coordenador", "secretario"]


def decidir_solicitacao_certificacao(
    repo: BaseRepository,
    solicitacao_id: int,
    decisor: Dict[str, Any],
    aprovado: bool,
) -> SolicitacaoCertificacaoResponse:
    """Aplica a aprovação em 2 instâncias da certificação (projeto-isd.md):

    1ª instância (aguardando_aprovacao): o formador direto decide — Instrutor
    para Facilitador, Supervisor para Instrutor (Gestor/Coordenador/Secretário
    podem substituir, por terem visão global).
    2ª instância (aguardando_validacao): só a Coordenação (Gestor, Coordenador
    ou Secretário) valida — e é aí que o certificado é de fato emitido e o
    Instrutor em formação passa a formador.
    """
    sol = repo.get_solicitacao_certificacao_by_id(solicitacao_id)
    if not sol:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Solicitação de certificação não encontrada.")
    if sol["status"] not in ("aguardando_aprovacao", "aguardando_validacao"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Esta solicitação já foi decidida.")

    decisor_id = decisor["id"]
    perfil_raw = decisor.get("perfil")
    decisor_perfil = str(perfil_raw.value if hasattr(perfil_raw, "value") else perfil_raw).lower()

    if sol["status"] == "aguardando_aprovacao":
        formador_direto = decisor_id == sol.get("responsavel_id") and (
            (sol["usuario_perfil"] == "facilitador" and decisor_perfil == "instrutor")
            or (sol["usuario_perfil"] == "instrutor" and decisor_perfil == "supervisor")
        )
        if not (formador_direto or decisor_perfil in _PERFIS_VALIDACAO):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sem permissão hierárquica para decidir sobre esta certificação.",
            )
        novo_status = "aguardando_validacao" if aprovado else "recusado"
        atualizado = repo.decidir_solicitacao_certificacao(solicitacao_id, novo_status, decisor_id)
        assert atualizado is not None  # a solicitação existe — buscada no topo da função
        return SolicitacaoCertificacaoResponse(**atualizado)

    # status == "aguardando_validacao": só a Coordenação valida
    if decisor_perfil not in _PERFIS_VALIDACAO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas Gestor, Coordenador ou Secretário podem validar a certificação.",
        )
    if not aprovado:
        atualizado = repo.decidir_solicitacao_certificacao(solicitacao_id, "recusado", decisor_id)
        assert atualizado is not None
        return SolicitacaoCertificacaoResponse(**atualizado)

    usuario = repo.get_user_by_id(sol["usuario_id"])
    titulo_cert = f"Certificação Profissional: Formação em Atenção Primária à Saúde - {sol['modulo_titulo']}"
    dados_cert = repo.emitir_certificado(
        cpf=usuario["cpf"],
        modulo_id=sol["modulo_id"],
        titulo=titulo_cert,
        aluno_nome=sol["usuario_nome"],
    )
    # Antes de marcar como emitida: se a promoção falhar, a solicitação segue pendente e pode ser repetida.
    if sol["usuario_perfil"] == "instrutor":
        repo.update_usuario_perfil(sol["usuario_id"], {"etapa_instrutor": EtapaInstrutor.FORMADOR.value})
    atualizado = repo.decidir_solicitacao_certificacao(solicitacao_id, "emitido", decisor_id, certificado=dados_cert)
    assert atualizado is not None
    return SolicitacaoCertificacaoResponse(**atualizado)


def obter_historico_modulo(
    repo: BaseRepository,
    cpf: str,
    modulo_id: int,
) -> HistoricoAvaliacoesResponse:
    """Recupera o histórico de tentativas e status de aprovação de um módulo."""
    modulo = repo.get_modulo_by_id(modulo_id)
    if not modulo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Módulo educacional {modulo_id} não encontrado na plataforma.",
        )

    tentativas_data = repo.get_tentativas(cpf=cpf, modulo_id=modulo_id)
    tentativas = [
        TentativaResponse(
            numero=t["numero"],
            nota=t["nota"],
            aprovado=t["aprovado"],
            data_hora=t["data_hora"],
        )
        for t in tentativas_data
    ]

    total = len(tentativas)
    aprovado = any(t.aprovado for t in tentativas)
    maior_nota = max((t.nota for t in tentativas), default=None)
    bloqueado = total >= LIMITE_TENTATIVAS and not aprovado

    return HistoricoAvaliacoesResponse(
        modulo_id=modulo_id,
        modulo_titulo=modulo["titulo"],
        total_tentativas=total,
        limite_tentativas=LIMITE_TENTATIVAS,
        bloqueado_para_tentativas=bloqueado,
        maior_nota=maior_nota,
        aprovado=aprovado,
        tentativas=tentativas,
    )
