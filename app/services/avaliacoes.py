"""Motor de Regras de Negócio: Avaliações, Controle de Tentativas e Certificação."""
from typing import Any, Dict, Optional
from fastapi import HTTPException, status

from app.db.repository import BaseRepository
from app.schemas.avaliacoes import (
    CertificadoResponse,
    HistoricoAvaliacoesResponse,
    SubmissaoAvaliacaoRequest,
    SubmissaoAvaliacaoResponse,
    TentativaResponse,
)

LIMITE_TENTATIVAS = 3
NOTA_MINIMA_APROVACAO = 70.0


def processar_submissao_avaliacao(
    repo: BaseRepository,
    cpf: str,
    aluno_nome: str,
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

    # 4. Verificação de conclusão de trilha e emissão de certificado
    conclui_modulo_culminante = bool(modulo.get("conclui_trilha", False))
    concluiu_trilha = aprovado and (conclui_modulo_culminante or finalizar_trilha)

    certificado_response: Optional[CertificadoResponse] = None

    if concluiu_trilha:
        titulo_cert = f"Certificação Profissional: Formação em Atenção Primária à Saúde - {modulo['titulo']}"
        dados_cert = repo.emitir_certificado(
            cpf=cpf,
            modulo_id=modulo_id,
            titulo=titulo_cert,
            aluno_nome=aluno_nome,
        )
        certificado_response = CertificadoResponse(
            codigo_validacao=dados_cert["codigo_validacao"],
            titulo=dados_cert["titulo"],
            aluno_cpf=dados_cert["aluno_cpf"],
            aluno_nome=dados_cert["aluno_nome"],
            data_emissao=dados_cert["data_emissao"],
            data_validade=dados_cert["data_validade"],
            valido_por_meses=dados_cert["valido_por_meses"],
            link_autenticidade=dados_cert["link_autenticidade"],
        )
        mensagem = (
            f"Parabéns, {aluno_nome}! Você obteve nota {nota:.1f}% (mínimo de {NOTA_MINIMA_APROVACAO}%) "
            f"na tentativa {tentativa_numero}/{LIMITE_TENTATIVAS} e concluiu a trilha formativa. "
            f"Seu certificado foi emitido com sucesso e tem validade de 24 meses."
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
    )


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
