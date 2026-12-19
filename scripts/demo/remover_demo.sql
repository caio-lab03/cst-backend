-- Apaga tudo que usa e-mail @demo.invalid (inserir_demo.sql e cadastros feitos ao vivo com esse domínio).
-- As contas reais ficam; o Estado RN dado às contas de teste também permanece.
BEGIN;
CREATE TEMP TABLE alvo ON COMMIT DROP AS SELECT id FROM usuarios WHERE email LIKE '%@demo.invalid';

DELETE FROM solicitacoes_certificacao WHERE usuario_id IN (SELECT id FROM alvo);
DELETE FROM certificados WHERE usuario_id IN (SELECT id FROM alvo);
DELETE FROM convites WHERE email LIKE '%@demo.invalid'
   OR responsavel_id IN (SELECT id FROM alvo) OR criado_por_id IN (SELECT id FROM alvo);
DELETE FROM password_reset_tokens WHERE email LIKE '%@demo.invalid';

-- Pessoas reais que ficaram ligadas a alguém fictício perdem só o vínculo.
UPDATE solicitacoes_certificacao SET responsavel_id = NULL WHERE responsavel_id IN (SELECT id FROM alvo);
UPDATE solicitacoes_certificacao SET decidido_por_id = NULL WHERE decidido_por_id IN (SELECT id FROM alvo);
UPDATE usuarios SET responsavel_id = NULL WHERE responsavel_id IN (SELECT id FROM alvo);

DELETE FROM usuarios WHERE id IN (SELECT id FROM alvo);  -- progresso e tentativas saem em cascata
COMMIT;

-- Conferência: deve mostrar 0.
SELECT count(*) AS pessoas_ficticias FROM usuarios WHERE email LIKE '%@demo.invalid';
