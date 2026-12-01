"""
Teste do casamento por nome do geo_sugerir (CNEFE x IES do INEP). Sem banco e sem rede.
Rodar:  python orquestracao/testes/08_teste_geo.py

Casos reais da comparação de 01/12 (PENDENCIAS D12): nome da IES como no INEP x DSC_ESTABELECIMENTO do CNEFE.
Aceitar = score >= ACEITA_CNEFE. Errar (aceitar o estabelecimento de outra entidade) é o que não pode; recusar só manda ao Nominatim.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from geo_sugerir import ACEITA_CNEFE, nulo, score_nome

ACEITAR = [  # (no_ies, sg_ies, candidato do CNEFE)
    ("UNIVERSIDADE DO ESTADO DA BAHIA", "UNEB", "UNIVERSIDADE DO ESTADO DA BAHIA"),
    ("UNIVERSIDADE DO ESTADO DA BAHIA", "UNEB", "UNEB"),
    ("INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DA BAHIA", "IFBA", "INST FEDERAL DE EDUCACAO CIENCIA E TEC"),
    ("UNIVERSIDADE FEDERAL DO RECÔNCAVO DA BAHIA", "UFRB", "UNIVERSIDADE FEDERAL DO RECONCAVO"),
    ("UNIVERSIDADE FEDERAL DO SUL DA BAHIA", "UFSB", "UNIVERSIDADE FEDERAL DO SUL DA BAHIA"),
    ("Centro Universitário de Excelência", "UNEX", "UNEX CENTRO UNIVERSITARIO DE EXCELENCIA"),
    ("UNIVERSIDADE FEDERAL DO OESTE DA BAHIA", "UFOB", "UFOB REITORIA"),
]
RECUSAR = [
    ("FACULDADE CASTRO ALVES", "FCA", "ESCOLA CASTRO ALVES"),                                    # escola, não faculdade
    ("Centro Universitário Estácio da Bahia", "Estácio Bahia", "FACULDADE ESTACIO LAURO DE FREITAS POLO EAD"),  # polo EAD
    ("UNIVERSIDADE FEDERAL DO SUL DA BAHIA", "UFSB", "FACULDADE CRUZEIRO DO SUL"),             # só "sul" em comum
    ("FACULDADE DA FRATERNIDADE DE VALENÇA", "FFV", "IF BAIANO VALENCA"),                     # só a cidade em comum
    ("FACULDADE BATISTA BRASILEIRA", "FBB", "IGREJA BATISTA DE MATATU"),                       # igreja
    ("INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA BAIANO", "IFBAIANO", "IF BAIANO POLO EAD"),
]

erros = [c for c in ACEITAR if score_nome(*c) < ACEITA_CNEFE] + [c for c in RECUSAR if score_nome(*c) >= ACEITA_CNEFE]
for c in erros:
    print("ERRO", round(score_nome(*c), 2), c)
assert not erros, f"{len(erros)} caso(s) errado(s)"

# a reitoria perde para o campus da mesma IES
assert score_nome("UNIVERSIDADE FEDERAL DO OESTE DA BAHIA", "UFOB", "UFOB REITORIA") < \
       score_nome("UNIVERSIDADE FEDERAL DO OESTE DA BAHIA", "UFOB", "UFOB CAMPUS BARRA")

# NULL do backup ('\N') não vira sigla nem consulta (em 01/12 gerou as buscas "Rua N" e "Remanso")
assert nulo("\\N") is None and nulo("") is None and nulo("UNEB") == "UNEB"
assert score_nome("FACULDADE X", "\\N", "N") == 0

print(f"ok: {len(ACEITAR)} aceitos, {len(RECUSAR)} recusados, reitoria < campus, NULL ignorado")
