# Modalidades e serviços

Como o app decide a modalidade de uma assistência (auto/guincho, pet, residencial) e onde isso é
usado. Antes de mudar a classificação, leia também `docs/REGRAS_DE_RISCO.md` e atualize os dois no
mesmo commit.

Marcação: **[CONFIRMADO]** = lido no código ou testado; **[HIPÓTESE]** = não comprovado nos dados.

## 1. De onde vem o nome do serviço

[CONFIRMADO] Na ingestão (`lcfo_dominio/ingestao.py`):
- **Coluna lida:** a coluna da planilha cujo cabeçalho normalizado seja "servico",
  "descricao_do_servico" ou "tipo_servico". Cabeçalhos que contêm "data" nunca são usados como serviço.
- **Tratamento do texto:** maiúsculas e correção de caracteres corrompidos. **Os acentos são
  mantidos**: "ELÉTRICA" continua com acento.
- **Sem coluna de serviço:** a linha recebe o serviço "ASSISTENCIA".
- **Onde fica gravado:** coluna `servico`, nas tabelas `criacoes_diarias` (Criações Diárias) e
  `assistencias` (Blacklist).

## 2. Como a modalidade é decidida

[CONFIRMADO] Função `classificar_modalidade` em `anomalias_engine.py`. O texto do serviço é comparado
em maiúsculas, por trecho, nesta ordem:

| Ordem | Modalidade | Trechos procurados (`anomalias_engine.py`) |
|---|---|---|
| 1 | pet | `_TRECHOS_PET`: PET, VETERIN |
| 2 | residencial | `_TRECHOS_RESID`: ELETRIC, ENCANAD, CHAVEIR, DESENTUP, HIDRAUL |
| 3 | auto/guincho | todo o resto |

- **Não existe a modalidade "outras".** [CONFIRMADO] Tudo o que não é pet nem residencial vira
  auto/guincho, inclusive atendimento médico, táxi e qualquer serviço novo.
- **Fora do radar.** [CONFIRMADO] Serviços com "INFORMATIV" ou "CONSULTA" no nome ficam fora do radar
  e do funil, qualquer que seja a modalidade.
- **Acentos.** [CONFIRMADO] Os trechos são comparados sem tirar acentos, então "ELÉTRICA" e
  "HIDRÁULICA" não casam com ELETRIC e HIDRAUL. [HIPÓTESE] Se esses nomes acentuados chegam nas
  planilhas, a ferramenta `tools/listar_servicos.py` mostra.
- **Trechos curtos.** [HIPÓTESE] "PET" casa com qualquer nome que contenha essas letras.

## 3. Onde a modalidade é usada

| Onde | Como | Fonte |
|---|---|---|
| Radar (Centro de Comando) | Conta pet e residencial por mês, com os **mesmos trechos**, numa consulta SQL. Um nome que case com os dois é contado nos dois. O total inclui todos os serviços, menos os de fora do radar | `_SQL_AGREGADO_MENSAL` em `anomalias_engine.py` |
| Mapa e linha do tempo | Usa as mesmas contagens. As pílulas filtram pelos alertas de pet e residencial | `territorio_engine.py`, `lcfo_ui/telas/centro_comando.py` |
| Funil da praça | Separa as ocorrências por modalidade e pré-marca as que estão em alerta antes de autuar | `classificar_modalidade` em `lcfo_ui/telas/centro_comando.py` |
| Score de caso | **Não usa a modalidade.** Tem o próprio padrão de residencial (ELETRIC, ENCANAD, CHAVEIR, DESENTUP, TELHAD, HIDRAUL, LINHA BRANCA, VIDRAC, RESIDENC) e mede a taxa de guincho (GUINCHO, REBOQUE) só como informação | `correlation_engine.py` |
| Grafo | Não usa | — |
| Ferramentas | `tools/gerar_criacoes_teste.py` gera nomes de cada modalidade; `tools/listar_servicos.py` repete as regras do app, e um teste garante que continuem iguais | `tools/` |

[CONFIRMADO] O padrão de residencial do score é diferente do radar: um serviço de telhado ou de linha
branca conta como residencial no score, mas como auto/guincho no radar e no funil.

## 4. Tabela para preencher: serviço → modalidade

Use `python tools/listar_servicos.py` (e `--base blacklist`) para listar os nomes. Preencha a
modalidade desejada; a coluna "atual" é o que o app faz hoje.

| Nome do serviço (como aparece) | Linhas | Modalidade atual | Modalidade desejada | Observação |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |

## 5. Como acrescentar uma modalidade (exemplo: assistência médica)

Os serviços médicos já chegam nas planilhas; hoje eles contam como auto/guincho (seção 2). Antes de
qualquer código:
1. Liste os nomes com `tools/listar_servicos.py` e preencha a tabela da seção 4.
2. Confira se algum nome médico contém "CONSULTA" (por exemplo, consulta médica): esses ficariam **fora
   do radar** pela regra atual.
3. Resolva a questão de LGPD: serviço de saúde pode ser **dado pessoal sensível**. A decisão é da
   empresa (ver `docs/ROADMAP.md`).

Arquivos a mudar, nesta ordem:

| Arquivo | O que muda |
|---|---|
| `anomalias_engine.py` | Novos trechos (por exemplo `_TRECHOS_MEDICO`), `MODALIDADES`, `classificar_modalidade` e, se a modalidade tiver alerta próprio, uma coluna nova em `_SQL_AGREGADO_MENSAL` e a regra no radar |
| `database.py` | Coluna nova na tabela de cache `cache_agregado_criacoes`, se houver contagem própria. Mude também `_ESQUEMA_AGREGADO` em `anomalias_engine.py` para o cache ser refeito |
| `territorio_engine.py` | A mesma regra em `calcular_alertas_por_mes`, um bit novo em `ALERTAS` e o dado no payload do mapa |
| `lcfo_ui/telas/centro_comando.py` | Pílula do alerta e pré-seleção do funil (mapa `em_alerta`) |
| `componente_mapa/` | Legenda e cor da pílula nova, se houver alerta |
| `tools/listar_servicos.py` | Os mesmos trechos (o teste de regras iguais falha se esquecer) |
| `tools/gerar_criacoes_teste.py` | Nomes da modalidade e, se houver alerta, um cenário plantado |
| `docs/REGRAS_DE_RISCO.md` e este arquivo | Regras e parâmetros novos |

Testes a rodar e atualizar:
- `tests/test_listar_servicos.py`: as regras da ferramenta iguais às do app;
- `tests/test_gerador_criacoes.py`: os cenários plantados e nenhum alerta a mais;
- `tests/test_territorio.py`: o radar e a linha do tempo idênticos;
- `tests/test_centro_comando.py`: a autuação por modalidade;
- a suíte completa com o banco de demonstração (`$env:LCFO_DEMO = "1"` e depois `python -m pytest`).

Riscos:
- [CONFIRMADO] Tirar serviços de auto/guincho muda o volume dessa modalidade no funil.
- [HIPÓTESE] Uma modalidade com alerta próprio muda os alertas e a severidade no mapa.
- [CONFIRMADO] Mudar o agregado exige refazer o cache (`_ESQUEMA_AGREGADO`), o que é lento uma vez em
  bases grandes.
- [HIPÓTESE] Trechos curtos demais (por exemplo, "MED") casam com nomes que não são médicos.
