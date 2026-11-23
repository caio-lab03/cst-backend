# Plataforma Educacional de Saúde - Backend

Backend em Python utilizando **FastAPI**, estruturado com base nos princípios de **Clean Architecture**, desenvolvimento orientado a contratos (**Contract-First**) e **Repository Pattern**.

---

## 📁 Estrutura do Projeto

```text
.
├── app/
│   ├── api/
│   │   ├── routes/              # Endpoints individuais da API
│   │   │   ├── agenda.py        # GET /agenda (filtragem por mês/ano)
│   │   │   ├── auth.py          # Login, registro, esqueci-senha e redefinir-senha
│   │   │   ├── avaliacoes.py    # POST /avaliacoes/{id}/submeter, GET /avaliacoes/certificados/{hash}
│   │   │   ├── convites.py      # GET /convite/{token}, POST /convite/{token}/cadastro
│   │   │   ├── dashboard.py     # GET /dashboard (resumo, próximo encontro, progresso)
│   │   │   ├── materiais.py     # GET /materiais (busca textual e filtro por tipo)
│   │   │   ├── perfil.py        # GET /perfil, PATCH /perfil (edição de perfil)
│   │   │   └── usuarios.py      # Gestão de usuários, convites, escopo e aprovação
│   │   ├── deps.py              # Injeção de dependências (Repository, Auth e RBAC)
│   │   ├── router.py            # Roteador central da API v1
│   │   └── __init__.py
│   ├── core/
│   │   ├── config.py            # Configurações com Pydantic Settings e variáveis de ambiente
│   │   ├── security.py          # Utilitários de autenticação, hashing (bcrypt) e JWT (pyjwt)
│   │   └── __init__.py
│   ├── db/
│   │   ├── repository.py        # BaseRepository (Interface) e InMemoryMockRepository
│   │   └── __init__.py
│   ├── schemas/                 # Contratos e modelos Pydantic (Request/Response)
│   │   ├── agenda.py            # EventoAgenda, AgendaMensalResponse
│   │   ├── auth.py              # LoginRequest, TokenResponse, Esqueci/Redefinir
│   │   ├── avaliacoes.py        # SubmissaoAvaliacaoRequest/Response, CertificadoResponse
│   │   ├── dashboard.py         # ModuloResumo, EncontroResumo, DashboardResponse
│   │   ├── materiais.py         # TipoMaterial, MaterialResponse
│   │   ├── usuarios.py          # Schemas RBAC, Convites, Perfis e Aprovações
│   │   └── __init__.py
│   ├── services/                # Regras e serviços de negócio
│   │   ├── avaliacoes.py        # Motor de regras: limite de 3 tentativas, nota mínima 70%, certificados
│   │   └── __init__.py
│   └── __init__.py
├── .env.example                 # Exemplo de variáveis de ambiente
├── .gitignore                   # Arquivos e pastas ignorados pelo Git
├── main.py                      # Ponto de entrada FastAPI e conexão dos roteadores
├── requirements.txt             # Dependências do projeto
└── test_api.py                  # Bateria de testes automatizados ponta a ponta
```

---

## 👥 Perfis RBAC e Hierarquia

A plataforma adota controle de acesso baseado em papéis (**Role-Based Access Control**):

- **`gestor`:** Acesso irrestrito a todos os usuários, relatórios, cadastros legados e importação em lote. Único com permissão para alterar Nome e CPF de usuários.
- **`coordenador`:** Visão global de turmas e usuários, convida e aprova Instrutores e Facilitadores, importação de convites em lote.
- **`instrutor`:** Responsável pelos seus Facilitadores diretos. Só convida e aprova Facilitadores.
- **`facilitador`:** Visualiza seu próprio perfil e conteúdos de aprendizagem.

### Status de Conta
- `ativo`: Acesso liberado à plataforma.
- `pendente`: Bloqueado no login (HTTP 403) aguardando aprovação pelo superior hierárquico.
- `recusado`: Bloqueado no login (HTTP 403) após recusa do cadastro.
- `desativado`: Bloqueado no login (HTTP 403) por decisão administrativa.

---

## ✉️ Fluxo de Cadastro por Convite

1. **Emissão de Convite (`POST /api/v1/usuarios/convites/novo`):** O superior gera convite individual com token seguro de 7 dias (ou em lote via `POST /api/v1/usuarios/importar`).
2. **Acesso Público (`GET /api/v1/convite/{token}`):** O convidado valida o link e confere seus dados pré-atribuídos.
3. **Preenchimento Complementar (`POST /api/v1/convite/{token}/cadastro`):** Exige consentimento LGPD, confere CPF/e-mail, define senha e cria a conta com status `pendente`.
4. **Decisão Hierárquica (`POST /api/v1/usuarios/{usuario_id}/decisao`):** O superior direto aprova a conta, tornando-a `ativa` para login.

---

## 🧪 Dados Mockados para Teste

Login é feito por **e-mail e senha**. Credenciais padrão disponíveis (senha `123456` para todas):

| Perfil | Nome | E-mail (login) | CPF | Status | Vínculo Hierárquico |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Gestor** | Dr. Roberto Mendes | `roberto.mendes@saude.gov.br` | `11122233344` | `ativo` | - |
| **Coordenador** | Profa. Helena Ramos | `helena.ramos@saude.gov.br` | `22233344455` | `ativo` | Subordinada a Dr. Roberto |
| **Instrutor** | Carlos Eduardo Silva | `carlos.silva@saude.gov.br` | `12345678900` | `ativo` | Subordinado a Profa. Helena |
| **Facilitador** | Juliana Costa | `juliana.costa@saude.gov.br` | `55566677788` | `ativo` | Subordinada a Carlos Eduardo |
| **Pendente** | Lucas Ferreira | `lucas.ferreira@saude.gov.br` | `44455566677` | `pendente` | Subordinado a Carlos Eduardo |
| **Recusado** | Tatiane Alves | `tatiane.alves@saude.gov.br` | `66677788899` | `recusado` | Subordinada a Carlos Eduardo |
| **Desativado** | Rodrigo Antunes | `rodrigo.antunes@saude.gov.br` | `77766655544` | `desativado` | Subordinado a Profa. Helena |

- **Convite Válido para Teste:** Token `convite-valido-teste-2026` (Mariana Lima, CPF `77788899900`)
- **Convite Expirado:** Token `convite-expirado-teste`
- **Token de Recuperação de Senha:** `token-reset-senha-teste` (`carlos.silva@saude.gov.br`)

---

## ⚙️ Motor de Regras de Negócio (Avaliações e Certificados)

O endpoint `POST /api/v1/avaliacoes/{modulo_id}/submeter` implementa:
1. **Controle de Tentativas:** Máximo de 3 tentativas por módulo. Se excedido, retorna **HTTP 403 Forbidden** com mensagem informando que requer liberação pela tutoria.
2. **Critério de Aprovação:** Nota mínima de **70%**. Cada tentativa é registrada com nota e timestamp.
3. **Emissão de Certificado:** Se o aluno atingir nota >= 70% e concluir a trilha formativa, é gerado um hash único SHA-256 (`CST-...`) com validade de **24 meses**.
4. **Validação de Autenticidade:** O certificado pode ser consultado publicamente via `GET /api/v1/avaliacoes/certificados/{codigo_validacao}`.


---

## 🚀 Como Executar

### 1. Criar e ativar o ambiente virtual
```bash
python3 -m venv .venv
source .venv/bin/activate  # No Linux/macOS
# ou: .venv\Scripts\activate  # No Windows
```

### 2. Instalar dependências
```bash
pip install -r requirements.txt
```

### 3. Iniciar o servidor de desenvolvimento
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

---

## 📚 Documentação Interativa da API

Após iniciar a aplicação, acesse:
- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)

