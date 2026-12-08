-- Migração: check-in / check-out do vistoriador
-- Aplicada automaticamente na subida da API (backend/migrar.py).
--
-- A tabela presencas_vistoria é criada pelo create_all().
-- A exigência de presença para pagar a comissão começa no dia seguinte ao deploy,
-- para não zerar vistorias já feitas. A data pode ser mudada em Configurações.

ALTER TABLE configuracoes
    ADD COLUMN IF NOT EXISTS tolerancia_checkin_minutos INTEGER NOT NULL DEFAULT 15;

ALTER TABLE configuracoes
    ADD COLUMN IF NOT EXISTS presenca_obrigatoria_desde DATE;

UPDATE configuracoes
   SET presenca_obrigatoria_desde = (now() AT TIME ZONE 'America/Sao_Paulo')::date + 1
 WHERE presenca_obrigatoria_desde IS NULL;
