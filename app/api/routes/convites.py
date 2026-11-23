"""Rotas públicas para validação e cadastro originados por convite."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_repository
from app.db.repository import BaseRepository, _clean_cpf, _clean_email
from app.schemas.usuarios import (
    CadastroViaConviteRequest,
    StatusConvite,
    UsuarioResponse,
    ValidacaoConviteResponse,
)

router = APIRouter()


@router.get(
    "/{token}",
    response_model=ValidacaoConviteResponse,
    summary="Validar Token de Convite (Pública)",
    description=(
        "Endpoint público acessado quando o convidado abre o link recebido. "
        "Verifica se o token existe, se está no prazo de validade e se não foi usado."
    ),
)
def validar_convite(
    token: str,
    repo: BaseRepository = Depends(get_repository),
) -> ValidacaoConviteResponse:
    convite = repo.get_convite_by_token(token)
    if not convite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Convite não encontrado. Verifique o link ou solicite um novo convite ao seu superior.",
        )

    now = datetime.now(timezone.utc)
    convite_status = convite.get("status")
    status_val = convite_status.value if hasattr(convite_status, "value") else str(convite_status)

    if status_val == StatusConvite.USADO.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este convite já foi utilizado para cadastro. Acesse a tela de login.",
        )

    if status_val == StatusConvite.CANCELADO.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este convite foi cancelado pela coordenação. Solicite um novo convite.",
        )

    if status_val == StatusConvite.EXPIRADO.value or convite["expira_em"] < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O prazo de validade deste convite expirou. Solicite o reenvio ao seu superior.",
        )

    return ValidacaoConviteResponse(
        token=convite["token"],
        valido=True,
        status=StatusConvite.ENVIADO,
        nome=convite["nome"],
        email=convite["email"],
        cpf=convite["cpf"],
        perfil=convite["perfil"],
        curso_id=convite.get("curso_id"),
        mensagem="Convite válido. Complete os dados complementares para concluir seu cadastro.",
    )


@router.post(
    "/{token}/cadastro",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Efetivar Cadastro via Convite (Pública)",
    description=(
        "Conclui o preenchimento do formulário de perfil pelo convidado. "
        "Exige que CPF e e-mail batam exatamente com o convite emitido, "
        "exige consentimento da LGPD e gera o usuário com status 'pendente'."
    ),
)
def cadastrar_via_convite(
    token: str,
    dados: CadastroViaConviteRequest,
    repo: BaseRepository = Depends(get_repository),
) -> UsuarioResponse:
    convite = repo.get_convite_by_token(token)
    if not convite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Convite não localizado. Solicite um novo convite.",
        )

    now = datetime.now(timezone.utc)
    convite_status = convite.get("status")
    status_val = convite_status.value if hasattr(convite_status, "value") else str(convite_status)

    if status_val != StatusConvite.ENVIADO.value and status_val != StatusConvite.ABERTO.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Este convite não está apto para uso (status: {status_val}). Solicite novo convite.",
        )

    if convite["expira_em"] < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O prazo de validade deste convite expirou. Solicite um novo convite ao seu superior.",
        )

    # Validação estrita: CPF e e-mail devem bater exatamente com o convite
    cpf_req = _clean_cpf(dados.cpf)
    cpf_convite = _clean_cpf(convite["cpf"])
    if cpf_req != cpf_convite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O CPF informado não coincide com os dados travados no convite.",
        )

    email_req = _clean_email(dados.email)
    email_convite = _clean_email(convite["email"])
    if email_req != email_convite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O e-mail informado não coincide com o endereço para o qual o convite foi emitido.",
        )

    # Exigência de consentimento LGPD
    if not dados.aceitou_termo_lgpd:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O aceite aos termos da LGPD é obrigatório para concluir o cadastro.",
        )

    # Checa se o usuário já não foi cadastrado por outro meio
    existente = repo.get_user_by_cpf(cpf_req)
    if existente:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Já existe um usuário cadastrado com este CPF na plataforma.",
        )

    # Cria o usuário com status PENDENTE e marca o convite como USADO
    novo_usuario = repo.create_usuario_via_convite(
        convite_token=token,
        dados_cadastro=dados.model_dump(),
    )

    return UsuarioResponse(**novo_usuario)
