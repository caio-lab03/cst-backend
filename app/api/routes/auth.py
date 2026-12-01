"""Rotas de autenticação e recuperação de credenciais."""
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_current_user, get_repository
from app.core.config import settings
from app.core.email import enviar_redefinicao_senha
from app.core.rate_limit import checar_limite
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.repository import BaseRepository
from app.schemas.auth import (
    EsqueciSenhaRequest,
    LoginRequest,
    RedefinirSenhaRequest,
    TokenResponse,
    UsuarioRegistroRequest,
    UsuarioResponse,
)
from app.schemas.usuarios import StatusUsuario

router = APIRouter()


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login de Usuário",
    description="Autentica o profissional de saúde através de e-mail e senha, retornando token JWT de acesso se a conta estiver ativa.",
)
def login(
    login_data: LoginRequest,
    request: Request,
    repo: BaseRepository = Depends(get_repository),
) -> TokenResponse:
    ip = request.client.host if request.client else "desconhecido"
    checar_limite(f"login:{ip}:{login_data.email.lower()}", max_tentativas=5, janela_segundos=60)

    user = repo.get_user_by_email(login_data.email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(login_data.senha, user["senha_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Validação do status da conta conforme regras de negócio
    user_status = user.get("status")
    status_val = user_status.value if hasattr(user_status, "value") else str(user_status)

    if status_val == StatusUsuario.PENDENTE.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado: sua conta está com cadastro pendente de aprovação pela coordenação/supervisão.",
        )
    elif status_val == StatusUsuario.RECUSADO.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado: seu cadastro foi recusado. Entre em contato com a coordenação.",
        )
    elif status_val == StatusUsuario.DESATIVADO.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado: sua conta foi desativada. Entre em contato com o suporte/coordenação.",
        )

    access_token = create_access_token(subject=user["email"])
    return TokenResponse(access_token=access_token, token_type="bearer")


@router.post(
    "/registro",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastro de Usuário (Compatibilidade)",
    description="Registra um profissional de saúde diretamente na plataforma caso o CPF ainda não exista.",
)
def registro(
    usuario_in: UsuarioRegistroRequest,
    repo: BaseRepository = Depends(get_repository),
) -> UsuarioResponse:
    existente = repo.get_user_by_cpf(usuario_in.cpf)
    if existente:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CPF já cadastrado na plataforma.",
        )

    novo_usuario = repo.create_user(usuario_in.model_dump())
    return UsuarioResponse(
        id=novo_usuario["id"],
        cpf=novo_usuario["cpf"],
        nome=novo_usuario["nome"],
        email=novo_usuario["email"],
        perfil=novo_usuario.get("perfil"),
        etapa_instrutor=novo_usuario.get("etapa_instrutor"),
        status=novo_usuario.get("status"),
        curso_id=novo_usuario.get("curso_id"),
        responsavel_id=novo_usuario.get("responsavel_id"),
        responsavel_nome=novo_usuario.get("responsavel_nome"),
        telefone=novo_usuario.get("telefone"),
        profissao=novo_usuario.get("profissao"),
        criado_em=novo_usuario["criado_em"],
    )


@router.get(
    "/me",
    response_model=UsuarioResponse,
    summary="Perfil do Usuário Autenticado",
    description="Retorna os dados do usuário atual a partir do token JWT enviado no cabeçalho Authorization.",
)
def obter_usuario_logado(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> UsuarioResponse:
    return UsuarioResponse(
        id=current_user["id"],
        cpf=current_user["cpf"],
        nome=current_user["nome"],
        email=current_user["email"],
        perfil=current_user.get("perfil"),
        etapa_instrutor=current_user.get("etapa_instrutor"),
        status=current_user.get("status"),
        curso_id=current_user.get("curso_id"),
        responsavel_id=current_user.get("responsavel_id"),
        responsavel_nome=current_user.get("responsavel_nome"),
        telefone=current_user.get("telefone"),
        instituicao=current_user.get("instituicao"),
        formacao=current_user.get("formacao"),
        municipio_uf=current_user.get("municipio_uf"),
        tempo_graduacao_anos=current_user.get("tempo_graduacao_anos"),
        tempo_experiencia_infantil_anos=current_user.get("tempo_experiencia_infantil_anos"),
        escolaridade=current_user.get("escolaridade"),
        qual_graduacao=current_user.get("qual_graduacao"),
        aceitou_termo_lgpd=current_user.get("aceitou_termo_lgpd", True),
        profissao=current_user.get("profissao"),
        criado_em=current_user["criado_em"],
    )


@router.post(
    "/esqueci-senha",
    summary="Solicitar Recuperação de Senha",
    description="Dispara e-mail de redefinição se o endereço existir. Sempre retorna a mesma mensagem neutra por segurança.",
)
def esqueci_senha(
    dados: EsqueciSenhaRequest,
    request: Request,
    repo: BaseRepository = Depends(get_repository),
) -> Dict[str, Any]:
    ip = request.client.host if request.client else "desconhecido"
    checar_limite(f"esqueci-senha:{ip}:{dados.email.lower()}", max_tentativas=3, janela_segundos=300)

    user = repo.get_user_by_email(dados.email)
    token_gerado = None
    email_enviado = False
    if user:
        token_gerado = repo.create_password_reset_token(dados.email)
        email_enviado = enviar_redefinicao_senha(
            dados.email, f"{settings.FRONTEND_URL}/redefinir-senha/{token_gerado}"
        )

    return {
        "mensagem": "Se o e-mail informado estiver cadastrado em nossa base, você receberá um link com as instruções para redefinição de senha.",
        # Só expõe o token quando não há envio real de e-mail (fallback de dev/teste);
        # com Resend configurado, o token nunca aparece na resposta da API.
        "token_debug": None if email_enviado else token_gerado,
    }


@router.post(
    "/redefinir-senha/{token}",
    summary="Redefinir Senha com Token Único",
    description="Valida o token único de recuperação e atualiza a senha de acesso do usuário.",
)
def redefinir_senha(
    token: str,
    dados: RedefinirSenhaRequest,
    repo: BaseRepository = Depends(get_repository),
) -> Dict[str, Any]:
    email = repo.verify_password_reset_token(token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de redefinição de senha inválido ou expirado.",
        )

    novo_hash = get_password_hash(dados.nova_senha)
    sucesso = repo.update_password_by_token(token, novo_hash)
    if not sucesso:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível redefinir a senha. Tente solicitar um novo link.",
        )

    return {
        "mensagem": "Senha redefinida com sucesso. Você já pode fazer login com suas novas credenciais.",
    }
