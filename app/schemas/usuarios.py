"""Contratos Pydantic para Gestão de Usuários, RBAC, Convites e Perfil."""
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, get_args
from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

UF = Literal[
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
]


class PerfilUsuario(str, Enum):
    """Hierarquia de perfis da plataforma (RBAC). Ver projeto-isd.md na raiz do projeto."""

    GESTOR = "gestor"
    COORDENADOR = "coordenador"
    SECRETARIO = "secretario"
    SUPERVISOR = "supervisor"
    INSTRUTOR = "instrutor"
    FACILITADOR = "facilitador"


class EtapaInstrutor(str, Enum):
    """Só relevante quando perfil == INSTRUTOR. Ausente/None == FORMADOR (ver repository)."""

    FORMACAO = "formacao"  # ainda é aluno, formado pelo Supervisor
    FORMADOR = "formador"  # já certificado, forma e gerencia Facilitadores


class StatusUsuario(str, Enum):
    """Estados possíveis para a conta de um usuário."""

    PENDENTE = "pendente"
    ATIVO = "ativo"
    RECUSADO = "recusado"
    DESATIVADO = "desativado"


class EscolaridadeEnum(str, Enum):
    """Níveis de escolaridade aceitos no cadastro complementar."""

    FUNDAMENTAL = "fundamental"
    MEDIO = "medio"
    GRADUACAO = "graduacao"
    POS_GRADUACAO = "pos_graduacao"


class StatusConvite(str, Enum):
    """Estados do ciclo de vida de um convite de cadastro."""

    ENVIADO = "enviado"
    ABERTO = "aberto"
    USADO = "usado"
    EXPIRADO = "expirado"
    CANCELADO = "cancelado"


class UsuarioResponse(BaseModel):
    """Dados consolidados do usuário com perfil completo e hierarquia."""

    id: int = Field(..., description="Identificador único")
    cpf: str = Field(..., description="CPF cadastrado")
    nome: str = Field(..., description="Nome completo")
    email: str = Field(..., description="E-mail principal")
    perfil: PerfilUsuario = Field(default=PerfilUsuario.FACILITADOR, description="Perfil de acesso (RBAC)")
    etapa_instrutor: Optional[EtapaInstrutor] = Field(
        default=None, description="Só quando perfil == instrutor; ausente equivale a 'formador'"
    )
    status: StatusUsuario = Field(default=StatusUsuario.ATIVO, description="Status atual da conta")
    curso_id: Optional[int] = Field(default=None, description="Identificador do curso vinculado")

    responsavel_id: Optional[int] = Field(default=None, description="ID do usuário superior hierárquico")
    responsavel_nome: Optional[str] = Field(default=None, description="Nome do superior hierárquico")
    telefone: Optional[str] = Field(default=None, description="Telefone de contato")
    data_nascimento: Optional[str] = Field(default=None, description="Data de nascimento (AAAA-MM-DD)")
    instituicao: Optional[str] = Field(default=None, description="Instituição de atuação")
    formacao: Optional[str] = Field(default=None, description="Área de formação")
    municipio_uf: Optional[str] = Field(default=None, description="Município e UF")
    estado: Optional[str] = Field(default=None, description="UF de vínculo com o programa")
    progresso_modulos: Dict[int, int] = Field(default_factory=dict, exclude=True)
    tempo_graduacao_anos: Optional[int] = Field(default=None, description="Anos desde a graduação")
    tempo_experiencia_infantil_anos: Optional[int] = Field(default=None, description="Anos de experiência infantil")
    escolaridade: Optional[EscolaridadeEnum] = Field(default=None, description="Nível de escolaridade")
    qual_graduacao: Optional[str] = Field(default=None, description="Especificação do curso de graduação")
    aceitou_termo_lgpd: bool = Field(default=False, description="Consentimento LGPD")
    profissao: Optional[str] = Field(default=None, description="Profissão ou ocupação")
    criado_em: datetime = Field(..., description="Data de criação do cadastro")

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def _estado_pelo_municipio(self) -> "UsuarioResponse":
        """Cadastros anteriores ao campo `estado` usam a UF informada em município/UF."""
        uf = (self.municipio_uf or "").rpartition("/")[2].strip().upper()
        if not self.estado and uf in get_args(UF):
            self.estado = uf
        return self

    @computed_field(description="Média de conclusão dos módulos da trilha")
    @property
    def progresso_percentual(self) -> int:
        valores = self.progresso_modulos.values()
        return sum(valores) // len(valores) if valores else 0


class ConviteCriarRequest(BaseModel):
    """Requisição para emissão de um convite individual."""

    nome: str = Field(..., min_length=2, max_length=120, description="Nome do convidado", examples=["Mariana Lima"])
    email: str = Field(
        ...,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        description="E-mail que receberá o convite",
        examples=["mariana.lima@saude.gov.br"],
    )
    cpf: str = Field(..., min_length=11, max_length=14, description="CPF do convidado", examples=["77788899900"])
    perfil: PerfilUsuario = Field(..., description="Perfil a ser atribuído", examples=[PerfilUsuario.FACILITADOR])
    curso_id: Optional[int] = Field(default=1, description="Curso associado")
    responsavel_id: Optional[int] = Field(default=None, description="ID do superior responsável (opcional se inferido)")
    estado: Optional[UF] = Field(default=None, description="UF de vínculo com o programa")


class ConviteResponse(BaseModel):
    """Resposta com dados de um convite emitido."""

    id: int = Field(..., description="Identificador do convite")
    token: str = Field(..., description="Token seguro de acesso ao convite")
    nome: str = Field(..., description="Nome do convidado")
    email: str = Field(..., description="E-mail destinatário")
    cpf: str = Field(..., description="CPF associado")
    perfil: PerfilUsuario = Field(..., description="Perfil do convite")
    curso_id: Optional[int] = Field(default=None, description="ID do curso")
    responsavel_id: Optional[int] = Field(default=None, description="ID do responsável")
    criado_por_id: Optional[int] = Field(default=None, description="ID do usuário que gerou o convite")
    estado: Optional[str] = Field(default=None, description="UF de vínculo com o programa")
    status: StatusConvite = Field(..., description="Situação do convite")
    criado_em: datetime = Field(..., description="Momento da criação")
    expira_em: datetime = Field(..., description="Data limite de uso")
    link_cadastro: str = Field(..., description="Link público de uso do convite")


class ConviteItemImportacao(BaseModel):
    """Linha ou item individual para importação em lote."""

    nome: str = Field(..., min_length=2, max_length=120)
    cpf: str = Field(..., min_length=11, max_length=14)
    email: str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    perfil: PerfilUsuario
    curso_id: Optional[int] = Field(default=1)
    responsavel_id: Optional[int] = Field(default=None)
    estado: Optional[UF] = Field(default=None)


class ImportarConvitesRequest(BaseModel):
    """Carga de convites para importação em lote."""

    convites: List[ConviteItemImportacao] = Field(..., description="Lista de usuários a serem convidados")


class ImportarConvitesResponse(BaseModel):
    """Resultado consolidado da importação de convites."""

    total_processados: int = Field(..., description="Total de itens recebidos")
    total_sucesso: int = Field(..., description="Total de convites gerados")
    total_erros: int = Field(..., description="Total de erros encontrados")
    convites_criados: List[ConviteResponse] = Field(default_factory=list)
    erros: List[str] = Field(default_factory=list)


class ValidacaoConviteResponse(BaseModel):
    """Retorno da verificação pública de um token de convite."""

    token: str = Field(..., description="Token analisado")
    valido: bool = Field(..., description="Indica se está apto para uso")
    status: StatusConvite = Field(..., description="Status atual do convite")
    nome: Optional[str] = Field(default=None, description="Nome travado no convite")
    email: Optional[str] = Field(default=None, description="E-mail travado no convite")
    cpf: Optional[str] = Field(default=None, description="CPF travado no convite")
    perfil: Optional[PerfilUsuario] = Field(default=None, description="Perfil pré-atribuído")
    curso_id: Optional[int] = Field(default=None, description="Curso pré-atribuído")
    mensagem: Optional[str] = Field(default=None, description="Instruções ou motivo de invalidade")


class CadastroViaConviteRequest(BaseModel):
    """Formulário complementar para efetivação de cadastro via convite."""

    cpf: str = Field(..., min_length=11, max_length=14, description="Confirmação do CPF do convite")
    email: str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", description="Confirmação do e-mail do convite")
    senha: str = Field(..., min_length=6, description="Senha de acesso escolhida")
    aceitou_termo_lgpd: bool = Field(..., description="Aceite obrigatório dos termos da LGPD")
    telefone: Optional[str] = Field(default=None, description="Telefone de contato", examples=["(11) 98765-4321"])
    data_nascimento: Optional[str] = Field(default=None, description="Data de nascimento (AAAA-MM-DD)", examples=["1990-05-15"])
    instituicao: Optional[str] = Field(default=None, description="Unidade ou órgão de atuação", examples=["UBS Vila Esperança"])
    formacao: Optional[str] = Field(default=None, description="Formação acadêmica", examples=["Enfermagem"])
    municipio_uf: Optional[str] = Field(default=None, description="Cidade e estado", examples=["Campinas/SP"])
    tempo_graduacao_anos: Optional[int] = Field(default=None, ge=0, description="Anos de formado", examples=[5])
    tempo_experiencia_infantil_anos: Optional[int] = Field(default=None, ge=0, description="Anos de experiência infantil", examples=[3])
    escolaridade: Optional[EscolaridadeEnum] = Field(default=None, description="Nível de escolaridade")
    qual_graduacao: Optional[str] = Field(default=None, description="Qual graduação cursada", examples=["Bacharelado em Enfermagem"])
    profissao: Optional[str] = Field(default=None, description="Profissão ou ocupação")


class UsuarioCriarDiretoRequest(BaseModel):
    """Cadastro administrativo direto (sem convite), restrito ao Gestor — projeto-isd.md."""

    nome: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    cpf: str = Field(..., min_length=11, max_length=14)
    senha: str = Field(..., min_length=6, description="Senha provisória de acesso")
    perfil: PerfilUsuario = Field(..., description="Restrito a gestor, coordenador, secretario ou supervisor")
    estado: Optional[UF] = Field(default=None, description="UF de vínculo com o programa")
    telefone: Optional[str] = Field(default=None)
    instituicao: Optional[str] = Field(default=None)
    formacao: Optional[str] = Field(default=None)


class EsqueciSenhaRequest(BaseModel):
    """Requisição para disparo de recuperação de senha."""

    email: str = Field(
        ...,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        description="E-mail cadastrado na plataforma",
        examples=["carlos.silva@saude.gov.br"],
    )


class RedefinirSenhaRequest(BaseModel):
    """Requisição para redefinição da senha com token de uso único."""

    nova_senha: str = Field(..., min_length=6, description="Nova senha de acesso (mínimo 6 caracteres)")


class DecisaoUsuarioRequest(BaseModel):
    """Aprovação ou recusa de um cadastro pendente."""

    decisao: str = Field(
        ...,
        description="Ação a ser executada: 'aprovar' (torna ativo) ou 'recusar' (torna recusado)",
        examples=["aprovar", "recusar"],
    )
    motivo: Optional[str] = Field(default=None, description="Motivo ou justificativa da decisão")


class PerfilUpdateRequest(BaseModel):
    """Edição de dados pelo próprio usuário autenticado."""

    telefone: Optional[str] = Field(default=None, description="Telefone atualizado")
    senha: Optional[str] = Field(default=None, min_length=6, description="Nova senha se desejar alterar")
    data_nascimento: Optional[str] = Field(default=None)
    instituicao: Optional[str] = Field(default=None)
    formacao: Optional[str] = Field(default=None)
    municipio_uf: Optional[str] = Field(default=None)
    tempo_graduacao_anos: Optional[int] = Field(default=None, ge=0)
    tempo_experiencia_infantil_anos: Optional[int] = Field(default=None, ge=0)
    escolaridade: Optional[EscolaridadeEnum] = Field(default=None)
    qual_graduacao: Optional[str] = Field(default=None)
    profissao: Optional[str] = Field(default=None)

    # Permitidos apenas para Gestor:
    nome: Optional[str] = Field(default=None, min_length=2, max_length=120)
    cpf: Optional[str] = Field(default=None, min_length=11, max_length=14)
