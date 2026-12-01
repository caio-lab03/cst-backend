-- Seed inicial de dados reais — mesmos dados do InMemoryMockRepository
-- (app/db/repository.py), restrito aos 7 perfis solicitados: Gestor, Coordenador,
-- Secretário, Supervisor, Instrutor (formador), Instrutor (em formação) e Facilitador.
-- Rode depois de 0001_schema.sql e 0002_eventos_link_acesso.sql.
-- Senha de todas as contas: 123456 (hash bcrypt abaixo).

-- 1. Módulos da trilha formativa
INSERT INTO modulos (id, titulo, descricao, carga_horaria_horas, ordem, conclui_trilha) VALUES
(1, 'Módulo 1: Fundamentos e Diretrizes da Atenção Primária no SUS', 'Princípios basilares da APS, territorialização, adscrição de clientela e atributos do cuidado.', 30, 1, FALSE),
(2, 'Módulo 2: Manejo Clínico de Doenças Crônicas na APS', 'Estratificação de risco cardiovascular, metas glicêmicas no diabetes e acompanhamento multiprofissional.', 45, 2, FALSE),
(3, 'Módulo 3: Protocolos de Urgência e Emergência no Ambiente da UBS', 'Suporte básico de vida, anafilaxia, dor torácica aguda e classificação de risco na recepção.', 30, 3, FALSE),
(4, 'Módulo 4: Gestão do Cuidado e Prontuário Eletrônico do Cidadão (PEC)', 'Registro clínico com método SOAP, vigilância em saúde e indicadores estratégicos do Previne Brasil.', 35, 4, TRUE);

-- 2. Agenda de encontros/eventos
INSERT INTO eventos_agenda (titulo, descricao, data_inicio, data_fim, tipo, link_acesso) VALUES
('Mentoria Clínica: Casos Complexos de Hipertensão e Diabetes', 'Discussão interativa de condutas clínicas e ajuste terapêutico com especialistas da tutoria.', '2026-10-28 19:00:00+00', '2026-10-28 20:30:00+00', 'mentoria', 'https://meet.google.com/cst-aps-2026'),
('Oficina Prática: Avaliação de Feridas e Coberturas Especiais', 'Abordagem prática de desbridamento e indicação de coberturas em lesões de membros inferiores.', '2026-11-05 14:00:00+00', '2026-11-05 17:00:00+00', 'aula', 'https://zoom.us/j/cst-oficina-feridas'),
('Webinar: Atualizações do Calendário Vacinal 2026', 'Novas diretrizes do PNI, esquemas vacinais para imunocomprometidos e vacinação em idosos.', '2026-11-18 19:30:00+00', '2026-11-18 21:00:00+00', 'webinar', 'https://youtube.com/live/cst-vacinas-2026'),
('Avaliação Regimental: Módulo 2', 'Período para submissão do teste avaliativo do Módulo 2 sobre Manejo de Doenças Crônicas.', '2026-10-29 08:00:00+00', '2026-10-31 23:59:00+00', 'prova', NULL),
('Seminário de Integração Ensino-Serviço na APS', 'Apresentação dos relatos de experiência dos alunos em suas respectivas unidades de saúde.', '2026-12-10 09:00:00+00', '2026-12-10 12:00:00+00', 'entrega', 'https://meet.google.com/cst-seminario-integracao');

-- 3. Materiais didáticos
INSERT INTO materiais (titulo, tipo, url_acesso, data_publicacao, modulo_associado_id) VALUES
('Guia Clínico de Hipertensão Arterial Sistêmica na APS', 'guia', 'https://materiais.saude.gov.br/guias/has_aps_2026.pdf', '2026-10-01 10:00:00+00', 2),
('Videoaula: Exame Físico Cardiovascular e Ausculta Clínica', 'video', 'https://videos.saude.gov.br/aulas/exame_fisico_cv.mp4', '2026-10-05 14:30:00+00', 2),
('Manual Instrutivo do Prontuário Eletrônico do Cidadão (PEC)', 'guia', 'https://materiais.saude.gov.br/manuais/e-sus_aps_manual.pdf', '2026-09-20 08:00:00+00', 4),
('Atividade de Fixação: Estudo de Caso Clínico - Rastreamento de Diabetes', 'atividade', 'https://plataforma.saude.gov.br/atividades/caso_diabetes_modulo2.pdf', '2026-10-12 11:00:00+00', 2),
('Videoaula: Abordagem Familiar e Genograma na Estratégia de Saúde da Família', 'video', 'https://videos.saude.gov.br/aulas/genograma_familia.mp4', '2026-09-15 09:00:00+00', 1),
('Guia Prático: Notificação Compulsória e Vigilância Epidemiológica', 'guia', 'https://materiais.saude.gov.br/guias/vigilancia_notificacao.pdf', '2026-09-28 16:00:00+00', 3),
('Atividade de Fixação: Simulado de Urgências e Emergências na UBS', 'atividade', 'https://plataforma.saude.gov.br/atividades/simulado_urgencias.pdf', '2026-10-14 15:00:00+00', 3);

-- 4. Usuários — ordem respeita a hierarquia (responsavel_id resolvido por subquery de cpf).
-- Hash bcrypt de "123456" (mesmo valor para todas as contas de seed).

-- 4.1 Gestor
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, status, curso_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em) VALUES
('11122233344', 'Dr. Roberto Mendes', 'roberto.mendes@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'gestor', 'ativo', 1, '(11) 98111-2233', 'Secretaria Estadual de Saúde', 'Gestor de Políticas Públicas', TRUE, now() - interval '90 days');

-- 4.2 Coordenador (vinculado ao Gestor)
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, status, curso_id, responsavel_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em)
SELECT '22233344455', 'Profa. Helena Ramos', 'helena.ramos@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'coordenador', 'ativo', 1, id, '(11) 98222-3344', 'Escola de Saúde Pública', 'Coordenadora Pedagógica', TRUE, now() - interval '80 days'
FROM usuarios WHERE cpf = '11122233344';

-- 4.3 Secretário (vinculado ao Gestor)
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, status, curso_id, responsavel_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em)
SELECT '33344455566', 'Marcela Nunes', 'marcela.nunes@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'secretario', 'ativo', 1, id, '(11) 98333-4455', 'Secretaria Estadual de Saúde', 'Secretária Executiva', TRUE, now() - interval '75 days'
FROM usuarios WHERE cpf = '11122233344';

-- 4.4 Supervisor (vinculado à Coordenadora)
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, status, curso_id, responsavel_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em)
SELECT '33355577799', 'Dra. Beatriz Lopes', 'beatriz.lopes@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'supervisor', 'ativo', 1, id, '(11) 98355-7799', 'Escola de Saúde Pública', 'Médica Supervisora de Ensino', TRUE, now() - interval '70 days'
FROM usuarios WHERE cpf = '22233344455';

-- 4.5 Instrutor (formador) — vinculado à Supervisora
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, etapa_instrutor, status, curso_id, responsavel_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em)
SELECT '12345678900', 'Carlos Eduardo Silva', 'carlos.silva@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'instrutor', 'formador', 'ativo', 1, id, '(11) 98444-5566', 'Unidade Básica de Saúde Central', 'Enfermeiro da Família - APS', TRUE, now() - interval '60 days'
FROM usuarios WHERE cpf = '33355577799';

-- 4.6 Instrutor (em formação) — vinculado à Supervisora
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, etapa_instrutor, status, curso_id, responsavel_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em)
SELECT '99977766655', 'Fernando Costa', 'fernando.costa@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'instrutor', 'formacao', 'ativo', 1, id, '(11) 98988-7776', 'UBS Nova Esperança', 'Técnico de Enfermagem', TRUE, now() - interval '20 days'
FROM usuarios WHERE cpf = '33355577799';

-- 4.7 Facilitador — vinculado ao Instrutor formador
INSERT INTO usuarios (cpf, nome, email, senha_hash, perfil, status, curso_id, responsavel_id, telefone, instituicao, profissao, aceitou_termo_lgpd, criado_em)
SELECT '55566677788', 'Juliana Costa', 'juliana.costa@saude.gov.br', '$2b$12$SHblw2YObsWjLdyiXy7CB.HnHrWh2i/Ne08PkTVmeWE1r/uJfJoS6', 'facilitador', 'ativo', 1, id, '(11) 98555-6677', 'UBS Jardim Esperança', 'Facilitadora Comunitária', TRUE, now() - interval '40 days'
FROM usuarios WHERE cpf = '12345678900';

-- 5. Progresso nos módulos (percentual por usuário)
INSERT INTO progresso_usuario_modulo (usuario_id, modulo_id, percentual)
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,100),(2,100),(3,100),(4,100)) AS m(modulo_id, percentual) WHERE cpf = '11122233344'
UNION ALL
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,100),(2,100),(3,100),(4,100)) AS m(modulo_id, percentual) WHERE cpf = '22233344455'
UNION ALL
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,100),(2,100),(3,100),(4,100)) AS m(modulo_id, percentual) WHERE cpf = '33344455566'
UNION ALL
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,100),(2,100),(3,100),(4,100)) AS m(modulo_id, percentual) WHERE cpf = '33355577799'
UNION ALL
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,100),(2,65),(3,0),(4,0)) AS m(modulo_id, percentual) WHERE cpf = '12345678900'
UNION ALL
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,50),(2,0),(3,0),(4,0)) AS m(modulo_id, percentual) WHERE cpf = '99977766655'
UNION ALL
SELECT id, m.modulo_id, m.percentual FROM usuarios, (VALUES (1,100),(2,40),(3,0),(4,0)) AS m(modulo_id, percentual) WHERE cpf = '55566677788';

-- 6. Convites de teste (criados pelo Instrutor Carlos)
INSERT INTO convites (token, nome, email, cpf, perfil, curso_id, responsavel_id, criado_por_id, status, criado_em, expira_em)
SELECT 'convite-valido-teste-2026', 'Mariana Lima', 'mariana.lima@saude.gov.br', '77788899900', 'facilitador', 1, id, id, 'enviado', now() - interval '2 hours', now() + interval '7 days'
FROM usuarios WHERE cpf = '12345678900';

INSERT INTO convites (token, nome, email, cpf, perfil, curso_id, responsavel_id, criado_por_id, status, criado_em, expira_em)
SELECT 'convite-expirado-teste', 'Paulo Souza', 'paulo.souza@saude.gov.br', '11199988822', 'facilitador', 1, id, id, 'expirado', now() - interval '10 days', now() - interval '3 days'
FROM usuarios WHERE cpf = '12345678900';

-- 7. Token de recuperação de senha pré-semeado (Carlos)
INSERT INTO password_reset_tokens (token, email, expira_em, usado) VALUES
('token-reset-senha-teste', 'carlos.silva@saude.gov.br', now() + interval '2 hours', FALSE);
