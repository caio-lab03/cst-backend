"""Semeia o Postgres do Supabase com os mesmos dados de InMemoryMockRepository.

Não reescreve os dados: instancia o mock e copia o que já existe lá, então
editar o seed de desenvolvimento (app/db/repository.py) edita também este seed.

Uso: python -m scripts.seed_supabase  (a partir da raiz de CST-main)
"""
from sqlalchemy import func, select

from app.db.repository import InMemoryMockRepository
from app.db.schema import (
    convites,
    engine,
    eventos_agenda,
    materiais,
    modulos,
    password_reset_tokens,
    progresso_usuario_modulo,
    usuarios,
)


def _enum(value):
    return value.value if hasattr(value, "value") else value


# Só os 7 perfis "reais" pedidos — exclui as contas de teste de status
# (pendente/recusada/desativada/legado) que só existem para exercitar fluxos no mock.
EMAILS_PERMITIDOS = {
    "roberto.mendes@saude.gov.br",   # Gestor
    "helena.ramos@saude.gov.br",     # Coordenador
    "marcela.nunes@saude.gov.br",    # Secretário
    "beatriz.lopes@saude.gov.br",    # Supervisor
    "carlos.silva@saude.gov.br",     # Instrutor (formador)
    "fernando.costa@saude.gov.br",   # Instrutor (em formação)
    "juliana.costa@saude.gov.br",    # Facilitador
}


def main() -> None:
    mock = InMemoryMockRepository()
    usuarios_selecionados = [u for u in mock.usuarios.values() if u["email"] in EMAILS_PERMITIDOS]

    with engine.begin() as conn:
        conn.execute(modulos.insert(), mock.modulos)

        seed_id_by_cpf = {u["cpf"]: u["id"] for u in usuarios_selecionados}

        linhas_usuarios = [
            {
                "cpf": u["cpf"],
                "nome": u["nome"],
                "email": u["email"],
                "senha_hash": u["senha_hash"],
                "perfil": _enum(u["perfil"]),
                "etapa_instrutor": _enum(u.get("etapa_instrutor")),
                "status": _enum(u["status"]),
                "curso_id": u.get("curso_id"),
                "telefone": u.get("telefone"),
                "data_nascimento": u.get("data_nascimento"),
                "instituicao": u.get("instituicao"),
                "formacao": u.get("formacao"),
                "municipio_uf": u.get("municipio_uf"),
                "estado": u.get("estado"),
                "tempo_graduacao_anos": u.get("tempo_graduacao_anos"),
                "tempo_experiencia_infantil_anos": u.get("tempo_experiencia_infantil_anos"),
                "escolaridade": u.get("escolaridade"),
                "qual_graduacao": u.get("qual_graduacao"),
                "aceitou_termo_lgpd": u.get("aceitou_termo_lgpd", False),
                "profissao": u.get("profissao"),
                "criado_em": u["criado_em"],
            }
            for u in usuarios_selecionados
        ]
        result = conn.execute(usuarios.insert().returning(usuarios.c.id, usuarios.c.cpf), linhas_usuarios)
        db_id_by_cpf = {row.cpf: row.id for row in result}
        db_id_by_seed_id = {seed_id_by_cpf[cpf]: db_id for cpf, db_id in db_id_by_cpf.items()}

        # responsavel_id referencia outro usuário pelo id de memória — resolve pro id real do Postgres.
        for u in usuarios_selecionados:
            if u.get("responsavel_id") in db_id_by_seed_id:
                conn.execute(
                    usuarios.update()
                    .where(usuarios.c.cpf == u["cpf"])
                    .values(responsavel_id=db_id_by_seed_id[u["responsavel_id"]])
                )

        linhas_progresso = [
            {"usuario_id": db_id_by_cpf[u["cpf"]], "modulo_id": modulo_id, "percentual": pct}
            for u in usuarios_selecionados
            for modulo_id, pct in u.get("progresso_modulos", {}).items()
        ]
        if linhas_progresso:
            conn.execute(progresso_usuario_modulo.insert(), linhas_progresso)

        # só convites cujo criador/responsável está entre os usuários semeados.
        linhas_convites = [
            {
                "token": c["token"],
                "nome": c["nome"],
                "email": c["email"],
                "cpf": c["cpf"],
                "perfil": _enum(c["perfil"]),
                "curso_id": c.get("curso_id"),
                "responsavel_id": db_id_by_seed_id.get(c.get("responsavel_id")),
                "criado_por_id": db_id_by_seed_id.get(c.get("criado_por_id")),
                "estado": c.get("estado"),
                "status": _enum(c["status"]),
                "criado_em": c["criado_em"],
                "expira_em": c["expira_em"],
            }
            for c in mock.convites.values()
            if c.get("criado_por_id") in db_id_by_seed_id
        ]
        conn.execute(convites.insert(), linhas_convites)

        emails_selecionados = {u["email"] for u in usuarios_selecionados}
        linhas_tokens = [
            {"token": tok, **dados}
            for tok, dados in mock.password_reset_tokens.items()
            if dados["email"] in emails_selecionados
        ]
        if linhas_tokens:
            conn.execute(password_reset_tokens.insert(), linhas_tokens)

        conn.execute(eventos_agenda.insert(), [{k: v for k, v in e.items() if k != "id"} for e in mock.eventos_agenda])

        linhas_materiais = [
            {k: (_enum(v) if k == "tipo" else v) for k, v in m.items() if k != "id"} for m in mock.materiais
        ]
        conn.execute(materiais.insert(), linhas_materiais)

    with engine.connect() as conn:
        total_usuarios = conn.execute(select(func.count()).select_from(usuarios)).scalar_one()
        assert total_usuarios == len(usuarios_selecionados), (
            f"esperava {len(usuarios_selecionados)} usuários, banco tem {total_usuarios}"
        )

    print(
        f"Seed concluído: {len(usuarios_selecionados)} usuários, {len(mock.modulos)} módulos, "
        f"{len(mock.eventos_agenda)} eventos, {len(mock.materiais)} materiais."
    )


if __name__ == "__main__":
    main()
