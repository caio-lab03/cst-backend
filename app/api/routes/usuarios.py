"""Rotas de gestão de usuários, convites, escopo hierárquico (RBAC) e aprovações."""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_repository, require_roles
from app.core.config import settings
from app.core.email import enviar_convite
from app.db.repository import BaseRepository
from app.schemas.usuarios import (
    ConviteCriarRequest,
    ConviteItemImportacao,
    ConviteResponse,
    DecisaoUsuarioRequest,
    ImportarConvitesRequest,
    ImportarConvitesResponse,
    PerfilUsuario,
    StatusConvite,
    StatusUsuario,
    UsuarioCriarDiretoRequest,
    UsuarioResponse,
)

router = APIRouter()


def _val(val: Any) -> str:
    """Extrai a string representativa de um enum ou valor genérico."""
    if hasattr(val, "value"):
        return str(val.value).lower()
    v = str(val).lower()
    if "." in v:
        return v.split(".")[-1]
    return v


_PERFIS_VISAO_GLOBAL = [PerfilUsuario.GESTOR.value, PerfilUsuario.COORDENADOR.value, PerfilUsuario.SECRETARIO.value]


def _checar_permissao_convite(criador_perfil: str, perfil_alvo: str, criador_etapa: Optional[str] = None) -> bool:
    """Aplica a regra de negócio para emissão de convites por perfil (projeto-isd.md).

    Só Instrutor e Facilitador são cadastrados via convite por link; os demais
    perfis são cadastro direto (ver `criar_usuario_direto`).
    """
    criador = _val(criador_perfil)
    alvo = _val(perfil_alvo)

    if alvo not in [PerfilUsuario.INSTRUTOR.value, PerfilUsuario.FACILITADOR.value]:
        return False

    if criador in _PERFIS_VISAO_GLOBAL:
        return True
    if criador == PerfilUsuario.SUPERVISOR.value:
        return alvo == PerfilUsuario.INSTRUTOR.value
    if criador == PerfilUsuario.INSTRUTOR.value:
        # Etapa ausente == "formador" (ver EtapaInstrutor) — só o Instrutor já
        # formador convida Facilitador; o Instrutor em formação (aluno) não convida ninguém.
        etapa = _val(criador_etapa) if criador_etapa else "formador"
        return etapa != "formacao" and alvo == PerfilUsuario.FACILITADOR.value
    return False


def _obter_ids_no_escopo(current_user: Dict[str, Any], repo: BaseRepository) -> Optional[List[int]]:
    """Calcula a lista de IDs de usuários visíveis para o usuário autenticado.

    Retorna None caso o usuário tenha visão irrestrita (Gestor, Coordenador ou Secretário).
    """
    perfil = _val(current_user.get("perfil", ""))
    user_id = current_user["id"]

    if perfil in _PERFIS_VISAO_GLOBAL:
        return None  # Visão global

    if perfil in [PerfilUsuario.SUPERVISOR.value, PerfilUsuario.INSTRUTOR.value]:
        # Supervisor vê os Instrutores que forma; Instrutor vê os Facilitadores que
        # forma (ou ninguém, se ainda estiver em formação — resultado vazio naturalmente).
        subordinados = repo.get_usuarios_subordinados(user_id)
        return [user_id] + [u["id"] for u in subordinados]

    # Facilitador: vê apenas a si mesmo
    return [user_id]



# --- Rotas de Convites ---


@router.post(
    "/convites/novo",
    response_model=ConviteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar Convite Individual",
    description=(
        "Gera um convite individual com token seguro de uso único. "
        "Regra hierárquica: Instrutor só convida Facilitador; "
        "Gestor e Coordenador convidam Instrutor e Facilitador."
    ),
)
def criar_convite(
    convite_in: ConviteCriarRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> ConviteResponse:
    criador_perfil = _val(current_user.get("perfil", ""))
    criador_etapa = current_user.get("etapa_instrutor")
    alvo_perfil = _val(convite_in.perfil)

    if not _checar_permissao_convite(criador_perfil, alvo_perfil, criador_etapa):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Perfil '{criador_perfil}' não possui permissão para convidar "
                f"usuários com o perfil '{alvo_perfil}'."
            ),
        )

    # Define o responsável hierárquico padrão se não informado (o convidante
    # vira o responsável de quem está convidando diretamente sob si).
    responsavel_id = convite_in.responsavel_id
    if not responsavel_id:
        if criador_perfil in [PerfilUsuario.INSTRUTOR.value, PerfilUsuario.SUPERVISOR.value]:
            responsavel_id = current_user["id"]


    dados_convite = convite_in.model_dump()
    dados_convite["responsavel_id"] = responsavel_id
    dados_convite["criado_por_id"] = current_user["id"]

    novo_convite = repo.create_convite(dados_convite)
    enviar_convite(
        novo_convite["email"], novo_convite["nome"], alvo_perfil,
        f"{settings.FRONTEND_URL}{novo_convite['link_cadastro']}",
    )
    return ConviteResponse(**novo_convite)


@router.post(
    "/importar",
    response_model=ImportarConvitesResponse,
    summary="Importar Convites em Lote",
    description="Permite que Gestores, Coordenadores e Secretários importem uma lista de convites em lote.",
    dependencies=[Depends(require_roles([PerfilUsuario.GESTOR, PerfilUsuario.COORDENADOR, PerfilUsuario.SECRETARIO]))],
)
def importar_convites(
    payload: ImportarConvitesRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> ImportarConvitesResponse:
    criados: List[ConviteResponse] = []
    erros: List[str] = []

    for item in payload.convites:
        try:
            dados = item.model_dump()
            dados["criado_por_id"] = current_user["id"]
            convite = repo.create_convite(dados)
            enviar_convite(
                convite["email"], convite["nome"], _val(convite["perfil"]),
                f"{settings.FRONTEND_URL}{convite['link_cadastro']}",
            )
            criados.append(ConviteResponse(**convite))
        except Exception as e:
            erros.append(f"Erro ao convidar {item.nome} ({item.cpf}): {str(e)}")

    return ImportarConvitesResponse(
        total_processados=len(payload.convites),
        total_sucesso=len(criados),
        total_erros=len(erros),
        convites_criados=criados,
        erros=erros,
    )


@router.get(
    "/convites",
    response_model=List[ConviteResponse],
    summary="Listar Convites Emitidos",
    description="Lista os convites emitidos no escopo do usuário (Gestor/Coordenador veem todos; outros veem os seus).",
)
def listar_convites(
    status: Optional[StatusConvite] = Query(default=None, description="Filtrar por status do convite"),
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> List[ConviteResponse]:
    perfil = str(current_user.get("perfil", "")).lower()

    if perfil in _PERFIS_VISAO_GLOBAL:
        convites = repo.list_convites(criado_por_id=None, status=status)
    else:
        convites = repo.list_convites(criado_por_id=current_user["id"], status=status)

    return [ConviteResponse(**c) for c in convites]


@router.post(
    "/convites/{convite_id}/cancelar",
    response_model=ConviteResponse,
    summary="Cancelar Convite",
    description="Cancela um convite emitido impedindo seu uso futuro.",
)
def cancelar_convite(
    convite_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> ConviteResponse:
    convite = repo.get_convite_by_id(convite_id)
    if not convite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Convite não encontrado.")

    perfil = str(current_user.get("perfil", "")).lower()
    if perfil not in _PERFIS_VISAO_GLOBAL:
        if convite.get("criado_por_id") != current_user["id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para cancelar este convite.")

    cancelado = repo.cancelar_convite(convite_id)
    return ConviteResponse(**cancelado)


@router.post(
    "/convites/{convite_id}/reenviar",
    response_model=ConviteResponse,
    summary="Reenviar/Renovar Convite",
    description="Restaura a validade de um convite expirado por mais 7 dias e o reativa.",
)
def reenviar_convite(
    convite_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> ConviteResponse:
    convite = repo.get_convite_by_id(convite_id)
    if not convite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Convite não encontrado.")

    perfil = str(current_user.get("perfil", "")).lower()
    if perfil not in _PERFIS_VISAO_GLOBAL:
        if convite.get("criado_por_id") != current_user["id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para reenviar este convite.")

    renovado = repo.reenviar_convite(convite_id)
    return ConviteResponse(**renovado)


# --- Rotas de Gestão de Usuários e Aprovações ---


@router.post(
    "",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastro Administrativo Direto",
    description=(
        "Cria Gestor, Coordenador, Secretário ou Supervisor direto no banco, sem convite "
        "por link — restrito ao Gestor geral (projeto-isd.md)."
    ),
    dependencies=[Depends(require_roles([PerfilUsuario.GESTOR]))],
)
def criar_usuario_direto(
    dados: UsuarioCriarDiretoRequest,
    repo: BaseRepository = Depends(get_repository),
) -> UsuarioResponse:
    perfis_permitidos = [
        PerfilUsuario.GESTOR.value,
        PerfilUsuario.COORDENADOR.value,
        PerfilUsuario.SECRETARIO.value,
        PerfilUsuario.SUPERVISOR.value,
    ]
    if _val(dados.perfil) not in perfis_permitidos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Perfil inválido para cadastro direto. Use gestor, coordenador, secretario ou supervisor.",
        )
    if repo.get_user_by_cpf(dados.cpf):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CPF já cadastrado na plataforma.")
    if repo.get_user_by_email(dados.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="E-mail já cadastrado na plataforma.")

    novo_usuario = repo.create_user(dados.model_dump())
    return UsuarioResponse(**novo_usuario)


@router.get(
    "",
    response_model=List[UsuarioResponse],
    summary="Listar Usuários no Escopo Hierárquico",
    description=(
        "Lista usuários respeitando estritamente o escopo: "
        "Gestor e Coordenador veem todos; Instrutor vê apenas seus Facilitadores."
    ),
)
def listar_usuarios(
    status: Optional[StatusUsuario] = Query(default=None, description="Filtrar por status"),
    curso_id: Optional[int] = Query(default=None, description="Filtrar por curso"),
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> List[UsuarioResponse]:
    escopo_ids = _obter_ids_no_escopo(current_user, repo)
    usuarios = repo.list_usuarios(filtro_ids=escopo_ids, status=status, curso_id=curso_id)
    return [UsuarioResponse(**u) for u in usuarios]


@router.get(
    "/pendentes",
    response_model=List[UsuarioResponse],
    summary="Listar Cadastros Pendentes no Escopo",
    description="Lista usuários aguardando aprovação hierárquica dentro do escopo do aprovador logado.",
)
def listar_usuarios_pendentes(
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> List[UsuarioResponse]:
    escopo_ids = _obter_ids_no_escopo(current_user, repo)
    usuarios = repo.list_usuarios(filtro_ids=escopo_ids, status=StatusUsuario.PENDENTE)
    return [UsuarioResponse(**u) for u in usuarios]


@router.get(
    "/legados",
    response_model=List[UsuarioResponse],
    summary="Listar Cadastros Legados Antigos",
    description="Apenas Gestor, Coordenador e Secretário podem visualizar cadastros legados pendentes.",
    dependencies=[Depends(require_roles([PerfilUsuario.GESTOR, PerfilUsuario.COORDENADOR, PerfilUsuario.SECRETARIO]))],
)
def listar_usuarios_legados(
    repo: BaseRepository = Depends(get_repository),
) -> List[UsuarioResponse]:
    # Cadastros com mais de 30 dias que ainda permanecem pendentes
    usuarios = repo.list_usuarios(status=StatusUsuario.PENDENTE)
    agora = datetime.now(timezone.utc)
    legados = [
        u for u in usuarios
        if (agora - u["criado_em"]).days >= 30
    ]
    return [UsuarioResponse(**u) for u in legados]


@router.post(
    "/{usuario_id}/decisao",
    response_model=UsuarioResponse,
    summary="Decisão de Aprovação/Recusa de Cadastro",
    description=(
        "Aprova (muda status para ativo) ou Recusa (muda status para recusado) um cadastro pendente. "
        "Valida estritamente a permissão hierárquica (Instrutor -> Facilitador; "
        "Supervisor -> Instrutor; Gestor/Coordenador/Secretário -> qualquer um)."
    ),
)
def decidir_cadastro(
    usuario_id: int,
    dados: DecisaoUsuarioRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> UsuarioResponse:
    alvo = repo.get_user_by_id(usuario_id)
    if not alvo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")

    decisor_perfil = _val(current_user.get("perfil", ""))
    decisor_id = current_user["id"]
    alvo_perfil = _val(alvo.get("perfil", ""))
    alvo_resp_id = alvo.get("responsavel_id")


    # Checa permissão hierárquica
    pode_decidir = False
    if decisor_perfil in _PERFIS_VISAO_GLOBAL:
        pode_decidir = True
    elif decisor_perfil == PerfilUsuario.SUPERVISOR.value:
        # Supervisor pode decidir sobre instrutores sob sua responsabilidade
        if alvo_perfil == PerfilUsuario.INSTRUTOR.value and alvo_resp_id == decisor_id:
            pode_decidir = True
    elif decisor_perfil == PerfilUsuario.INSTRUTOR.value:
        # Instrutor pode decidir sobre facilitadores sob sua responsabilidade
        if alvo_perfil == PerfilUsuario.FACILITADOR.value and alvo_resp_id == decisor_id:
            pode_decidir = True

    if not pode_decidir:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão hierárquica para aprovar ou recusar este usuário.",
        )

    acao = dados.decisao.strip().lower()
    if acao in ["aprovar", "ativo"]:
        novo_status = StatusUsuario.ATIVO
    elif acao in ["recusar", "recusado"]:
        novo_status = StatusUsuario.RECUSADO
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Decisão inválida. Utilize 'aprovar' ou 'recusar'.",
        )

    atualizado = repo.update_usuario_status(usuario_id, novo_status, motivo=dados.motivo)
    return UsuarioResponse(**atualizado)


@router.get(
    "/{usuario_id}",
    response_model=UsuarioResponse,
    summary="Detalhes do Usuário no Escopo",
    description="Retorna detalhes de um usuário. Retorna HTTP 403 se estiver fora do escopo de visão do usuário logado.",
)
def obter_usuario_por_id(
    usuario_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: BaseRepository = Depends(get_repository),
) -> UsuarioResponse:
    alvo = repo.get_user_by_id(usuario_id)
    if not alvo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")

    escopo_ids = _obter_ids_no_escopo(current_user, repo)
    if escopo_ids is not None and usuario_id not in escopo_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado: usuário fora do seu escopo hierárquico.",
        )

    return UsuarioResponse(**alvo)
