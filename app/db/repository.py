"""Camada de repositório de dados abstraída (Repository Pattern).

Define a interface abstrata BaseRepository e a implementação em memória
InMemoryMockRepository com suporte a RBAC, controle de convites e recuperação de senha.
"""
from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
from typing import Any, Dict, List, Optional
import unicodedata
import uuid

from sqlalchemy import delete, func, select, true, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.security import get_password_hash
from app.db.schema import (
    certificados,
    convites,
    engine,
    eventos_agenda,
    materiais,
    modulos,
    password_reset_tokens,
    progresso_usuario_modulo,
    solicitacoes_certificacao,
    tentativas,
    usuarios,
)
from app.schemas.agenda import EventoAgenda
from app.schemas.dashboard import DashboardResponse, EncontroResumo, ModuloResumo
from app.schemas.materiais import MaterialResponse, TipoMaterial
from app.schemas.usuarios import (
    EscolaridadeEnum,
    EtapaInstrutor,
    PerfilUsuario,
    StatusConvite,
    StatusUsuario,
)


def _clean_cpf(cpf: str) -> str:
    """Remove caracteres não numéricos do CPF."""
    return "".join(c for c in cpf if c.isdigit())


def _clean_email(email: str) -> str:
    """Normaliza o e-mail em minúsculas e sem espaços."""
    return email.strip().lower()


def _val(value: Any) -> Any:
    """Normaliza um Enum (ou já-string) pro valor cru gravado nas colunas VARCHAR."""
    return value.value if hasattr(value, "value") else value


def _parse_date(value: Any) -> Optional[date]:
    """Aceita 'AAAA-MM-DD' (vindo dos schemas, tipados como str) ou já um date."""
    if value is None or isinstance(value, date):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


class BaseRepository(ABC):
    """Interface abstrata do Repositório de Dados."""

    # Usuários
    @abstractmethod
    def get_user_by_cpf(self, cpf: str) -> Optional[Dict[str, Any]]:
        """Busca usuário pelo CPF."""
        pass

    @abstractmethod
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Busca usuário pelo ID."""
        pass

    @abstractmethod
    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Busca usuário pelo e-mail."""
        pass

    @abstractmethod
    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Cria e persiste um novo usuário."""
        pass

    @abstractmethod
    def list_usuarios(
        self,
        filtro_ids: Optional[List[int]] = None,
        status: Optional[StatusUsuario] = None,
        curso_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Lista usuários aplicando filtros de escopo, status e curso."""
        pass

    @abstractmethod
    def get_usuarios_subordinados(self, usuario_id: int) -> List[Dict[str, Any]]:
        """Retorna os usuários vinculados hierarquicamente ao responsável."""
        pass

    @abstractmethod
    def update_usuario_status(
        self,
        usuario_id: int,
        novo_status: StatusUsuario,
        motivo: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Atualiza o status de aprovação de um usuário."""
        pass

    @abstractmethod
    def update_usuario_perfil(
        self,
        usuario_id: int,
        update_data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Atualiza informações do perfil do usuário."""
        pass

    # Convites
    @abstractmethod
    def create_convite(self, convite_data: Dict[str, Any]) -> Dict[str, Any]:
        """Cria e armazena um novo convite de cadastro."""
        pass

    @abstractmethod
    def get_convite_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Busca convite pelo token público."""
        pass

    @abstractmethod
    def get_convite_by_id(self, convite_id: int) -> Optional[Dict[str, Any]]:
        """Busca convite pelo ID numérico."""
        pass

    @abstractmethod
    def list_convites(
        self,
        criado_por_id: Optional[int] = None,
        status: Optional[StatusConvite] = None,
    ) -> List[Dict[str, Any]]:
        """Lista convites com filtros opcionais de emissor e status."""
        pass

    @abstractmethod
    def cancelar_convite(self, convite_id: int) -> Optional[Dict[str, Any]]:
        """Cancela um convite existente."""
        pass

    @abstractmethod
    def reenviar_convite(self, convite_id: int) -> Optional[Dict[str, Any]]:
        """Renova a validade e status de um convite."""
        pass

    @abstractmethod
    def marcar_convite_usado(self, token: str) -> bool:
        """Marca o convite como consumido."""
        pass

    @abstractmethod
    def create_usuario_via_convite(
        self,
        convite_token: str,
        dados_cadastro: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Efetiva o cadastro de usuário originado de um convite com status pendente."""
        pass

    # Recuperação de Senha
    @abstractmethod
    def create_password_reset_token(self, email: str) -> str:
        """Gera e registra um token de redefinição de senha."""
        pass

    @abstractmethod
    def verify_password_reset_token(self, token: str) -> Optional[str]:
        """Valida se o token de recuperação é válido e retorna o e-mail."""
        pass

    @abstractmethod
    def update_password_by_token(self, token: str, new_password_hash: str) -> bool:
        """Aplica a nova senha associada ao token de recuperação."""
        pass

    # Dashboard
    @abstractmethod
    def get_dashboard(self, cpf: str) -> DashboardResponse:
        """Retorna os dados consolidados do dashboard do aluno."""
        pass

    # Módulos do Curso
    @abstractmethod
    def get_modulos(self, cpf: str) -> List[ModuloResumo]:
        """Lista os módulos do curso e o progresso do aluno."""
        pass

    @abstractmethod
    def get_modulo_by_id(self, modulo_id: int) -> Optional[Dict[str, Any]]:
        """Busca detalhes de um módulo pelo ID."""
        pass

    # Agenda
    @abstractmethod
    def get_eventos_agenda(self, mes: int, ano: int) -> List[EventoAgenda]:
        """Lista os eventos da agenda filtrados por mês e ano."""
        pass

    # Materiais
    @abstractmethod
    def get_materiais(
        self,
        busca: Optional[str] = None,
        tipo: Optional[TipoMaterial] = None,
    ) -> List[MaterialResponse]:
        """Lista materiais didáticos com filtros opcionais de busca e tipo."""
        pass

    # Avaliações & Tentativas
    @abstractmethod
    def get_tentativas(self, cpf: str, modulo_id: int) -> List[Dict[str, Any]]:
        """Retorna o histórico de tentativas do aluno em determinado módulo."""
        pass

    @abstractmethod
    def registrar_tentativa(
        self,
        cpf: str,
        modulo_id: int,
        nota: float,
        aprovado: bool,
    ) -> Dict[str, Any]:
        """Registra uma nova tentativa de avaliação para o aluno."""
        pass

    # Certificados
    @abstractmethod
    def emitir_certificado(
        self,
        cpf: str,
        modulo_id: int,
        titulo: str,
        aluno_nome: str,
    ) -> Dict[str, Any]:
        """Gera e armazena um certificado com hash único válido por 24 meses."""
        pass

    @abstractmethod
    def get_certificado_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        """Consulta um certificado pelo seu código hash único de validação."""
        pass

    @abstractmethod
    def liberar_tentativas_tutoria(self, cpf: str, modulo_id: int) -> None:
        """Permite que a tutoria desbloqueie novas tentativas para o aluno."""
        pass

    # Solicitações de Certificação (aprovação em 2 instâncias — projeto-isd.md)
    @abstractmethod
    def criar_solicitacao_certificacao(
        self,
        usuario_id: int,
        usuario_nome: str,
        usuario_perfil: str,
        responsavel_id: Optional[int],
        modulo_id: int,
        modulo_titulo: str,
        nota: float,
    ) -> Dict[str, Any]:
        """Cria uma solicitação de certificação aguardando aprovação do formador direto."""
        pass

    @abstractmethod
    def get_solicitacao_certificacao_by_id(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Busca uma solicitação de certificação pelo ID."""
        pass

    @abstractmethod
    def list_solicitacoes_certificacao(
        self,
        filtro_ids: Optional[List[int]] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Lista solicitações de certificação, opcionalmente filtradas por escopo e status."""
        pass

    @abstractmethod
    def decidir_solicitacao_certificacao(
        self,
        solicitacao_id: int,
        novo_status: str,
        decisor_id: int,
        certificado: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Atualiza o status de uma solicitação de certificação (aprovação/validação/recusa)."""
        pass


class InMemoryMockRepository(BaseRepository):
    """Implementação em memória (Mock) para desenvolvimento e testes desacoplados."""

    def __init__(self) -> None:
        self.usuarios: Dict[str, Dict[str, Any]] = {}
        self.convites: Dict[str, Dict[str, Any]] = {}  # token -> convite
        self.convites_por_id: Dict[int, Dict[str, Any]] = {}  # id -> convite
        self.password_reset_tokens: Dict[str, Dict[str, Any]] = {}  # token -> {email, expira_em, usado}
        self.modulos: List[Dict[str, Any]] = []
        self.eventos_agenda: List[Dict[str, Any]] = []
        self.materiais: List[Dict[str, Any]] = []
        self.tentativas: Dict[str, List[Dict[str, Any]]] = {}  # key: f"{cpf}:{modulo_id}"
        self.certificados: Dict[str, Dict[str, Any]] = {}  # key: codigo_validacao
        self.solicitacoes_certificacao: Dict[int, Dict[str, Any]] = {}  # id -> solicitação
        self._user_id_seq = 1
        self._convite_id_seq = 1
        self._solicitacao_id_seq = 1
        self._seed_mock_data()

    def _seed_mock_data(self) -> None:
        """Inicializa os dados falsos realistas do sistema."""
        now = datetime.now(timezone.utc)

        # 1. Usuários Mockados com Hierarquia Completa RBAC
        # 1.1 Gestor Regional
        u_gestor = {
            "id": self._user_id_seq,
            "cpf": "11122233344",
            "nome": "Dr. Roberto Mendes",
            "email": "roberto.mendes@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.GESTOR,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": None,
            "responsavel_nome": None,
            "telefone": "(11) 98111-2233",
            "instituicao": "Secretaria Estadual de Saúde",
            "profissao": "Gestor de Políticas Públicas",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=90),
            "progresso_modulos": {1: 100, 2: 100, 3: 100, 4: 100},
        }
        self.usuarios[u_gestor["cpf"]] = u_gestor
        self._user_id_seq += 1

        # 1.2 Coordenadora Pedagógica (vinculada ao Gestor)
        u_coordenador = {
            "id": self._user_id_seq,
            "cpf": "22233344455",
            "nome": "Profa. Helena Ramos",
            "email": "helena.ramos@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.COORDENADOR,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": u_gestor["id"],
            "responsavel_nome": u_gestor["nome"],
            "telefone": "(11) 98222-3344",
            "instituicao": "Escola de Saúde Pública",
            "profissao": "Coordenadora Pedagógica",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=80),
            "progresso_modulos": {1: 100, 2: 100, 3: 100, 4: 100},
        }
        self.usuarios[u_coordenador["cpf"]] = u_coordenador
        self._user_id_seq += 1

        # 1.2b Secretária (mesmo escopo do Coordenador, vinculada ao Gestor)
        u_secretario = {
            "id": self._user_id_seq,
            "cpf": "33344455566",
            "nome": "Marcela Nunes",
            "email": "marcela.nunes@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.SECRETARIO,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": u_gestor["id"],
            "responsavel_nome": u_gestor["nome"],
            "telefone": "(11) 98333-4455",
            "instituicao": "Secretaria Estadual de Saúde",
            "profissao": "Secretária Executiva",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=75),
            "progresso_modulos": {1: 100, 2: 100, 3: 100, 4: 100},
        }
        self.usuarios[u_secretario["cpf"]] = u_secretario
        self._user_id_seq += 1

        # 1.2c Supervisora (forma os Instrutores, vinculada à Coordenadora Helena)
        u_supervisor = {
            "id": self._user_id_seq,
            "cpf": "33355577799",
            "nome": "Dra. Beatriz Lopes",
            "email": "beatriz.lopes@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.SUPERVISOR,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": u_coordenador["id"],
            "responsavel_nome": u_coordenador["nome"],
            "telefone": "(11) 98355-7799",
            "instituicao": "Escola de Saúde Pública",
            "profissao": "Médica Supervisora de Ensino",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=70),
            "progresso_modulos": {1: 100, 2: 100, 3: 100, 4: 100},
        }
        self.usuarios[u_supervisor["cpf"]] = u_supervisor
        self._user_id_seq += 1

        # 1.3 Instrutor (Carlos Eduardo Silva - Usuário de Teste Padrão), já certificado e
        # formando Facilitadores — etapa_instrutor=FORMADOR, vinculado à Supervisora Beatriz.
        test_cpf = "12345678900"
        u_instrutor = {
            "id": self._user_id_seq,
            "cpf": test_cpf,
            "nome": "Carlos Eduardo Silva",
            "email": "carlos.silva@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.INSTRUTOR,
            "etapa_instrutor": EtapaInstrutor.FORMADOR,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": u_supervisor["id"],
            "responsavel_nome": u_supervisor["nome"],
            "telefone": "(11) 98444-5566",
            "instituicao": "Unidade Básica de Saúde Central",
            "profissao": "Enfermeiro da Família - APS",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=60),
            "progresso_modulos": {
                1: 100,  # Módulo 1 Concluído
                2: 65,   # Módulo 2 Em Andamento
                3: 0,    # Módulo 3 Não Iniciado
                4: 0,    # Módulo 4 Não Iniciado
            },
        }
        self.usuarios[test_cpf] = u_instrutor
        self._user_id_seq += 1

        # 1.3b Instrutor em formação (aluno, ainda sendo formado pela Supervisora Beatriz) —
        # consome a trilha de curso como um Facilitador (etapa_instrutor=FORMACAO).
        u_instrutor_aluno = {
            "id": self._user_id_seq,
            "cpf": "99977766655",
            "nome": "Fernando Costa",
            "email": "fernando.costa@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.INSTRUTOR,
            "etapa_instrutor": EtapaInstrutor.FORMACAO,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": u_supervisor["id"],
            "responsavel_nome": u_supervisor["nome"],
            "telefone": "(11) 98988-7776",
            "instituicao": "UBS Nova Esperança",
            "profissao": "Técnico de Enfermagem",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=20),
            "progresso_modulos": {1: 50, 2: 0, 3: 0, 4: 0},
        }
        self.usuarios[u_instrutor_aluno["cpf"]] = u_instrutor_aluno
        self._user_id_seq += 1

        # 1.5 Facilitadora (Juliana Costa, vinculada ao Instrutor Carlos)
        u_facilitador = {
            "id": self._user_id_seq,
            "cpf": "55566677788",
            "nome": "Juliana Costa",
            "email": "juliana.costa@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.FACILITADOR,
            "status": StatusUsuario.ATIVO,
            "curso_id": 1,
            "responsavel_id": u_instrutor["id"],
            "responsavel_nome": u_instrutor["nome"],
            "telefone": "(11) 98555-6677",
            "instituicao": "UBS Jardim Esperança",
            "profissao": "Facilitadora Comunitária",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=40),
            "progresso_modulos": {1: 100, 2: 40, 3: 0, 4: 0},
        }
        self.usuarios[u_facilitador["cpf"]] = u_facilitador
        self._user_id_seq += 1

        # 1.6 Usuário com status PENDENTE de aprovação (Lucas Ferreira, vinculado a Carlos)
        u_pendente = {
            "id": self._user_id_seq,
            "cpf": "44455566677",
            "nome": "Lucas Ferreira",
            "email": "lucas.ferreira@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.FACILITADOR,
            "status": StatusUsuario.PENDENTE,
            "curso_id": 1,
            "responsavel_id": u_instrutor["id"],
            "responsavel_nome": u_instrutor["nome"],
            "telefone": "(11) 98666-7788",
            "instituicao": "UBS Vila Nova",
            "profissao": "Agente Comunitário de Saúde",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=2),
            "progresso_modulos": {1: 0, 2: 0, 3: 0, 4: 0},
        }
        self.usuarios[u_pendente["cpf"]] = u_pendente
        self._user_id_seq += 1

        # 1.7 Usuário com status RECUSADO (Tatiane Alves)
        u_recusado = {
            "id": self._user_id_seq,
            "cpf": "66677788899",
            "nome": "Tatiane Alves",
            "email": "tatiane.alves@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.FACILITADOR,
            "status": StatusUsuario.RECUSADO,
            "curso_id": 1,
            "responsavel_id": u_instrutor["id"],
            "responsavel_nome": u_instrutor["nome"],
            "telefone": "(11) 98777-8899",
            "instituicao": "UBS Primavera",
            "profissao": "Técnica de Enfermagem",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=15),
            "progresso_modulos": {1: 0, 2: 0, 3: 0, 4: 0},
        }
        self.usuarios[u_recusado["cpf"]] = u_recusado
        self._user_id_seq += 1

        # 1.8 Usuário com status DESATIVADO (Rodrigo Antunes)
        u_desativado = {
            "id": self._user_id_seq,
            "cpf": "77766655544",
            "nome": "Rodrigo Antunes",
            "email": "rodrigo.antunes@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.INSTRUTOR,
            "etapa_instrutor": EtapaInstrutor.FORMADOR,
            "status": StatusUsuario.DESATIVADO,
            "curso_id": 1,
            "responsavel_id": u_supervisor["id"],
            "responsavel_nome": u_supervisor["nome"],
            "telefone": "(11) 98888-9900",
            "instituicao": "UBS Santo Amaro",
            "profissao": "Médico de Família",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=100),
            "progresso_modulos": {1: 100, 2: 100, 3: 0, 4: 0},
        }
        self.usuarios[u_desativado["cpf"]] = u_desativado
        self._user_id_seq += 1

        # 1.9 Usuário Legado Antigo Pendente (para endpoint /usuarios/legados)
        u_legado = {
            "id": self._user_id_seq,
            "cpf": "88899900011",
            "nome": "Antônio Legado Silva",
            "email": "antonio.legado@saude.gov.br",
            "senha_hash": get_password_hash("123456"),
            "perfil": PerfilUsuario.FACILITADOR,
            "status": StatusUsuario.PENDENTE,
            "curso_id": 1,
            "responsavel_id": u_instrutor["id"],
            "responsavel_nome": u_instrutor["nome"],
            "telefone": "(11) 98999-0011",
            "instituicao": "UBS Histórica",
            "profissao": "Agente de Saúde",
            "aceitou_termo_lgpd": True,
            "criado_em": now - timedelta(days=120),  # Cadastro de 4 meses atrás
            "progresso_modulos": {1: 0, 2: 0, 3: 0, 4: 0},
        }
        self.usuarios[u_legado["cpf"]] = u_legado
        self._user_id_seq += 1

        # 2. Convites Iniciais Mockados
        # 2.1 Convite Válido para teste
        c_valido = {
            "id": self._convite_id_seq,
            "token": "convite-valido-teste-2026",
            "nome": "Mariana Lima",
            "email": "mariana.lima@saude.gov.br",
            "cpf": "77788899900",
            "perfil": PerfilUsuario.FACILITADOR,
            "curso_id": 1,
            "responsavel_id": u_instrutor["id"],
            "criado_por_id": u_instrutor["id"],
            "status": StatusConvite.ENVIADO,
            "criado_em": now - timedelta(hours=2),
            "expira_em": now + timedelta(days=7),
            "link_cadastro": "/convite/convite-valido-teste-2026",
        }
        self.convites[c_valido["token"]] = c_valido
        self.convites_por_id[c_valido["id"]] = c_valido
        self._convite_id_seq += 1

        # 2.2 Convite Expirado para teste
        c_expirado = {
            "id": self._convite_id_seq,
            "token": "convite-expirado-teste",
            "nome": "Paulo Souza",
            "email": "paulo.souza@saude.gov.br",
            "cpf": "11199988822",
            "perfil": PerfilUsuario.FACILITADOR,
            "curso_id": 1,
            "responsavel_id": u_instrutor["id"],
            "criado_por_id": u_instrutor["id"],
            "status": StatusConvite.EXPIRADO,
            "criado_em": now - timedelta(days=10),
            "expira_em": now - timedelta(days=3),
            "link_cadastro": "/convite/convite-expirado-teste",
        }
        self.convites[c_expirado["token"]] = c_expirado
        self.convites_por_id[c_expirado["id"]] = c_expirado
        self._convite_id_seq += 1

        # 3. Token pré-semeado de recuperação de senha
        self.password_reset_tokens["token-reset-senha-teste"] = {
            "email": "carlos.silva@saude.gov.br",
            "expira_em": now + timedelta(hours=2),
            "usado": False,
        }

        # 4. Módulos da Trilha Formativa
        self.modulos = [
            {
                "id": 1,
                "titulo": "Módulo 1: Fundamentos e Diretrizes da Atenção Primária no SUS",
                "descricao": "Princípios basilares da APS, territorialização, adscrição de clientela e atributos do cuidado.",
                "carga_horaria_horas": 30,
                "ordem": 1,
                "conclui_trilha": False,
            },
            {
                "id": 2,
                "titulo": "Módulo 2: Manejo Clínico de Doenças Crônicas na APS",
                "descricao": "Estratificação de risco cardiovascular, metas glicêmicas no diabetes e acompanhamento multiprofissional.",
                "carga_horaria_horas": 45,
                "ordem": 2,
                "conclui_trilha": False,
            },
            {
                "id": 3,
                "titulo": "Módulo 3: Protocolos de Urgência e Emergência no Ambiente da UBS",
                "descricao": "Suporte básico de vida, anafilaxia, dor torácica aguda e classificação de risco na recepção.",
                "carga_horaria_horas": 30,
                "ordem": 3,
                "conclui_trilha": False,
            },
            {
                "id": 4,
                "titulo": "Módulo 4: Gestão do Cuidado e Prontuário Eletrônico do Cidadão (PEC)",
                "descricao": "Registro clínico com método SOAP, vigilância em saúde e indicadores estratégicos do Previne Brasil.",
                "carga_horaria_horas": 35,
                "ordem": 4,
                "conclui_trilha": True,  # Conclui a trilha de formação completa
            },
        ]

        # 5. Agenda de Encontros / Eventos
        self.eventos_agenda = [
            {
                "id": 1,
                "titulo": "Mentoria Clínica: Casos Complexos de Hipertensão e Diabetes",
                "descricao": "Discussão interativa de condutas clínicas e ajuste terapêutico com especialistas da tutoria.",
                "data_inicio": datetime(2026, 10, 28, 19, 0, tzinfo=timezone.utc),
                "data_fim": datetime(2026, 10, 28, 20, 30, tzinfo=timezone.utc),
                "tipo": "mentoria",
                "link_acesso": "https://meet.google.com/cst-aps-2026",
            },
            {
                "id": 2,
                "titulo": "Oficina Prática: Avaliação de Feridas e Coberturas Especiais",
                "descricao": "Abordagem prática de desbridamento e indicação de coberturas em lesões de membros inferiores.",
                "data_inicio": datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc),
                "data_fim": datetime(2026, 11, 5, 17, 0, tzinfo=timezone.utc),
                "tipo": "aula",
                "link_acesso": "https://zoom.us/j/cst-oficina-feridas",
            },
            {
                "id": 3,
                "titulo": "Webinar: Atualizações do Calendário Vacinal 2026",
                "descricao": "Novas diretrizes do PNI, esquemas vacinais para imunocomprometidos e vacinação em idosos.",
                "data_inicio": datetime(2026, 11, 18, 19, 30, tzinfo=timezone.utc),
                "data_fim": datetime(2026, 11, 18, 21, 0, tzinfo=timezone.utc),
                "tipo": "webinar",
                "link_acesso": "https://youtube.com/live/cst-vacinas-2026",
            },
            {
                "id": 4,
                "titulo": "Avaliação Regimental: Módulo 2",
                "descricao": "Período para submissão do teste avaliativo do Módulo 2 sobre Manejo de Doenças Crônicas.",
                "data_inicio": datetime(2026, 10, 29, 8, 0, tzinfo=timezone.utc),
                "data_fim": datetime(2026, 10, 31, 23, 59, tzinfo=timezone.utc),
                "tipo": "prova",
                "link_acesso": None,
            },
            {
                "id": 5,
                "titulo": "Seminário de Integração Ensino-Serviço na APS",
                "descricao": "Apresentação dos relatos de experiência dos alunos em suas respectivas unidades de saúde.",
                "data_inicio": datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc),
                "data_fim": datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc),
                "tipo": "entrega",
                "link_acesso": "https://meet.google.com/cst-seminario-integracao",
            },
        ]

        # 6. Materiais Didáticos
        self.materiais = [
            {
                "id": 1,
                "titulo": "Guia Clínico de Hipertensão Arterial Sistêmica na APS",
                "tipo": TipoMaterial.GUIA,
                "url_acesso": "https://materiais.saude.gov.br/guias/has_aps_2026.pdf",
                "data_publicacao": datetime(2026, 10, 1, 10, 0, tzinfo=timezone.utc),
                "modulo_associado_id": 2,
            },
            {
                "id": 2,
                "titulo": "Videoaula: Exame Físico Cardiovascular e Ausculta Clínica",
                "tipo": TipoMaterial.VIDEO,
                "url_acesso": "https://videos.saude.gov.br/aulas/exame_fisico_cv.mp4",
                "data_publicacao": datetime(2026, 10, 5, 14, 30, tzinfo=timezone.utc),
                "modulo_associado_id": 2,
            },
            {
                "id": 3,
                "titulo": "Manual Instrutivo do Prontuário Eletrônico do Cidadão (PEC)",
                "tipo": TipoMaterial.GUIA,
                "url_acesso": "https://materiais.saude.gov.br/manuais/e-sus_aps_manual.pdf",
                "data_publicacao": datetime(2026, 9, 20, 8, 0, tzinfo=timezone.utc),
                "modulo_associado_id": 4,
            },
            {
                "id": 4,
                "titulo": "Atividade Prática: Estudo de Caso Clínico - Rastreamento de Diabetes",
                "tipo": TipoMaterial.ATIVIDADE,
                "url_acesso": "https://plataforma.saude.gov.br/atividades/caso_diabetes_modulo2.pdf",
                "data_publicacao": datetime(2026, 10, 12, 11, 0, tzinfo=timezone.utc),
                "modulo_associado_id": 2,
            },
            {
                "id": 5,
                "titulo": "Videoaula: Abordagem Familiar e Genograma na Estratégia de Saúde da Família",
                "tipo": TipoMaterial.VIDEO,
                "url_acesso": "https://videos.saude.gov.br/aulas/genograma_familia.mp4",
                "data_publicacao": datetime(2026, 9, 15, 9, 0, tzinfo=timezone.utc),
                "modulo_associado_id": 1,
            },
            {
                "id": 6,
                "titulo": "Guia Prático: Notificação Compulsória e Vigilância Epidemiológica",
                "tipo": TipoMaterial.GUIA,
                "url_acesso": "https://materiais.saude.gov.br/guias/vigilancia_notificacao.pdf",
                "data_publicacao": datetime(2026, 9, 28, 16, 0, tzinfo=timezone.utc),
                "modulo_associado_id": 3,
            },
            {
                "id": 7,
                "titulo": "Atividade de Fixação: Simulado de Urgências e Emergências na UBS",
                "tipo": TipoMaterial.ATIVIDADE,
                "url_acesso": "https://plataforma.saude.gov.br/atividades/simulado_urgencias.pdf",
                "data_publicacao": datetime(2026, 10, 14, 15, 0, tzinfo=timezone.utc),
                "modulo_associado_id": 3,
            },
        ]

    # --- Implementações de Usuários ---

    def get_user_by_cpf(self, cpf: str) -> Optional[Dict[str, Any]]:
        clean = _clean_cpf(cpf)
        return self.usuarios.get(clean)

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        for user in self.usuarios.values():
            if user["id"] == user_id:
                return user
        return None

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        clean = _clean_email(email)
        for user in self.usuarios.values():
            if _clean_email(user["email"]) == clean:
                return user
        return None

    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        cpf = _clean_cpf(user_data["cpf"])
        now = datetime.now(timezone.utc)
        new_user = {
            "id": self._user_id_seq,
            "cpf": cpf,
            "nome": user_data["nome"],
            "email": user_data["email"],
            "senha_hash": get_password_hash(user_data["senha"]),
            "perfil": user_data.get("perfil", PerfilUsuario.FACILITADOR),
            "status": user_data.get("status", StatusUsuario.ATIVO),
            "curso_id": user_data.get("curso_id", 1),
            "responsavel_id": user_data.get("responsavel_id"),
            "responsavel_nome": user_data.get("responsavel_nome"),
            "telefone": user_data.get("telefone"),
            "data_nascimento": user_data.get("data_nascimento"),
            "instituicao": user_data.get("instituicao"),
            "formacao": user_data.get("formacao"),
            "municipio_uf": user_data.get("municipio_uf"),
            "estado": user_data.get("estado"),
            "tempo_graduacao_anos": user_data.get("tempo_graduacao_anos"),
            "tempo_experiencia_infantil_anos": user_data.get("tempo_experiencia_infantil_anos"),
            "escolaridade": user_data.get("escolaridade"),
            "qual_graduacao": user_data.get("qual_graduacao"),
            "aceitou_termo_lgpd": user_data.get("aceitou_termo_lgpd", False),
            "profissao": user_data.get("profissao", "Profissional de Saúde"),
            "criado_em": now,
            "progresso_modulos": {m["id"]: 0 for m in self.modulos},
        }
        self.usuarios[cpf] = new_user
        self._user_id_seq += 1
        return new_user

    def list_usuarios(
        self,
        filtro_ids: Optional[List[int]] = None,
        status: Optional[StatusUsuario] = None,
        curso_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        resultado = []
        for u in self.usuarios.values():
            # Filtro por IDs (escopo hierárquico)
            if filtro_ids is not None and u["id"] not in filtro_ids:
                continue
            # Filtro por status
            if status is not None and u.get("status") != status:
                continue
            # Filtro por curso
            if curso_id is not None and u.get("curso_id") != curso_id:
                continue
            resultado.append(deepcopy(u))
        resultado.sort(key=lambda x: x["id"])
        return resultado

    def get_usuarios_subordinados(self, usuario_id: int) -> List[Dict[str, Any]]:
        """Retorna todos os usuários cujo responsavel_id seja o usuario_id."""
        return [deepcopy(u) for u in self.usuarios.values() if u.get("responsavel_id") == usuario_id]

    def update_usuario_status(
        self,
        usuario_id: int,
        novo_status: StatusUsuario,
        motivo: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        user = self.get_user_by_id(usuario_id)
        if not user:
            return None
        user["status"] = novo_status
        if motivo:
            user["motivo_status"] = motivo
        return deepcopy(user)

    def update_usuario_perfil(
        self,
        usuario_id: int,
        update_data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        user = self.get_user_by_id(usuario_id)
        if not user:
            return None

        # Campos atualizáveis
        for field, value in update_data.items():
            if value is not None and field != "id":
                if field == "senha":
                    user["senha_hash"] = get_password_hash(value)
                elif field == "cpf":
                    clean = _clean_cpf(value)
                    # Se alterou CPF, atualiza a chave no dict de usuários
                    old_cpf = user["cpf"]
                    if clean != old_cpf:
                        del self.usuarios[old_cpf]
                        user["cpf"] = clean
                        self.usuarios[clean] = user
                else:
                    user[field] = value

        return deepcopy(user)

    # --- Implementações de Convites ---

    def create_convite(self, convite_data: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        clean_cpf = _clean_cpf(convite_data["cpf"])
        clean_email = _clean_email(convite_data["email"])
        token = convite_data.get("token") or f"convite-{uuid.uuid4().hex[:16]}"
        expira_em = now + timedelta(days=7)

        convite = {
            "id": self._convite_id_seq,
            "token": token,
            "nome": convite_data["nome"],
            "email": clean_email,
            "cpf": clean_cpf,
            "perfil": convite_data["perfil"],
            "curso_id": convite_data.get("curso_id", 1),
            "responsavel_id": convite_data.get("responsavel_id"),
            "criado_por_id": convite_data.get("criado_por_id"),
            "estado": convite_data.get("estado"),
            "status": StatusConvite.ENVIADO,
            "criado_em": now,
            "expira_em": expira_em,
            "link_cadastro": f"/convite/{token}",
        }
        self.convites[token] = convite
        self.convites_por_id[convite["id"]] = convite
        self._convite_id_seq += 1
        return deepcopy(convite)

    def get_convite_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        c = self.convites.get(token.strip())
        if not c:
            return None
        # Verifica se expirou automaticamente
        now = datetime.now(timezone.utc)
        if c["status"] == StatusConvite.ENVIADO and c["expira_em"] < now:
            c["status"] = StatusConvite.EXPIRADO
        return deepcopy(c)

    def get_convite_by_id(self, convite_id: int) -> Optional[Dict[str, Any]]:
        c = self.convites_por_id.get(convite_id)
        if not c:
            return None
        now = datetime.now(timezone.utc)
        if c["status"] == StatusConvite.ENVIADO and c["expira_em"] < now:
            c["status"] = StatusConvite.EXPIRADO
        return deepcopy(c)

    def list_convites(
        self,
        criado_por_id: Optional[int] = None,
        status: Optional[StatusConvite] = None,
    ) -> List[Dict[str, Any]]:
        now = datetime.now(timezone.utc)
        resultado = []
        for c in self.convites_por_id.values():
            if c["status"] == StatusConvite.ENVIADO and c["expira_em"] < now:
                c["status"] = StatusConvite.EXPIRADO

            if criado_por_id is not None and c.get("criado_por_id") != criado_por_id:
                continue
            if status is not None and c.get("status") != status:
                continue
            resultado.append(deepcopy(c))
        resultado.sort(key=lambda x: x["id"], reverse=True)
        return resultado

    def cancelar_convite(self, convite_id: int) -> Optional[Dict[str, Any]]:
        c = self.convites_por_id.get(convite_id)
        if not c:
            return None
        c["status"] = StatusConvite.CANCELADO
        # Atualiza no mapa por token também
        if c["token"] in self.convites:
            self.convites[c["token"]]["status"] = StatusConvite.CANCELADO
        return deepcopy(c)

    def reenviar_convite(self, convite_id: int) -> Optional[Dict[str, Any]]:
        c = self.convites_por_id.get(convite_id)
        if not c:
            return None
        now = datetime.now(timezone.utc)
        c["status"] = StatusConvite.ENVIADO
        c["expira_em"] = now + timedelta(days=7)
        if c["token"] in self.convites:
            self.convites[c["token"]]["status"] = StatusConvite.ENVIADO
            self.convites[c["token"]]["expira_em"] = c["expira_em"]
        return deepcopy(c)

    def marcar_convite_usado(self, token: str) -> bool:
        c = self.convites.get(token.strip())
        if not c:
            return False
        c["status"] = StatusConvite.USADO
        if c["id"] in self.convites_por_id:
            self.convites_por_id[c["id"]]["status"] = StatusConvite.USADO
        return True

    def create_usuario_via_convite(
        self,
        convite_token: str,
        dados_cadastro: Dict[str, Any],
    ) -> Dict[str, Any]:
        convite = self.convites.get(convite_token.strip())
        if not convite:
            raise ValueError("Convite não encontrado.")

        # Obtém nome do responsável
        resp_nome = None
        if convite.get("responsavel_id"):
            resp = self.get_user_by_id(convite["responsavel_id"])
            if resp:
                resp_nome = resp["nome"]

        now = datetime.now(timezone.utc)
        clean_cpf = _clean_cpf(dados_cadastro["cpf"])
        clean_email = _clean_email(dados_cadastro["email"])

        novo_usuario = {
            "id": self._user_id_seq,
            "cpf": clean_cpf,
            "nome": convite["nome"],
            "email": clean_email,
            "senha_hash": get_password_hash(dados_cadastro["senha"]),
            "perfil": convite["perfil"],
            # Instrutor entra como aluno; vira formador quando a certificação é validada.
            "etapa_instrutor": EtapaInstrutor.FORMACAO if convite["perfil"] == "instrutor" else None,
            "status": StatusUsuario.PENDENTE,  # Conforme regra: status pendente aguardando aprovação
            "curso_id": convite.get("curso_id", 1),
            "responsavel_id": convite.get("responsavel_id"),
            "responsavel_nome": resp_nome,
            "telefone": dados_cadastro.get("telefone"),
            "data_nascimento": dados_cadastro.get("data_nascimento"),
            "instituicao": dados_cadastro.get("instituicao"),
            "formacao": dados_cadastro.get("formacao"),
            "municipio_uf": dados_cadastro.get("municipio_uf"),
            "estado": convite.get("estado"),
            "tempo_graduacao_anos": dados_cadastro.get("tempo_graduacao_anos"),
            "tempo_experiencia_infantil_anos": dados_cadastro.get("tempo_experiencia_infantil_anos"),
            "escolaridade": dados_cadastro.get("escolaridade"),
            "qual_graduacao": dados_cadastro.get("qual_graduacao"),
            "aceitou_termo_lgpd": dados_cadastro.get("aceitou_termo_lgpd", True),
            "profissao": dados_cadastro.get("profissao", "Profissional de Saúde"),
            "criado_em": now,
            "progresso_modulos": {m["id"]: 0 for m in self.modulos},
        }

        self.usuarios[clean_cpf] = novo_usuario
        self._user_id_seq += 1
        self.marcar_convite_usado(convite_token)
        return deepcopy(novo_usuario)

    # --- Recuperação de Senha ---

    def create_password_reset_token(self, email: str) -> str:
        clean = _clean_email(email)
        token = f"reset-{uuid.uuid4().hex}"
        now = datetime.now(timezone.utc)
        self.password_reset_tokens[token] = {
            "email": clean,
            "expira_em": now + timedelta(hours=2),
            "usado": False,
        }
        return token

    def verify_password_reset_token(self, token: str) -> Optional[str]:
        reg = self.password_reset_tokens.get(token.strip())
        if not reg:
            return None
        now = datetime.now(timezone.utc)
        if reg["usado"] or reg["expira_em"] < now:
            return None
        return reg["email"]

    def update_password_by_token(self, token: str, new_password_hash: str) -> bool:
        email = self.verify_password_reset_token(token)
        if not email:
            return False
        user = self.get_user_by_email(email)
        if not user:
            return False
        user["senha_hash"] = new_password_hash
        self.password_reset_tokens[token.strip()]["usado"] = True
        return True

    # --- Implementações de Dashboard ---

    def get_dashboard(self, cpf: str) -> DashboardResponse:
        clean = _clean_cpf(cpf)
        user = self.usuarios.get(clean)

        # Módulo em andamento
        modulo_em_andamento = None
        progresso_modulos = user["progresso_modulos"] if user and "progresso_modulos" in user else {1: 100, 2: 65, 3: 0, 4: 0}

        for m in self.modulos:
            m_id = m["id"]
            p = progresso_modulos.get(m_id, 0)
            if 0 < p < 100:
                modulo_em_andamento = ModuloResumo(
                    id=m_id,
                    titulo=m["titulo"],
                    progresso_percentual=p,
                )
                break

        if not modulo_em_andamento:
            for m in self.modulos:
                m_id = m["id"]
                p = progresso_modulos.get(m_id, 0)
                if p < 100:
                    modulo_em_andamento = ModuloResumo(
                        id=m_id,
                        titulo=m["titulo"],
                        progresso_percentual=p,
                    )
                    break

        # Próximo encontro agendado a partir de agora
        now = datetime.now(timezone.utc)
        proximos = [e for e in self.eventos_agenda if e["data_inicio"] >= now]
        proximos.sort(key=lambda x: x["data_inicio"])

        proximo_encontro = None
        if proximos:
            pe = proximos[0]
            proximo_encontro = EncontroResumo(
                id=pe["id"],
                titulo=pe["titulo"],
                data_hora=pe["data_inicio"],
                link_acesso=pe.get("link_acesso"),
            )
        elif self.eventos_agenda:
            pe = self.eventos_agenda[0]
            proximo_encontro = EncontroResumo(
                id=pe["id"],
                titulo=pe["titulo"],
                data_hora=pe["data_inicio"],
                link_acesso=pe.get("link_acesso"),
            )

        # Progresso geral
        total_p = sum(progresso_modulos.values())
        media_p = int(total_p / len(self.modulos)) if self.modulos else 0

        # Materiais recentes
        materiais_recentes = [
            {
                "id": m["id"],
                "titulo": m["titulo"],
                "tipo": m["tipo"].value if hasattr(m["tipo"], "value") else m["tipo"],
                "url_acesso": m["url_acesso"],
                "data_publicacao": m["data_publicacao"].isoformat(),
            }
            for m in self.materiais[:3]
        ]

        return DashboardResponse(
            modulo_em_andamento=modulo_em_andamento,
            proximo_encontro=proximo_encontro,
            progresso_geral_percentual=media_p,
            total_pendencias=2,
            materiais_recentes=materiais_recentes,
        )

    # --- Implementações de Módulos ---

    def get_modulos(self, cpf: str) -> List[ModuloResumo]:
        clean = _clean_cpf(cpf)
        user = self.usuarios.get(clean)
        progresso_modulos = user["progresso_modulos"] if user and "progresso_modulos" in user else {}

        res = []
        for m in self.modulos:
            p = progresso_modulos.get(m["id"], 0)
            res.append(
                ModuloResumo(
                    id=m["id"],
                    titulo=m["titulo"],
                    progresso_percentual=p,
                )
            )
        return res

    def get_modulo_by_id(self, modulo_id: int) -> Optional[Dict[str, Any]]:
        for m in self.modulos:
            if m["id"] == modulo_id:
                return deepcopy(m)
        return None

    # --- Implementações de Agenda ---

    def get_eventos_agenda(self, mes: int, ano: int) -> List[EventoAgenda]:
        resultado = []
        for e in self.eventos_agenda:
            dt = e["data_inicio"]
            if dt.month == mes and dt.year == ano:
                resultado.append(
                    EventoAgenda(
                        id=e["id"],
                        titulo=e["titulo"],
                        descricao=e.get("descricao"),
                        data_inicio=e["data_inicio"],
                        data_fim=e["data_fim"],
                        tipo=e["tipo"],
                    )
                )
        resultado.sort(key=lambda x: x.data_inicio)
        return resultado

    # --- Implementações de Materiais ---

    def get_materiais(
        self,
        busca: Optional[str] = None,
        tipo: Optional[TipoMaterial] = None,
    ) -> List[MaterialResponse]:
        def _strip_accents(text: str) -> str:
            return "".join(
                c for c in unicodedata.normalize("NFD", text)
                if unicodedata.category(c) != "Mn"
            ).lower()

        resultado = []
        for m in self.materiais:
            if tipo is not None and m["tipo"] != tipo:
                continue

            if busca:
                busca_norm = _strip_accents(busca.strip())
                titulo_norm = _strip_accents(m["titulo"])
                if busca_norm not in titulo_norm:
                    continue

            resultado.append(
                MaterialResponse(
                    id=m["id"],
                    titulo=m["titulo"],
                    tipo=m["tipo"],
                    url_acesso=m["url_acesso"],
                    data_publicacao=m["data_publicacao"],
                    modulo_associado_id=m.get("modulo_associado_id"),
                )
            )
        return resultado

    # --- Implementações de Avaliações & Tentativas ---

    def get_tentativas(self, cpf: str, modulo_id: int) -> List[Dict[str, Any]]:
        clean = _clean_cpf(cpf)
        key = f"{clean}:{modulo_id}"
        return deepcopy(self.tentativas.get(key, []))

    def registrar_tentativa(
        self,
        cpf: str,
        modulo_id: int,
        nota: float,
        aprovado: bool,
    ) -> Dict[str, Any]:
        clean = _clean_cpf(cpf)
        key = f"{clean}:{modulo_id}"
        if key not in self.tentativas:
            self.tentativas[key] = []

        numero = len(self.tentativas[key]) + 1
        now = datetime.now(timezone.utc)
        tentativa = {
            "numero": numero,
            "nota": float(nota),
            "aprovado": bool(aprovado),
            "data_hora": now,
        }
        self.tentativas[key].append(tentativa)

        # Atualiza o progresso do usuário no módulo se aprovado
        if aprovado:
            user = self.usuarios.get(clean)
            if user and "progresso_modulos" in user:
                user["progresso_modulos"][modulo_id] = 100

        return tentativa

    # --- Implementações de Certificados ---

    def emitir_certificado(
        self,
        cpf: str,
        modulo_id: int,
        titulo: str,
        aluno_nome: str,
    ) -> Dict[str, Any]:
        clean = _clean_cpf(cpf)
        now = datetime.now(timezone.utc)
        validade = now + timedelta(days=730)  # 24 meses

        raw_seed = f"{clean}:{modulo_id}:{now.isoformat()}:{uuid.uuid4()}"
        sha_hash = hashlib.sha256(raw_seed.encode("utf-8")).hexdigest().upper()
        codigo_validacao = f"CST-{sha_hash[:16]}"

        certificado = {
            "codigo_validacao": codigo_validacao,
            "titulo": titulo,
            "aluno_cpf": clean,
            "aluno_nome": aluno_nome,
            "data_emissao": now,
            "data_validade": validade,
            "valido_por_meses": 24,
            "link_autenticidade": f"https://cst-saude.gov.br/certificados/validar?codigo={codigo_validacao}",
        }
        self.certificados[codigo_validacao] = certificado
        return certificado

    def get_certificado_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        cod = codigo.strip().upper()
        return deepcopy(self.certificados.get(cod))

    def liberar_tentativas_tutoria(self, cpf: str, modulo_id: int) -> None:
        clean = _clean_cpf(cpf)
        key = f"{clean}:{modulo_id}"
        if key in self.tentativas:
            self.tentativas[key] = []

    # --- Implementações de Solicitações de Certificação ---

    def criar_solicitacao_certificacao(
        self,
        usuario_id: int,
        usuario_nome: str,
        usuario_perfil: str,
        responsavel_id: Optional[int],
        modulo_id: int,
        modulo_titulo: str,
        nota: float,
    ) -> Dict[str, Any]:
        solicitacao = {
            "id": self._solicitacao_id_seq,
            "usuario_id": usuario_id,
            "usuario_nome": usuario_nome,
            "usuario_perfil": usuario_perfil,
            "responsavel_id": responsavel_id,
            "modulo_id": modulo_id,
            "modulo_titulo": modulo_titulo,
            "nota": nota,
            "status": "aguardando_aprovacao",
            "criado_em": datetime.now(timezone.utc),
            "decidido_por_id": None,
            "decidido_em": None,
            "certificado": None,
        }
        self.solicitacoes_certificacao[solicitacao["id"]] = solicitacao
        self._solicitacao_id_seq += 1
        return deepcopy(solicitacao)

    def get_solicitacao_certificacao_by_id(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        sol = self.solicitacoes_certificacao.get(solicitacao_id)
        return deepcopy(sol) if sol else None

    def list_solicitacoes_certificacao(
        self,
        filtro_ids: Optional[List[int]] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        resultado = []
        for sol in self.solicitacoes_certificacao.values():
            if filtro_ids is not None and sol["usuario_id"] not in filtro_ids:
                continue
            if status is not None and sol["status"] != status:
                continue
            resultado.append(deepcopy(sol))
        resultado.sort(key=lambda s: s["criado_em"], reverse=True)
        return resultado

    def decidir_solicitacao_certificacao(
        self,
        solicitacao_id: int,
        novo_status: str,
        decisor_id: int,
        certificado: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        sol = self.solicitacoes_certificacao.get(solicitacao_id)
        if not sol:
            return None
        sol["status"] = novo_status
        sol["decidido_por_id"] = decisor_id
        sol["decidido_em"] = datetime.now(timezone.utc)
        if certificado is not None:
            sol["certificado"] = certificado
        return deepcopy(sol)


class PostgresRepository(BaseRepository):
    """Implementação real contra o Postgres (Supabase), via SQLAlchemy Core.

    Stateless: cada método abre sua própria conexão/transação no `engine` de
    app/db/schema.py. Os dicts devolvidos espelham exatamente o formato de
    InMemoryMockRepository (mesmas chaves, incluindo as derivadas por JOIN
    como responsavel_nome/progresso_modulos/usuario_nome), porque é esse o
    contrato que routes/ e services/ já esperam.
    """

    # --- Usuários ---

    def _build_usuarios(self, conn, rows) -> List[Dict[str, Any]]:
        """Completa as linhas com nome do responsável e progresso, em 2 consultas para a lista toda."""
        if not rows:
            return []
        ids = [r["id"] for r in rows]
        responsaveis = {r["responsavel_id"] for r in rows if r["responsavel_id"] is not None}
        nomes = dict(
            conn.execute(select(usuarios.c.id, usuarios.c.nome).where(usuarios.c.id.in_(responsaveis))).all()
        ) if responsaveis else {}
        # Módulo sem linha de progresso vem como 0: sem isso a média do usuário sairia inflada.
        progresso: Dict[int, Dict[int, int]] = {i: {} for i in ids}
        for usuario_id, modulo_id, percentual in conn.execute(
            select(usuarios.c.id, modulos.c.id, func.coalesce(progresso_usuario_modulo.c.percentual, 0))
            .select_from(
                usuarios.join(modulos, true()).outerjoin(
                    progresso_usuario_modulo,
                    (progresso_usuario_modulo.c.modulo_id == modulos.c.id)
                    & (progresso_usuario_modulo.c.usuario_id == usuarios.c.id),
                )
            )
            .where(usuarios.c.id.in_(ids))
        ):
            progresso[usuario_id][modulo_id] = percentual

        resultado = []
        for row in rows:
            d = dict(row)
            d["responsavel_nome"] = nomes.get(d["responsavel_id"])
            d["progresso_modulos"] = progresso[d["id"]]
            if d.get("data_nascimento") is not None:
                d["data_nascimento"] = d["data_nascimento"].isoformat()
            resultado.append(d)
        return resultado

    def _build_usuario_dict(self, conn, row) -> Dict[str, Any]:
        return self._build_usuarios(conn, [row])[0]

    def get_user_by_cpf(self, cpf: str) -> Optional[Dict[str, Any]]:
        clean = _clean_cpf(cpf)
        with engine.connect() as conn:
            row = conn.execute(select(usuarios).where(usuarios.c.cpf == clean)).mappings().first()
            return self._build_usuario_dict(conn, row) if row else None

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        with engine.connect() as conn:
            row = conn.execute(select(usuarios).where(usuarios.c.id == user_id)).mappings().first()
            return self._build_usuario_dict(conn, row) if row else None

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        clean = _clean_email(email)
        with engine.connect() as conn:
            row = conn.execute(select(usuarios).where(func.lower(usuarios.c.email) == clean)).mappings().first()
            return self._build_usuario_dict(conn, row) if row else None

    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        cpf = _clean_cpf(user_data["cpf"])
        now = datetime.now(timezone.utc)
        valores = {
            "cpf": cpf,
            "nome": user_data["nome"],
            "email": user_data["email"],
            "senha_hash": get_password_hash(user_data["senha"]),
            "perfil": _val(user_data.get("perfil", PerfilUsuario.FACILITADOR)),
            "etapa_instrutor": _val(user_data.get("etapa_instrutor")),
            "status": _val(user_data.get("status", StatusUsuario.ATIVO)),
            "curso_id": user_data.get("curso_id", 1),
            "responsavel_id": user_data.get("responsavel_id"),
            "telefone": user_data.get("telefone"),
            "data_nascimento": _parse_date(user_data.get("data_nascimento")),
            "instituicao": user_data.get("instituicao"),
            "formacao": user_data.get("formacao"),
            "municipio_uf": user_data.get("municipio_uf"),
            "estado": user_data.get("estado"),
            "tempo_graduacao_anos": user_data.get("tempo_graduacao_anos"),
            "tempo_experiencia_infantil_anos": user_data.get("tempo_experiencia_infantil_anos"),
            "escolaridade": _val(user_data.get("escolaridade")),
            "qual_graduacao": user_data.get("qual_graduacao"),
            "aceitou_termo_lgpd": user_data.get("aceitou_termo_lgpd", False),
            "profissao": user_data.get("profissao", "Profissional de Saúde"),
            "criado_em": now,
        }
        with engine.begin() as conn:
            new_id = conn.execute(usuarios.insert().returning(usuarios.c.id), valores).scalar_one()
            row = conn.execute(select(usuarios).where(usuarios.c.id == new_id)).mappings().one()
            return self._build_usuario_dict(conn, row)

    def list_usuarios(
        self,
        filtro_ids: Optional[List[int]] = None,
        status: Optional[StatusUsuario] = None,
        curso_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        stmt = select(usuarios)
        if filtro_ids is not None:
            stmt = stmt.where(usuarios.c.id.in_(filtro_ids))
        if status is not None:
            stmt = stmt.where(usuarios.c.status == _val(status))
        if curso_id is not None:
            stmt = stmt.where(usuarios.c.curso_id == curso_id)
        stmt = stmt.order_by(usuarios.c.id)
        with engine.connect() as conn:
            rows = conn.execute(stmt).mappings().all()
            return self._build_usuarios(conn, rows)

    def get_usuarios_subordinados(self, usuario_id: int) -> List[Dict[str, Any]]:
        with engine.connect() as conn:
            rows = conn.execute(select(usuarios).where(usuarios.c.responsavel_id == usuario_id)).mappings().all()
            return self._build_usuarios(conn, rows)

    def update_usuario_status(
        self,
        usuario_id: int,
        novo_status: StatusUsuario,
        motivo: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        # motivo não é persistido: nenhum schema de resposta o expõe (idem no mock,
        # onde "motivo_status" também nunca é lido de volta por ninguém).
        with engine.begin() as conn:
            result = conn.execute(
                update(usuarios).where(usuarios.c.id == usuario_id).values(status=_val(novo_status))
            )
            if result.rowcount == 0:
                return None
            row = conn.execute(select(usuarios).where(usuarios.c.id == usuario_id)).mappings().one()
            return self._build_usuario_dict(conn, row)

    def update_usuario_perfil(
        self,
        usuario_id: int,
        update_data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        with engine.begin() as conn:
            existe = conn.execute(select(usuarios.c.id).where(usuarios.c.id == usuario_id)).first()
            if not existe:
                return None

            valores: Dict[str, Any] = {}
            for field, value in update_data.items():
                if value is None or field == "id":
                    continue
                if field == "senha":
                    valores["senha_hash"] = get_password_hash(value)
                elif field == "cpf":
                    valores["cpf"] = _clean_cpf(value)
                elif field == "data_nascimento":
                    valores["data_nascimento"] = _parse_date(value)
                elif field == "escolaridade":
                    valores["escolaridade"] = _val(value)
                else:
                    valores[field] = value

            if valores:
                conn.execute(update(usuarios).where(usuarios.c.id == usuario_id).values(**valores))

            row = conn.execute(select(usuarios).where(usuarios.c.id == usuario_id)).mappings().one()
            return self._build_usuario_dict(conn, row)

    # --- Convites ---

    def _convite_row_to_dict(self, row) -> Dict[str, Any]:
        d = dict(row)
        d["link_cadastro"] = f"/convite/{d['token']}"
        return d

    def _expirar_convites_vencidos(self, conn) -> None:
        conn.execute(
            update(convites)
            .where(convites.c.status == _val(StatusConvite.ENVIADO))
            .where(convites.c.expira_em < func.now())
            .values(status=_val(StatusConvite.EXPIRADO))
        )

    def create_convite(self, convite_data: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        token = convite_data.get("token") or f"convite-{uuid.uuid4().hex[:16]}"
        valores = {
            "token": token,
            "nome": convite_data["nome"],
            "email": _clean_email(convite_data["email"]),
            "cpf": _clean_cpf(convite_data["cpf"]),
            "perfil": _val(convite_data["perfil"]),
            "curso_id": convite_data.get("curso_id", 1),
            "responsavel_id": convite_data.get("responsavel_id"),
            "criado_por_id": convite_data.get("criado_por_id"),
            "estado": convite_data.get("estado"),
            "status": _val(StatusConvite.ENVIADO),
            "criado_em": now,
            "expira_em": now + timedelta(days=7),
        }
        with engine.begin() as conn:
            new_id = conn.execute(convites.insert().returning(convites.c.id), valores).scalar_one()
            row = conn.execute(select(convites).where(convites.c.id == new_id)).mappings().one()
            return self._convite_row_to_dict(row)

    def get_convite_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        with engine.begin() as conn:
            self._expirar_convites_vencidos(conn)
            row = conn.execute(select(convites).where(convites.c.token == token.strip())).mappings().first()
            return self._convite_row_to_dict(row) if row else None

    def get_convite_by_id(self, convite_id: int) -> Optional[Dict[str, Any]]:
        with engine.begin() as conn:
            self._expirar_convites_vencidos(conn)
            row = conn.execute(select(convites).where(convites.c.id == convite_id)).mappings().first()
            return self._convite_row_to_dict(row) if row else None

    def list_convites(
        self,
        criado_por_id: Optional[int] = None,
        status: Optional[StatusConvite] = None,
    ) -> List[Dict[str, Any]]:
        with engine.begin() as conn:
            self._expirar_convites_vencidos(conn)
            stmt = select(convites)
            if criado_por_id is not None:
                stmt = stmt.where(convites.c.criado_por_id == criado_por_id)
            if status is not None:
                stmt = stmt.where(convites.c.status == _val(status))
            stmt = stmt.order_by(convites.c.id.desc())
            rows = conn.execute(stmt).mappings().all()
            return [self._convite_row_to_dict(r) for r in rows]

    def cancelar_convite(self, convite_id: int) -> Optional[Dict[str, Any]]:
        with engine.begin() as conn:
            result = conn.execute(
                update(convites).where(convites.c.id == convite_id).values(status=_val(StatusConvite.CANCELADO))
            )
            if result.rowcount == 0:
                return None
            row = conn.execute(select(convites).where(convites.c.id == convite_id)).mappings().one()
            return self._convite_row_to_dict(row)

    def reenviar_convite(self, convite_id: int) -> Optional[Dict[str, Any]]:
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            result = conn.execute(
                update(convites)
                .where(convites.c.id == convite_id)
                .values(status=_val(StatusConvite.ENVIADO), expira_em=now + timedelta(days=7))
            )
            if result.rowcount == 0:
                return None
            row = conn.execute(select(convites).where(convites.c.id == convite_id)).mappings().one()
            return self._convite_row_to_dict(row)

    def marcar_convite_usado(self, token: str) -> bool:
        with engine.begin() as conn:
            result = conn.execute(
                update(convites).where(convites.c.token == token.strip()).values(status=_val(StatusConvite.USADO))
            )
            return result.rowcount > 0

    def create_usuario_via_convite(
        self,
        convite_token: str,
        dados_cadastro: Dict[str, Any],
    ) -> Dict[str, Any]:
        with engine.begin() as conn:
            convite = conn.execute(
                select(convites).where(convites.c.token == convite_token.strip())
            ).mappings().first()
            if not convite:
                raise ValueError("Convite não encontrado.")

            now = datetime.now(timezone.utc)
            valores = {
                "cpf": _clean_cpf(dados_cadastro["cpf"]),
                "nome": convite["nome"],
                "email": _clean_email(dados_cadastro["email"]),
                "senha_hash": get_password_hash(dados_cadastro["senha"]),
                "perfil": convite["perfil"],
                # Instrutor entra como aluno; vira formador quando a certificação é validada.
                "etapa_instrutor": EtapaInstrutor.FORMACAO.value if convite["perfil"] == "instrutor" else None,
                "status": _val(StatusUsuario.PENDENTE),
                "curso_id": convite.get("curso_id", 1),
                "responsavel_id": convite.get("responsavel_id"),
                "telefone": dados_cadastro.get("telefone"),
                "data_nascimento": _parse_date(dados_cadastro.get("data_nascimento")),
                "instituicao": dados_cadastro.get("instituicao"),
                "formacao": dados_cadastro.get("formacao"),
                "municipio_uf": dados_cadastro.get("municipio_uf"),
                "estado": convite.get("estado"),
                "tempo_graduacao_anos": dados_cadastro.get("tempo_graduacao_anos"),
                "tempo_experiencia_infantil_anos": dados_cadastro.get("tempo_experiencia_infantil_anos"),
                "escolaridade": _val(dados_cadastro.get("escolaridade")),
                "qual_graduacao": dados_cadastro.get("qual_graduacao"),
                "aceitou_termo_lgpd": dados_cadastro.get("aceitou_termo_lgpd", True),
                "profissao": dados_cadastro.get("profissao", "Profissional de Saúde"),
                "criado_em": now,
            }
            new_id = conn.execute(usuarios.insert().returning(usuarios.c.id), valores).scalar_one()
            conn.execute(
                update(convites)
                .where(convites.c.token == convite_token.strip())
                .values(status=_val(StatusConvite.USADO))
            )
            row = conn.execute(select(usuarios).where(usuarios.c.id == new_id)).mappings().one()
            return self._build_usuario_dict(conn, row)

    # --- Recuperação de senha ---

    def create_password_reset_token(self, email: str) -> str:
        clean = _clean_email(email)
        token = f"reset-{uuid.uuid4().hex}"
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            conn.execute(
                password_reset_tokens.insert(),
                {"token": token, "email": clean, "expira_em": now + timedelta(hours=2), "usado": False},
            )
        return token

    def verify_password_reset_token(self, token: str) -> Optional[str]:
        with engine.connect() as conn:
            row = conn.execute(
                select(password_reset_tokens).where(password_reset_tokens.c.token == token.strip())
            ).mappings().first()
        if not row:
            return None
        now = datetime.now(timezone.utc)
        if row["usado"] or row["expira_em"] < now:
            return None
        return row["email"]

    def update_password_by_token(self, token: str, new_password_hash: str) -> bool:
        email = self.verify_password_reset_token(token)
        if not email:
            return False
        with engine.begin() as conn:
            result = conn.execute(
                update(usuarios).where(func.lower(usuarios.c.email) == email).values(senha_hash=new_password_hash)
            )
            if result.rowcount == 0:
                return False
            conn.execute(
                update(password_reset_tokens)
                .where(password_reset_tokens.c.token == token.strip())
                .values(usado=True)
            )
        return True

    # --- Dashboard ---

    def get_dashboard(self, cpf: str) -> DashboardResponse:
        clean = _clean_cpf(cpf)
        with engine.connect() as conn:
            user_row = conn.execute(select(usuarios.c.id).where(usuarios.c.cpf == clean)).first()
            if user_row:
                progresso_modulos = dict(
                    conn.execute(
                        select(progresso_usuario_modulo.c.modulo_id, progresso_usuario_modulo.c.percentual)
                        .where(progresso_usuario_modulo.c.usuario_id == user_row.id)
                    ).all()
                )
            else:
                progresso_modulos = {1: 100, 2: 65, 3: 0, 4: 0}

            modulos_rows = conn.execute(select(modulos).order_by(modulos.c.id)).mappings().all()

            modulo_em_andamento = None
            for m in modulos_rows:
                p = progresso_modulos.get(m["id"], 0)
                if 0 < p < 100:
                    modulo_em_andamento = ModuloResumo(id=m["id"], titulo=m["titulo"], progresso_percentual=p)
                    break
            if not modulo_em_andamento:
                for m in modulos_rows:
                    p = progresso_modulos.get(m["id"], 0)
                    if p < 100:
                        modulo_em_andamento = ModuloResumo(id=m["id"], titulo=m["titulo"], progresso_percentual=p)
                        break

            now = datetime.now(timezone.utc)
            eventos_rows = conn.execute(select(eventos_agenda).order_by(eventos_agenda.c.data_inicio)).mappings().all()
            proximos = [e for e in eventos_rows if e["data_inicio"] >= now]
            pe = proximos[0] if proximos else (eventos_rows[0] if eventos_rows else None)
            proximo_encontro = None
            if pe:
                proximo_encontro = EncontroResumo(
                    id=pe["id"], titulo=pe["titulo"], data_hora=pe["data_inicio"], link_acesso=pe.get("link_acesso")
                )

            total_p = sum(progresso_modulos.values())
            media_p = int(total_p / len(modulos_rows)) if modulos_rows else 0

            materiais_rows = conn.execute(select(materiais).order_by(materiais.c.id).limit(3)).mappings().all()
            materiais_recentes = [
                {
                    "id": m["id"],
                    "titulo": m["titulo"],
                    "tipo": m["tipo"],
                    "url_acesso": m["url_acesso"],
                    "data_publicacao": m["data_publicacao"].isoformat(),
                }
                for m in materiais_rows
            ]

        return DashboardResponse(
            modulo_em_andamento=modulo_em_andamento,
            proximo_encontro=proximo_encontro,
            progresso_geral_percentual=media_p,
            total_pendencias=2,
            materiais_recentes=materiais_recentes,
        )

    # --- Módulos ---

    def get_modulos(self, cpf: str) -> List[ModuloResumo]:
        clean = _clean_cpf(cpf)
        with engine.connect() as conn:
            user_row = conn.execute(select(usuarios.c.id).where(usuarios.c.cpf == clean)).first()
            progresso_modulos: Dict[int, int] = {}
            if user_row:
                progresso_modulos = dict(
                    conn.execute(
                        select(progresso_usuario_modulo.c.modulo_id, progresso_usuario_modulo.c.percentual)
                        .where(progresso_usuario_modulo.c.usuario_id == user_row.id)
                    ).all()
                )
            modulos_rows = conn.execute(select(modulos).order_by(modulos.c.id)).mappings().all()
        return [
            ModuloResumo(id=m["id"], titulo=m["titulo"], progresso_percentual=progresso_modulos.get(m["id"], 0))
            for m in modulos_rows
        ]

    def get_modulo_by_id(self, modulo_id: int) -> Optional[Dict[str, Any]]:
        with engine.connect() as conn:
            row = conn.execute(select(modulos).where(modulos.c.id == modulo_id)).mappings().first()
        return dict(row) if row else None

    # --- Agenda ---

    def get_eventos_agenda(self, mes: int, ano: int) -> List[EventoAgenda]:
        with engine.connect() as conn:
            rows = conn.execute(select(eventos_agenda)).mappings().all()
        resultado = [
            EventoAgenda(
                id=r["id"], titulo=r["titulo"], descricao=r.get("descricao"),
                data_inicio=r["data_inicio"], data_fim=r["data_fim"], tipo=r["tipo"],
            )
            for r in rows
            if r["data_inicio"].month == mes and r["data_inicio"].year == ano
        ]
        resultado.sort(key=lambda x: x.data_inicio)
        return resultado

    # --- Materiais ---

    def get_materiais(
        self,
        busca: Optional[str] = None,
        tipo: Optional[TipoMaterial] = None,
    ) -> List[MaterialResponse]:
        def _strip_accents(text: str) -> str:
            return "".join(
                c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
            ).lower()

        stmt = select(materiais)
        if tipo is not None:
            stmt = stmt.where(materiais.c.tipo == _val(tipo))
        with engine.connect() as conn:
            rows = conn.execute(stmt).mappings().all()

        resultado = []
        for m in rows:
            if busca:
                if _strip_accents(busca.strip()) not in _strip_accents(m["titulo"]):
                    continue
            resultado.append(
                MaterialResponse(
                    id=m["id"], titulo=m["titulo"], tipo=m["tipo"], url_acesso=m["url_acesso"],
                    data_publicacao=m["data_publicacao"], modulo_associado_id=m.get("modulo_associado_id"),
                )
            )
        return resultado

    # --- Avaliações & Tentativas ---

    def get_tentativas(self, cpf: str, modulo_id: int) -> List[Dict[str, Any]]:
        clean = _clean_cpf(cpf)
        with engine.connect() as conn:
            user_row = conn.execute(select(usuarios.c.id).where(usuarios.c.cpf == clean)).first()
            if not user_row:
                return []
            rows = conn.execute(
                select(tentativas)
                .where(tentativas.c.usuario_id == user_row.id, tentativas.c.modulo_id == modulo_id)
                .order_by(tentativas.c.numero)
            ).mappings().all()
        return [
            {"numero": r["numero"], "nota": float(r["nota"]), "aprovado": r["aprovado"], "data_hora": r["data_hora"]}
            for r in rows
        ]

    def registrar_tentativa(
        self,
        cpf: str,
        modulo_id: int,
        nota: float,
        aprovado: bool,
    ) -> Dict[str, Any]:
        clean = _clean_cpf(cpf)
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            user_id = conn.execute(select(usuarios.c.id).where(usuarios.c.cpf == clean)).scalar_one()
            numero_atual = conn.execute(
                select(func.count()).select_from(tentativas)
                .where(tentativas.c.usuario_id == user_id, tentativas.c.modulo_id == modulo_id)
            ).scalar_one()
            numero = numero_atual + 1
            conn.execute(
                tentativas.insert(),
                {
                    "usuario_id": user_id, "modulo_id": modulo_id, "numero": numero,
                    "nota": float(nota), "aprovado": bool(aprovado), "data_hora": now,
                },
            )
            if aprovado:
                upsert = pg_insert(progresso_usuario_modulo).values(
                    usuario_id=user_id, modulo_id=modulo_id, percentual=100
                )
                conn.execute(
                    upsert.on_conflict_do_update(
                        index_elements=["usuario_id", "modulo_id"], set_={"percentual": 100}
                    )
                )
        return {"numero": numero, "nota": float(nota), "aprovado": bool(aprovado), "data_hora": now}

    # --- Certificados ---

    def emitir_certificado(
        self,
        cpf: str,
        modulo_id: int,
        titulo: str,
        aluno_nome: str,
    ) -> Dict[str, Any]:
        clean = _clean_cpf(cpf)
        now = datetime.now(timezone.utc)
        validade = now + timedelta(days=730)
        raw_seed = f"{clean}:{modulo_id}:{now.isoformat()}:{uuid.uuid4()}"
        codigo_validacao = f"CST-{hashlib.sha256(raw_seed.encode('utf-8')).hexdigest().upper()[:16]}"
        with engine.begin() as conn:
            user_id = conn.execute(select(usuarios.c.id).where(usuarios.c.cpf == clean)).scalar_one()
            conn.execute(
                certificados.insert(),
                {
                    "codigo_validacao": codigo_validacao, "titulo": titulo, "usuario_id": user_id,
                    "data_emissao": now, "data_validade": validade, "valido_por_meses": 24,
                },
            )
        return {
            "codigo_validacao": codigo_validacao, "titulo": titulo, "aluno_cpf": clean, "aluno_nome": aluno_nome,
            "data_emissao": now, "data_validade": validade, "valido_por_meses": 24,
            "link_autenticidade": f"https://cst-saude.gov.br/certificados/validar?codigo={codigo_validacao}",
        }

    def get_certificado_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        cod = codigo.strip().upper()
        with engine.connect() as conn:
            row = conn.execute(
                select(certificados, usuarios.c.cpf.label("aluno_cpf"), usuarios.c.nome.label("aluno_nome"))
                .select_from(certificados.join(usuarios, certificados.c.usuario_id == usuarios.c.id))
                .where(certificados.c.codigo_validacao == cod)
            ).mappings().first()
        if not row:
            return None
        d = dict(row)
        d["link_autenticidade"] = f"https://cst-saude.gov.br/certificados/validar?codigo={d['codigo_validacao']}"
        return d

    def liberar_tentativas_tutoria(self, cpf: str, modulo_id: int) -> None:
        clean = _clean_cpf(cpf)
        with engine.begin() as conn:
            user_row = conn.execute(select(usuarios.c.id).where(usuarios.c.cpf == clean)).first()
            if not user_row:
                return
            conn.execute(
                delete(tentativas).where(tentativas.c.usuario_id == user_row.id, tentativas.c.modulo_id == modulo_id)
            )

    # --- Solicitações de certificação ---

    def _select_solicitacoes(self):
        return (
            select(
                solicitacoes_certificacao,
                usuarios.c.nome.label("usuario_nome"),
                usuarios.c.perfil.label("usuario_perfil"),
                modulos.c.titulo.label("modulo_titulo"),
            )
            .select_from(
                solicitacoes_certificacao
                .join(usuarios, solicitacoes_certificacao.c.usuario_id == usuarios.c.id)
                .join(modulos, solicitacoes_certificacao.c.modulo_id == modulos.c.id)
            )
        )

    def _build_solicitacao_dict(self, conn, row) -> Dict[str, Any]:
        d = dict(row)
        d["nota"] = float(d["nota"])
        codigo = d.pop("codigo_validacao", None)
        d["certificado"] = None
        if codigo:
            cert_row = conn.execute(
                select(certificados, usuarios.c.cpf.label("aluno_cpf"), usuarios.c.nome.label("aluno_nome"))
                .select_from(certificados.join(usuarios, certificados.c.usuario_id == usuarios.c.id))
                .where(certificados.c.codigo_validacao == codigo)
            ).mappings().first()
            if cert_row:
                cert = dict(cert_row)
                cert["link_autenticidade"] = f"https://cst-saude.gov.br/certificados/validar?codigo={cert['codigo_validacao']}"
                d["certificado"] = cert
        return d

    def criar_solicitacao_certificacao(
        self,
        usuario_id: int,
        usuario_nome: str,
        usuario_perfil: str,
        responsavel_id: Optional[int],
        modulo_id: int,
        modulo_titulo: str,
        nota: float,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            new_id = conn.execute(
                solicitacoes_certificacao.insert().returning(solicitacoes_certificacao.c.id),
                {
                    "usuario_id": usuario_id, "responsavel_id": responsavel_id, "modulo_id": modulo_id,
                    "nota": nota, "status": "aguardando_aprovacao", "criado_em": now,
                },
            ).scalar_one()
            row = conn.execute(
                self._select_solicitacoes().where(solicitacoes_certificacao.c.id == new_id)
            ).mappings().one()
            return self._build_solicitacao_dict(conn, row)

    def get_solicitacao_certificacao_by_id(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        with engine.connect() as conn:
            row = conn.execute(
                self._select_solicitacoes().where(solicitacoes_certificacao.c.id == solicitacao_id)
            ).mappings().first()
            return self._build_solicitacao_dict(conn, row) if row else None

    def list_solicitacoes_certificacao(
        self,
        filtro_ids: Optional[List[int]] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        stmt = self._select_solicitacoes()
        if filtro_ids is not None:
            stmt = stmt.where(solicitacoes_certificacao.c.usuario_id.in_(filtro_ids))
        if status is not None:
            stmt = stmt.where(solicitacoes_certificacao.c.status == status)
        stmt = stmt.order_by(solicitacoes_certificacao.c.criado_em.desc())
        with engine.connect() as conn:
            rows = conn.execute(stmt).mappings().all()
            return [self._build_solicitacao_dict(conn, r) for r in rows]

    def decidir_solicitacao_certificacao(
        self,
        solicitacao_id: int,
        novo_status: str,
        decisor_id: int,
        certificado: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            valores: Dict[str, Any] = {"status": novo_status, "decidido_por_id": decisor_id, "decidido_em": now}
            if certificado is not None:
                valores["codigo_validacao"] = certificado["codigo_validacao"]
            result = conn.execute(
                update(solicitacoes_certificacao)
                .where(solicitacoes_certificacao.c.id == solicitacao_id)
                .values(**valores)
            )
            if result.rowcount == 0:
                return None
            row = conn.execute(
                self._select_solicitacoes().where(solicitacoes_certificacao.c.id == solicitacao_id)
            ).mappings().one()
            return self._build_solicitacao_dict(conn, row)


# Instância singleton do repositório em memória
in_memory_repository = InMemoryMockRepository()

# Instância singleton do repositório real (Postgres/Supabase) — stateless, seguro reusar.
postgres_repository = PostgresRepository()
