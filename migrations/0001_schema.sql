-- Schema inicial da Plataforma CST — modelo de 6 perfis (projeto-isd.md).
-- Rode isto no SQL Editor do painel do Supabase (Project → SQL Editor → New query).
-- Ordem importa: tabelas com FK vêm depois do que elas referenciam.

CREATE TABLE usuarios (
    id                              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cpf                             VARCHAR(11)  NOT NULL UNIQUE,
    nome                            VARCHAR(120) NOT NULL,
    email                           VARCHAR(255) NOT NULL UNIQUE,
    senha_hash                      VARCHAR(255) NOT NULL,
    perfil                          VARCHAR(20)  NOT NULL
        CHECK (perfil IN ('gestor','coordenador','secretario','supervisor','instrutor','facilitador')),
    etapa_instrutor                 VARCHAR(20)
        CHECK (etapa_instrutor IN ('formacao','formador')),
    status                          VARCHAR(20)  NOT NULL DEFAULT 'pendente'
        CHECK (status IN ('pendente','ativo','recusado','desativado')),
    curso_id                        INTEGER,
    responsavel_id                  BIGINT REFERENCES usuarios(id),
    telefone                        VARCHAR(20),
    data_nascimento                 DATE,
    instituicao                     VARCHAR(255),
    formacao                        VARCHAR(255),
    municipio_uf                    VARCHAR(100),
    tempo_graduacao_anos            INTEGER,
    tempo_experiencia_infantil_anos INTEGER,
    escolaridade                    VARCHAR(20)
        CHECK (escolaridade IN ('fundamental','medio','graduacao','pos_graduacao')),
    qual_graduacao                  VARCHAR(255),
    aceitou_termo_lgpd              BOOLEAN NOT NULL DEFAULT FALSE,
    profissao                       VARCHAR(255),
    criado_em                       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE modulos (
    id                   INTEGER PRIMARY KEY,
    titulo               VARCHAR(255) NOT NULL,
    descricao            TEXT,
    carga_horaria_horas  INTEGER,
    ordem                INTEGER,
    conclui_trilha       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE progresso_usuario_modulo (
    usuario_id  BIGINT  NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    modulo_id   INTEGER NOT NULL REFERENCES modulos(id)  ON DELETE CASCADE,
    percentual  INTEGER NOT NULL DEFAULT 0 CHECK (percentual BETWEEN 0 AND 100),
    PRIMARY KEY (usuario_id, modulo_id)
);

CREATE TABLE convites (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token          VARCHAR(64)  NOT NULL UNIQUE,
    nome           VARCHAR(120) NOT NULL,
    email          VARCHAR(255) NOT NULL,
    cpf            VARCHAR(11)  NOT NULL,
    perfil         VARCHAR(20)  NOT NULL CHECK (perfil IN ('instrutor','facilitador')),
    curso_id       INTEGER,
    responsavel_id BIGINT REFERENCES usuarios(id),
    criado_por_id  BIGINT REFERENCES usuarios(id),
    status         VARCHAR(20) NOT NULL DEFAULT 'enviado'
        CHECK (status IN ('enviado','aberto','usado','expirado','cancelado')),
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expira_em      TIMESTAMPTZ NOT NULL
);

CREATE TABLE password_reset_tokens (
    token      VARCHAR(128) PRIMARY KEY,
    email      VARCHAR(255) NOT NULL,
    expira_em  TIMESTAMPTZ NOT NULL,
    usado      BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE eventos_agenda (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titulo      VARCHAR(255) NOT NULL,
    descricao   TEXT,
    data_inicio TIMESTAMPTZ NOT NULL,
    data_fim    TIMESTAMPTZ NOT NULL,
    tipo        VARCHAR(50)  NOT NULL,
    link_acesso TEXT
);

CREATE TABLE materiais (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titulo              VARCHAR(255) NOT NULL,
    tipo                VARCHAR(20)  NOT NULL CHECK (tipo IN ('guia','video','atividade')),
    url_acesso          TEXT NOT NULL,
    data_publicacao     TIMESTAMPTZ NOT NULL,
    modulo_associado_id INTEGER REFERENCES modulos(id)
);

CREATE TABLE tentativas (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario_id BIGINT  NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    modulo_id  INTEGER NOT NULL REFERENCES modulos(id),
    numero     INTEGER NOT NULL,
    nota       NUMERIC(5,1) NOT NULL,
    aprovado   BOOLEAN NOT NULL,
    data_hora  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (usuario_id, modulo_id, numero)
);

CREATE TABLE certificados (
    codigo_validacao  VARCHAR(32) PRIMARY KEY,
    titulo            VARCHAR(255) NOT NULL,
    usuario_id        BIGINT NOT NULL REFERENCES usuarios(id),
    data_emissao      TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_validade     TIMESTAMPTZ NOT NULL,
    valido_por_meses  INTEGER NOT NULL DEFAULT 24
);

CREATE TABLE solicitacoes_certificacao (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario_id       BIGINT  NOT NULL REFERENCES usuarios(id),
    responsavel_id   BIGINT  REFERENCES usuarios(id),
    modulo_id        INTEGER NOT NULL REFERENCES modulos(id),
    nota             NUMERIC(5,1) NOT NULL,
    status           VARCHAR(20) NOT NULL DEFAULT 'aguardando_aprovacao'
        CHECK (status IN ('aguardando_aprovacao','aguardando_validacao','emitido','recusado')),
    criado_em        TIMESTAMPTZ NOT NULL DEFAULT now(),
    decidido_por_id  BIGINT REFERENCES usuarios(id),
    decidido_em      TIMESTAMPTZ,
    codigo_validacao VARCHAR(32) REFERENCES certificados(codigo_validacao)
);

CREATE INDEX idx_usuarios_responsavel_id ON usuarios(responsavel_id);
CREATE INDEX idx_convites_responsavel_id ON convites(responsavel_id);
CREATE INDEX idx_convites_criado_por_id ON convites(criado_por_id);
CREATE INDEX idx_tentativas_usuario_modulo ON tentativas(usuario_id, modulo_id);
CREATE INDEX idx_solicitacoes_status ON solicitacoes_certificacao(status);
