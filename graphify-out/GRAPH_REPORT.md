# Graph Report - Amostragem APIS  (2026-12-01)

## Corpus Check
- 49 files · ~993,708 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 53 file(s) not represented in the graph (top: .csv 52, (none) 1)

## Summary
- 601 nodes · 948 edges · 46 communities (32 shown, 14 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 56 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `d532431b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Exploracao de Valores Unicos CT&I - INEP, BNDES, SICONFI, ANATEL e IBGE
- gerar_amostras.py
- ANEEL (fonte de dados)
- 06_inep_modelo.sql
- gerar_docx_executivo.js
- etl_verificar_mudanca.py
- IBGE (SIDRA / API agregados / malhas)
- painel.sql
- orquestrador_apl.py
- orquestrador_simulado.py
- environment
- 03_ibge_modelo.sql
- Planejamento IBGE — Painel Territorial CT&I
- CLAUDE.md — Teste-API-dados-abetos
- geo_sugerir.py
- 05_auditoria.sql
- PostgreSQL portátil do repositório
- Workflow check_<fonte> (check_inep)
- Resultados da amostragem (documento concentrador)
- cti_nivel / cti_motivo BNDES (regra explicita de CT&I)
- Especificacao de Extracao das APIs/Fonte da Planilha
- Tabelas Supabase (lista_cursos_cti, lista_ativos_cti, lista_municipioxterritorio, stats_ti, firjan)
- meta.v_linha_origem
- Planejamento — APLs (Arranjos Produtivos Locais)
- datetime
- HttpFile
- aneel_decfec_ba.py
- probe_identificadores_mudanca.py
- 01_controle.sql
- etl.carga_bndes_nao_automatica
- requests
- 02_carga_incremental.sql
- 07_apl_modelo.sql
- meta.v_status_dataset
- extrair_amostras_aneel_ba.py
- 06_teste_inep.sql
- apl.apl
- meta.v_dicionario
- 03_teste_incremental.sql
- 05_teste_auditoria.sql

## God Nodes (most connected - your core abstractions)
1. `log()` - 20 edges
2. `montar()` - 15 edges
3. `Planejamento IBGE — Painel Territorial CT&I` - 14 edges
4. `meta.v_linha_origem` - 13 edges
5. `meta.v_linha_origem` - 12 edges
6. `executar()` - 11 edges
7. `chave_nome()` - 10 edges
8. `Planejamento — CRUD do painel e fila de validação humana` - 10 edges
9. `Orquestração ETL/ELT — Painel Territorial CT&I` - 10 edges
10. `get()` - 9 edges

## Surprising Connections (you probably didn't know these)
- `Convenções` --references--> `fonte()`  [INFERRED]
  CLAUDE.md → orquestracao/orquestrador_simulado.py
- `Mapa do repositório` --references--> `ibge()`  [INFERRED]
  CLAUDE.md → scripts/gerar_amostras.py
- `4. Inconsistências e lacunas` --references--> `ibge()`  [INFERRED]
  MER_IBGE_INEP.md → scripts/gerar_amostras.py
- `C. Decisões técnicas e de produto — Dono` --references--> `ibge()`  [INFERRED]
  PENDENCIAS_E_PERGUNTAS.md → scripts/gerar_amostras.py
- `8. Registro de decisões` --references--> `inep()`  [INFERRED]
  PLANEJAMENTO_IBGE.md → scripts/gerar_amostras.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Familia de datasets ANEEL homologados (SIGA, SAMP, INDGER, P&D, DEC/FEC)** — aneel_exploracao_valores_unicos_cti_siga, aneel_exploracao_valores_unicos_cti_samp, aneel_exploracao_valores_unicos_cti_indger, aneel_exploracao_valores_unicos_cti_ped, aneel_exploracao_valores_unicos_cti_dec_fec_indqual [EXTRACTED 1.00]
- **Fluxo de ingestao Hop com deteccao de mudanca** — automacao_hop_postgres_plano_workflow_check_fonte, automacao_hop_postgres_plano_deteccao_mudanca, automacao_hop_postgres_plano_fonte_controle, automacao_hop_postgres_plano_staging_upsert, automacao_hop_postgres_plano_apache_hop [EXTRACTED 1.00]
- **Estrategia de classificacao CT&I (nivel_cti, cti_nivel, P&D ANEEL)** — resultados_amostragem_nivel_cti, resultados_amostragem_bndes_cti_nivel, resultados_amostragem_aneel_ped_projetos, resultados_amostragem_quatro_situacoes_filtro_cti [INFERRED 0.85]

## Communities (46 total, 14 thin omitted)

### Community 0 - "Exploracao de Valores Unicos CT&I - INEP, BNDES, SICONFI, ANATEL e IBGE"
Cohesion: 0.31
Nodes (9): ANATEL - Banda larga fixa e conectividade, ANEEL (referencia cruzada), Classificacao CINE Brasil (areas gerais 05-09), Exploracao de Valores Unicos CT&I - INEP, BNDES, SICONFI, ANATEL e IBGE, Funcao 19 (Ciencia e Tecnologia) e Subfuncao 126 (TI), IBGE - Base demografica, PIB/VAB e malha, INEP - Censo da Educacao Superior 2024, Nucleo STEM (CINE 05, 06, 07: 399 cursos, 67.325 matriculas) (+1 more)

### Community 1 - "gerar_amostras.py"
Cohesion: 0.10
Nodes (22): 1. Princípio: verificar antes de baixar, 2. Resultado dos testes de identificadores (`scripts/probe_identificadores_mudanca.py`), 3. Carga incremental e exclusão pontual (`sql/`), 4. ETL × ELT, 5. Estrutura proposta no Hop (`orquestracao/hop/`, a criar), 6. Pendências, Chave por fonte, Observações por fonte (+14 more)

### Community 3 - "ANEEL (fonte de dados)"
Cohesion: 0.24
Nodes (9): ANEEL (fonte de dados), DEC/FEC e INDQUAL (954 conjuntos eletricos), INDGER - Unidades consumidoras por municipio, P&D ANEEL (99 projetos COELBA), SAMP - Mercado de energia (COELBA), SIGA - Geracao (1.163 usinas BA), SIGA Solar e Eolica (EOL/UFV, 1.026 usinas, 74 municipios), ANEEL (CKAN datastore_search: SIGA, INDGER, SAMP, P&D, DEC/FEC) (+1 more)

### Community 4 - "06_inep_modelo.sql"
Cohesion: 0.15
Nodes (18): inep.ano_vigente(), inep.cine_classificacao, inep.curso, inep.curso_censo, inep.exigir_sede_ba(), inep.ies, inep.ies_local, inep.regra_cti (+10 more)

### Community 5 - "gerar_docx_executivo.js"
Cohesion: 0.07
Nodes (22): 1. Domínio: município, IBGE e INEP, 2. Controle e rastreabilidade, 3. Situação de cada relacionamento, 4. Inconsistências e lacunas, MER atual: IBGE × INEP, 7.1 Onde fica cada tipo de linha, 7.2 Views que o CRUD lê (schema `api`, papel `curador`), 7.3 Retenção de 12 meses (+14 more)

### Community 6 - "etl_verificar_mudanca.py"
Cohesion: 0.20
Nodes (4): digital(), escopo(), head(), NoSNIAdapter

### Community 7 - "IBGE (SIDRA / API agregados / malhas)"
Cohesion: 0.27
Nodes (10): Area territorial municipal (malhas IBGE), Densidade demografica (indicador derivado), IBGE (SIDRA / API agregados / malhas), PIB municipal (agregado 5938, variavel 37), PIB per capita (tabela 6784 + base oficial XLSX fallback), Populacao municipal (agregado 6579), ANATEL (SCM densidade, banda larga fixa, cobertura 4G), IBGE (amostras 2.1 a 2.7, sem variavel CT&I) (+2 more)

### Community 8 - "painel.sql"
Cohesion: 0.07
Nodes (18): apl.apl_municipio, audit.evento, bndes.operacao_nao_automatica, etl.exclusao, etl.historico, meta.layout_ftp, meta.variavel, stg.apl (+10 more)

### Community 9 - "orquestrador_apl.py"
Cohesion: 0.06
Nodes (30): aproximado(), carregar(), chave_nome(), com_uf(), data_excel(), espacos(), inteiro(), ler_xlsx() (+22 more)

### Community 10 - "orquestrador_simulado.py"
Cohesion: 0.11
Nodes (26): carregar_ano(), inteiro(), ler_zip(), limpa(), sondar(), carregar_meta(), fonte(), checkpoint() (+18 more)

### Community 11 - "environment"
Cohesion: 0.05
Nodes (36): postgres, HOP_FILE_PATH, HOP_PROJECT_FOLDER, HOP_PROJECT_NAME, HOP_RUN_CONFIG, PG_HOST, PG_PASSWORD, POSTGRES_DB (+28 more)

### Community 12 - "03_ibge_modelo.sql"
Cohesion: 0.11
Nodes (13): etl.merge_tabela(), ibge.malha, ibge.pib_municipal, meta.calendario, meta.fonte_tabela, meta.layout_ftp, meta.periodo, meta.v_dicionario (+5 more)

### Community 13 - "Planejamento IBGE — Painel Territorial CT&I"
Cohesion: 0.07
Nodes (26): 1. Papel do IBGE no projeto, 2. Conjuntos e canais, 3. PIB: API × FTP, 4. Outras ressalvas de dados, 5. Tipologias territoriais (FTP, BA, 2023), 6. Atividades econômicas dominantes (FTP, BA, 2021), 7. Modelo de armazenamento (PostgreSQL), 7A. Atualização incremental: o Hop nunca baixa e substitui tudo (+18 more)

### Community 14 - "CLAUDE.md — Teste-API-dados-abetos"
Cohesion: 0.11
Nodes (15): Ambiente (Windows), CLAUDE.md — Teste-API-dados-abetos, Convenções, Decisões já tomadas (não reabrir sem motivo), graphify, Mapa do repositório, O que é este repositório, Tarefa atual (atualizar ao fim de cada sessão) (+7 more)

### Community 15 - "geo_sugerir.py"
Cohesion: 0.16
Nodes (13): campus(), carregar(), cnefe(), foto_commons(), gravar(), km(), nominatim(), nulo() (+5 more)

### Community 16 - "05_auditoria.sql"
Cohesion: 0.13
Nodes (5): audit.contexto(), audit.evento, evento_chave_idx, evento_tabela_idx, meta.v_linha_origem

### Community 17 - "PostgreSQL portátil do repositório"
Cohesion: 0.40
Nodes (4): Comandos (`powershell -File pg-portatil\pg.ps1 <acao>`), O que vai para o git e o que não vai, PostgreSQL portátil do repositório, Recuperar em máquina nova (ou se a pasta se perder)

### Community 19 - "Workflow check_<fonte> (check_inep)"
Cohesion: 0.29
Nodes (8): Apache Hop (workflows de ingestao), Deteccao de mudanca na origem (ETag, Last-Modified, 304, CKAN metadata_modified), Plano de automacao de ingestao Apache Hop + PostgreSQL, Tabela fonte_controle, Demais fontes futuras (IBGE, SICONFI, ANATEL, BNDES, ANEEL), PostgreSQL (destino da ingestao), Schema staging e upsert apos aprovacao, Workflow check_<fonte> (check_inep)

### Community 20 - "Resultados da amostragem (documento concentrador)"
Cohesion: 0.29
Nodes (6): ANEEL - Exploracao de Valores Unicos para CT&I, TERRITORIOS_SECTI_Amostras_CTI.xlsx, Resultados da amostragem (documento concentrador), Scripts de reproducao (gerar_amostras.py, extrair_amostras_aneel_ba.py, ibge_pib_per_capita_oficial.py), status_validacao_fontes.csv e filtros_cti_consolidado.csv, TERRITORIOS SECTI - Resumo Executivo de Dados (PDF)

### Community 21 - "cti_nivel / cti_motivo BNDES (regra explicita de CT&I)"
Cohesion: 0.33
Nodes (5): BNDES - Operacoes de financiamento (80.964 ops BA), BNDES (nao automaticas, indiretas automaticas, agregado 5.5), cti_nivel / cti_motivo BNDES (regra explicita de CT&I), INEP (amostras IES e cursos, microdados CSV), nivel_cti (classificacao derivada de CO_CINE_AREA_GERAL)

### Community 22 - "Especificacao de Extracao das APIs/Fonte da Planilha"
Cohesion: 0.33
Nodes (5): codigo_ibge (chave territorial), Especificacao de Extracao das APIs/Fonte da Planilha, Planilha de Avaliacao das Fontes do Painel Territorial, 27 Territorios de Identidade (SECTI/SEPLAN) e 417 municipios BA, Modelo proposto: ies, codigo_ibge, co_curso_inep

### Community 23 - "Tabelas Supabase (lista_cursos_cti, lista_ativos_cti, lista_municipioxterritorio, stats_ti, firjan)"
Cohesion: 0.33
Nodes (4): INEP (primeira fonte a automatizar), Supabase vicaqpcluxkwbbbwdpkg (banco atual do TERRITORIOS SECTI), Tabelas Supabase (lista_cursos_cti, lista_ativos_cti, lista_municipioxterritorio, stats_ti, firjan), Lista SECTI de 642 cursos CT&I (pendente)

### Community 24 - "meta.v_linha_origem"
Cohesion: 0.18
Nodes (12): ibge.malha, ibge.municipio, ibge.pib_municipal, inep.cine_classificacao, inep.curso, inep.curso_censo, inep.ies, inep.ies_local (+4 more)

### Community 25 - "Planejamento — APLs (Arranjos Produtivos Locais)"
Cohesion: 0.20
Nodes (9): 1. Fonte e download, 2. Recorte e dados pessoais, 3. Modelo (igual ao Supabase), 4. Cruzamento nome → `codigo_ibge` (decidido em 26/11), 5. Testes (`orquestracao/testes/07_teste_aproximacao.py`), 6. Conferência com o Supabase (só leitura, 26/11), 7. BrasilAPI (teste de 26/11; não incorporado), 8. Pendências (+1 more)

### Community 29 - "aneel_decfec_ba.py"
Cohesion: 0.27
Nodes (4): ckan(), http_get(), indices_zip(), todos()

### Community 30 - "probe_identificadores_mudanca.py"
Cohesion: 0.27
Nodes (5): aneel_url(), ckan_resource(), NoSNIAdapter, probe_http(), req()

### Community 31 - "01_controle.sql"
Cohesion: 0.50
Nodes (6): etl.checkpoint, etl.exclusao, etl.execucao, etl.historico, etl.recurso, etl.v_status

### Community 32 - "etl.carga_bndes_nao_automatica"
Cohesion: 0.25
Nodes (7): etl.carga_bndes_nao_automatica(), etl.execucao, ibge.populacao, inep.ano_vigente(), _src, stg.bndes_operacao_nao_automatica, stg.ibge_populacao

### Community 34 - "02_carga_incremental.sql"
Cohesion: 0.43
Nodes (4): etl.carga_ibge_populacao(), ibge.populacao, _src, stg.ibge_populacao

### Community 35 - "07_apl_modelo.sql"
Cohesion: 0.38
Nodes (4): apl.apl, apl.apl_municipio, stg.apl, stg.apl_municipio

### Community 36 - "meta.v_status_dataset"
Cohesion: 0.33
Nodes (7): etl.checkpoint, etl.recurso, etl.v_status, meta.calendario, meta.fonte_tabela, meta.periodo, meta.v_status_dataset

### Community 39 - "apl.apl"
Cohesion: 0.67
Nodes (3): apl.apl, tg_audit_carimbo, tg_audit_evento

## Knowledge Gaps
- **133 isolated node(s):** `stg.ibge_pib_municipal`, `stg.ibge_malha`, `meta.layout_ftp`, `stg.inep_cine`, `stg.inep_regra_cti` (+128 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 287 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `inep()` connect `gerar_amostras.py` to `orquestrador_apl.py`, `Planejamento IBGE — Painel Territorial CT&I`?**
  _High betweenness centrality (0.045) - this node is a cross-community bridge._
- **Why does `fonte()` connect `orquestrador_simulado.py` to `Planejamento IBGE — Painel Territorial CT&I`, `CLAUDE.md — Teste-API-dados-abetos`?**
  _High betweenness centrality (0.042) - this node is a cross-community bridge._
- **Why does `Armazenamento dos metadados (schema `meta`)` connect `Planejamento IBGE — Painel Territorial CT&I` to `orquestrador_simulado.py`, `gerar_docx_executivo.js`?**
  _High betweenness centrality (0.042) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `montar()` (e.g. with `1. O que existe hoje` and `3.3 Linha duvidosa: fica no CRUD, fora do painel público`) actually correct?**
  _`montar()` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `stg.ibge_pib_municipal`, `stg.ibge_malha`, `meta.layout_ftp` to the rest of the system?**
  _133 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `gerar_amostras.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0967741935483871 - nodes in this community are weakly interconnected._
- **Should `sys` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._