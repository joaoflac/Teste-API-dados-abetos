"""Sugere o ponto no mapa (e uma foto) de cada campus do INEP e da sede de cada APL — proposta B (PENDENCIAS D12).

Cadeia por entidade, do melhor para o pior; a pessoa confirma no CRUD (geo.local.confirmado) e o script nunca mais toca na linha:
  campus  CNEFE 2022 pelo nome do estabelecimento  >  Nominatim pelo nome  >  centroide do município
  APL     endereço do CNPJ (só ATIVO e no município-polo): CNEFE por CEP+logradouro+número > Nominatim  >  centroide do polo
Os dois geocodificadores rodam sempre; a distância entre eles (divergencia_km) diz o que conferir primeiro.
Incremental: só entidades sem linha em geo.local (--refazer: também as não confirmadas). Fonte fora do ar = centroide + log, nunca erro.

Uso: python orquestracao/geo_sugerir.py [--refazer] [--limite N]
"""
import csv, io, json, math, re, sys, time, urllib.parse, zipfile, hashlib
import requests, psycopg
from orquestrador_simulado import dsn, OPCOES_AUDITORIA, CACHE, API, executar, log
from orquestrador_apl import chave_nome

RID = "geo_sugestao"
UA = {"User-Agent": "painel-territorial-cti-etl/0.1"}   # sem dado pessoal (CLAUDE.md); o Nominatim exige um UA próprio
CNEFE = ("https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/"
         "Censo_Demografico_2022/Arquivos_CNEFE/CSV/Municipio/29_BA/")
NOMINATIM = "https://nominatim.openstreetmap.org/search"
COMMONS = "https://commons.wikimedia.org/w/api.php"
BRASILAPI = "https://brasilapi.com.br/api/cnpj/v1/"
ACEITA_CNEFE = 0.75          # abaixo disso o casamento por nome errou na comparação de 01/12 (UFSB→Cruzeiro do Sul, FFV→IF Baiano)
RAIO_FOTO_M = 300

# palavras genéricas: não distinguem uma IES da outra
GENERICAS = set("de da do das dos e em a o faculdade faculdades centro universitario universidade instituto ensino superior "
                "educacao ciencia tecnologia bahia ltda sa campus".split())   # "baiano" fica: distingue o IF Baiano do IFBA
# o candidato do CNEFE precisa ser de ensino superior (sem isso "Faculdade Castro Alves" casa com "Escola Castro Alves")
SUPERIOR = ("faculdade", "faculdades", "universidade", "universitario", "federal", "unidade", "campus")
VETADAS = {"polo", "ead"}    # o painel é só presencial (Estácio Salvador casou com um polo EAD em Lauro de Freitas)


def palavras(s):
    return [chave_nome(t) for t in re.split(r"[\s\-/,.()]+", s or "") if chave_nome(t)]


def nulo(v):
    """O backup traz NULL como '\\N'; nome vazio ou nulo não vira consulta."""
    return None if v in (None, "", "\\N") else v


def score_nome(no_ies, sigla, candidato):
    """0..1. Sigla inteira no nome = 1; senão, fração das palavras distintivas da IES presentes no candidato.
    Exige palavra de ensino superior quando não é pela sigla; veta polo/EAD; reitoria perde para campus."""
    c = palavras(candidato)
    if not c or VETADAS & set(c):
        return 0.0
    junto = "".join(c)
    s = palavras(sigla) if nulo(sigla) else []
    if s and all(t in c for t in s):
        v = 1.0
    else:
        a = {t for t in palavras(no_ies) if t not in GENERICAS}
        if not a or not any(p in junto for p in SUPERIOR):
            return 0.0
        v = len(a & set(c)) / len(a)   # shortcut: palavra a mais no candidato não pesa ("Instituto Federal Baiano" casa com IFBA); a divergência com o Nominatim e a curadoria pegam
    return round(v - (0.2 if "reitoria" in c else 0), 2)


def km(la1, lo1, la2, lo2):
    p = math.pi / 180
    h = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


# ------------------------------------------------------------------------------------------------ fontes
_s = requests.Session(); _s.headers.update(UA)
_ultimo_nominatim = [0.0]


def cnefe(codigo_ibge, _listagem={}, _cache={}):
    """Linhas com estabelecimento do CNEFE do município (ZIP por município em orquestracao/cache/cnefe)."""
    if codigo_ibge in _cache:
        return _cache[codigo_ibge]
    if not _listagem:
        _listagem["html"] = _s.get(CNEFE, timeout=120).content.decode("latin-1")
    nome = re.search(rf'href="({codigo_ibge}_[^"]+\.zip)"', _listagem["html"])
    if not nome:
        raise LookupError(f"município {codigo_ibge} não está no FTP do CNEFE")
    arq = CACHE / "cnefe" / nome.group(1)
    if not arq.exists():   # shortcut: o CNEFE muda a cada censo; ao sair o próximo, apagar orquestracao/cache/cnefe
        arq.parent.mkdir(parents=True, exist_ok=True)
        r = _s.get(CNEFE + nome.group(1), timeout=600); r.raise_for_status(); arq.write_bytes(r.content)
    z = zipfile.ZipFile(arq)
    # shortcut: domicílio particular (espécie 1) fica fora para caber na memória (Salvador); sede de APL em casa não casa pelo CNEFE e cai no Nominatim
    linhas = [x for x in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8-sig"), delimiter=";")
              if x["DSC_ESTABELECIMENTO"].strip() or x["COD_ESPECIE"] != "1"]
    _cache[codigo_ibge] = linhas
    return linhas


def nominatim(municipio, vetar=("boundary", "place", "highway"), **q):
    """Primeiro resultado no município certo cuja categoria não esteja vetada (por nome: nem o município, nem rua, nem região)."""
    espera = 1.1 - (time.time() - _ultimo_nominatim[0])   # política do Nominatim: no máximo 1 req/s
    if espera > 0:
        time.sleep(espera)
    r = _s.get(NOMINATIM, params={**q, "format": "jsonv2", "addressdetails": 1, "limit": 5, "countrycodes": "br"}, timeout=60)
    _ultimo_nominatim[0] = time.time(); r.raise_for_status()
    for x in r.json():
        a = x.get("address", {})
        cid = a.get("city") or a.get("town") or a.get("municipality") or a.get("village") or ""
        if chave_nome(cid) == chave_nome(municipio) and x.get("category") not in vetar:
            return {"fonte": "nominatim", "nome": x.get("name") or x["display_name"][:80], "lat": float(x["lat"]),
                    "lon": float(x["lon"]), "tipo": x.get("type"), "url": f"https://www.openstreetmap.org/{x['osm_type']}/{x['osm_id']}"}
    return None


def foto_commons(lat, lon, nomes):
    """Foto do Commons a até 300 m cujo título cite a entidade (a foto mais próxima pode ser de outro prédio)."""
    alvo = {t for n in nomes if nulo(n) for t in palavras(n) if t not in GENERICAS and len(t) > 2}
    if not alvo:
        return None
    g = _s.get(COMMONS, params={"action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}", "gsradius": RAIO_FOTO_M,
                                "gsnamespace": 6, "gslimit": 50, "format": "json"}, timeout=60).json()
    for t in [x["title"] for x in g.get("query", {}).get("geosearch", [])]:
        if alvo & set(palavras(t)):
            p = _s.get(COMMONS, params={"action": "query", "titles": t, "prop": "imageinfo", "iiprop": "url|extmetadata",
                                        "iiurlwidth": 800, "format": "json"}, timeout=60).json()
            ii = next(iter(p["query"]["pages"].values()))["imageinfo"][0]; m = ii.get("extmetadata", {})
            return {"foto_url": ii.get("thumburl") or ii["url"], "foto_pagina": ii["descriptionurl"],
                    "foto_autor": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", ""))[:200] or None,
                    "foto_licenca": m.get("LicenseShortName", {}).get("value"), "foto_fonte": "commons"}
    return None


def tentar(nome, f, *a, **k):
    try:
        return f(*a, **k)
    except Exception as e:   # fonte fora do ar não derruba a rodada: a entidade cai para o próximo da cadeia
        log(RID, f"  {nome} falhou: {str(e)[:150]}")
        return None


# ------------------------------------------------------------------------------------------------ cadeias
def campus(e):
    cands, c = [], None
    linhas = tentar("CNEFE", cnefe, e["co_municipio"]) or []
    melhor = max(((score_nome(e["no_ies"], e["sg_ies"], x["DSC_ESTABELECIMENTO"]), x) for x in linhas
                  if x["COD_ESPECIE"] == "4"), key=lambda t: t[0], default=(0, None))
    if melhor[1] is not None and melhor[0] > 0:
        x = melhor[1]
        c = {"fonte": "cnefe", "nome": x["DSC_ESTABELECIMENTO"], "lat": float(x["LATITUDE"]), "lon": float(x["LONGITUDE"]),
             "score": melhor[0], "url": CNEFE}
        cands.append(c)
    n = None
    for termo in (nulo(e["no_ies"]), nulo(e["sg_ies"])):
        if termo and not n:
            n = tentar("Nominatim", nominatim, e["municipio"], q=f"{termo}, {e['municipio']}, Bahia")
    if n:
        cands.append(n)
    escolhido = (c if c and c["score"] >= ACEITA_CNEFE else None) or n
    return escolhido, cands, "estabelecimento"


def sede_apl(e):
    """Endereço do CNPJ só quando ATIVO e no município-polo (26/11: 1 CNPJ fora do APL, 1 inválido, 1 INAPTO)."""
    if not nulo(e["cnpj"]) or not e["codigo_ibge_polo"]:
        return None, [], "endereco"
    j = tentar("BrasilAPI", lambda: _s.get(BRASILAPI + re.sub(r"\D", "", e["cnpj"]), timeout=60).json())
    if not j or j.get("descricao_situacao_cadastral") != "ATIVA" or j.get("codigo_municipio_ibge") != e["codigo_ibge_polo"]:
        return None, [], "endereco"
    cands, c = [], None
    cep, num, rua = re.sub(r"\D", "", j.get("cep") or ""), (j.get("numero") or "").strip(), set(palavras(j.get("logradouro")))
    for x in (tentar("CNEFE", cnefe, e["codigo_ibge_polo"]) or []) if e["polo_na_ba"] else []:
        if x["CEP"] == cep and x["NUM_ENDERECO"] == num and rua and rua <= set(palavras(x["NOM_SEGLOGR"])):
            c = {"fonte": "cnefe", "nome": j.get("razao_social"), "lat": float(x["LATITUDE"]), "lon": float(x["LONGITUDE"]),
                 "url": CNEFE}; cands.append(c); break
    rua_txt = " ".join(filter(None, [j.get("descricao_tipo_de_logradouro"), j.get("logradouro"), num]))
    n = tentar("Nominatim", nominatim, e["municipio"], ("boundary",), street=rua_txt, city=e["municipio"], postalcode=cep, country="Brasil")
    if n:
        n["nome"] = j.get("razao_social"); cands.append(n)
    return c or n, cands, "endereco"


def sugerir(e):
    """Linha de geo.local para uma entidade (dict com 'tipo' = campus | apl)."""
    esc, cands, precisao = (campus if e["tipo"] == "campus" else sede_apl)(e)
    if not esc and e["lat_c"] is not None:
        esc, precisao = {"fonte": "centroide", "nome": e["municipio"], "lat": e["lat_c"], "lon": e["lon_c"], "url": None}, "municipio"
    if not esc and e["tipo"] == "apl" and e["codigo_ibge_polo"]:   # polo fora da BA (Petrolina, Jatobá): fora de ibge.municipio
        m = tentar("IBGE", lambda: (lambda j: (j["nome"], j["microrregiao"]["mesorregiao"]["UF"]["nome"]))(
            _s.get(f"{API}/v1/localidades/municipios/{e['codigo_ibge_polo']}", timeout=60).json()))
        if m:
            e["municipio"] = m[0]
            esc = tentar("Nominatim", nominatim, m[0], (), city=m[0], state=m[1], country="Brasil")
    if not esc:
        precisao = "municipio"
    div = None
    if len({x["fonte"] for x in cands}) == 2:
        a, b = cands
        div = round(km(a["lat"], a["lon"], b["lat"], b["lon"]), 2)
    foto = tentar("Commons", foto_commons, esc["lat"], esc["lon"], [e.get("no_ies") or e.get("nome_apl"), e.get("sg_ies")]) \
        if esc and precisao != "municipio" else None
    return {"lat": esc and round(esc["lat"], 6), "lon": esc and round(esc["lon"], 6),
            "fonte": esc["fonte"] if esc else "centroide", "precisao": precisao,
            "nome_encontrado": esc and esc["nome"], "score": esc and esc.get("score"), "divergencia_km": div,
            "candidatos": json.dumps(cands, ensure_ascii=False), "url_fonte": esc and esc.get("url"),
            **(foto or dict.fromkeys(["foto_url", "foto_pagina", "foto_autor", "foto_licenca", "foto_fonte"]))}


PENDENTES = """
SELECT 'campus' tipo, l.co_ies, l.co_municipio, NULL::int id_apl, i.no_ies, i.sg_ies, NULL nome_apl, NULL cnpj,
       NULL::int codigo_ibge_polo, true polo_na_ba, m.municipio, m.centroide_lat::float lat_c, m.centroide_lon::float lon_c
  FROM inep.ies_local l JOIN inep.ies i USING (co_ies) JOIN ibge.municipio m ON m.codigo_ibge = l.co_municipio
  LEFT JOIN geo.local g ON (g.co_ies, g.co_municipio) = (l.co_ies, l.co_municipio)
 WHERE g.id IS NULL OR (%(refazer)s AND NOT g.confirmado)
UNION ALL
SELECT 'apl', NULL, NULL, a.id_apl, NULL, NULL, a.nome_apl, a.cnpj, a.codigo_ibge_polo, m.codigo_ibge IS NOT NULL,
       m.municipio, m.centroide_lat::float, m.centroide_lon::float
  FROM apl.apl a LEFT JOIN ibge.municipio m ON m.codigo_ibge = a.codigo_ibge_polo
  LEFT JOIN geo.local g ON g.id_apl = a.id_apl
 WHERE g.id IS NULL OR (%(refazer)s AND NOT g.confirmado)
 ORDER BY 1, 2, 3, 4"""

COLS = ["lat", "lon", "fonte", "precisao", "nome_encontrado", "score", "divergencia_km", "candidatos", "url_fonte",
        "foto_url", "foto_pagina", "foto_autor", "foto_licenca", "foto_fonte"]


def gravar(cur, exe, e, s):
    """UPSERT que nunca toca linha confirmada. Devolve True se inseriu."""
    chave = ["co_ies", "co_municipio"] if e["tipo"] == "campus" else ["id_apl"]
    h = hashlib.md5(json.dumps([s[c] for c in COLS], default=str).encode()).hexdigest()
    todas = chave + COLS + ["_hash", "_execucao_id"]
    cur.execute(f"""INSERT INTO geo.local ({', '.join(todas)}) VALUES ({', '.join(['%s'] * len(todas))})
                    ON CONFLICT ({', '.join(chave)}) DO UPDATE SET
                    {', '.join(f'{c} = EXCLUDED.{c}' for c in COLS + ['_hash', '_execucao_id'])},
                    data_coleta = current_date, _modificado_em = now()
                    WHERE NOT geo.local.confirmado AND geo.local._hash IS DISTINCT FROM EXCLUDED._hash
                    RETURNING (xmax = 0)""", [e[c] for c in chave] + [s[c] for c in COLS] + [h, exe])
    r = cur.fetchone()
    return None if r is None else r[0]


def carregar(cur, exe, pendentes):
    ins = upd = 0
    for k, e in enumerate(pendentes, 1):
        s = sugerir(e)
        r = gravar(cur, exe, e, s)
        ins += r is True; upd += r is False
        log(RID, f"{k}/{len(pendentes)} {e['tipo']} {e.get('sg_ies') or e.get('no_ies') or e['nome_apl']} | {e['municipio']} -> "
                 f"{s['fonte']}/{s['precisao']} {s['nome_encontrado'] or ''}"
                 + (f" | diverge {s['divergencia_km']} km" if s["divergencia_km"] else "") + (" | foto" if s["foto_url"] else ""))
    return ins, upd, 0


if __name__ == "__main__":
    refazer = "--refazer" in sys.argv
    limite = int(sys.argv[sys.argv.index("--limite") + 1]) if "--limite" in sys.argv else None
    with psycopg.connect(dsn(), options=OPCOES_AUDITORIA.replace("orquestrador_simulado", "geo_sugerir")) as conn:
        with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
            cur.execute("""INSERT INTO etl.recurso (id, fonte, modo, metodo, url, tabela_destino, frequencia, parametros)
                           VALUES (%s, 'IBGE/OSM', 'ETL_API', 'http', %s, 'geo.local', 'semanal', %s)
                           ON CONFLICT (id) DO UPDATE SET url = EXCLUDED.url, parametros = EXCLUDED.parametros""",
                        (RID, CNEFE, json.dumps({"cadeia": ["supabase", "cnefe", "nominatim", "centroide"], "aceita_cnefe": ACEITA_CNEFE})))
            cur.execute(PENDENTES, {"refazer": refazer})
            pendentes = cur.fetchall()[:limite]
            conn.commit()
        log(RID, f"passo 0: {len(pendentes)} entidade(s) sem ponto" + (" (refazendo as não confirmadas)" if refazer else ""))
        executar(conn, RID, {"pendentes": len(pendentes)}, {"pendentes": len(pendentes)} if pendentes else None,
                 lambda cur, exe: carregar(cur, exe, pendentes))
