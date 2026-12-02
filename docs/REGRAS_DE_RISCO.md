# Regras de risco

Como o app calcula alertas, scores e sinais de risco. Nenhuma regra foi alterada para escrever este
documento. Antes de mudar qualquer cálculo de risco, leia este arquivo e
`docs/MODALIDADES_E_SERVICOS.md`, e atualize os dois no mesmo commit.

Marcação usada:
- **[CONFIRMADO]**: lido no código ou comprovado por teste.
- **[HIPÓTESE]**: possibilidade plausível que o código permite, mas que não foi comprovada nos dados.

## Mapa das regras

| Regra | Onde | Base de dados | Usada em |
|---|---|---|---|
| Radar territorial (5 alertas) | `anomalias_engine.py` (`calcular_anomalias_macro_cached`) e, mês a mês, `territorio_engine.py` (`calcular_alertas_por_mes`) | Criações diárias | Centro de Comando: mapa, ranking, linha do tempo |
| Funil da praça | `anomalias_engine.py` (`extrair_top_infratores_municipio`) e `lcfo_ui/telas/centro_comando.py` | Criações diárias | Painel do município, autuação |
| Score de caso (0 a 100) | `correlation_engine.py` (`calcular_score_caso`) | Blacklist (triagem) ou dados da Mesa | Casos (fila priorizada), Mesa do Caso |
| Células (clusters) | `graph_engine.py` | Blacklist | Casos, grafo |
| Deslocamento improvável | `territorio_engine.py` (`detectar_deslocamentos_improvaveis`) | Ocorrências do caso | Mapa do caso (arcos), pivô "deslocamentos" |
| Hub nos pivôs | `lcfo_dominio/pivos.py` (`_eh_hub`) | Criações e Blacklist | Expansão por pivô |
| Sugestão de duplicatas | `lcfo_dominio/fusao.py` (`sugerir_duplicatas`) | Entidades do sketch | Fusão (só sugere) |

## 1. Radar territorial

**O que detecta.** Municípios cujo volume de assistências no mês foge do próprio padrão: alta geral,
alta em pet, alta em residencial, uso intenso sem histórico, ou município sob vigilância.

**Entrada.** [CONFIRMADO] Tabela `criacoes_diarias`, colunas `cidade`, `uf`, `data` e `servico`,
somadas por município e mês (as várias grafias de um município são somadas sob o nome oficial). Ficam
de fora:
- linhas sem data ou sem cidade;
- cidade com "NAO ... LOCALIZ" ou "INFORMATIV";
- serviço com "INFORMATIV" ou "CONSULTA".

**Como calcula.** [CONFIRMADO]
- **Mês avaliado:** o último mês presente nos dados. **Histórico:** os meses anteriores em que o
  município teve acionamento.
- **Média:** média dos meses com acionamento. Meses sem nenhum acionamento não entram como zero.
- **Razão:** volume do mês ÷ média, com uma casa decimal. Média zero vira 0,4 na divisão.
- Pet e residencial são contados por trechos do nome do serviço (ver `docs/MODALIDADES_E_SERVICOS.md`).

| Alerta (bit) | Critério atual |
|---|---|
| Explosão de Volume Macro (1) | volume ≥ 15 **e** meses de histórico ≥ 3 **e** (razão ≥ 3,0 **ou** média ≤ 3,0) |
| Pico sem Histórico Prévio (16) | volume ≥ 15 **e** meses de histórico < 3 |
| Anomalia em Serviços Pet (2) | pet ≥ 6 **e** (razão pet ≥ 3,0 **ou** média pet ≤ 1,0) |
| Salto em Serviços Residenciais (4) | residencial ≥ 12 **e** (razão residencial ≥ 2,5 **ou** média residencial ≤ 2,0) |
| Município em Watchlist de Risco (8) | município na watchlist **e** volume ≥ 5 |

**Exemplo do "Pico sem Histórico Prévio".** É o caso de **uso intenso em município sem histórico
prévio**: um município que quase não aparecia (menos de 3 meses com acionamento) e de repente tem 15
ou mais assistências no mês.

**Onde ficam os parâmetros.** [CONFIRMADO] Os números estão **espalhados e duplicados**:
- os limites do radar estão em `anomalias_engine.py` (`calcular_anomalias_macro_cached`) **e**, iguais,
  em `territorio_engine.py` (`calcular_alertas_por_mes`, a linha do tempo do mapa);
- os trechos de pet e residencial estão na consulta `_SQL_AGREGADO_MENSAL` e em `_TRECHOS_PET` e
  `_TRECHOS_RESID` (`anomalias_engine.py`);
- os rótulos e bits estão em `ALERTAS` (`territorio_engine.py`);
- a cor da severidade está em `componente_mapa/cores.js` (`severidade`): conta quantos alertas o
  município tem, a explosão de volume pesa dobrado, e o máximo é 3.

**Interpretação.** O alerta é um convite para olhar o município, não uma acusação. A severidade cresce
com o número de alertas simultâneos.

**Falsos positivos e negativos:**
- [CONFIRMADO] O mês avaliado é o **último mês presente nos dados**. Uma única linha com data no
  futuro faz o radar avaliar esse mês, quase vazio, e os alertas do mês real somem (falso negativo
  geral).
- [CONFIRMADO] Nos primeiros meses de uma base, ou de um município novo na base, **todo** município com
  15 ou mais acionamentos vira "Pico sem Histórico Prévio" (falso positivo).
- [CONFIRMADO] A média ignora meses sem acionamento. Um município com uso esporádico tem média mais
  alta do que a real, e a razão fica menor (possível falso negativo).
- [CONFIRMADO] Os trechos de serviço comparam texto sem tirar acentos: "ELÉTRICA" ou "HIDRÁULICO" não
  contêm "ELETRIC" ou "HIDRAUL" (falso negativo). [HIPÓTESE] Se isso ocorre depende de como os nomes
  chegam nas planilhas; `tools/listar_servicos.py` mostra.
- [HIPÓTESE] "PET" é procurado em qualquer parte do nome do serviço; um serviço que contenha essas
  letras sem ser pet seria contado como pet (falso positivo).
- [CONFIRMADO] Na ingestão, se a planilha não tiver coluna de cidade ou de UF, a linha recebe a cidade
  e a UF padrão do código (`lcfo_dominio/ingestao.py`, função `sanear`), o que infla o volume desse
  município (falso positivo).
- [CONFIRMADO] Nas três regras com "ou média ≤ …", essa segunda condição nunca muda o resultado: com o
  volume mínimo exigido e uma média tão baixa, a razão já passa do limite. Não é erro; só não
  acrescenta nada.
- [HIPÓTESE] Os limites absolutos (15, 6, 12, 5) não consideram população: em municípios muito
  pequenos, poucas assistências já disparam; em capitais, só a razão costuma disparar.

**Testes que cobrem:** [CONFIRMADO]
- `tests/test_gerador_criacoes.py`: cada cenário plantado dispara o alerta certo e nenhum outro
  município alerta (inclui o pico sem histórico);
- `tests/test_territorio.py`: o último mês da linha do tempo é idêntico ao radar;
- `tests/test_radar_grafias.py`: as grafias são somadas;
- `tests/test_centro_comando.py`: o fluxo da tela e as pílulas de filtro.

## 2. Funil da praça

**O que faz.** Ao clicar num município, mostra quem mais aparece ali (CPF com titular, telefone,
placa) e separa as ocorrências por modalidade antes de autuar.

**Como calcula.** [CONFIRMADO]
- Usa **todas** as ocorrências do município em `criacoes_diarias`, de todos os meses (não só o mês do
  alerta), fora informativos e consultas.
- Mostra os 10 primeiros de cada tipo.
- Marca as entidades já conhecidas na Blacklist e na Base Mestra.
- **Pré-seleção de modalidades:** auto/guincho vem marcada se houver explosão ou pico; pet e
  residencial, se houver o alerta próprio; se nenhuma estiver em alerta (por exemplo, só watchlist),
  todas vêm marcadas.

**Riscos:**
- [HIPÓTESE] Por usar o histórico inteiro, o topo pode trazer usuários antigos e frequentes que nada
  têm a ver com o pico do mês.
- [CONFIRMADO] O serviço que não é pet nem residencial cai em auto/guincho (ver
  `docs/MODALIDADES_E_SERVICOS.md`).

**Testes:** [CONFIRMADO] `tests/test_centro_comando.py` (autuação por modalidade) e
`tests/test_gerador_criacoes.py` (a quadrilha plantada domina o funil).

## 3. Células (clusters)

**O que são.** [CONFIRMADO] Grupos de CPF, telefone e placa ligados entre si por aparecerem na mesma
assistência da Blacklist (`graph_engine.py`). Só viram célula os grupos com **3 ou mais** entidades.
O hub da célula é a entidade com mais ligações.

**Riscos:**
- [HIPÓTESE] Um telefone muito usado (central de atendimento, número de empresa) pode juntar células
  sem relação numa só.
- [CONFIRMADO] Grupos com duas entidades não aparecem como célula.

## 4. Score de caso (0 a 100)

**O que mede.** A prioridade de investigação de uma célula ou de um caso, somando seis pilares.

**Entrada.** [CONFIRMADO]
- **Na fila de Casos (triagem):** as assistências da Blacklist das entidades da célula, só para as
  **100 maiores células**.
- **Na Mesa do Caso:** os dados do caso aberto, com o grafo.

| Pilar (teto) | Critério atual [CONFIRMADO] |
|---|---|
| Relacional (25) | placas ÷ CPFs ≥ 3,0: +12 (≥ 1,8: +6); CPFs ÷ telefones ≥ 2,5: +13 (≥ 1,5: +7) |
| Velocidade (25) | 4+ acionamentos em até 7 dias: +15; senão, ≥ 0,5 por dia: +10 (≥ 0,2: +5). Último acionamento há até 15 dias: +10 (até 45: +5). Sem datas válidas: +2 |
| Reincidência residencial (20) | mesmo CPF e mesmo serviço residencial 3 vezes em até 60 dias: 10 pontos (15 se 4+ vezes), reduzidos para 60% se o último foi há mais de 60 dias e para 25% se há mais de 180 |
| Geográfico (25) | 5+ cidades: +10 (3+: +5); alguma cidade na watchlist: +12; "incompatibilidade física" (mesma placa ou telefone em intervalo de até 24 h com ≥ 350 km ou mais de 120 km/h): +15 |
| Topológico (25) | hub com ≥ 50% das ligações: +12 (≥ 30%: +6); intermediação máxima ≥ 0,35: +13 (≥ 0,15: +7). Sem grafo: +5 fixos |
| Transversalidade (20) | 3+ seguradoras com períodos a até 90 dias um do outro: 20; 2 seguradoras: 12 |

- **Total:** soma dos pilares, limitada a 100.
- **Níveis:** CRÍTICO ≥ 75, ALTO ≥ 50, MÉDIO ≥ 25, BAIXO abaixo disso.
- **Fila de casos:** ordenada por score e depois por tamanho.
- **Parâmetros:** todos em `correlation_engine.py`, um bloco por pilar (funções `_analisar_*`). Os
  níveis ficam em `calcular_score_caso`.

**Falsos positivos e negativos:**
- [CONFIRMADO] As datas são gravadas só com o dia, sem hora. Com isso, a "incompatibilidade física"
  **não vê pares no mesmo dia** (intervalo zero é ignorado) e, de um dia para o outro, dispara a partir
  de 350 km. Ela não segue o critério do mapa do caso (seção 5).
- [CONFIRMADO] Na triagem não há grafo: o pilar topológico vale sempre 5 pontos, e o score da fila
  pode diferir do score visto na Mesa.
- [CONFIRMADO] A recência usa a data de hoje: o score de um caso cai com o tempo sem que nada mude nos
  dados. Uma data no futuro conta como "recente".
- [CONFIRMADO] O padrão de serviço residencial do score inclui TELHAD, LINHA BRANCA, VIDRAC e RESIDENC,
  que o radar não usa: as duas regras não contam "residencial" do mesmo jeito.
- [HIPÓTESE] Frotas, locadoras e oficinas (CNPJ com muitas placas) pontuam alto no pilar relacional.
- [HIPÓTESE] Um cliente legítimo com contratos em duas seguradoras (por exemplo, carro e casa) pontua
  no pilar de transversalidade.
- [CONFIRMADO] Células fora das 100 maiores não recebem score: na fila aparecem com 0 e nível BAIXO,
  mesmo que tenham sinais fortes (falso negativo na priorização).

**Testes:** [CONFIRMADO] Só `tests/test_caches_mesa.py`, que confere que o score em cache é igual ao
calculado direto. **Não há teste das regras de cada pilar.**

## 5. Deslocamento improvável

**O que detecta.** A mesma placa ou o mesmo telefone em municípios distantes num intervalo curto.

**Como calcula.** [CONFIRMADO] (`territorio_engine.py`)
- Distância entre as coordenadas dos municípios (não do endereço).
- No **mesmo dia**, a partir de **300 km** (`KM_MESMO_DIA`).
- Até **1 dia** depois (`JANELA_DIAS`), a partir de **600 km** (`KM_JANELA`).
- Linhas sem código IBGE ou sem coordenada ficam fora da verificação, e o app avisa quantas.

**Interpretação.** "Improvável", não "impossível": a base não tem hora. É um indício para checar.

**Riscos:**
- [HIPÓTESE] Telefone compartilhado de forma legítima (empresa, central) ou cidade digitada errada
  geram arcos falsos.
- [CONFIRMADO] Por usar só o município, deslocamentos curtos e rápidos não aparecem.

**Testes:** [CONFIRMADO] `tests/test_territorio.py` (deslocamento improvável; sem coordenada vira
aviso) e `tests/test_pivos.py` (pivô de deslocamentos).

## 6. Hub nos pivôs

**O que faz.** [CONFIRMADO] Ao expandir a rede por pivô, uma entidade presente em muitos municípios
é sinalizada como hub e não é expandida, a menos que o analista confirme (`lcfo_dominio/pivos.py`).
- **Critério:** municípios ≥ maior valor entre **15** (`HUB_MIN_MUNICIPIOS`) e **5 ×** a mediana da
  fronteira (`HUB_FATOR_MEDIANA`).
- **Outros limites:** profundidade máxima 3 (`PROFUNDIDADE_MAX`), limite padrão de 500 nós
  (`LIMITE_NOS_PADRAO`) e confirmação acima de 500 (`TETO_CONFIRMACAO`).

**Risco:** [HIPÓTESE] Um hub verdadeiro de fraude também fica sem expansão até o analista pedir.

**Testes:** [CONFIRMADO] `tests/test_pivos.py` (hub sinalizado e não expandido).

## 7. Sugestão de duplicatas (apoio à fusão)

[CONFIRMADO] `lcfo_dominio/fusao.py` sugere pares para revisão:
- placas, telefones ou CPFs que diferem por uma troca de dígito;
- nomes parecidos (semelhança ≥ 0,88, parâmetro `limiar`).

Nunca funde sozinha. Testes em `tests/test_fusao.py`.

## Como calibrar

1. **Antes de mexer:**
   - rode a suíte com o banco de demonstração (`$env:LCFO_DEMO = "1"` e depois `python -m pytest`);
   - na base real, numa máquina autorizada, anote quantos municípios alertam por tipo e quais casos
     estão no topo da fila. Guarde só contagens, sem identificadores.
2. **Onde mexer para reduzir falsos positivos:**
   - **Radar:** os limites da tabela da seção 1, **nos dois lugares**
     (`anomalias_engine.py` e `territorio_engine.py`), e os trechos de serviço
     (`docs/MODALIDADES_E_SERVICOS.md`).
   - **Score:** os limites e pontos de cada pilar em `correlation_engine.py`, e os níveis em
     `calcular_score_caso`.
   - **Deslocamento:** `KM_MESMO_DIA`, `KM_JANELA` e `JANELA_DIAS` em `territorio_engine.py`.
   - **Hub:** `HUB_MIN_MUNICIPIOS` e `HUB_FATOR_MEDIANA` em `lcfo_dominio/pivos.py`.
3. **O que os testes protegem:**
   - `tests/test_gerador_criacoes.py` exige que cada cenário plantado continue alertando e que nenhum
     outro município alerte; uma mudança que esconda um cenário ou crie alerta novo quebra o teste;
   - `tests/test_territorio.py` exige que a linha do tempo e o radar continuem idênticos no último
     mês, então mudar só um dos dois lugares quebra o teste;
   - o score **não tem teste de regra**: antes de calibrar, vale criar testes com casos fictícios para
     cada pilar.
4. **Depois de mexer:** rode a suíte de novo, compare as contagens com as de antes, atualize este
   documento e registre a decisão (o que mudou e por quê) em `docs/DECISOES.md`.
