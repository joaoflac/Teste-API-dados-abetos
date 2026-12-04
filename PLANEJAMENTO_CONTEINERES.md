# Planejamento — Contêineres e implantação na VPS

Rascunho de 02/12/2026. Define **quais contêineres o Painel Territorial em CT&I terá na VPS compartilhada** e o que os cerca: rede, proxy, papéis, segredos, volumes, migração, ETL, deploy, convivência e fases. **Nada aqui foi executado:** o `orquestracao/docker-compose.yml` continua como está, e nenhuma linha de compose, Dockerfile ou script foi gravada. Os trechos abaixo são ilustrativos.

**Decisão de 04/12 (prevalece sobre o texto abaixo onde divergir):** o projeto Compose `territorios` (`/opt/territorios/docker-compose.yml`) é do front, mantido por um colega e versionado no `territorios_secti`. O banco, o ETL e a API ficam num **projeto separado, `territorios-back`**, versionado num repositório novo de mesmo nome (pasta `../territorios-back`, `deploy/compose.yml`) e publicado em `/opt/territorios-back/` na VPS. Postgres **17.12**, contêiner `territorios-postgres`, volume `territorios-pgdata`, rede `territorios-back`, sem porta publicada (no ar e `healthy` desde 04/12).

Base: `CLAUDE.md`, `PENDENCIAS_E_PERGUNTAS.md` (C2, C3, C4, D6), `orquestracao/PLANO_ORQUESTRACAO_ETL.md`, `PLANEJAMENTO_CRUD_CURADORIA.md` §4 (API), `PLANEJAMENTO_IBGE.md` §7B a §7D e `automacao-hop-postgres/PLANO.md` §0, §6 e §9c.

**Toda tag de imagem citada está "a confirmar".** Nenhuma foi verificada no Docker Hub nesta sessão. Antes de fixar uma tag, rode na VPS `docker manifest inspect <imagem>:<tag>` (ou `docker pull`) e registre o digest com `docker inspect --format '{{index .RepoDigests 0}}' <imagem>:<tag>`.

---

## 0. Resumo: o que muda em relação à proposta preliminar (4 contêineres)

| Proposta preliminar | Este plano | Por quê |
|---|---|---|
| `territorios-postgres` | **mantido**, mas **sem porta publicada** | ninguém de fora do Docker precisa do banco; manutenção por `docker compose exec` ou túnel SSH sob demanda |
| `territorios-api` (uma API com leitura + CRUD) | **mantido como PostgREST**, também **sem porta publicada** | é a recomendação já escrita em `PLANEJAMENTO_CRUD_CURADORIA.md` §4; leitura e CRUD na mesma API, separados por papel do banco |
| `territorios-front` (nginx com o build) | **`territorios-web`**: nginx com o build **e** proxy interno de `/api/` para o PostgREST | uma origem só: o host precisa de **uma** regra (`/territorios/`), sem CORS; limites e cabeçalhos da API ficam sob nosso controle, e não sob a equipe dona do nginx do host |
| `territorios-hop` sob demanda | **adiado**. Entra **`territorios-etl`** (Python, sob demanda) | não existe nenhum `.hwf` (`orquestracao/hop/` nem foi criado). Tudo o que carrega hoje são os scripts Python testados. O Hop entra quando o primeiro workflow real existir (§6.4) |

Resultado: **3 contêineres permanentes** (`postgres`, `api`, `web`), **1 sob demanda** (`etl`) e **1 futuro** (`hop`). Só uma porta é publicada no host: a do `web`, em `127.0.0.1`.

---

## 1. Inventário de contêineres

Projeto Compose: `name: territorios`, pasta `/opt/territorios/`. Todo contêiner, volume, rede e imagem local leva o prefixo `territorios`.

| Serviço / `container_name` | Imagem (fixar; a confirmar) | Quando roda | Porta no host | Limites | Healthcheck | Volumes | Rede |
|---|---|---|---|---|---|---|---|
| `postgres` / `territorios-postgres` | `postgres:17.6` (igual ao portátil e ao `pg_dump` 17.6 do backup) | sempre (`restart: unless-stopped`) | **nenhuma** | `mem_limit: 1g`, `cpus: 1.0` | `pg_isready -U postgres -d painel` | `territorios_pgdata` (nomeado) → `/var/lib/postgresql/data`; `/opt/territorios/backup` → `/backup` | `interna` |
| `api` / `territorios-api` | `postgrest/postgrest:vX.Y.Z` (última estável no dia; conferir as *releases* no GitHub) | sempre | **nenhuma** | `mem_limit: 128m`, `cpus: 0.5` | a imagem **não tem shell nem curl**: o check sai do host por `http://127.0.0.1:18090/healthz/api`, que o `web` repassa ao `/ready` do *admin server* (`PGRST_ADMIN_SERVER_PORT=3001`). Conferir a rota na versão escolhida | nenhum | `interna` |
| `web` / `territorios-web` | `territorios-web:<sha-do-front>`, construída na VPS `FROM nginx:1.x-alpine` (a confirmar) | sempre | **`127.0.0.1:18090→80`** (a confirmar com `ss -tlnp`) | `mem_limit: 64m`, `cpus: 0.25` | `wget -qO- http://127.0.0.1/healthz` | nenhum (o `dist` entra na imagem) | `interna` |
| `etl` / (sem nome fixo, `run --rm`) | `territorios-etl:<sha-deste-repo>`, construída na VPS `FROM python:3.12-slim-bookworm` (a confirmar) | **sob demanda**: cron do host ou manual (`profiles: ["etl"]`) | nenhuma | `mem_limit: 1g`, `cpus: 1.0` | não se aplica (o código de saída é o sinal) | `/opt/territorios/cache` → `/app/orquestracao/cache`; `/opt/territorios/entrada` → `/entrada:ro` | `interna` |
| `hop` (futuro) | `territorios-hop:<sha>` `FROM apache/hop:2.20.0` + Python (a confirmar, §6.4) | sob demanda, quando houver workflow | nenhuma | `mem_limit: 2g`, `cpus: 1.0`, `HOP_OPTIONS=-Xmx1g` | não se aplica | `./hop` → `/project`; cache e entrada como no `etl` | `interna` |

**Ficou de fora de propósito:**
- **`hop-web` na VPS:** a GUI do Hop roda na máquina de quem desenha (Hop zip + Java 21 portátil, sem admin: "Caminho B" do `automacao-hop-postgres/PLANO.md` §6.2). Se um dia for preciso na VPS, sobe com `profiles: ["dev"]` em `127.0.0.1:18091` e é acessada por `ssh -L`, nunca publicada.
- **pgAdmin, Adminer, Portainer:** `psql` por `docker compose exec` basta. Cada painel web é mais uma porta e mais uma senha num servidor que não é nosso.
- **Redis, fila, cache de API:** o volume de leitura é pequeno (417 municípios). O PostgREST com `max-rows` e o cache do nginx para `/assets/` bastam.
- **Contêiner de backup e de cron (ofelia, etc.):** o cron do host já existe e não consome memória parada.
- **Contêiner só de build do front** (padrão `observatorio-front-builder` deles): o build já roda no Windows (`npm run build`). Não há o que compilar na VPS.
- **TLS dentro dos contêineres:** o TLS termina no nginx/Apache do host, que já tem o certificado de `observatoriocti.secti.ba.gov.br`.

### 1.1 Compose ilustrativo (não gravar ainda)

```yaml
name: territorios

x-logs: &logs
  driver: json-file
  options: {max-size: "10m", max-file: "3"}

services:
  postgres:
    image: postgres:17.6                     # a confirmar + digest
    container_name: territorios-postgres
    restart: unless-stopped
    env_file: .env                           # POSTGRES_PASSWORD (superusuário postgres)
    environment: {POSTGRES_DB: painel}       # SEM ./sql em /docker-entrypoint-initdb.d (§5.3)
    command: ["postgres", "-c", "shared_buffers=256MB", "-c", "work_mem=16MB",
              "-c", "max_connections=40", "-c", "log_min_duration_statement=2000"]
    volumes:
      - pgdata:/var/lib/postgresql/data
      - /opt/territorios/backup:/backup
    healthcheck: {test: ["CMD-SHELL", "pg_isready -U postgres -d painel"], interval: 10s, retries: 6}
    mem_limit: 1g
    cpus: 1.0
    networks: [interna]
    logging: *logs

  api:
    image: postgrest/postgrest:vX.Y.Z        # a confirmar
    container_name: territorios-api
    restart: unless-stopped
    environment:
      PGRST_DB_URI: postgres://authenticator:${AUTHENTICATOR_PASSWORD}@postgres:5432/painel
      PGRST_DB_SCHEMAS: api
      PGRST_DB_ANON_ROLE: web_anon
      PGRST_DB_PRE_REQUEST: audit.pre_request   # fora do schema exposto
      PGRST_DB_MAX_ROWS: "10000"
      PGRST_DB_POOL: "5"
      PGRST_JWT_SECRET: ${PGRST_JWT_SECRET}
      PGRST_ADMIN_SERVER_PORT: "3001"
      PGRST_OPENAPI_MODE: disabled           # não publicar o catálogo da API
    depends_on: {postgres: {condition: service_healthy}}
    mem_limit: 128m
    cpus: 0.5
    networks: [interna]
    logging: *logs

  web:
    image: territorios-web:${WEB_TAG}
    build: ./web                             # Dockerfile: FROM nginx:1.x-alpine; COPY nginx.conf; COPY dist/
    container_name: territorios-web
    restart: unless-stopped
    ports: ["127.0.0.1:18090:80"]            # ÚNICA porta publicada; nunca 0.0.0.0
    depends_on: [api]
    healthcheck: {test: ["CMD", "wget", "-qO-", "http://127.0.0.1/healthz"], interval: 30s}
    mem_limit: 64m
    cpus: 0.25
    networks: [interna]
    logging: *logs

  etl:
    image: territorios-etl:${ETL_TAG}
    build: ./etl
    profiles: ["etl"]                        # não sobe com "up -d"; só com "run --rm etl ..."
    environment:
      PG_DSN: host=postgres port=5432 dbname=painel user=etl password=${ETL_PASSWORD}
      ETL_DISPARO: ${ETL_DISPARO:-manual}
      PYTHONIOENCODING: utf-8
    volumes:
      - /opt/territorios/cache:/app/orquestracao/cache
      - /opt/territorios/entrada:/entrada:ro
    depends_on: {postgres: {condition: service_healthy}}
    mem_limit: 1g
    cpus: 1.0
    networks: [interna]
    logging: *logs

networks:
  interna: {}            # vira "territorios_interna"; bridge comum, sem "internal: true" (o ETL precisa de internet)

volumes:
  pgdata: {}             # vira "territorios_pgdata"
```

`etl` e `postgres` precisam sair para a internet (fontes e pacotes), por isso a rede não é `internal`. O isolamento vem de **não publicar portas**.

---

## 2. Redes e portas

- **Uma rede bridge do projeto**, `territorios_interna`. Os serviços se acham por nome (`postgres`, `api`). Não se liga a nenhuma rede de outro projeto.
- **Publica porta só o `web`:** `127.0.0.1:18090`. Postgres e PostgREST não publicam nada. Manutenção: `docker compose exec postgres psql`. Um cliente gráfico no Windows (DBeaver) exige túnel `ssh -L`, que por sua vez exige porta publicada no host: só nesse caso, publish temporário em `127.0.0.1:18092`, retirado ao terminar.
- **Porta proposta: 18090** (e 18091/18092 reservadas para `hop-web`/manutenção). Nenhuma está na lista do `docker ps` deles. O `docker ps` não mostra serviços nativos do host, então confirme antes:
  ```bash
  ss -tlnp | grep -E ':(18090|18091|18092)\b' || echo livre
  ```
- **Evitar:** 5433 (o `oda_postgres` em `100.96.0.1:5433`), 5432 (padrão, muito cobiçado), 8080, 3000, toda a lista já ocupada, e qualquer bind em `0.0.0.0`.
- **Sub-rede:** o Docker escolhe uma livre. Se a equipe dona fixa faixas em `/etc/docker/daemon.json` (`default-address-pools`), não mexer; só conferir com `docker network inspect`.

---

## 3. Proxy do host (pedir à equipe dona)

Uma regra só, porque a API passa pelo `web`. O `web` serve tudo **na raiz** (`/`, `/assets/`, `/api/`). O host **retira** o prefixo `/territorios/`.

### 3.1 Se o host usa nginx

```nginx
# Painel Territorial CT&I (SECTI) -> contêiner territorios-web em 127.0.0.1:18090
location = /territorios { return 301 /territorios/; }

location /territorios/ {
    proxy_pass http://127.0.0.1:18090/;    # COM barra final: /territorios/x -> /x no contêiner
    proxy_http_version 1.1;
    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Prefix /territorios;
    client_max_body_size 2m;
    proxy_read_timeout 60s;
}
```

- **A barra final em `proxy_pass` é o que remove o prefixo.** Sem ela, o contêiner receberia `/territorios/assets/...` e responderia 404.
- **O TLS continua no host**, no `server { listen 443 ssl; server_name observatoriocti.secti.ba.gov.br; ... }` que já existe. A regra entra nesse bloco e **substitui** o `alias`/`root` atual de `/var/www/territorios-secti/`.
- **SPA fallback não fica no host.** Ele fica no `web` (§3.3), então o host não precisa de `try_files`.
- **Rollback da regra:** guardar o bloco antigo comentado. Voltar = reativar o `alias` estático, que continua em `/var/www/territorios-secti/` até a fase 4 estabilizar.

### 3.2 Se o host usa Apache

```apache
Redirect permanent /territorios /territorios/
ProxyPreserveHost On
ProxyPass        /territorios/ http://127.0.0.1:18090/
ProxyPassReverse /territorios/ http://127.0.0.1:18090/
RequestHeader set X-Forwarded-Proto "https"
RequestHeader set X-Forwarded-Prefix "/territorios"
```

Exige `mod_proxy`, `mod_proxy_http` e `mod_headers`.

**Se o nginx do host rodar em contêiner** (não em systemd), `127.0.0.1` dentro dele não é o host. Nesse caso a equipe dona precisa ligar o contêiner deles à nossa rede, ou usar o IP da bridge (`172.17.0.1`). Perguntar (§12).

### 3.3 nginx dentro do `territorios-web` (nosso)

```nginx
limit_req_zone $binary_remote_addr zone=api:10m   rate=10r/s;
limit_req_zone $binary_remote_addr zone=login:1m  rate=5r/m;
real_ip_header X-Forwarded-For; set_real_ip_from 172.16.0.0/12; set_real_ip_from 127.0.0.1;

server {
  listen 80;
  root /usr/share/nginx/html;
  server_tokens off;
  add_header X-Content-Type-Options nosniff always;
  add_header Referrer-Policy strict-origin-when-cross-origin always;

  location = /healthz { access_log off; return 200 "ok\n"; }
  location = /healthz/api { access_log off; proxy_pass http://api:3001/ready; }   # web -> PostgREST -> banco

  location = /api/rpc/entrar {                       # login: limite próprio
    limit_req zone=login burst=5 nodelay;
    proxy_pass http://api:3000/rpc/entrar;
    proxy_set_header X-Request-Id $request_id;
  }
  location /api/ {
    limit_req zone=api burst=40 nodelay;
    client_max_body_size 1m;
    proxy_pass http://api:3000/;                     # barra final: /api/x -> /x no PostgREST
    proxy_set_header X-Request-Id $request_id;       # vai para audit.evento.request_id (§7.3)
    proxy_read_timeout 30s;
  }
  location /assets/ { expires 1y; add_header Cache-Control "public, immutable"; }
  location / {                                       # SPA fallback (React Router com basename /territorios)
    try_files $uri $uri/ /index.html;
    add_header Cache-Control "no-cache";
  }
}
```

O Vite já gera os caminhos com `base: '/territorios/'`. O navegador pede `/territorios/assets/x.js`, o host retira o prefixo e o `web` serve `/assets/x.js`. O front chama a API em **`/territorios/api/...`**: mesma origem, **sem CORS**.

**`supabase-js` e `/rest/v1`** (`PLANEJAMENTO_CRUD_CURADORIA.md` §4): ou o front troca para `@supabase/postgrest-js` com a base `/territorios/api` (recomendado: menos mágica), ou o `web` ganha `location /rest/v1/ { proxy_pass http://api:3000/; }` durante a transição. O login (`/auth/v1`) não tem equivalente no PostgREST (§7.2).

---

## 4. Papéis e segredos no Postgres

### 4.1 Papéis

> Superado por `PLANEJAMENTO_BANCO.md` (04/12).

Os nomes reaproveitam os que já existem no repositório (`api_crud`, `etl`) e os do `PLANEJAMENTO_CRUD_CURADORIA.md` §4 (`web_anon`, `curador`). Nenhum nome novo além do mínimo.

| Papel | LOGIN | O que pode | Quem usa |
|---|---|---|---|
| `postgres` | sim, **restrito ao socket local** (o `pg_hba.conf` padrão da imagem aceita senha de qualquer host: acrescentar `host all postgres all reject` antes das linhas genéricas, na fase 1) | superusuário | criação do cluster, `pg_dump` via `docker exec`, emergências. Nunca usado por aplicação |
| `dono` | **não** | dono de todos os schemas, tabelas, funções e views | migrações: `SET ROLE dono` antes de aplicar `sql/NN_*.sql` |
| `etl` | sim | `USAGE` nos schemas; DML nas tabelas de dados, `etl.*`, `meta.*`; `TRUNCATE` em `stg.*`; `EXECUTE` nas funções de carga. **Não é dono nem superusuário** | `territorios-etl` (e depois o `hop`) |
| `authenticator` | sim, `NOINHERIT` | nada sozinho; só `GRANT web_anon, curador TO authenticator` | o PostgREST (a única credencial que a API conhece) |
| `web_anon` | não | `SELECT` só nas **views públicas** do schema `api` | painel público ("leitura") |
| `curador` | não | `web_anon` + views de curadoria do `api` + `EXECUTE` em `curadoria.decidir`, `api.editar`, `api.restaurar` etc. | o CRUD, depois do login (JWT com `role: curador`) |
| `api_crud` | não | **vira o pacote de grants de escrita do `curador`** (`GRANT api_crud TO curador`), já **sem** o DML direto em `ibge.*` (§4 do plano do CRUD) | não usado direto pela API |

**Funções expostas são RPC.** Com `db-schemas=api`, **toda** função do schema `api` vira `/api/rpc/<nome>`, e o Postgres dá `EXECUTE` a `PUBLIC` por padrão: sem revogar, o `web_anon` chamaria `api.editar` e `api.restaurar`. No script de papéis:
```sql
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA api FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE dono REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.entrar(text, text) TO web_anon;
GRANT EXECUTE ON FUNCTION api.editar(...), api.restaurar(...) TO curador;   -- e as demais da curadoria, uma a uma
```
E o `pre_request` **fica fora do schema exposto** (`audit.pre_request`, §7.3).

**Correção obrigatória:** no compose atual `POSTGRES_USER=etl` torna o `etl` **superusuário**. O `05_auditoria.sql` avisa que a proteção da auditoria só vale para quem não é dono. Verificado no código: os orquestradores só fazem DML e `TRUNCATE stg.*`, nenhum DDL. Logo, `etl` sem posse funciona. O script de papéis (`09_papeis_producao.sql`, a escrever) também precisa de `ALTER DEFAULT PRIVILEGES FOR ROLE dono ...` para que tabelas novas já nasçam com os grants do `etl`.

### 4.2 Segredos

- **`/opt/territorios/.env`**, dono `secti-gustavo` (ou o usuário de deploy), **`chmod 600`**, fora de qualquer git. Conteúdo: `POSTGRES_PASSWORD`, `ETL_PASSWORD`, `AUTHENTICATOR_PASSWORD`, `PGRST_JWT_SECRET` (≥ 32 caracteres aleatórios), `WEB_TAG`, `ETL_TAG`. No repositório vai só um `.env.example` com os nomes.
- Gerar na VPS: `openssl rand -base64 36`. A senha nunca passa pelo Windows nem pelo chat.
- As senhas dos papéis entram por `psql -v` a partir do `.env`, nunca num `.sql` versionado (`ALTER ROLE etl PASSWORD :'senha'`).
- **O segredo do JWT** fica no `.env` (PostgREST) e numa tabela legível só pela função `SECURITY DEFINER` de login, **nunca numa GUC** (`PLANEJAMENTO_CRUD_CURADORIA.md` §4).
- `docker inspect` mostra variáveis de ambiente para quem está no grupo `docker`. Numa VPS compartilhada isso inclui a outra equipe. Aceitável (o grupo `docker` já equivale a root), mas é motivo para nunca reaproveitar essas senhas em outro lugar.
- **Quem nunca expõe o banco:** nenhum serviço publica `5432`. Não há `listen` externo, nem regra de firewall, nem túnel permanente.

---

## 5. Armazenamento, backup e migração

### 5.1 Layout na VPS

```
/opt/territorios/
  compose.yaml            # vem do repo (deploy/), nunca editado à mão na VPS
  .env                    # 600, fora do git
  web/   Dockerfile  nginx.conf  dist/          # dist enviado pelo deploy do front
  etl/   Dockerfile  orquestracao/              # cópia de orquestracao/ deste repo (git archive)
  cache/                  # ZIPs grandes (IBGE FTP, INEP 457 MB, ANATEL 1 GB, CNEFE): bind mount, fora do git
  entrada/                # planilha do APL baixada à mão (captcha no gov.br)
  backup/                 # pg_dump diário (fora do git)
  logs/                   # saída do cron do ETL
  run/                    # lockfiles do flock
```

| O quê | Tipo | Por quê |
|---|---|---|
| dados do Postgres | **volume nomeado** `territorios_pgdata` | o Docker cuida de dono e permissão; não se edita à mão |
| cache de downloads | **bind mount** `/opt/territorios/cache` | precisa ser visto, medido (`du -sh`) e limpo pelo host |
| entrada do APL | **bind mount** `:ro` | a pessoa copia a planilha por `scp` |
| backups | **bind mount** `/opt/territorios/backup` | o cron do host grava e roda a retenção |
| projeto Hop (futuro) | **bind mount** `./hop` → `/project` | versionado no git, como no compose atual |

**O `CACHE` está fixo no código** (`orquestrador_simulado.py`: `RAIZ / "orquestracao" / "cache"`). Por isso o bind mount cai **exatamente** em `/app/orquestracao/cache`, sem mudar código. O disco necessário é de ~3 GB para o INEP mais o ANATEL. Conferir com `df -h`.

### 5.2 Backup

> Superado por `PLANEJAMENTO_BANCO.md` (04/12).

- **Cron do host, 02:30, antes do ETL:**
  ```bash
  docker exec territorios-postgres pg_dump -U postgres -d painel -Fc --exclude-table-data='stg.*' \
    > /opt/territorios/backup/painel_$(date +%F).dump
  docker exec territorios-postgres pg_dumpall -U postgres --roles-only > /opt/territorios/backup/papeis_$(date +%F).sql
  ```
- **Retenção:** 14 diários + o do dia 1 de cada mês por 12 meses (`find ... -mtime +14 ! -name '*-01.dump' -delete`). Isso dá menos de 1 GB (o dump texto de hoje tem 9,7 MB).
- **Cópia fora da VPS:** sem ela, o backup morre junto com a máquina. Opções: `scp` semanal para uma máquina da SECTI, ou um storage indicado pela TI (§12).
- **Teste de restauração mensal:** `pg_restore` num banco `painel_restore_teste` no mesmo contêiner, comparação das contagens por tabela com o `painel`, depois `DROP`. É o critério de "backup existe".
- **Produção passa a ser a fonte da verdade.** O dump de produção **não vai para o git**, porque `audit.evento` guarda usuário e IP de quem editou. O `pg-portatil/backup/painel.sql` versionado vira **base de desenvolvimento**: depois da virada (fase 1), a curadoria feita na VPS não volta para ele.

### 5.3 Migração do `pg-portatil` para a VPS

> Superado por `PLANEJAMENTO_BANCO.md` (04/12).

O dump já contém **01 a 07** (schemas `apl`, `audit`, `bndes`, `etl`, `ibge`, `inep`, `meta`, `stg`, com dados e grants). **Não há `geo`**, porque o `08` ainda não foi aplicado (D12). Também não há o schema `curadoria` (F1 do CRUD, não implementado).

**Por que restaurar o dump, e não "só o schema e o Hop recarrega"** (o que `automacao-hop-postgres/PLANO.md` §8 decidiu em 13/11): o banco hoje guarda dados que **não se recarregam** de fonte nenhuma. São `inep.regra_cti` (decisões da SECTI), `inep.curso.oculto_curadoria`, a planilha do APL (download manual) e os pares do de-para. Recarregar também refaria os 4 censos do INEP (4 × 457 MB) à toa. Ver "Decisões", item 4.

Passos (fase 1):
1. **Ajustar o compose de produção:** retirar o mount `./sql:/docker-entrypoint-initdb.d`. Num volume novo ele rodaria 01 a 08 e a restauração colidiria com isso. Retirar também `./testes`: **teste nunca roda no banco de produção** (incidente de 19/11).
2. `docker compose up -d postgres` (volume novo; superusuário `postgres`, banco `painel`).
3. Criar os papéis (`09_papeis_producao.sql`, como `postgres`): `dono`, `etl`, `api_crud`, `web_anon`, `curador`, `authenticator`; `ALTER DATABASE painel OWNER TO dono`. O `api_crud` precisa existir **antes** da restauração, porque o dump tem `GRANT ... TO api_crud` (como já faz o `pg.ps1 restaurar`).
4. Na máquina local: `pg.ps1 backup` e enviar `scp pg-portatil/backup/painel.sql secti-gustavo@72.61.132.112:/opt/territorios/backup/`.
5. Restaurar **como `dono`** (o dump foi feito com `--no-owner`; quem roda vira dono) e **com o psql do contêiner** (a linha `\restrict` exige psql 17.6 ou mais novo):
   ```bash
   docker exec -i territorios-postgres psql -U postgres -d painel -v ON_ERROR_STOP=1 \
     -c 'SET ROLE dono' -f /backup/painel.sql
   ```
6. Aplicar o que o dump não tem, em ordem e como `dono`: `08_geo_modelo.sql` → `09_papeis_producao.sql` (grants do `etl` e `ALTER DEFAULT PRIVILEGES`) → depois, fase a fase, os SQL da curadoria e do schema `api`.
7. **Conferência:** contagem de linhas por tabela, local × VPS (um `SELECT` com `count(*)` por tabela, rodado nos dois lados e comparado). Também `SELECT count(*) FROM inep.v_curso_atual` = 552 e `ibge.municipio` = 417.
8. **Testes** (`orquestracao/testes/`) rodam num banco `painel_teste` restaurado do mesmo dump no mesmo contêiner, nunca no `painel`.
9. **Registro de migrações:** criar `meta.migracao(arquivo, sha256, aplicado_em)`. Cada `NN_*.sql` aplicado na VPS ganha uma linha, e o script de migração recusa reaplicar um arquivo cujo hash já está lá. Hoje a ordem está só na cabeça de quem lembra.

---

## 6. ETL em produção

### 6.1 Como os scripts Python entram

**Recomendação: um contêiner Python próprio (`territorios-etl`) agora; o Hop real depois, chamando os mesmos scripts.**

| Opção | Prós | Contras |
|---|---|---|
| **(a) `territorios-etl` (Python 3.12 slim), cron do host** | é o código que já carrega e passa nos testes; imagem pequena; nada a reescrever | não usa o Hop (que é decisão do projeto) |
| (b) Hop real chamando os scripts pela action *Shell* | cumpre o "Hop orquestra"; GUI para ver execuções | a imagem do Hop precisa de Python + psycopg + curl (imagem própria); a JVM ocupa 1 a 2 GB numa VPS carregada; hoje o Hop seria só um cron caro |
| (c) Reescrever em pipelines do Hop | tudo visual | joga fora código testado (MERGE, trava, checkpoint, auditoria já estão no SQL; o Python é cola) |

Caminho: **(a) já**; **(b) quando houver o primeiro workflow que precise do Hop** (ex.: ELT do ANATEL com Bulk Loader). Aí `territorios-hop` é construída `FROM apache/hop:<tag>` com os mesmos scripts, e o `territorios-etl` é aposentado: os mesmos scripts, numa imagem só.

**Imagem `territorios-etl` (ilustrativa):**
```dockerfile
FROM python:3.12-slim-bookworm                         # a confirmar + digest
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*                        # curl: o INEP só responde a ele (cadeia TLS)
RUN pip install --no-cache-dir "psycopg[binary]==3.3.9" "requests==<a versão que roda local>"
WORKDIR /app/orquestracao
COPY orquestracao/ /app/orquestracao/                  # inteira: os scripts importam orquestrador_simulado e meta/*.csv
COPY automacao-hop-postgres/analise/regra_cti_rotulos.csv /app/automacao-hop-postgres/analise/   # REGRA_CSV do orquestrador_inep.py
USER 1000                                              # o mesmo uid deve ser dono de /opt/territorios/cache (chown 1000 no host)
```
- **Conferido no código (`RAIZ / ...`):** fora de `orquestracao/`, os scripts só leem `automacao-hop-postgres/analise/regra_cti_rotulos.csv` (semente do `regra_cti`) e `pg-portatil/pgpass.txt` (só sem `PG_DSN`). Por isso a imagem leva os dois caminhos acima, e o `git archive` do §8.4 também.
- `.dockerignore`: `cache/`, `__pycache__/`, `*.csv` grandes de probe.
- **`PG_DSN` é obrigatório.** Sem ele, `dsn()` tenta ler `pg-portatil/pgpass.txt`, que não existe na imagem, e falha (o que é bom: não conecta em lugar errado).
- O APL roda com `--xlsx /entrada/<arquivo>.xlsx`.
- Nada de pandas: os orquestradores só usam stdlib, requests e psycopg (conferido nos imports).

### 6.2 Agendamento: cron do host

O cron do host, e não o scheduler do Hop: já existe, não ocupa memória parado, e o plano do INEP (§9c) já decidiu "agendamento fora do Hop". Arquivo `/etc/cron.d/territorios` (ou crontab do usuário de deploy, se ele estiver no grupo `docker`):

```cron
# m  h  dom mon dow  usuario   comando
30 2  *   *   *      deploy    /opt/territorios/bin/backup.sh               >> /opt/territorios/logs/backup.log 2>&1
0  4  *   *   *      deploy    /opt/territorios/bin/etl.sh orquestrador_simulado.py          >> /opt/territorios/logs/etl.log 2>&1
30 4  *   *   1      deploy    /opt/territorios/bin/etl-inep.sh             >> /opt/territorios/logs/etl.log 2>&1
0  5  *   *   *      deploy    /opt/territorios/bin/retencao.sh             >> /opt/territorios/logs/etl.log 2>&1
```

`etl.sh` (essência):
```bash
cd /opt/territorios
exec flock -n run/etl.lock docker compose run --rm -e ETL_DISPARO=agendado etl python "$@"
```
- **`flock`** impede duas cargas simultâneas pelo cron (D6 ainda não tem lock no banco). Complemento no código, depois: `pg_advisory_lock` no início do `executar()`, porque carga manual e Hop futuro não passam pelo `flock`.
- **INEP:** o Passo 0 (ETag + sonda do ano seguinte) é barato, então roda semanal. Só baixa os 457 MB se mudou. O ano não vai escrito no cron (o cron não calcula `ANO-1`, e `%` exige escape): `etl-inep.sh` lê o último censo `ok` de `etl.execucao` e passa esse ano; o próprio orquestrador já sonda o ano seguinte.
- **IBGE:** diário. O `modificacao` por período torna a rodada sem mudança uma questão de segundos. D3 (usar `meta.calendario`) refina isso depois.
- **APL:** **não agendado.** Download manual; quem baixa roda `bin/etl.sh orquestrador_apl.py --xlsx /entrada/<arquivo>`.
- **`geo_sugerir.py`:** manual, depois de carga do INEP ou do APL que criou campus/APL novo (é incremental e nunca reescreve linha confirmada).

### 6.3 Checkpoint, retenção e trava

Nada muda no desenho; só onde roda:
- **Checkpoint:** `etl.checkpoint` só avança com carga `ok` (`etl.finalizar`). Carga que falha é refeita na próxima rodada.
- **Trava de exclusão em massa:** continua em `etl.merge_tabela` (10% IBGE, 20% INEP e APL). Quando a trava dispara, a carga aborta com código ≠ 0 e aparece no alerta (§10).
- **Retenção de 12 meses** (`audit.evento`, `etl.exclusao`, `etl.historico`, pendências fechadas): a rotina SQL (F5 do CRUD) ainda não existe. Quando existir, `retencao.sh` a chama pelo `etl` (`psql` com `app.origem=etl`), registrando em `etl.execucao` (recurso `retencao`). Até lá, o job fica desligado no cron.
- **`ETL_DISPARO`:** o cron passa `agendado`; o manual fica com o padrão `manual`; `--forcar` deve vir com `ETL_DISPARO=forcado`.

### 6.4 Hop: versão e entrada

**Recomendação: `apache/hop:2.20.0`**, fixada e com digest, **só quando o primeiro workflow existir.**
- **2.10.0** (compose atual): Java 17, muito atrás da linha estável. Ficar nela é escolher uma versão velha sem motivo.
- **2.18.0** já está baixada na VPS (projeto `modulo-fomento`, parado). Reaproveitar a camada economiza só download, e atrela nossa versão à deles. A partir da 2.18 o Java 21 já é obrigatório, então não há ganho de compatibilidade em ficar nela.
- **2.20.0**: a estável que o plano do INEP decidiu (Java 21). **Confirmar se a tag existe:** `docker manifest inspect apache/hop:2.20.0`. Se não existir, usar a última 2.x publicada e registrar aqui. Conferir também a base da imagem (`docker run --rm --entrypoint cat apache/hop:2.20.0 /etc/os-release`), para saber se o Python entra por `apt` ou `apk`.
- O Hop Desktop na máquina de quem desenha tem de ser **da mesma versão** (zip + Java 21 portátil).
- Atualiza C2 de `PENDENCIAS_E_PERGUNTAS.md`.

---

## 7. API

### 7.1 Stack

| Opção | Prós | Contras para este caso |
|---|---|---|
| **PostgREST** (recomendado; `PLANEJAMENTO_CRUD_CURADORIA.md` §4) | zero código de servidor; as regras (views, papéis, `curadoria.*`, auditoria por trigger) **já estão no banco**; `db-pre-request` resolve o `audit.contexto` por transação; sintaxe igual à do `supabase-js` (`.from()`, `.rpc()`); imagem de ~20 MB | login precisa ser montado (função SQL + JWT); erro de permissão aparece como 401/403 genérico; quem mantém precisa saber SQL (a equipe já sabe) |
| FastAPI + psycopg (Python) | a equipe já escreve Python; validação e mensagens sob medida; login com biblioteca pronta | duplica no código o que o banco já garante; mais um código a manter, testar e atualizar; cada rota nova é deploy |
| Node/Express (ou Fastify) | mesma linguagem do front | mesmo problema do FastAPI, e numa linguagem que hoje não tem código servidor no projeto |

**Recomendo o PostgREST.** O modelo de dados foi desenhado para ele: schema `api` como contrato (C4), `curadoria.decidir` com `evidencia_hash`, triggers de auditoria. Uma API própria só se justifica se aparecer lógica que não cabe em função SQL (ex.: chamar a BrasilAPI na hora da edição), e aí ela entra ao lado, não no lugar.

### 7.2 Autenticação do CRUD

- **Recomendado: login no próprio banco** (opção b do §4 do plano do CRUD). `api.entrar(email, senha)` confere o hash bcrypt (`pgcrypto`) e devolve um JWT HS256 com `role: curador`, `sub: <email>` e `exp` curto (8 h). O PostgREST valida o JWT com `PGRST_JWT_SECRET`.
- Cadastro de curadores por SQL (`dono`), não por tela. São poucos (B4).
- `/api/rpc/entrar` tem limite próprio no nginx (5/min por IP).
- O front guarda o token em memória ou `sessionStorage` e manda `Authorization: Bearer`. Sem cookie, não há CSRF.
- **Alternativa mais simples, se os curadores forem 2 ou 3:** autenticação básica no `web` (`auth_basic` em `/api/` para métodos de escrita e em `/admin`) repassando o usuário num cabeçalho. Só é segura porque o PostgREST não tem porta publicada. Perde o logout e a expiração.
- **Supabase Auth:** não recomendado, porque mantém a dependência de que o projeto quer sair.

### 7.3 `audit.contexto = 'api'` por transação

O PostgREST abre uma transação por requisição e roda o `db-pre-request` dentro dela. O `set_config(..., true)` do `audit.contexto` vale até o `COMMIT`, que é exatamente o que o pool exige. **Precisa ramificar por papel**, porque `audit.contexto` recusa usuário vazio e quebraria toda leitura anônima:

```sql
CREATE FUNCTION audit.pre_request() RETURNS void LANGUAGE plpgsql AS $$   -- fora do schema api: não vira RPC
BEGIN
  IF current_user = 'curador' THEN
    PERFORM audit.contexto('api',
      current_setting('request.jwt.claims', true)::json ->> 'sub',
      current_setting('request.headers',    true)::json ->> 'x-request-id');
  END IF;
END $$;
```

O PostgREST recebe `PGRST_DB_PRE_REQUEST=audit.pre_request`, e o `authenticator` (com os papéis que assume) precisa de `EXECUTE` nela. O `X-Request-Id` vem do nginx do `web` (`$request_id`) e aparece no log de acesso dele. Assim uma linha de `audit.evento` se liga à requisição HTTP. Limite conhecido: `audit.evento.ip` grava o IP do contêiner da API. O IP real do usuário, se for preciso, entra por `request.headers ->> 'x-forwarded-for'` numa coluna nova.

### 7.4 CORS e limites

- **CORS: nenhum.** Front e API estão na mesma origem (`/territorios/` e `/territorios/api/`). Sem cabeçalho `Access-Control-*`.
- `PGRST_DB_MAX_ROWS=10000` (a maior view pública tem poucos milhares de linhas; a malha em jsonb deve ter view própria, sem `SELECT *`).
- `PGRST_DB_POOL=5`, com `max_connections=40` no Postgres.
- Timeout por papel: `ALTER ROLE web_anon SET statement_timeout = '5s'`; `curador` com `15s`.
- Rate limit e tamanho do corpo no nginx do `web` (§3.3).
- `PGRST_OPENAPI_MODE=disabled` em produção.

---

## 8. Deploy

Princípio: **cada serviço é atualizado sozinho** com `docker compose up -d --no-deps --build <serviço>`. Nunca `down` no projeto inteiro para atualizar uma parte.

### 8.1 Onde fica cada coisa

- **Este repositório** ganha `deploy/`: `compose.yaml`, `.env.example`, `etl/Dockerfile`, `web/Dockerfile`, `web/nginx.conf`, `bin/` (scripts do host) e os `.ps1` abaixo. Faz sentido aqui porque o banco, o SQL e o ETL moram aqui.
- **`territorios_secti`** só produz o `dist`. O script de deploy dele passa a entregar o `dist` na VPS e pedir a reconstrução do `web`.

### 8.2 Front (`territorios-web`)

1. Local (Windows): `npm test` → `npm run build` (com a base da API em `/territorios/api`).
2. `scp -r dist/* secti-gustavo@72.61.132.112:/opt/territorios/web/dist/` (pasta limpa antes).
3. `ssh ...`: gravar `WEB_TAG=<sha>` **no `.env`** (não inline: senão um `docker compose up -d` qualquer, depois, recria o `web` com a tag velha do `.env`) e `docker compose up -d --no-deps --build web`.
4. `ssh ... "curl -fsS http://127.0.0.1:18090/healthz && curl -fsS http://127.0.0.1:18090/healthz/api && curl -fsS -o /dev/null http://127.0.0.1:18090/"`.
5. **Rollback:** as imagens `territorios-web:<sha>` antigas continuam locais. Gravar `WEB_TAG=<sha-anterior>` no `.env` e `docker compose up -d --no-deps web`. Manter as 3 últimas e remover as outras **pelo nome** (`docker image rm territorios-web:<sha>`), nunca com `prune`.

**O que muda no script de deploy atual** (`territorios_secti`): o destino do `scp` deixa de ser `/var/www/territorios-secti/` e o `chmod` sai. Entram o passo 3 (build e `up` do `web`), o passo 4 (*smoke test*) e o parâmetro `-Rollback <sha>`. Até a fase 4 virar a regra do host, o script antigo continua funcionando em paralelo.

### 8.3 API (`territorios-api`)

- **Trocar a versão:** mudar a tag no `compose.yaml` → `docker compose up -d --no-deps api`. A troca leva segundos; o `web` devolve 502 nesse intervalo.
- **Mudar views ou funções do schema `api`** não exige reiniciar o contêiner: aplicar o `NN_*.sql` como `dono` e rodar `NOTIFY pgrst, 'reload schema'` (o PostgREST relê o cache de schema).
- **Rollback:** a tag anterior no compose; para SQL, um `NN_*.sql` novo que desfaça (migração para frente, nunca editar a aplicada).

### 8.4 ETL (`territorios-etl`) e Hop

1. Local: `git archive HEAD orquestracao automacao-hop-postgres/analise/regra_cti_rotulos.csv | ssh ... "mkdir -p /opt/territorios/etl && tar -x -C /opt/territorios/etl"`.
2. `ssh ...`: gravar `ETL_TAG=<sha>` no `.env` (não inline) e `docker compose build etl`. Não há `up`: a próxima rodada do cron já usa a imagem nova.
3. Teste sem efeito: `docker compose run --rm etl python orquestrador_inep.py <ano> --verificar` (só o Passo 0).
4. **Rollback:** gravar `ETL_TAG=<sha-anterior>` no `.env`.
5. Para não trocar a imagem no meio de uma carga, o passo 2 roda com o mesmo `flock` do cron.

### 8.5 Scripts PowerShell sugeridos (descrição, não implementação)

| Script | O que faz |
|---|---|
| `deploy/vps-checar.ps1` | roda por SSH o checklist só-leitura do §9.1 e imprime um resumo (memória, disco, porta 18090, nomes `territorios*`, grupo docker). Executado antes de cada deploy |
| `deploy/deploy-etl.ps1 [-Rollback <sha>]` | §8.4 |
| `deploy/migrar.ps1 <arquivo.sql>` | `scp` do arquivo → aplica como `dono` dentro do contêiner → grava em `meta.migracao` → `NOTIFY pgrst` se o arquivo mexer no schema `api` |
| `deploy/backup-baixar.ps1` | traz o dump mais recente da VPS para uma pasta fora do repositório (cópia externa e base de desenvolvimento) |
| `territorios_secti/deploy.ps1` (o atual, alterado) | §8.2 |

Os `.ps1` usam o `ssh`/`scp` do Windows (OpenSSH) ou do Git Bash. A chave do usuário de deploy fica no Windows de quem faz o deploy, nunca no repositório.

---

## 9. Convivência com a VPS compartilhada

### 9.1 Checklist só-leitura antes de subir qualquer coisa

```bash
id                                   # secti-gustavo está no grupo docker? (sem isso, tudo com sudo)
cat /etc/os-release; uname -r
docker version --format '{{.Server.Version}}'; docker compose version   # precisa do Compose v2 (chave "name:")
nproc; uptime; free -h               # memória livre de verdade, contando o que já está alocado
df -h / /var/lib/docker /opt         # espaço para imagens (~0,5 GB), volume e cache (~3 GB)
ss -tlnp | grep -E ':(18090|18091|18092)\b' || echo 'portas livres'
docker ps -a --format '{{.Names}}' | grep -i territorios       # deve vir vazio
docker network ls | grep -i territorios; docker volume ls | grep -i territorios
ls -la /opt                          # confirmar que /opt/territorios não existe
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' | sort -k2 -h | tail -20
sudo nginx -T 2>/dev/null | grep -n 'territorios' ; sudo apache2ctl -S 2>/dev/null   # só ler; quem é o servidor web do host
```

**Critério para seguir:** pelo menos ~1,5 GB de memória livre para os três contêineres permanentes (soma dos limites: 1,2 GB), mais 1 GB durante a carga do ETL; ~5 GB livres em disco; 18090 livre; nenhum nome `territorios*` existente.

### 9.2 Comandos proibidos na VPS

- `docker system prune`, `docker image prune`, `docker volume prune`, `docker network prune`, `docker builder prune` (apagam coisas **deles**).
- **`docker compose down -v`** (apaga o volume do banco) e `docker volume rm territorios_pgdata`.
- `docker stop/rm/restart` em qualquer contêiner sem o prefixo `territorios-`, inclusive os parados ou *unhealthy* (não são nossos).
- `docker compose ...` fora de `/opt/territorios` ou sem `name: territorios` no arquivo: num diretório deles, o comando atua no projeto deles.
- `systemctl restart docker` (derruba todos os projetos), `systemctl reload nginx`/`apache2` e qualquer edição em `/etc/nginx`, `/etc/apache2` e `/etc/docker/daemon.json`.
- `apt upgrade`, `ufw`/`iptables`, `sysctl`, mudanças de usuário e grupo.
- Publicar porta em `0.0.0.0` (alguns projetos deles fazem isso; **não copiar**), e usar a 5433.

### 9.3 Como não colidir

- **Nomes:** `name: territorios` e `container_name: territorios-*`. Rede e volume saem com o prefixo `territorios_`, e as imagens locais são `territorios-web` e `territorios-etl`.
- **Imagens públicas** (postgres, nginx, postgrest, python, hop) podem coincidir com as deles. Isso não é problema, porque imagem é imutável e compartilhada por digest. O problema seria **apagar**: nunca remova imagem pública, só as `territorios-*:<sha>`.
- **Recursos:** `mem_limit` e `cpus` em todos os serviços (§1). `shared_buffers` em ~25% do `mem_limit` do Postgres. O ETL roda de madrugada (04:00), fora do horário provável de uso deles; combinar (§9.4).
- **Logs:** `json-file` com rotação (§10), para não encher o disco comum.

### 9.4 O que combinar

**Com a equipe dona da VPS e do nginx do host:**
- a regra do §3 (texto pronto), a porta 18090 e quem aplica e recarrega o nginx;
- se o nginx do host é nativo ou em contêiner (§3.2);
- a janela de horário para o ETL e para o primeiro `pull` de imagens;
- se existe política de backup da VPS (snapshot) e de monitoração em que possamos entrar;
- um contato para "a VPS está sem memória, quem é?".

**Com quem libera o acesso (SECTI/TI):**
- `secti-gustavo` no grupo `docker`, ou um usuário próprio do projeto (ex.: `territorios-deploy`) no grupo `docker`, com chave SSH por pessoa, e não uma chave compartilhada;
- permissão para criar `/opt/territorios` e `/etc/cron.d/territorios`;
- destino da cópia externa dos backups.

---

## 10. Observabilidade mínima

- **Logs dos contêineres:** driver `json-file`, `max-size: 10m`, `max-file: 3` (no máximo 30 MB por serviço). Ler com `docker compose logs --tail 200 <serviço>`.
- **Log do ETL:** stdout do `docker compose run` → `/opt/territorios/logs/etl.log`, com `logrotate` semanal (4 cópias). O orquestrador já imprime passo a passo (`log(...)`).
- **Healthchecks:** `postgres` (`pg_isready`), `web` (`/healthz`). A API, sem shell, é conferida de fora: `curl -fsS http://127.0.0.1:18090/healthz/api` deve devolver 200 (passa por `web`, pelo *admin server* do PostgREST e pelo banco de uma vez; a raiz `/api/` não serve, porque o OpenAPI está desligado). Esse `curl` entra no `vps-checar.ps1` e num cron de 5 em 5 minutos, que só escreve no log quando falha.
- **Como saber se a carga falhou:**
  1. **Código de saída** do `etl.sh` ≠ 0 → linha `FALHA` no `etl.log`;
  2. **No banco:** `SELECT recurso_id, status, inicio, erro FROM etl.execucao WHERE inicio > now() - interval '2 days' AND status <> 'ok'`;
  3. **Dado parado:** `meta.v_status_dataset` mostra a última carga ok de cada recurso e a próxima divulgação prevista;
  4. **Aviso visível:** uma view `api.status_cargas` (só `curador`) que o `AdminPage` mostra como faixa "a última carga do INEP falhou em <data>". Não depende de servidor de e-mail.
  5. **E-mail** (opcional): só se a VPS tiver MTA configurado (`MAILTO` no cron) — perguntar (§12). D6 registra o alerta como pendência.

---

## 11. Riscos e fases

### 11.1 Riscos

| Risco | Efeito | Mitigação |
|---|---|---|
| Memória da VPS no limite | OOM killer mata o nosso Postgres (ou o deles) | `mem_limit` em tudo; `free -h` antes; ETL de madrugada; Hop adiado (a JVM é o maior consumidor) |
| Comando Docker atinge projeto deles | indisponibilidade de outra equipe | §9.2; sempre em `/opt/territorios`; `container_name` com prefixo |
| Teste rodar no banco de produção | apaga anos reais (já aconteceu em 19/11) | `./testes` fora do compose de produção; testes só em `painel_teste` |
| Restauração não testada | backup inútil no dia do problema | restauração mensal com conferência de contagens (§5.2) |
| `etl` superusuário | auditoria contornável | papéis do §4 (`etl` sem posse) |
| Regra do host demora (outra equipe) | front/API prontos sem rota | a fase 4 depende só disso; o deploy estático atual continua no ar até lá |
| INEP/ANEEL com TLS estranho a partir da VPS | carga falha | `curl` na imagem; testar da VPS na fase 2 (D10) |
| Hop 2.20.0 sem imagem publicada | atraso | o Hop não está no caminho crítico (§6.4) |
| Drift local × produção | curadoria feita em dois lugares | após a fase 1, curadoria só na VPS; o local vira desenvolvimento |

### 11.2 Fases

| Fase | Entrega | Critério de aceite |
|---|---|---|
| **0. Verificar** | checklist do §9.1; respostas da §12 marcadas "VPS"; tags confirmadas com `docker manifest inspect` | relatório do `vps-checar` sem bloqueio; porta 18090 livre; acesso ao grupo `docker` (ou `sudo` combinado); regra do host **pedida** à equipe dona |
| **1. Postgres + migração** | `territorios-postgres`, papéis, restauração do dump, `08`, `meta.migracao`, backup por cron | contagens por tabela iguais às locais; `v_curso_atual` = 552; `etl` não é superusuário (`\du`); `pg_dump` da noite gerado e **restaurado** com sucesso em `painel_restore_teste` |
| **2. ETL** | `territorios-etl` + cron + `flock` | `orquestrador_simulado.py` agendado roda e termina `ok` sem mudanças (0 linhas alteradas); `orquestrador_inep.py <ano> --verificar` responde da VPS (TLS do INEP ok); duas execuções simultâneas: a segunda sai pelo `flock`; uma falha forçada aparece em `etl.execucao` e no `etl.log` |
| **3. API de leitura** | `territorios-api` + schema `api` (views públicas) + `web_anon`; `web` só com o proxy `/api/` | de dentro da VPS: `curl 127.0.0.1:18090/healthz/api` = 200 e `curl 127.0.0.1:18090/api/<view>` devolve dados; `web_anon` não consegue chamar nenhuma função de escrita por `/api/rpc/`; escrita anônima → 401/403; `GET` em `ibge.*` impossível (schema não exposto); `max-rows` respeitado |
| **4. Front** | `territorios-web` com o `dist`; regra do host aplicada pela equipe dona | `https://observatoriocti.secti.ba.gov.br/territorios/` abre; *deep link* (`/territorios/algum/caminho`) abre pelo fallback; assets com cache longo; o painel lê a API nova nas telas já migradas (C4); rollback por `WEB_TAG` testado uma vez |
| **5. CRUD + login** | F1 a F3 do plano do CRUD na VPS (`curadoria.*`, `api.entrar`, `curador`, `pre_request`); `/admin` com login | login errado é recusado e limitado; o curador decide uma pendência e edita uma coluna; `audit.evento` registra `origem = 'api'`, o `sub` do JWT e o `X-Request-Id` do log do nginx; a recarga seguinte mantém a edição (teste 5 do F1, em `painel_teste`) |

---

## 12. Perguntas em aberto

**Para você (dono do projeto):**
1. Stack da API: PostgREST (recomendado) ou código próprio?
2. O `territorios_secti` (branch `redesign`) já tem algum backend ou só fala com o Supabase? (Pelo `PLANEJAMENTO_CRUD_CURADORIA.md` §1, só `supabase-js`; confirmar.)
3. Versão final do Hop (2.20.0 recomendada) e se ele entra agora ou só com o primeiro workflow.
4. Migração: restaurar o dump inteiro (recomendado) ou só o schema?
5. Login: no próprio banco (recomendado) ou autenticação básica no nginx, para 2 ou 3 curadores?
6. `deploy/` neste repositório ou no `territorios_secti`?
7. Prefixo final: continua `/territorios/` em `observatoriocti.secti.ba.gov.br`, ou haverá subdomínio próprio (que eliminaria o problema da barra e da regra compartilhada)?

**Para a SECTI:**
1. Quem são os curadores e quantos (B4, e §8.1 do plano do CRUD)? Precisa de aprovação em dois níveis?
2. Destino da cópia dos backups fora da VPS, e se o log com usuário e IP (`audit.evento`) tem exigência de LGPD/retenção além dos 12 meses.
3. Calendário de atualização que o painel precisa (B5): define a frequência do cron.

**Para a equipe dona da VPS:**
1. Quem administra o nginx do host, se ele é nativo ou em contêiner, e quem aplica a regra do §3.
2. A porta 18090 está livre e pode ficar reservada para nós?
3. `secti-gustavo` está no grupo `docker`? Podemos ter um usuário de deploy do projeto com chave por pessoa?
4. Podemos criar `/opt/territorios` e `/etc/cron.d/territorios`?
5. Há MTA para o `MAILTO` do cron, snapshot da VPS ou monitoração comum?
6. Horário de menor uso para o ETL e limite de memória que eles aceitam para o nosso projeto.
7. Distribuição e versão do Linux (C3) e se há `default-address-pools` fixos no Docker.

---

## Decisões que preciso de você

1. **Topologia: 3 contêineres permanentes (`postgres`, `api`, `web`) + `etl` sob demanda; Hop adiado.** *Recomendo aprovar.* É a proposta preliminar com duas mudanças: o `web` faz proxy da API (uma regra no host, sem CORS, nenhuma porta de API ou banco publicada), e o ETL roda o Python que já funciona.
2. **API em PostgREST**, schema `api` como contrato, papéis `web_anon`/`curador`/`authenticator`, `api_crud` sem DML direto em `ibge.*`. *Recomendo:* é o que o `PLANEJAMENTO_CRUD_CURADORIA.md` §4 já previu, e a auditoria por trigger depende de o banco ser a regra.
3. **Hop: `apache/hop:2.20.0` fixada com digest (confirmar a tag), só quando houver o primeiro `.hwf`**; depois, imagem única Hop + scripts, aposentando o `territorios-etl`. *Recomendo*: fecha C2 sem pagar a JVM antes da hora.
4. **Migração por restauração completa do dump** (01 a 07 com dados e curadoria), mais o `08`, e não "só o schema e recarrega". *Recomendo*: substitui a decisão de 13/11, porque `regra_cti`, `oculto_curadoria` e o APL manual não se recarregam.
5. **Produção vira a fonte da verdade depois da fase 1**: backup de produção fora do git, e o `painel.sql` versionado vira só base de desenvolvimento. *Recomendo*, por causa do usuário e do IP em `audit.evento`.
6. **`etl` deixa de ser superusuário**; um papel `dono` sem login é dono de tudo e aplica as migrações. *Recomendo*: sem isso, a proteção da auditoria vale só no papel.
7. **Login dos curadores no próprio banco** (`api.entrar` + JWT HS256). Autenticação básica no nginx fica como atalho se forem 2 ou 3 pessoas. *Recomendo o JWT*, que tem expiração e usuário por pessoa no `audit.evento`.
8. **Única porta publicada `127.0.0.1:18090`**, confirmada com `ss -tlnp`, e o pedido da regra do §3 à equipe dona já na fase 0, porque ela é o caminho crítico da fase 4. *Recomendo enviar o pedido agora.*
