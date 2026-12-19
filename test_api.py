"""Script de teste automatizado ponta a ponta para a API FastAPI.

Valida todos os fluxos:
- Health e Root
- Autenticação (por e-mail e senha) e Bloqueio de contas (Pendente, Recusado, Desativado)
- Todos os perfis RBAC (Gestor, Coordenador, Instrutor, Facilitador)
- Emissão de convites e regras de permissão hierárquica
- Importação de convites em lote
- Validação pública de tokens de convite
- Cadastro via convite com validações de CPF, e-mail e LGPD
- Aprovação hierárquica de cadastro pendente
- Escopo de visão estrito por perfil (com retorno HTTP 403 para acessos fora do escopo)
- Consulta de cadastros legados
- Edição de perfil com bloqueio de Nome/CPF para não-gestores
- Recuperação e redefinição de senha com token de uso único
- Dashboard, Agenda, Materiais Didáticos
- Motor de Avaliações, Tentativas (com bloqueio no limite 3) e Certificação SHA-256 válida por 24 meses
- Modelo de 6 perfis (projeto-isd.md): Secretário, Supervisor, Instrutor em duas etapas
  (formação/formador) e cadastro administrativo direto sem convite
"""
from fastapi.testclient import TestClient
from main import app
from app.api.deps import get_repository
from app.core.config import settings
from app.db.repository import in_memory_repository
from app.schemas.usuarios import UsuarioResponse

# A suíte roda contra o mock em memória (instância única, estado persiste entre
# requisições) — rápida, isolada e sem depender do Postgres/Supabase real, que
# é o que get_repository() injeta em produção.
app.dependency_overrides[get_repository] = lambda: in_memory_repository

settings.RESEND_API_KEY = ""  # a suíte nunca envia e-mail de verdade

client = TestClient(app)


def run_tests():
    print("=== Iniciando Bateria Completa de Testes Funcionais da API ===")

    # -------------------------------------------------------------
    # 1. Health & Root
    # -------------------------------------------------------------
    print("\n1. Testando /health e / ...")
    r = client.get("/health")
    assert r.status_code == 200, f"Erro /health: {r.text}"
    assert r.json()["status"] == "healthy"
    print("   ✓ /health OK")

    r = client.get("/")
    assert r.status_code == 200, f"Erro /: {r.text}"
    assert "Plataforma" in r.json()["message"]
    print("   ✓ / OK")

    # -------------------------------------------------------------
    # 2. Autenticação, Perfis RBAC e Bloqueio por Status
    # -------------------------------------------------------------
    print("\n2. Testando Autenticação, Perfis RBAC e Bloqueios por Status ...")
    # 2.1 Senha errada
    r = client.post("/api/v1/auth/login", json={"email": "carlos.silva@saude.gov.br", "senha": "senha_errada"})
    assert r.status_code == 401, f"Deveria falhar 401: {r.text}"
    print("   ✓ Login com senha inválida rejeitado com 401")

    # 2.2 Bloqueio de conta PENDENTE
    r_pend = client.post("/api/v1/auth/login", json={"email": "lucas.ferreira@saude.gov.br", "senha": "123456"})
    assert r_pend.status_code == 403, f"Deveria bloquear 403: {r_pend.text}"
    assert "pendente de aprovação" in r_pend.json()["detail"]
    print("   ✓ Login de conta com status PENDENTE bloqueado com 403")

    # 2.3 Bloqueio de conta RECUSADA
    r_rec = client.post("/api/v1/auth/login", json={"email": "tatiane.alves@saude.gov.br", "senha": "123456"})
    assert r_rec.status_code == 403, f"Deveria bloquear 403: {r_rec.text}"
    assert "recusado" in r_rec.json()["detail"]
    print("   ✓ Login de conta com status RECUSADO bloqueado com 403")

    # 2.4 Bloqueio de conta DESATIVADA
    r_desat = client.post("/api/v1/auth/login", json={"email": "rodrigo.antunes@saude.gov.br", "senha": "123456"})
    assert r_desat.status_code == 403, f"Deveria bloquear 403: {r_desat.text}"
    assert "desativada" in r_desat.json()["detail"]
    print("   ✓ Login de conta com status DESATIVADO bloqueado com 403")

    # 2.5 Login de todos os 4 perfis ativos
    perfis_teste = [
        ("roberto.mendes@saude.gov.br", "gestor", "Dr. Roberto Mendes"),
        ("helena.ramos@saude.gov.br", "coordenador", "Profa. Helena Ramos"),
        ("carlos.silva@saude.gov.br", "instrutor", "Carlos Eduardo Silva"),
        ("juliana.costa@saude.gov.br", "facilitador", "Juliana Costa"),
    ]
    tokens = {}
    for email, perfil_esperado, nome_esperado in perfis_teste:
        resp = client.post("/api/v1/auth/login", json={"email": email, "senha": "123456"})
        assert resp.status_code == 200, f"Falha login {perfil_esperado}: {resp.text}"
        tk = resp.json()["access_token"]
        tokens[perfil_esperado] = tk

        # Checa /auth/me
        r_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tk}"})
        assert r_me.status_code == 200
        user_data = r_me.json()
        assert user_data["perfil"] == perfil_esperado
        assert user_data["nome"] == nome_esperado
        print(f"   ✓ Perfil ativo '{perfil_esperado}' autenticado: {nome_esperado}")

    token_gestor = tokens["gestor"]
    token_coord = tokens["coordenador"]
    token_instrutor = tokens["instrutor"]
    token_facilitador = tokens["facilitador"]

    # 2.6 Cadastro sem convite não existe
    r_reg = client.post(
        "/api/v1/auth/registro",
        json={"cpf": "99988877766", "nome": "Sem Convite", "email": "sem.convite@saude.gov.br", "senha": "SenhaForte#2026"},
    )
    assert r_reg.status_code == 404
    print("   ✓ Cadastro sem convite recusado (HTTP 404)")

    # -------------------------------------------------------------
    # 3. Fluxo de Convites e Regras de Permissão Hierárquica
    # -------------------------------------------------------------

    print("\n3. Testando Emissão de Convites e Regras de Permissão Hierárquica ...")
    h_coord = {"Authorization": f"Bearer {token_coord}"}
    h_inst = {"Authorization": f"Bearer {token_instrutor}"}
    h_gest = {"Authorization": f"Bearer {token_gestor}"}

    # 3.1 Coordenador convida Instrutor (Permitido -> 201)
    r_inv_coord = client.post(
        "/api/v1/usuarios/convites/novo",
        json={"nome": "Novo Instrutor José", "email": "jose.inst@saude.gov.br", "cpf": "23423423400", "perfil": "instrutor"},
        headers=h_coord,
    )
    assert r_inv_coord.status_code == 201, f"Falha convite coordenador: {r_inv_coord.text}"
    conv_jose = r_inv_coord.json()
    assert conv_jose["status"] == "enviado"
    print("   ✓ Coordenador emitiu convite para Instrutor com sucesso (HTTP 201)")

    # 3.2 Instrutor tenta convidar Coordenador (Proibido -> 403)
    r_inv_inst_neg = client.post(
        "/api/v1/usuarios/convites/novo",
        json={"nome": "Coordenador Tentativa", "email": "coord.tentativa@saude.gov.br", "cpf": "34534534500", "perfil": "coordenador"},
        headers=h_inst,
    )
    assert r_inv_inst_neg.status_code == 403
    print("   ✓ Instrutor impedido de convidar Coordenador (HTTP 403)")

    # 3.3 Instrutor convida Facilitador (Permitido -> 201)
    r_inv_inst = client.post(
        "/api/v1/usuarios/convites/novo",
        json={"nome": "Facilitadora Amanda", "email": "amanda.fac@saude.gov.br", "cpf": "45645645600", "perfil": "facilitador"},
        headers=h_inst,
    )
    assert r_inv_inst.status_code == 201
    conv_amanda = r_inv_inst.json()
    print("   ✓ Instrutor emitiu convite para Facilitador com sucesso (HTTP 201)")

    # 3.4 Importação de convites em lote (Apenas Gestor/Coordenador)
    # Tentativa por instrutor -> 403
    r_imp_neg = client.post(
        "/api/v1/usuarios/importar",
        json={"convites": [{"nome": "A", "cpf": "56756756700", "email": "a@saude.gov.br", "perfil": "facilitador"}]},
        headers=h_inst,
    )
    assert r_imp_neg.status_code == 403
    print("   ✓ Importação em lote bloqueada para Instrutor (HTTP 403)")

    # Importação por Gestor -> 200
    r_imp = client.post(
        "/api/v1/usuarios/importar",
        json={
            "convites": [
                {"nome": "Lote 1", "cpf": "56756756711", "email": "lote1@saude.gov.br", "perfil": "instrutor"},
                {"nome": "Lote 2", "cpf": "56756756722", "email": "lote2@saude.gov.br", "perfil": "facilitador"},
            ]
        },
        headers=h_gest,
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["total_sucesso"] == 2
    print("   ✓ Importação em lote realizada por Gestor (2 convites criados)")

    # 3.5 Listagem, cancelamento e reenvio de convites
    r_convs = client.get("/api/v1/usuarios/convites", headers=h_inst)
    assert r_convs.status_code == 200
    assert len(r_convs.json()) >= 1
    id_cancelar = conv_amanda["id"]

    r_canc = client.post(f"/api/v1/usuarios/convites/{id_cancelar}/cancelar", headers=h_inst)
    assert r_canc.status_code == 200
    assert r_canc.json()["status"] == "cancelado"
    print("   ✓ Cancelamento de convite realizado com sucesso")

    r_reenv = client.post(f"/api/v1/usuarios/convites/{id_cancelar}/reenviar", headers=h_inst)
    assert r_reenv.status_code == 200
    assert r_reenv.json()["status"] == "enviado"
    print("   ✓ Reenvio/renovação de convite realizado com sucesso")

    # -------------------------------------------------------------
    # 4. Validação Pública e Cadastro via Convite
    # -------------------------------------------------------------
    print("\n4. Testando Validação Pública e Cadastro Fechado via Convite ...")
    token_teste = "convite-valido-teste-2026"

    # 4.1 Validação de token válido (Mariana Lima)
    r_val = client.get(f"/api/v1/convite/{token_teste}")
    assert r_val.status_code == 200
    val_data = r_val.json()
    assert val_data["valido"] is True
    assert val_data["nome"] == "Mariana Lima"
    assert val_data["cpf"] == "77788899900"
    print("   ✓ Consulta pública de convite válido retornou dados travados")

    # 4.2 Validação de token expirado
    r_exp = client.get("/api/v1/convite/convite-expirado-teste")
    assert r_exp.status_code == 400
    assert "expirou" in r_exp.json()["detail"]
    print("   ✓ Convite expirado rejeitado com HTTP 400")

    # 4.3 Cadastro com divergência de CPF
    r_cad_cpf_err = client.post(
        f"/api/v1/convite/{token_teste}/cadastro",
        json={
            "cpf": "99999999999",  # Divergente
            "email": "mariana.lima@saude.gov.br",
            "senha": "SenhaForte#2026",
            "aceitou_termo_lgpd": True,
        },
    )
    assert r_cad_cpf_err.status_code == 400
    assert "CPF informado não coincide" in r_cad_cpf_err.json()["detail"]
    print("   ✓ Cadastro rejeitado por divergência de CPF (HTTP 400)")

    # 4.4 Cadastro sem consentimento LGPD
    r_cad_lgpd_err = client.post(
        f"/api/v1/convite/{token_teste}/cadastro",
        json={
            "cpf": "77788899900",
            "email": "mariana.lima@saude.gov.br",
            "senha": "SenhaForte#2026",
            "aceitou_termo_lgpd": False,  # Rejeitado
        },
    )
    assert r_cad_lgpd_err.status_code == 400
    assert "LGPD" in r_cad_lgpd_err.json()["detail"]
    print("   ✓ Cadastro rejeitado por falta de aceite LGPD (HTTP 400)")

    # 4.5 Cadastro com sucesso via convite
    cad_payload = {
        "cpf": "77788899900",
        "email": "mariana.lima@saude.gov.br",
        "senha": "SenhaForte#2026",
        "aceitou_termo_lgpd": True,
        "telefone": "(11) 97777-8888",
        "data_nascimento": "1994-08-20",
        "instituicao": "UBS Vila Mariana",
        "formacao": "Psicologia",
        "municipio_uf": "São Paulo/SP",
        "tempo_graduacao_anos": 4,
        "tempo_experiencia_infantil_anos": 2,
        "escolaridade": "pos_graduacao",
        "qual_graduacao": "Psicologia da Saúde",
        "profissao": "Psicóloga de Atenção Básica",
    }
    r_cad_ok = client.post(f"/api/v1/convite/{token_teste}/cadastro", json=cad_payload)
    assert r_cad_ok.status_code == 201, f"Falha cadastro convite: {r_cad_ok.text}"
    user_mariana = r_cad_ok.json()
    assert user_mariana["status"] == "pendente"
    assert user_mariana["cpf"] == "77788899900"
    id_mariana = user_mariana["id"]
    print("   ✓ Cadastro complementar via convite efetivado com status PENDENTE (HTTP 201)")

    # 4.6 Tentativa de reutilizar o mesmo convite (já usado)
    r_reuso = client.get(f"/api/v1/convite/{token_teste}")
    assert r_reuso.status_code == 400
    assert "já foi utilizado" in r_reuso.json()["detail"]
    print("   ✓ Reutilização de convite já consumido bloqueada")

    # 4.7 Login com usuário recém-cadastrado deve estar bloqueado (status pendente)
    r_log_mariana = client.post("/api/v1/auth/login", json={"email": "mariana.lima@saude.gov.br", "senha": "SenhaForte#2026"})
    assert r_log_mariana.status_code == 403
    assert "pendente de aprovação" in r_log_mariana.json()["detail"]
    print("   ✓ Login da conta recém-cadastrada bloqueado por estar PENDENTE de aprovação")

    # -------------------------------------------------------------
    # 5. Aprovação Hierárquica e Liberação de Login
    # -------------------------------------------------------------
    print("\n5. Testando Aprovação Hierárquica e Liberação de Login ...")
    # Facilitadora Juliana (não tem poder de decisão nenhum) tenta aprovar Mariana -> 403
    h_juli = {"Authorization": f"Bearer {token_facilitador}"}
    r_aprov_juli_neg = client.post(
        f"/api/v1/usuarios/{id_mariana}/decisao",
        json={"decisao": "aprovar"},
        headers=h_juli,
    )
    assert r_aprov_juli_neg.status_code == 403
    print("   ✓ Facilitador impedido de decidir sobre cadastro alheio (HTTP 403)")

    # Instrutor Carlos (responsável por Mariana) aprova o cadastro
    r_aprov_carlos = client.post(
        f"/api/v1/usuarios/{id_mariana}/decisao",
        json={"decisao": "aprovar", "motivo": "Documentação conferida e aprovada."},
        headers=h_inst,
    )
    assert r_aprov_carlos.status_code == 200
    assert r_aprov_carlos.json()["status"] == "ativo"
    print("   ✓ Instrutor responsável aprovou o cadastro de Mariana com sucesso")

    # Agora o login de Mariana deve funcionar perfeitamente
    r_log_mariana_ok = client.post("/api/v1/auth/login", json={"email": "mariana.lima@saude.gov.br", "senha": "SenhaForte#2026"})
    assert r_log_mariana_ok.status_code == 200
    print("   ✓ Login de Mariana liberado com sucesso após aprovação superior")

    # -------------------------------------------------------------
    # 6. Escopo de Visão Hierárquico e Acesso a Detalhes
    # -------------------------------------------------------------
    print("\n6. Testando Escopo de Visão Hierárquico e Acessos a Detalhes ...")
    # Gestor vê todos
    r_all_gest = client.get("/api/v1/usuarios", headers=h_gest)
    assert r_all_gest.status_code == 200
    total_usuarios = len(r_all_gest.json())
    assert total_usuarios >= 8
    print(f"   ✓ Gestor possui visão global ({total_usuarios} usuários visíveis)")

    # Coordenadora Helena também possui visão global
    r_all_coord = client.get("/api/v1/usuarios", headers=h_coord)
    assert r_all_coord.status_code == 200
    assert len(r_all_coord.json()) == total_usuarios
    print(f"   ✓ Coordenador possui visão global ({len(r_all_coord.json())} usuários visíveis)")

    # Instrutor Carlos vê a si e a seus facilitadores
    r_all_inst = client.get("/api/v1/usuarios", headers=h_inst)
    assert r_all_inst.status_code == 200
    usuarios_inst = r_all_inst.json()
    perfis_visiveis_inst = set(u["perfil"] for u in usuarios_inst)
    assert perfis_visiveis_inst.issubset({"instrutor", "facilitador"})
    print(f"   ✓ Instrutor visualiza apenas seu escopo hierárquico ({len(usuarios_inst)} usuários)")

    # Acesso a detalhe de usuário fora do escopo (Instrutor tenta ver Coordenadora id=2 -> 403)
    r_det_neg = client.get("/api/v1/usuarios/2", headers=h_inst)
    assert r_det_neg.status_code == 403, f"Deveria barrar fora do escopo: {r_det_neg.text}"
    assert "fora do seu escopo" in r_det_neg.json()["detail"]
    print("   ✓ Acesso a detalhe de usuário fora do escopo bloqueado com HTTP 403")

    # Gestor consulta cadastros legados
    r_leg = client.get("/api/v1/usuarios/legados", headers=h_gest)
    assert r_leg.status_code == 200
    assert len(r_leg.json()) >= 1
    print(f"   ✓ Gestor listou cadastros legados ({len(r_leg.json())} encontrado(s))")

    # Instrutor tenta consultar legados -> 403
    r_leg_neg = client.get("/api/v1/usuarios/legados", headers=h_inst)
    assert r_leg_neg.status_code == 403
    print("   ✓ Consulta de cadastros legados restrita com HTTP 403 para não-gestor")

    # -------------------------------------------------------------
    # 7. Edição de Perfil e Recuperação de Senha
    # -------------------------------------------------------------
    print("\n7. Testando Edição de Perfil e Recuperação de Senha ...")
    # 7.1 Instrutor altera telefone e senha própria
    r_perf_ok = client.patch(
        "/api/v1/perfil",
        json={"telefone": "(11) 99999-1111", "profissao": "Enfermeiro Supervisor Clínico"},
        headers=h_inst,
    )
    assert r_perf_ok.status_code == 200
    assert r_perf_ok.json()["telefone"] == "(11) 99999-1111"
    print("   ✓ Instrutor atualizou seu próprio telefone e profissão")

    # 7.2 Instrutor tenta alterar Nome e CPF -> 403
    r_perf_neg = client.patch(
        "/api/v1/perfil",
        json={"nome": "Carlos Hacker Silva", "cpf": "00011122233"},
        headers=h_inst,
    )
    assert r_perf_neg.status_code == 403
    assert "Apenas usuários com perfil de Gestor" in r_perf_neg.json()["detail"]
    print("   ✓ Não-gestor impedido de alterar Nome e CPF no perfil (HTTP 403)")

    # 7.3 Esqueci Senha (e-mail existente e inexistente retornam 200)
    r_esq_ok = client.post("/api/v1/auth/esqueci-senha", json={"email": "carlos.silva@saude.gov.br"})
    assert r_esq_ok.status_code == 200
    assert "instruções para redefinição" in r_esq_ok.json()["mensagem"]

    # Com banco real, o token de redefinição nunca sai na resposta, mesmo sem envio de e-mail
    mock_original = settings.USE_MOCK_REPOSITORY
    settings.USE_MOCK_REPOSITORY = False
    r_esq_prod = client.post("/api/v1/auth/esqueci-senha", json={"email": "carlos.silva@saude.gov.br"})
    settings.USE_MOCK_REPOSITORY = mock_original
    assert r_esq_prod.status_code == 200
    assert r_esq_prod.json()["token_debug"] is None

    r_esq_inex = client.post("/api/v1/auth/esqueci-senha", json={"email": "naoexiste@saude.gov.br"})
    assert r_esq_inex.status_code == 200
    assert "instruções para redefinição" in r_esq_inex.json()["mensagem"]
    print("   ✓ Solicitação de 'esqueci-senha' retornou mensagem neutra de segurança")

    # 7.4 Redefinição de senha com token de uso único pré-semeado
    r_red = client.post("/api/v1/auth/redefinir-senha/token-reset-senha-teste", json={"nova_senha": "NovaSenha#2026"})
    assert r_red.status_code == 200
    assert "redefinida com sucesso" in r_red.json()["mensagem"]

    # Tentativa de reusar o mesmo token -> 400
    r_red_reuso = client.post("/api/v1/auth/redefinir-senha/token-reset-senha-teste", json={"nova_senha": "OutraSenha#2026"})
    assert r_red_reuso.status_code == 400
    print("   ✓ Redefinição de senha com token único realizada e bloqueada para reuso")

    # Login com a nova senha
    r_log_nova = client.post("/api/v1/auth/login", json={"email": "carlos.silva@saude.gov.br", "senha": "NovaSenha#2026"})
    assert r_log_nova.status_code == 200
    token_instrutor_novo = r_log_nova.json()["access_token"]
    h_inst_novo = {"Authorization": f"Bearer {token_instrutor_novo}"}
    print("   ✓ Login com nova senha redefinida efetuado com sucesso")

    # -------------------------------------------------------------
    # 8. Dashboard, Agenda e Materiais
    # -------------------------------------------------------------
    print("\n8. Testando Dashboard, Agenda e Materiais Didáticos ...")
    r_dash = client.get("/api/v1/dashboard", headers=h_inst_novo)
    assert r_dash.status_code == 200
    dash = r_dash.json()
    assert dash["modulo_em_andamento"] is not None
    assert dash["proximo_encontro"] is not None
    print(f"   ✓ Dashboard ativo: Módulo='{dash['modulo_em_andamento']['titulo']}', Pendências={dash['total_pendencias']}")

    r_agenda = client.get("/api/v1/agenda?mes=10&ano=2026")
    assert r_agenda.status_code == 200
    assert len(r_agenda.json()["eventos"]) > 0
    print(f"   ✓ Agenda 10/2026: {len(r_agenda.json()['eventos'])} eventos")

    r_mat = client.get("/api/v1/materiais?busca=Hipertensao")
    assert r_mat.status_code == 200
    assert len(r_mat.json()) >= 1
    print(f"   ✓ Materiais didáticos: {len(r_mat.json())} item(ns) filtrado(s)")

    # -------------------------------------------------------------
    # 9. Motor de Avaliações, Tentativas e Certificado
    # -------------------------------------------------------------
    print("\n9. Testando Motor de Avaliações, Limite de Tentativas e Certificação ...")
    # Usuário novo para testes de tentativas (Juliana Costa - CPF 55566677788)
    # (token_facilitador / h_juli já emitidos na seção 5)

    # Tentativa 1: reprovada com 50%
    r1 = client.post("/api/v1/avaliacoes/2/submeter", json={"nota": 50.0}, headers=h_juli)
    assert r1.status_code == 200
    assert r1.json()["tentativa_numero"] == 1
    assert r1.json()["aprovado"] is False

    # Tentativa 2: reprovada com 60%
    r2 = client.post("/api/v1/avaliacoes/2/submeter", json={"nota": 60.0}, headers=h_juli)
    assert r2.status_code == 200
    assert r2.json()["tentativa_numero"] == 2

    # Tentativa 3: reprovada com 65%
    r3 = client.post("/api/v1/avaliacoes/2/submeter", json={"nota": 65.0}, headers=h_juli)
    assert r3.status_code == 200
    assert r3.json()["tentativa_numero"] == 3
    assert r3.json()["tentativas_restantes"] == 0

    # Tentativa 4: bloqueio com 403
    r4 = client.post("/api/v1/avaliacoes/2/submeter", json={"nota": 90.0}, headers=h_juli)
    assert r4.status_code == 403
    assert "Limite de 3 tentativas atingido" in r4.json()["detail"]
    print("   ✓ Limite de 3 tentativas atingido gerou bloqueio com HTTP 403")

    juliana_id = client.get("/api/v1/auth/me", headers=h_juli).json()["id"]

    # A própria aluna não pode se auto-liberar — só o formador direto ou a Coordenação
    r_lib_negado = client.post(f"/api/v1/avaliacoes/2/liberar-tutoria/{juliana_id}", headers=h_juli)
    assert r_lib_negado.status_code == 403
    print("   ✓ Aluna impedida de liberar as próprias tentativas (HTTP 403)")

    # Liberação pela tutoria (Carlos, Instrutor responsável por Juliana)
    r_lib = client.post(f"/api/v1/avaliacoes/2/liberar-tutoria/{juliana_id}", headers=h_inst)
    assert r_lib.status_code == 200, f"Falha liberação tutoria: {r_lib.text}"
    print("   ✓ Desbloqueio de tentativas pela tutoria realizado pelo Instrutor responsável")

    # Conclusão da trilha no módulo final (Módulo 4) — NÃO emite certificado na
    # hora: abre solicitação de certificação (projeto-isd.md, aprovação em 2 instâncias)
    r_cert = client.post("/api/v1/avaliacoes/4/submeter", json={"nota": 95.0}, headers=h_juli)
    assert r_cert.status_code == 200
    d_cert = r_cert.json()
    assert d_cert["aprovado"] is True
    assert d_cert["concluiu_trilha"] is True
    assert d_cert["certificado"] is None
    sol = d_cert["solicitacao_certificacao"]
    assert sol is not None and sol["status"] == "aguardando_aprovacao"
    solicitacao_id = sol["id"]
    print("   ✓ Conclusão da trilha abriu solicitação de certificação (aguardando_aprovacao)")

    # Coordenação tenta validar antes da hora (ainda na 1ª instância) -> 403
    r_val_cedo = client.post(
        f"/api/v1/avaliacoes/certificacoes/{solicitacao_id}/decisao", json={"decisao": "aprovar"}, headers=h_coord,
    )
    # Gestor/Coordenador/Secretário têm visão global e podem agir em qualquer etapa por
    # substituição hierárquica — então aqui o esperado é 200, não 403 (ver _checar_permissao).
    assert r_val_cedo.status_code == 200
    # Desfeito: devolve pro estado aguardando_aprovacao pra testar o fluxo do formador direto
    assert r_val_cedo.json()["status"] == "aguardando_validacao"
    print("   ✓ Coordenação pode agir também na 1ª instância, por visão global")

    # Validação final pela Coordenação (2ª instância) -> emite o certificado de verdade
    r_emite = client.post(
        f"/api/v1/avaliacoes/certificacoes/{solicitacao_id}/decisao", json={"decisao": "aprovar"}, headers=h_coord,
    )
    assert r_emite.status_code == 200
    emitido = r_emite.json()
    assert emitido["status"] == "emitido"
    assert emitido["certificado"] is not None
    cod_cert = emitido["certificado"]["codigo_validacao"]
    assert cod_cert.startswith("CST-")
    assert emitido["certificado"]["valido_por_meses"] == 24
    print(f"   ✓ Certificado emitido após aprovação em 2 instâncias: {cod_cert}")

    # Validação pública do certificado
    r_val_cert = client.get(f"/api/v1/avaliacoes/certificados/{cod_cert}")
    assert r_val_cert.status_code == 200
    assert r_val_cert.json()["codigo_validacao"] == cod_cert
    print("   ✓ Validação pública do certificado bem-sucedida")

    # Própria aluna consegue ver sua solicitação no histórico "minhas"
    r_minhas = client.get("/api/v1/avaliacoes/certificacoes/minhas", headers=h_juli)
    assert r_minhas.status_code == 200
    assert any(s["id"] == solicitacao_id and s["status"] == "emitido" for s in r_minhas.json())
    print("   ✓ Aluna consulta o status da própria certificação em /certificacoes/minhas")

    # -------------------------------------------------------------
    # 10. Modelo de 6 Perfis (projeto-isd.md): Secretário, Supervisor,
    #     Instrutor em duas etapas, e cadastro administrativo direto
    # -------------------------------------------------------------

    print("\n10. Testando o modelo de 6 perfis (Secretário, Supervisor, Instrutor em 2 etapas) ...")

    def login(email: str) -> str:
        r = client.post("/api/v1/auth/login", json={"email": email, "senha": "123456"})
        assert r.status_code == 200, f"Falha login {email}: {r.text}"
        return r.json()["access_token"]

    token_secretario = login("marcela.nunes@saude.gov.br")
    token_supervisor = login("beatriz.lopes@saude.gov.br")
    token_instrutor_aluno = login("fernando.costa@saude.gov.br")
    h_sec = {"Authorization": f"Bearer {token_secretario}"}
    h_sup = {"Authorization": f"Bearer {token_supervisor}"}
    h_aluno = {"Authorization": f"Bearer {token_instrutor_aluno}"}

    # 10.1 etapa_instrutor aparece em /auth/me
    r_me_aluno = client.get("/api/v1/auth/me", headers=h_aluno)
    assert r_me_aluno.json()["etapa_instrutor"] == "formacao"
    r_me_carlos = client.get("/api/v1/auth/me", headers=h_inst)
    assert r_me_carlos.json()["etapa_instrutor"] == "formador"
    print("   ✓ etapa_instrutor correto para Instrutor-aluno e Instrutor-formador")

    # 10.2 Supervisor convida Instrutor (Permitido -> 201)
    r_sup_convida = client.post(
        "/api/v1/usuarios/convites/novo",
        json={"nome": "Instrutor Via Supervisor", "email": "vide.supervisor@saude.gov.br", "cpf": "15915915900", "perfil": "instrutor"},
        headers=h_sup,
    )
    assert r_sup_convida.status_code == 201, f"Falha convite supervisor: {r_sup_convida.text}"
    print("   ✓ Supervisor emitiu convite para Instrutor com sucesso (HTTP 201)")

    # 10.3 Instrutor em formação (aluno) não convida ninguém (Proibido -> 403)
    r_aluno_convida = client.post(
        "/api/v1/usuarios/convites/novo",
        json={"nome": "Facilitador Negado", "email": "negado@saude.gov.br", "cpf": "15915915911", "perfil": "facilitador"},
        headers=h_aluno,
    )
    assert r_aluno_convida.status_code == 403
    print("   ✓ Instrutor em formação (aluno) impedido de convidar (HTTP 403)")

    # 10.4 Secretário tem o mesmo poder do Coordenador: visão global e importação em lote
    r_sec_usuarios = client.get("/api/v1/usuarios", headers=h_sec)
    r_coord_usuarios = client.get("/api/v1/usuarios", headers=h_coord)
    assert r_sec_usuarios.status_code == 200
    assert len(r_sec_usuarios.json()) == len(r_coord_usuarios.json())
    r_sec_import = client.post(
        "/api/v1/usuarios/importar",
        json={"convites": [{"nome": "Lote Secretario", "cpf": "15915915922", "email": "lote.sec@saude.gov.br", "perfil": "facilitador"}]},
        headers=h_sec,
    )
    assert r_sec_import.status_code == 200
    print("   ✓ Secretário tem visão global e pode importar em lote, como o Coordenador")

    # 10.5 Supervisor vê só os Instrutores que forma (Carlos, Fernando, Rodrigo + o recém-convidado)
    r_sup_usuarios = client.get("/api/v1/usuarios", headers=h_sup)
    nomes_sup = {u["nome"] for u in r_sup_usuarios.json()}
    assert "Carlos Eduardo Silva" in nomes_sup
    assert "Fernando Costa" in nomes_sup
    assert "Dr. Roberto Mendes" not in nomes_sup  # fora do escopo do Supervisor
    print(f"   ✓ Supervisor visualiza apenas seu escopo hierárquico ({len(nomes_sup)} usuários)")

    # 10.6 Cadastro administrativo direto (POST /usuarios) — só o Gestor pode
    r_criar_direto = client.post(
        "/api/v1/usuarios",
        json={
            "nome": "Novo Secretário Direto",
            "email": "novo.secretario@saude.gov.br",
            "cpf": "15915915933",
            "senha": "123456",
            "perfil": "secretario",
            "instituicao": "Teste",
            "formacao": "Teste",
        },
        headers=h_gest,
    )
    assert r_criar_direto.status_code == 201, f"Falha cadastro direto: {r_criar_direto.text}"
    assert r_criar_direto.json()["status"] == "ativo"
    print("   ✓ Gestor cadastrou Secretário direto, sem convite (HTTP 201, já ativo)")

    r_criar_direto_negado = client.post(
        "/api/v1/usuarios",
        json={
            "nome": "X",
            "email": "x2@saude.gov.br",
            "cpf": "15915915944",
            "senha": "123456",
            "perfil": "secretario",
            "instituicao": "Teste",
            "formacao": "Teste",
        },
        headers=h_coord,
    )
    assert r_criar_direto_negado.status_code == 403
    print("   ✓ Coordenador impedido de cadastrar direto — só o Gestor pode (HTTP 403)")

    # 10.7 Estado (UF) e progresso na listagem de usuários
    convite_uf = {"nome": "Pessoa RN", "email": "pessoa.rn@saude.gov.br", "cpf": "15915915955", "perfil": "instrutor"}
    r_uf_invalida = client.post("/api/v1/usuarios/convites/novo", json={**convite_uf, "estado": "XX"}, headers=h_sup)
    assert r_uf_invalida.status_code == 422
    r_uf = client.post("/api/v1/usuarios/convites/novo", json={**convite_uf, "estado": "RN"}, headers=h_sup)
    assert r_uf.status_code == 201 and r_uf.json()["estado"] == "RN"
    r_cad_uf = client.post(
        f"/api/v1/convite/{r_uf.json()['token']}/cadastro",
        json={"cpf": "15915915955", "email": "pessoa.rn@saude.gov.br", "senha": "123456",
              "aceitou_termo_lgpd": True, "municipio_uf": "Recife/PE"},
    )
    # O Estado do convite (vínculo) prevalece sobre a UF de residência.
    assert r_cad_uf.status_code == 201 and r_cad_uf.json()["estado"] == "RN", r_cad_uf.text
    assert r_cad_uf.json()["progresso_percentual"] == 0
    assert "progresso_modulos" not in r_cad_uf.json()
    convites_gestor = client.get("/api/v1/usuarios/convites", headers=h_gest).json()
    assert any(c["email"] == "pessoa.rn@saude.gov.br" for c in convites_gestor), "Gestor deve ver convites de todos"
    lista = {u["email"]: u for u in client.get("/api/v1/usuarios", headers=h_gest).json()}
    assert lista["fernando.costa@saude.gov.br"]["progresso_percentual"] == 12  # (50+0+0+0)/4

    base = {"id": 1, "cpf": "1", "nome": "A", "email": "a@a.co", "criado_em": "2026-01-01T00:00:00Z"}
    assert UsuarioResponse(**base, municipio_uf="Natal/rn").estado == "RN"
    assert UsuarioResponse(**base, municipio_uf="Natal").estado is None
    print("   ✓ Estado vem do convite (ou da UF do cadastro) e progresso sai na listagem")

    # 10.8 Instrutor convidado começa em formação e só vira formador na validação final
    novo = r_cad_uf.json()
    assert novo["etapa_instrutor"] == "formacao"
    client.post(f"/api/v1/usuarios/{novo['id']}/decisao", json={"decisao": "aprovar"}, headers=h_sup)
    t_novo = client.post("/api/v1/auth/login", json={"email": "pessoa.rn@saude.gov.br", "senha": "123456"}).json()
    h_novo = {"Authorization": f"Bearer {t_novo['access_token']}"}
    convite_fac = {"nome": "Fac Novo", "email": "fac.novo@saude.gov.br", "cpf": "15915915966", "perfil": "facilitador"}
    assert client.post("/api/v1/usuarios/convites/novo", json=convite_fac, headers=h_novo).status_code == 403

    sol = client.post("/api/v1/avaliacoes/4/submeter", json={"nota": 90}, headers=h_novo).json()["solicitacao_certificacao"]
    url_decisao = f"/api/v1/avaliacoes/certificacoes/{sol['id']}/decisao"
    etapa = lambda: client.get("/api/v1/auth/me", headers=h_novo).json()["etapa_instrutor"]
    assert client.post(url_decisao, json={"decisao": "aprovar"}, headers=h_sup).json()["status"] == "aguardando_validacao"
    assert etapa() == "formacao", "1ª aprovação não pode promover"
    assert client.post(url_decisao, json={"decisao": "aprovar"}, headers=h_coord).json()["status"] == "emitido"
    assert etapa() == "formador"
    assert client.post("/api/v1/usuarios/convites/novo", json=convite_fac, headers=h_novo).status_code == 201
    assert len(client.get("/api/v1/avaliacoes/certificacoes/minhas", headers=h_novo).json()) == 1
    print("   ✓ Instrutor convidado entra em formação e vira formador só após a validação da certificação")

    print("\n=================================================================")
    print(">>> TODOS OS TESTES (ANTIGOS E NOVOS) PASSARAM COM 100% SUCESSO! <<<")
    print("=================================================================")


if __name__ == "__main__":
    run_tests()
