-- 08_geo_modelo.sql — Ponto no mapa (e foto) de cada campus do INEP e da sede de cada APL.
-- Proposta B (PENDENCIAS_E_PERGUNTAS.md D12): o script orquestracao/geo_sugerir.py SUGERE o ponto
-- (Supabase > CNEFE 2022 > Nominatim > centroide do município) e a pessoa CONFIRMA no CRUD.
-- "A pessoa vence": linha com confirmado = true nunca é reescrita pelo script.
-- Uma tabela para todas as entidades (campus público ou privado, sede de APL); entidade nova = nova coluna-chave + CHECK.

CREATE SCHEMA IF NOT EXISTS geo;

CREATE TABLE IF NOT EXISTS geo.local (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- chave: exatamente uma entidade por linha
    co_ies          int,
    co_municipio    int,
    id_apl          int REFERENCES apl.apl(id_apl) ON DELETE CASCADE,   -- a carga do APL exclui pelo MERGE: o ponto sai junto
    FOREIGN KEY (co_ies, co_municipio) REFERENCES inep.ies_local(co_ies, co_municipio) ON DELETE CASCADE,
    CONSTRAINT local_uma_entidade CHECK (
        (co_ies IS NOT NULL AND co_municipio IS NOT NULL AND id_apl IS NULL) OR
        (co_ies IS NULL AND co_municipio IS NULL AND id_apl IS NOT NULL)),
    UNIQUE (co_ies, co_municipio),
    UNIQUE (id_apl),
    -- ponto
    lat             numeric(9,6),      -- NULL = sem ponto (polo de APL fora da BA que nem o Nominatim achou)
    lon             numeric(9,6),
    fonte           text NOT NULL CHECK (fonte IN ('supabase', 'cnefe', 'nominatim', 'centroide', 'curadoria')),
    precisao        text NOT NULL CHECK (precisao IN ('estabelecimento', 'endereco', 'municipio')),
    nome_encontrado text,              -- nome do estabelecimento ou do lugar que a fonte devolveu
    score           numeric(4,2),      -- semelhança de nome (CNEFE); NULL nas outras fontes
    divergencia_km  numeric(8,2),      -- distância CNEFE x Nominatim quando os dois acharam: valor alto = conferir primeiro
    candidatos      jsonb NOT NULL DEFAULT '[]',   -- o melhor de cada fonte, para a pessoa escolher no CRUD
    url_fonte       text,
    data_coleta     date NOT NULL DEFAULT current_date,
    -- foto (Commons com licença livre, ou enviada pela curadoria); o Street View o front monta a partir de lat/lon
    foto_url        text,
    foto_pagina     text,
    foto_autor      text,
    foto_licenca    text,
    foto_fonte      text CHECK (foto_fonte IN ('commons', 'curadoria')),
    -- curadoria
    confirmado      boolean NOT NULL DEFAULT false,
    confirmado_por  text,
    confirmado_em   timestamptz,
    _hash text NOT NULL, _criado_em timestamptz NOT NULL DEFAULT now(), _modificado_em timestamptz NOT NULL DEFAULT now(),
    _modificado_fonte_em date, _execucao_id bigint REFERENCES etl.execucao(id)
);
COMMENT ON TABLE geo.local IS 'Ponto no mapa e foto de cada campus (inep.ies_local) e da sede de cada APL. Sugerido por orquestracao/geo_sugerir.py, confirmado no CRUD. Linhas confirmadas nunca são reescritas pelo script.';
COMMENT ON COLUMN geo.local.fonte IS 'De onde veio o ponto. cnefe = IBGE (dado aberto); nominatim = OpenStreetMap (ODbL: o mapa público tem de creditar "© OpenStreetMap"); centroide = ibge.municipio';
COMMENT ON COLUMN geo.local.precisao IS 'estabelecimento = casou pelo nome; endereco = casou pelo endereço (CNPJ do APL); municipio = centroide ou cidade';
COMMENT ON COLUMN geo.local.confirmado IS 'true = uma pessoa conferiu no CRUD. O script não toca mais na linha.';

SELECT audit.ativar('geo.local', '{co_ies,co_municipio,id_apl}');

GRANT USAGE ON SCHEMA geo TO api_crud;
GRANT SELECT ON geo.local TO api_crud;
