# Planejamento — Banco `painel` na VPS

04/12/2026. Substitui os §4.1, §5.2 e §5.3 de `PLANEJAMENTO_CONTEINERES.md`. O código vive em `../territorios-back`.

## 1. Situação

- `territorios-postgres` (PostgreSQL 17.12) no ar e `healthy`, projeto Compose `territorios-back` em `/opt/territorios-back` (conta `joaovsantos`).
- Volume `territorios-pgdata`, rede `territorios-back`, nenhuma porta publicada. `./backup` do host é `/backup` no contêiner.
- Banco `painel` **vazio**. Senha do `postgres` no `.env` da VPS.

## 2. Estrutura

**Um banco (`painel`), um schema por assunto.** FK e `JOIN` não atravessam bancos.

| Schema | Conteúdo | Origem |
|---|---|---|
| `ibge` | municípios (tabela-mestre), população, PIB, malha | dump |
| `inep` | IES, campi, cursos, regra CT&I | dump |
| `apl` | arranjos produtivos locais | dump |
| `bndes` | operações (vazio) | dump |
| `meta`, `etl`, `stg`, `audit` | catálogo das fontes, controle das cargas, área temporária, auditoria | dump |
| `geo` | ponto no mapa de campi e APLs | `sql/08` |
| `api` | views que cruzam os schemas; é o que a API expõe | a criar |
| `curadoria` | edições do CRUD (`PLANEJAMENTO_CRUD_CURADORIA.md`) | futuro |

`inep.ies_local`, `apl.apl_municipio` e `geo.local` se ligam por FK às dimensões; `codigo_ibge` referencia sempre `ibge.municipio`. O cruzamento é feito por views no schema `api`, não pela aplicação.

## 3. Papéis

**A arquitetura é nossa; o ETL só carrega.** Estrutura muda por arquivo SQL numerado, aplicado como `dono` antes de publicar o ETL que a usa.

| Papel | Login | Para quê | Quando |
|---|---|---|---|
| `postgres` | sim | administração e backup; nunca em aplicação | existe |
| `dono` | não | dono de schemas, tabelas, views e funções; aplica migrações | antes da restauração |
| `api_crud` | não | grants de escrita da curadoria (o dump tem `GRANT` para ele) | antes da restauração |
| `etl` | sim | carga de dados, sem DDL e sem posse | antes da restauração (sem login); grants no `09` |
| `authenticator`, `web_anon`, `curador` | só o primeiro | API de leitura e CRUD | com a API |

Recomendado: no `pg_hba.conf`, `host all postgres all reject` antes das linhas genéricas. Sem isso, qualquer contêiner ligado à rede `territorios-back` pode entrar como `postgres` com a senha.

Senhas: definidas na VPS com `\password <papel>`; nunca em `.sql` versionado.

## 4. `sql/09_papeis_producao.sql` (a escrever)

Roda como `dono`, só com grants, `ALTER DEFAULT PRIVILEGES` e `meta.migracao`: **não cria papéis** (o `dono` não pode) e **não tem `BEGIN`/`COMMIT`** (o `-1` do §5 já abre a transação).

Requisitos, levantados nos `sql/01` a `08` e nos orquestradores:

- `USAGE` nos schemas `ibge`, `inep`, `apl`, `bndes`, `geo`, `meta`, `etl`, `stg` e `audit`.
- `SELECT, INSERT, UPDATE, DELETE` nas tabelas de dados, em `meta.*` e em `geo.local` (`geo_sugerir.py`); `SELECT` nas views.
- `etl.execucao` e `etl.checkpoint`: leitura e escrita. `etl.recurso`: leitura e escrita (os orquestradores cadastram recursos).
- `etl.historico` e `etl.exclusao`: `INSERT`. As funções de carga **não** são `SECURITY DEFINER` (só `audit.registrar` é), então escrevem com a permissão de quem chama.
- `USAGE` nas sequências `etl.execucao_id_seq`, `etl.historico_id_seq` e `etl.exclusao_id_seq`.
- `stg.*`: `SELECT, INSERT, UPDATE, DELETE, TRUNCATE` (`copiar()` trunca antes do `COPY`).
- **Não** revogar `TEMP` de `PUBLIC`: as funções de carga criam tabelas temporárias.
- `EXECUTE` nas funções de carga.
- `ALTER DEFAULT PRIVILEGES FOR ROLE dono ...`, para tabelas, sequências e funções novas nascerem com os grants.
- Nenhum grant de escrita em `audit.evento` para o `etl`.
- Criar `meta.migracao(arquivo, sha256, aplicado_em)`.

**Não testado.** No Postgres portátil o `etl` é superusuário, então o teste precisa de um cluster descartável (um segundo cluster com os binários do `pg-portatil`, noutra porta, ex.: 5434): restaurar o dump, aplicar `08` e `09` e rodar as cargas como o `etl` sem posse. Nunca em produção.

O modo de simulação do `orquestrador_simulado.py` altera e apaga linhas reais: não roda na VPS.

## 5. Restauração

Pré-requisito: `09` escrito e testado (§4).

| # | Onde | Passo |
|---|---|---|
| 1 | VPS | como `postgres`, sem `SET ROLE`: criar `dono`, `api_crud` e `etl` (`CREATE ROLE ... NOLOGIN`) |
| 2 | VPS | `ALTER DATABASE painel OWNER TO dono` |
| 3 | VPS e PC | na VPS, `chmod 700 /opt/territorios-back/backup`; no PC, `pg.ps1 backup` se o banco local mudou e `scp` do `painel.sql`, do `08`, do `09`, do `10` e do `11` para `/opt/territorios-back/backup/` |
| 4 | VPS | restaurar o dump (comando abaixo) |
| 5 | VPS | aplicar o `08`, o `09`, o `10` (`10_rnp_ict.sql`: colunas manuais `ies.ict` e `ies_local.rnp`, nulas = não verificado) e o `11` (`11_geo_imagem.sql`: várias imagens por entidade, só a chave do objeto no bucket), nessa ordem, com o mesmo comando |
| 6 | VPS | `ALTER ROLE etl LOGIN` e `\password etl` |
| 7 | VPS | registrar `01` a `11` em `meta.migracao` |
| 8 | VPS | conferir (abaixo) |

```bash
cd /opt/territorios-back
docker compose exec -T postgres psql -U postgres -d painel -v ON_ERROR_STOP=1 -1 \
  -c 'SET ROLE dono' -f /backup/painel.sql
```

`-1` faz tudo numa transação: se falhar, o banco continua vazio, e não pela metade.

**Conferência:** `ibge.municipio` 417 · `ibge.populacao` 9.591 · `ibge.pib_municipal` 5.838 · `ibge.malha` 417 · `inep.ies` 165 · `inep.ies_local` 237 · `inep.curso` 1.105 · `inep.curso_censo` 3.940 · `apl.apl` 56 · `apl.apl_municipio` 352 · `inep.v_curso_atual` 552. Contagens do dump de 04/12; se o dump for refeito, comparar com o local. `\du` deve mostrar o `etl` sem superusuário.

## 6. Backup

- Diário, por um script chamado pelo cron da conta de deploy. O `umask 077` é obrigatório: a VPS é compartilhada, o dump tem usuário e IP (`audit.evento`) e o arquivo de papéis tem hashes de senha.
  ```bash
  #!/bin/sh
  set -e
  umask 077
  cd /opt/territorios-back/backup
  docker exec territorios-postgres pg_dump -U postgres -d painel -Fc --exclude-table-data='stg.*' > painel_$(date +%F).dump
  docker exec territorios-postgres pg_dumpall -U postgres --roles-only > papeis_$(date +%F).sql
  ```
- **Imagens (decidido em 05/12: pasta + nginx, não bucket S3):** o `pg_dump` não leva os arquivos. Quando o volume `territorios-imagens` existir, o script ganha `tar -czf imagens_$(date +%F).tgz -C <ponto de montagem do volume> .`. Regras de leitura, envio e operação: seção geo do artifact "DER do banco painel" e `sql/11_geo_imagem.sql`.
- Retenção: 14 diários e o do dia 1 de cada mês por 12 meses.
- **Cópia fora da VPS**, destino a definir.
- Restauração de teste mensal num banco à parte, com conferência das contagens.
- Dumps de produção não vão para o git (`audit.evento` guarda usuário e IP).

## 7. Fases

| Fase | Entrega | Aceite |
|---|---|---|
| 1 | `09` escrito e testado em cluster descartável | cargas terminam `ok` com `etl` sem posse; `CREATE TABLE` e `DISABLE TRIGGER` recusados |
| 2 | restauração na VPS | contagens do §5 |
| 3 | backup agendado | dump gerado e restaurado uma vez |
| 4 | serviço `etl` no compose | carga agendada `ok` na VPS |
| 5 | schema `api` e API de leitura | views respondem; anônimo não escreve |
| 6 | CRUD (`curadoria`) | `PLANEJAMENTO_CRUD_CURADORIA.md` |

A rota da API pelo front depende do colega (nginx do `territorios-web`) e de quem administra o servidor web do host.

## 8. Verificado e não verificado

- **Verificado:** o dump é do 17.6, com 37 tabelas, 6 views, 11 funções e 24 triggers; o único papel citado é `api_crud`; não há `OWNER TO`, então quem restaura vira dono; `geo` não está no dump.
- **Não verificado:** o `09`, a restauração na VPS e o ETL com permissões reduzidas.

## 9. Decisões em aberto

| # | Pergunta | Recomendação |
|---|---|---|
| 1 | O histórico de desenvolvimento (`audit.evento` 7.014, `etl.execucao` 70, `etl.historico` 98) vai para produção? | levar: as FKs de `_execucao_id` impedem limpar `etl.execucao` sozinha |
| 2 | Bloquear o `postgres` por rede (`pg_hba`)? | sim |
| 3 | API: PostgREST ou código próprio? | PostgREST; o schema `api` é necessário nos dois casos |
| 4 | Destino da cópia dos backups fora da VPS? | a combinar com a TI |
