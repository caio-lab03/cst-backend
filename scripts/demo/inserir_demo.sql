-- Dados FICTÍCIOS para apresentação do MVP. Rode no SQL Editor do Supabase.
-- Todos usam e-mail @demo.invalid e não conseguem entrar (senha inválida de propósito).
-- Para desfazer, ou antes de rodar de novo: remover_demo.sql.
BEGIN;

-- Contas de teste que já existiam ficam no RN, se ainda não tiverem Estado.
UPDATE usuarios SET estado = 'RN'
WHERE estado IS NULL
  AND email IN ('beatriz.lopes@saude.gov.br', 'carlos.silva@saude.gov.br',
                'fernando.costa@saude.gov.br', 'juliana.costa@saude.gov.br');

-- Sem ON COMMIT DROP: o Supabase pode acrescentar um ALTER TABLE (RLS) depois do COMMIT.
DROP TABLE IF EXISTS pg_temp.demo;
CREATE TEMP TABLE demo (
    n INT, nome TEXT, login TEXT, perfil TEXT, etapa TEXT, status TEXT, estado TEXT, responsavel TEXT,
    m1 INT, m2 INT, m3 INT, m4 INT
);

INSERT INTO demo VALUES
-- Supervisores
( 1,'Lívia Arruda (demo)',    'livia',   'supervisor', NULL,      'ativo',   'CE','helena.ramos@saude.gov.br',  0,0,0,0),
( 2,'Otávio Pires (demo)',    'otavio',  'supervisor', NULL,      'ativo',   'PB','helena.ramos@saude.gov.br',  0,0,0,0),
( 3,'Sônia Barros (demo)',    'sonia',   'supervisor', NULL,      'ativo',   'PE','helena.ramos@saude.gov.br',  0,0,0,0),
-- Instrutores
( 4,'Renata Queiroz (demo)',  'renata',  'instrutor','formacao', 'ativo',   'RN','beatriz.lopes@saude.gov.br', 100,100,100,100),
( 5,'Tiago Moura (demo)',     'tiago',   'instrutor','formacao', 'ativo',   'RN','beatriz.lopes@saude.gov.br', 100,60,0,0),
( 6,'Bruna Falcão (demo)',    'bruna',   'instrutor','formacao', 'pendente','RN','beatriz.lopes@saude.gov.br', 0,0,0,0),
( 7,'Davi Sampaio (demo)',    'davi',    'instrutor','formador', 'ativo',   'CE','livia@demo.invalid',         100,100,100,100),
( 8,'Elisa Nogueira (demo)',  'elisa',   'instrutor','formacao', 'ativo',   'CE','livia@demo.invalid',         100,100,100,100),
( 9,'Heitor Lins (demo)',     'heitor',  'instrutor','formacao', 'ativo',   'CE','livia@demo.invalid',         100,100,40,0),
(10,'Iara Coutinho (demo)',   'iara',    'instrutor','formador', 'ativo',   'PB','otavio@demo.invalid',        100,100,100,100),
(11,'Jonas Freire (demo)',    'jonas',   'instrutor','formacao', 'ativo',   'PB','otavio@demo.invalid',        100,30,0,0),
(12,'Karina Melo (demo)',     'karina',  'instrutor','formacao', 'ativo',   'PE','sonia@demo.invalid',         60,0,0,0),
(13,'Leandro Prado (demo)',   'leandro', 'instrutor','formacao', 'ativo',   'PE','sonia@demo.invalid',         20,0,0,0),
-- Facilitadores
(14,'Marta Vidal (demo)',     'marta',   'facilitador',NULL,     'ativo',   'RN','carlos.silva@saude.gov.br',  100,100,100,100),
(15,'Nilo Bastos (demo)',     'nilo',    'facilitador',NULL,     'ativo',   'RN','carlos.silva@saude.gov.br',  100,100,20,0),
(16,'Olga Teles (demo)',      'olga',    'facilitador',NULL,     'pendente','RN','carlos.silva@saude.gov.br',  0,0,0,0),
(17,'Paula Rangel (demo)',    'paula',   'facilitador',NULL,     'ativo',   'CE','davi@demo.invalid',          100,100,60,0),
(18,'Raul Siqueira (demo)',   'raul',    'facilitador',NULL,     'ativo',   'CE','davi@demo.invalid',          100,50,0,0),
(19,'Selma Dutra (demo)',     'selma',   'facilitador',NULL,     'ativo',   'CE','davi@demo.invalid',          100,100,100,0),
(20,'Ugo Meireles (demo)',    'ugo',     'facilitador',NULL,     'ativo',   'PB','iara@demo.invalid',          100,0,0,0),
(21,'Vera Luz (demo)',        'vera',    'facilitador',NULL,     'ativo',   'PB','iara@demo.invalid',          70,0,0,0);

INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, etapa_instrutor, status, curso_id, estado, instituicao, aceitou_termo_lgpd, criado_em)
SELECT '990000000' || lpad(n::text, 2, '0'), nome, login || '@demo.invalid', 'demo-sem-login', perfil, etapa, status, 1, estado,
       'Instituição fictícia', TRUE, now() - (30 - n) * interval '1 day'
FROM demo;

UPDATE usuarios u SET responsavel_id = r.id
FROM demo d JOIN usuarios r ON r.email = d.responsavel
WHERE u.email = d.login || '@demo.invalid';

INSERT INTO progresso_usuario_modulo (usuario_id, modulo_id, percentual)
SELECT u.id, m.modulo_id, m.percentual
FROM demo d
JOIN usuarios u ON u.email = d.login || '@demo.invalid'
CROSS JOIN LATERAL (VALUES (1, d.m1), (2, d.m2), (3, d.m3), (4, d.m4)) AS m(modulo_id, percentual)
WHERE d.perfil <> 'supervisor';

-- Módulo concluído tem a avaliação aprovada correspondente.
INSERT INTO tentativas (usuario_id, modulo_id, numero, nota, aprovado, data_hora)
SELECT p.usuario_id, p.modulo_id, 1, 78 + p.modulo_id * 3, TRUE, now() - (12 - p.modulo_id) * interval '1 day'
FROM progresso_usuario_modulo p JOIN usuarios u ON u.id = p.usuario_id
WHERE u.email LIKE '%@demo.invalid' AND p.percentual = 100;

-- Certificação: 2 na 1ª instância (Beatriz e Carlos), 1 na 2ª e 2 já emitidas.
INSERT INTO certificados (codigo_validacao, titulo, usuario_id, data_emissao, data_validade)
SELECT 'CST-DEMO-' || upper(split_part(email, '@', 1)), 'Certificação fictícia para demonstração', id,
       now() - interval '5 days', now() - interval '5 days' + interval '24 months'
FROM usuarios WHERE email IN ('davi@demo.invalid', 'iara@demo.invalid');

INSERT INTO solicitacoes_certificacao (usuario_id, responsavel_id, modulo_id, nota, status, criado_em, decidido_por_id, decidido_em, codigo_validacao)
SELECT u.id, u.responsavel_id, 4, 90, s.status, now() - interval '7 days',
       CASE s.status WHEN 'aguardando_validacao' THEN u.responsavel_id
                     WHEN 'emitido' THEN (SELECT id FROM usuarios WHERE email = 'helena.ramos@saude.gov.br') END,
       CASE WHEN s.status <> 'aguardando_aprovacao' THEN now() - interval '5 days' END,
       c.codigo_validacao
FROM (VALUES ('renata', 'aguardando_aprovacao'), ('marta', 'aguardando_aprovacao'), ('elisa', 'aguardando_validacao'),
             ('davi', 'emitido'), ('iara', 'emitido')) AS s(login, status)
JOIN usuarios u ON u.email = s.login || '@demo.invalid'
LEFT JOIN certificados c ON c.usuario_id = u.id;

INSERT INTO convites (token, nome, email, cpf, perfil, curso_id, estado, responsavel_id, criado_por_id, status, criado_em, expira_em)
SELECT 'demo-' || md5(random()::text || c.n), c.nome, c.login || '@demo.invalid', '990000000' || c.n, c.perfil, 1, r.estado, r.id, r.id,
       c.status, now() - c.dias * interval '1 day', now() + (7 - c.dias) * interval '1 day'
FROM (VALUES
    (31, 'Wagner Reis (demo)',   'wagner',  'instrutor',   'beatriz.lopes@saude.gov.br', 'enviado',   1),
    (32, 'Ximena Alves (demo)',  'ximena',  'instrutor',   'livia@demo.invalid',         'enviado',   2),
    (33, 'Yuri Campelo (demo)',  'yuri',    'instrutor',   'sonia@demo.invalid',         'enviado',   3),
    (34, 'Zilda Porto (demo)',   'zilda',   'facilitador', 'iara@demo.invalid',          'enviado',   1),
    (35, 'Abel Cordeiro (demo)', 'abel',    'facilitador', 'davi@demo.invalid',          'expirado', 15),
    (36, 'Célia Macedo (demo)',  'celia',   'instrutor',   'otavio@demo.invalid',        'cancelado', 4)
) AS c(n, nome, login, perfil, responsavel, status, dias)
JOIN usuarios r ON r.email = c.responsavel;

COMMIT;

-- Conferência: deve mostrar 21 pessoas fictícias e 6 convites.
SELECT (SELECT count(*) FROM usuarios WHERE email LIKE '%@demo.invalid') AS pessoas,
       (SELECT count(*) FROM convites WHERE email LIKE '%@demo.invalid') AS convites;
