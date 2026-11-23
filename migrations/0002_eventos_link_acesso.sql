-- Corrige coluna ausente em eventos_agenda (link_acesso), usada pelo dashboard
-- (ver app/db/repository.py, campo "proximo_encontro"). Rode após 0001_schema.sql.
ALTER TABLE eventos_agenda ADD COLUMN IF NOT EXISTS link_acesso TEXT;
