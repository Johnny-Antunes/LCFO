import urllib.request
import csv
import unicodedata
import re

# Tabela oficial do IBGE dos 27 estados brasileiros (fixa e offline)
MAPA_UF = {
    '11': 'RO', '12': 'AC', '13': 'AM', '14': 'RR', '15': 'PA', '16': 'AP', '17': 'TO',
    '21': 'MA', '22': 'PI', '23': 'CE', '24': 'RN', '25': 'PB', '26': 'PE', '27': 'AL',
    '28': 'SE', '29': 'BA',
    '31': 'MG', '32': 'ES', '33': 'RJ', '35': 'SP',
    '41': 'PR', '42': 'SC', '43': 'RS',
    '50': 'MS', '51': 'MT', '52': 'GO', '53': 'DF'
}

URL_MUNICIPIOS = "https://raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv"

def normalizar_cidade(texto):
    if not texto:
        return ""
    nfkd = unicodedata.normalize('NFKD', str(texto))
    sem_acento = "".join([c for c in nfkd if not unicodedata.combining(c)])
    limpo = re.sub(r'[^a-zA-Z0-9\s]', ' ', sem_acento)
    return " ".join(limpo.upper().split())

def gerar_base_estatica():
    print("Baixando base de municípios do IBGE...")
    req = urllib.request.Request(URL_MUNICIPIOS, headers={'User-Agent': 'Mozilla/5.0'})
    
    with urllib.request.urlopen(req, timeout=25) as resp:
        # utf-8-sig remove automaticamente caracteres invisíveis de cabeçalho (BOM)
        linhas = resp.read().decode('utf-8-sig').splitlines()

    leitor = csv.DictReader(linhas)
    # Limpa espaços e caracteres invisíveis nos nomes das colunas
    leitor.fieldnames = [c.strip().lstrip('\ufeff') for c in leitor.fieldnames]

    total = 0
    with open("ibge_dados.py", "w", encoding="utf-8") as f:
        f.write("# -*- coding: utf-8 -*-\n")
        f.write("# Base Estática de Coordenadas Municipais do Brasil (IBGE)\n")
        f.write("# Chave composta: (CIDADE_NORMALIZADA, UF) -> (Latitude, Longitude)\n\n")
        f.write("COORDENADAS_MUNICIPIOS = {\n")

        for r in leitor:
            nome_norm = normalizar_cidade(r["nome"])
            
            # Obtém a UF via código do município (os 2 primeiros dígitos) ou coluna codigo_uf
            cod_ibge = str(r.get("codigo_ibge", "")).strip()
            cod_uf = str(r.get("codigo_uf", "")).strip() or cod_ibge[:2]
            uf = MAPA_UF.get(cod_uf, "")
            
            lat = round(float(r["latitude"]), 4)
            lon = round(float(r["longitude"]), 4)
            
            f.write(f'    ({repr(nome_norm)}, {repr(uf)}): ({lat}, {lon}),\n')
            total += 1

        f.write("}\n")

    print(f"✅ Sucesso! Arquivo 'ibge_dados.py' gerado com {total:,} municípios indexados.")

if __name__ == '__main__':
    gerar_base_estatica()