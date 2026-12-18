-- Estado (UF) de vínculo com o programa, definido no convite ou no cadastro direto.
-- Rode no SQL Editor do Supabase ANTES do deploy do backend: o código novo lê estas colunas.
-- Quem ficar com NULL aparece pela UF de municipio_uf; sem ela, como "Não informado".
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS estado VARCHAR(2);
ALTER TABLE convites ADD COLUMN IF NOT EXISTS estado VARCHAR(2);

-- Para preencher o Estado de quem já existe (exemplo):
-- UPDATE usuarios SET estado = 'RN' WHERE email = 'pessoa@exemplo.com';
