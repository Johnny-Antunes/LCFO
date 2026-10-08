"""
Correção de datas pela origem: simula, aplica com backup, não apaga nada e
corrige também as linhas promovidas/anexadas a casos.
"""

from __future__ import annotations

from pathlib import Path

import database

CAB = "NRO_ASSISTENCIA;DATA_DO_EXPEDIENTE;TITULAR;CPF_CNPJ_USUARIO;TELEFONE_TITULAR;PLACA;SERVICO;CIDADE_OCORRENCIA;ESTADO_OCORRENCIA\n"


def _csv(pasta: Path, nome: str, linhas):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_text(CAB + "".join(";".join(l) + "\n" for l in linhas), encoding="utf-8-sig")


def _datas(tabela):
    conn = database.get_db_connection()
    try:
        return {r["id_assistencia"] + "|" + r["arquivo"]: r["data"]
                for r in conn.execute(f"SELECT id_assistencia, arquivo, data FROM {tabela}")}
    finally:
        conn.close()


def _simular_bug_antigo():
    """Grava as datas como o parser antigo gravava: dia <= 12 com dia e mês trocados."""
    conn = database.get_db_connection()
    for tabela in ("assistencias", "criacoes_diarias"):
        conn.execute(f"""UPDATE {tabela} SET data = substr(data,1,5) || substr(data,9,2) || '-' || substr(data,6,2)
                         WHERE CAST(substr(data,9,2) AS INT) <= 12""")
    conn.commit()
    conn.close()


def test_simula_aplica_e_preserva(banco_temporario):
    bl, cr = banco_temporario / "bl", banco_temporario / "cr"
    _csv(bl, "BL_1.csv", [("B1", "2026-09-01 08:00:00", "X", "12345678901", "11911111111", "ABC1D23", "REBOQUE", "SANTOS", "SP"),
                          ("B2", "2026-09-20", "Y", "23456789012", "11922222222", "", "REBOQUE", "SANTOS", "SP")])
    _csv(bl, "BL_SUMIU.csv", [("B9", "2026-03-05", "Z", "98765432100", "", "", "REBOQUE", "SANTOS", "SP")])
    _csv(cr, "CR_1.csv", [("C1", "2026-08-03", "W", "34567890123", "11933333333", "", "REBOQUE", "SANTOS", "SP"),
                          ("C2", "2026-08-04", "V", "45678901234", "", "", "REBOQUE", "SANTOS", "SP"),
                          ("C2", "2026-08-07", "V", "45678901234", "", "", "GUINCHO", "SANTOS", "SP")])  # chave ambígua
    database.carregar_arquivos_para_sqlite(str(bl))
    database.carregar_criacoes_diarias_para_sqlite(str(cr))
    (bl / "BL_SUMIU.csv").unlink()                         # planilha de origem não existe mais

    conn = database.get_db_connection()                     # discoveries já promovida e anexada a um caso
    for rotulo in ("PROMOVIDO_CRIACAO", "ANEXADO_CEL-ABC123"):
        conn.execute("INSERT INTO assistencias (arquivo, id_assistencia, data, cpf, telefone, placa, servico) "
                     "VALUES (?, 'C1', '2026-08-03', '34567890123', '11933333333', '', 'REBOQUE')", (rotulo,))
    conn.commit(); conn.close()
    _simular_bug_antigo()
    antes_a, antes_c = _datas("assistencias"), _datas("criacoes_diarias")
    assert antes_a["B1|BL_1.csv"] == "2026-01-09" and antes_c["C1|CR_1.csv"] == "2026-03-08"

    sim = database.corrigir_datas_pela_origem(str(bl), str(cr), aplicar=False)
    assert sim["aplicado"] is False and sim["backup"] is None
    assert _datas("assistencias") == antes_a                 # simulação não grava nada
    assert sim["assistencias"]["corrigir"] == 1 and sim["assistencias"]["ja_corretas"] == 1
    assert sim["assistencias"]["arquivos_ausentes"] == ["BL_SUMIU.csv"]
    assert sim["criacoes_diarias"]["corrigir"] == 1 and sim["criacoes_diarias"]["ambiguas"] == 2
    assert sim["promovidas_e_anexadas"]["corrigir"] == 2

    res = database.corrigir_datas_pela_origem(str(bl), str(cr), aplicar=True)
    assert res["aplicado"] and Path(res["backup"]).exists()
    depois_a, depois_c = _datas("assistencias"), _datas("criacoes_diarias")
    assert depois_a["B1|BL_1.csv"] == "2026-09-01"
    assert depois_a["B2|BL_1.csv"] == "2026-09-20"
    assert depois_a["B9|BL_SUMIU.csv"] == antes_a["B9|BL_SUMIU.csv"]      # sem origem: intocada
    assert depois_a["C1|PROMOVIDO_CRIACAO"] == "2026-08-03"
    assert depois_a["C1|ANEXADO_CEL-ABC123"] == "2026-08-03"
    assert depois_c["C1|CR_1.csv"] == "2026-08-03"
    assert depois_c["C2|CR_1.csv"] == antes_c["C2|CR_1.csv"]              # ambígua: intocada
    assert set(depois_a) == set(antes_a) and set(depois_c) == set(antes_c)  # nada apagado

    again = database.corrigir_datas_pela_origem(str(bl), str(cr), aplicar=True)
    assert again["assistencias"]["corrigir"] == 0 and again["backup"] is None   # idempotente
