"""
Gera um banco de DEMONSTRAÇÃO com dados 100% fictícios, para quem chega ao projeto ver o app
funcionando e rodar a suíte sem o banco real.

Tudo é criado aqui, com semente fixa, e gravado pelas funções reais do app (ingestão com
`sanear`, casos, sketches, vínculos, lixeira, fusão, pivô, pareceres com menções). Nenhum banco
existente é lido: o único acesso a um arquivo que já existe é conferir a marca de demonstração
antes de substituí-lo.

Conteúdo: blacklist fictícia (células em vários municípios, um telefone "hub", uma ponte entre
células, um CNPJ e um deslocamento improvável), 13 meses de criações diárias
(`tools/gerar_criacoes_teste.py`, cruzando com a blacklist fictícia), watchlist e dois casos
com sketch. Nomes levam a marca FICTÍCIA; o autor de tudo é "demo".

Uso (na pasta do projeto):
    python tools/gerar_banco_demo.py              # grava demo/banco_demo.db
    LCFO_DB_PATH=outro.db python tools/gerar_banco_demo.py

Depois, para abrir o app com ele (PowerShell):  $env:LCFO_DB_PATH="demo\\banco_demo.db"; python app_nicegui.py

Recusa rodar se o destino já existir e não for um banco de demonstração, ou se o arquivo se
chamar banco_fraudes.db.
"""

from __future__ import annotations

import argparse
import os
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO_PADRAO = RAIZ / "demo" / "banco_demo.db"
MARCA = "LCFO_DEMO_FICTICIO"
AUTOR = "demo"
SEMENTE = 2026

# Municípios (chaves do ibge_dados) usados na blacklist fictícia.
CELULAS = [("SANTO ANDRE", "SP"), ("CAMPINAS", "SP"), ("FORTALEZA", "CE"), ("RECIFE", "PE"),
           ("CURITIBA", "PR"), ("SALVADOR", "BA")]
MUNICIPIOS_HUB = [("SAO PAULO", "SP"), ("SANTOS", "SP"), ("CAMPINAS", "SP"), ("SOROCABA", "SP"), ("OSASCO", "SP"),
                  ("GUARULHOS", "SP"), ("JUNDIAI", "SP"), ("PIRACICABA", "SP"), ("BAURU", "SP"), ("FRANCA", "SP"),
                  ("MARILIA", "SP"), ("LIMEIRA", "SP"), ("TAUBATE", "SP"), ("BARUERI", "SP"), ("BELO HORIZONTE", "MG"),
                  ("GOIANIA", "GO"), ("PORTO ALEGRE", "RS"), ("BELEM", "PA")]


class Recusado(Exception):
    pass


# ------------------------------------------------------------------ destino
def destino_seguro() -> Path:
    destino = Path(os.environ.get("LCFO_DB_PATH") or DESTINO_PADRAO).resolve()
    if destino.name.lower() == "banco_fraudes.db":
        raise Recusado(f"recusado: o destino se chama banco_fraudes.db ({destino.name}); use outro nome.")
    if destino.exists():
        if not eh_banco_demo(destino):
            raise Recusado("recusado: o destino já existe e não é um banco de demonstração. Nada foi alterado.")
        for sufixo in ("", "-wal", "-shm"):
            Path(str(destino) + sufixo).unlink(missing_ok=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    return destino


def eh_banco_demo(caminho: Path) -> bool:
    """Lê SÓ a marca (tabela demo_meta), em modo somente leitura."""
    try:
        con = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
        try:
            linha = con.execute("SELECT valor FROM demo_meta WHERE chave = 'origem'").fetchone()
        finally:
            con.close()
        return bool(linha) and linha[0] == MARCA
    except sqlite3.Error:
        return False


# ------------------------------------------------------------------ dados fictícios
def cpf_valido_ficticio(rng) -> str:
    while True:
        d = [rng.randint(0, 9) for _ in range(9)]
        for n in (9, 10):
            d.append(sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10)
        v = "".join(map(str, d))
        if len(set(v)) > 1:
            return v


def cnpj_valido_ficticio(rng) -> str:
    d = [rng.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        r = sum(x * p for x, p in zip(d, pesos)) % 11
        d.append(0 if r < 2 else 11 - r)
    return "".join(map(str, d))


def montar_blacklist(rng, g) -> tuple[list[list[str]], dict]:
    """Linhas no formato da exportação (mesmas colunas das criações) e as entidades-chave."""
    linhas, seq = [], 0
    chave = {}

    def linha(data, titular, doc, tel, pl, cid, uf, serv=None, bairro="CENTRO"):
        nonlocal seq
        seq += 1
        linhas.append([f"DEMO-BL-{seq:05d}", data, titular, doc, tel, pl, serv or rng.choice(g.SERV_AUTO),
                       bairro, cid, uf, rng.choice(g.CLIENTES)])

    celulas = []
    for k, (cid, uf) in enumerate(CELULAS):
        cel = {"cpfs": [cpf_valido_ficticio(rng) for _ in range(3)], "nomes": [g.nome(rng) for _ in range(3)],
               "tels": [g.telefone(rng, uf) for _ in range(2)], "placas": [g.placa(rng) for _ in range(2)]}
        if k == 2:                                   # uma empresa (CNPJ) na célula de Fortaleza
            cel["cpfs"][2], cel["nomes"][2] = cnpj_valido_ficticio(rng), "OFICINA FICTÍCIA DO CEARÁ"
        celulas.append(cel)
        for _ in range(10):
            i = rng.randrange(3)
            linha(f"{rng.randint(1, 28):02d}/{rng.randint(1, 9):02d}/2026 {rng.randint(0, 23):02d}:00",
                  cel["nomes"][i], cel["cpfs"][i], rng.choice(cel["tels"]), rng.choice(cel["placas"]), cid, uf)

    # Ponte: o mesmo telefone em Curitiba e em Salvador liga as duas células.
    ponte = celulas[4]["tels"][0]
    linha("12/06/2026 10:00", celulas[5]["nomes"][0], celulas[5]["cpfs"][0], ponte, celulas[5]["placas"][0], "SALVADOR", "BA")

    # Deslocamento improvável: a mesma placa em São Paulo e em Manaus no mesmo dia.
    c0 = celulas[0]
    placa_desloc = c0["placas"][0]
    linha("10/08/2026 08:00", c0["nomes"][0], c0["cpfs"][0], c0["tels"][0], placa_desloc, "SAO PAULO", "SP")
    linha("10/08/2026 19:00", c0["nomes"][1], c0["cpfs"][1], c0["tels"][1], placa_desloc, "MANAUS", "AM")

    # Hub: um telefone usado por muitos titulares em muitos municípios.
    hub = "11900007777"
    placas_hub = [g.placa(rng) for _ in range(3)]       # o hub também aparece com alguns veículos
    for cid, uf in MUNICIPIOS_HUB:
        linha(f"{rng.randint(1, 28):02d}/{rng.randint(1, 9):02d}/2026 14:00", g.nome(rng), cpf_valido_ficticio(rng),
              hub, rng.choice(placas_hub), cid, uf, serv="SOCORRO MECANICO")

    chave.update(celulas=celulas, hub=hub, ponte=ponte, placa_desloc=placa_desloc)
    return linhas, chave


def gravar_csv(pasta: Path, nome_arq: str, colunas, linhas):
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / nome_arq, "w", encoding="utf-8-sig", newline="") as f:
        f.write(";".join(colunas) + "\n")
        for ln in linhas:
            f.write(";".join(str(x).replace(";", ",") for x in ln) + "\n")


# ------------------------------------------------------------------ montagem
def gerar(meses: int = 13, linhas_por_mes: int = 1500) -> Path:
    destino = destino_seguro()
    # Antes de importar o app: o banco é o destino e o "usuário" é fixo (nunca o do Windows).
    os.environ["LCFO_DB_PATH"] = str(destino)
    for var in ("LOGNAME", "USER", "LNAME", "USERNAME"):
        os.environ[var] = AUTOR
    sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]

    import database
    import gerar_criacoes_teste as g
    import graph_engine
    from lcfo_dominio import fusao, mencoes, pivos
    from lcfo_dominio import sketch_repo as repo

    assert Path(database.DB_PATH).resolve() == destino
    rng = random.Random(SEMENTE)

    con = sqlite3.connect(destino)
    con.execute("CREATE TABLE IF NOT EXISTS demo_meta (chave TEXT PRIMARY KEY, valor TEXT)")
    con.execute("INSERT OR REPLACE INTO demo_meta VALUES ('origem', ?)", (MARCA,))
    con.commit()
    con.close()
    database.garantir_schema_db()

    with tempfile.TemporaryDirectory() as tmp:          # só o NOME do arquivo fica no banco
        pasta_bl, pasta_cr = Path(tmp) / "blacklist", Path(tmp) / "criacoes"
        linhas_bl, k = montar_blacklist(rng, g)
        gravar_csv(pasta_bl, "DEMO_BLACKLIST_FICTICIA.csv", g.COLUNAS, linhas_bl)
        database.carregar_arquivos_para_sqlite(str(pasta_bl))
        c0 = k["celulas"][0]
        g.gerar(pasta_cr, "2026-09", meses, linhas_por_mes, SEMENTE, extras_tel=(c0["tels"][0],), extras_cpf=(c0["cpfs"][0],))
        database.carregar_criacoes_diarias_para_sqlite(str(pasta_cr))
    database.cadastrar_cidade_risco("CAUCAIA", "CE", "[DEMO] município fictício em watchlist", AUTOR)
    database.semear_base_mestra_da_blacklist()

    # Casos: a célula de Santo André (com o deslocamento) e a do hub.
    _, clusters = graph_engine.carregar_redes()
    def cluster_de(node_id):
        return next(c for c in clusters if node_id in c["nodes"])
    caso_a = cluster_de(f"CPF_{c0['cpfs'][0]}")
    caso_b = cluster_de(f"TEL_{k['hub']}")
    assert caso_b["id"] != caso_a["id"]
    casos = [(caso_a, "CÉLULA FICTÍCIA DE SANTO ANDRÉ", "Em Investigação"),
             (caso_b, "CÉLULA FICTÍCIA DO TELEFONE HUB", "Monitoramento Contínuo")]
    sketches = {}
    for cl, nome, status in casos:
        database.salvar_dados_caso(cl["id"], nome, status, AUTOR, "")
        sketches[cl["id"]] = database.criar_sketch(cl["id"], "Cluster Relacional Principal",
                                                   tipo_origem="CLUSTER_OFICIAL", cluster_origem_id=cl["id"])

    sk = sketches[caso_a["id"]]
    # Entidades incluídas à mão e um vínculo manual (hipótese).
    end = repo.criar_entidade(sk, "endereco", "RUA FICTÍCIA DAS FLORES, 100",
                              campos={"cidade": "SANTO ANDRE", "uf": "SP"}, quem=AUTOR)
    tel_extra = repo.criar_entidade(sk, "telefone", "11955550001", quem=AUTOR)
    repo.criar_vinculo(sk, tel_extra, end, rotulo="mesmo endereço", situacao="hipotese",
                       observacao="anotação fictícia de demonstração", quem=AUTOR)
    # Lixeira: uma entidade digitada errado, removida com motivo.
    errada = repo.criar_entidade(sk, "telefone", "11955550099", quem=AUTOR)
    repo.remover(sk, [errada], motivo="erro de digitação", quem=AUTOR)
    # Fusão: três placas quase iguais (digitação), fundidas na primeira.
    p1 = repo.criar_entidade(sk, "placa", "FIC1A23", quem=AUTOR)
    p2 = repo.criar_entidade(sk, "placa", "FIC1A24", campos={"modelo": "MODELO FICTÍCIO"}, quem=AUTOR)
    p3 = repo.criar_entidade(sk, "placa", "FCI1A23", quem=AUTOR)
    repo.criar_vinculo(sk, p2, tel_extra, rotulo="condutor", quem=AUTOR)
    fusao.fundir(sk, p1, [p2, p3], quem=AUTOR)
    # Pivô executado sobre um CPF oficial da célula.
    pivos.executar(sk, "vinculos_diretos", [{"node_id": f"CPF_{c0['cpfs'][0]}", "tipo": "cpf", "campos": {}}],
                   {"profundidade": 1}, quem=AUTOR)
    repo.salvar_posicoes(sk, "organico", {end: {"x": 220.0, "y": -140.0}, tel_extra: {"x": 320.0, "y": -60.0}}, quem=AUTOR)

    # Parecer com menções (entidade, município e sketch).
    texto = ("<p>Parecer de DEMONSTRAÇÃO, com dados fictícios. O titular "
             f"{mencoes.mencao_html('CPF_' + c0['cpfs'][0])} usa o telefone {mencoes.mencao_html('TEL_' + c0['tels'][0])} "
             f"e aparece em {mencoes.mencao_html('MUN_3547809', 'Santo André/SP')}. "
             f"Detalhes no sketch {mencoes.mencao_html('SKT_' + sk, 'Cluster Relacional Principal')}.</p>")
    id_parecer = database.registrar_parecer(caso_a["id"], "Parecer inicial (FICTÍCIO)", AUTOR, "Em Investigação", texto)
    mencoes.reconstruir_retrolinks(id_parecer, texto)
    return destino


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--meses", type=int, default=13, help="meses de criações diárias (padrão: 13)")
    ap.add_argument("--linhas-por-mes", type=int, default=1500, help="volume aproximado por mês (padrão: 1500)")
    a = ap.parse_args()
    try:
        destino = gerar(a.meses, a.linhas_por_mes)
    except Recusado as e:
        print(e)
        sys.exit(2)
    print(f"Banco de demonstração gerado: {destino.name} (dados 100% fictícios).")


if __name__ == "__main__":
    main()
