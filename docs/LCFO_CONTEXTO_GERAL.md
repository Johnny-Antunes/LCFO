# LCFO — Forensic Intelligence Cockpit
## Plataforma de inteligência e detecção de fraudes em assistências e sinistros

Documento de contexto: arquitetura real, decisões e invariantes. As instruções curtas para o
agente ficam em `CLAUDE.md`. Todo caminho citado aqui entre crases existe no repositório; o teste
`tests/test_docs_atualizados.py` falha se algum deixar de existir.

Outros documentos: `docs/GUIA_DE_ENTRADA.md` (para quem chega), `docs/DECISOES.md` (decisões e
motivos), `docs/CODIGO_LEGADO.md` (inventário do legado) e a especificação Flowsint de 13 itens,
`docs/LCFO_especificacao_flowsint.pdf`, cujo estado (feito/parcial) fica em `docs/ESTADO_ESPECIFICACAO.md`.

---

## 1. Propósito
Transformar as bases de assistências diárias e sinistros num ambiente de comando único: triagem
territorial de anomalias (visão macro) e dissecação relacional e probatória de células e quadrilhas
(visão micro).

---

## 2. Stack e princípios inegociáveis
- **Python 3.12+** (mínimo), **NiceGUI** (Socket.IO/WebSocket). O FastAPI existe só por baixo do
  NiceGUI; não há API própria. Entrada: `python app_nicegui.py` (porta 8501).
- **SQLite** em WAL. O banco (banco_fraudes.db, fora do git) é resolvido a partir de `database.py`;
  NÃO mover esse arquivo. O DDL fica em `lcfo_dominio/schema.py`, chamado por `database.py`.
- **Visualização:** Vanilla JS sobre Canvas 2D em iframes isolados: `componente_mapa/` (malha TopoJSON
  própria, `componente_mapa/data/brasil.topo.json`, gerada por `tools/gerar_malha.py` a partir das APIs
  do IBGE) e `componente_grafo/` (vis-network vendorizado, `componente_grafo/vis-network.min.js`).
- **Zero-CDN:** o app não carrega nenhum recurso externo (script, CSS, fonte, ícone, imagem,
  fetch); ícones e fontes vêm do próprio pacote NiceGUI. Única exceção: o grafo usa o arquivo local
  do vis-network e, em último caso, a CDN fixada (cdnjs, vis-network 9.1.9, a mesma versão do local).
  As ferramentas de `tools/` podem usar internet. Ver seção 6.
- **Padrão visual:** fundo `#18181A`, bordas `#2B2B2F`, vidro `backdrop-blur-md bg-[#18181A]/90`,
  destaque `#FF7300`.
- **Rolagem:** Centro de Comando e Mesa não têm rolagem de página (`h-screen overflow-hidden`).
  Ingestão, Configurações e as telas de formulário/lista (casos, watchlist, base mestra) rolam dentro
  de um contêiner interno (`overflow-y-auto`).

---

## 3. Módulos

### Domínio (sem NiceGUI) — `lcfo_dominio/`
- `lcfo_dominio/tipos.py`: tipos de entidade, normalização e ids `PREFIXO_valorCanônico`.
- `lcfo_dominio/tipos_custom.py`: tipos customizados (estados, versão, checksum, importação/exportação JSON).
- `lcfo_dominio/sketch_repo.py`: persistência do sketch (nós, arestas, eventos, lixeira).
- `lcfo_dominio/fusao.py`: fusão de entidades e desfazer (só na ordem inversa).
- `lcfo_dominio/pivos.py`: pivôs de enriquecimento (contrato tipado, execução com log e proveniência, cache, desfazer execução).
- `lcfo_dominio/ingestao.py`: saneamento de planilhas (função `sanear`), única porta de entrada de dados.
- `lcfo_dominio/mencoes.py`: menções clicáveis a entidades nos pareceres.
- `lcfo_dominio/schema.py`: DDL e migrações.
- Os itens da especificação Flowsint (`docs/LCFO_especificacao_flowsint.pdf`) vivem nestes módulos e
  nas interfaces correspondentes de `lcfo_ui/`.

### Interface — `lcfo_ui/`
- `lcfo_ui/servicos.py`: serviços de dados usados pelas telas (consultas pesadas via `run.io_bound`).
- `lcfo_ui/pagina.py`, `lcfo_ui/workspace.py`, `lcfo_ui/sidebar.py`, `lcfo_ui/navbar.py`: casca da aplicação.
- `lcfo_ui/quick_add.py` (inclusão rápida e colar com detecção), `lcfo_ui/fusao_ui.py`,
  `lcfo_ui/pivos_ui.py`, `lcfo_ui/lixeira.py`, `lcfo_ui/mencoes_ui.py`.
- `lcfo_ui/ponte_grafo.py`: protocolo de mensagens iframe↔Python do grafo.
- Telas em `lcfo_ui/telas/`: `lcfo_ui/telas/centro_comando.py`, `lcfo_ui/telas/mesa.py` (painéis em
  `lcfo_ui/telas/paineis/`), `lcfo_ui/telas/ingestao.py`, `lcfo_ui/telas/configuracoes.py`,
  `lcfo_ui/telas/casos.py`, `lcfo_ui/telas/watchlist.py`, `lcfo_ui/telas/base_mestra.py`.
- Notas de arquitetura da interface: `lcfo_ui/README_ARQUITETURA.md`.

### Motores
- `anomalias_engine.py`: radar territorial por razão sobre a média histórica do município
  (mês corrente ÷ média; não é z-score).
- `territorio_engine.py`: mapa do caso e arcos de deslocamento improvável.
- `graph_engine.py`, `correlation_engine.py`, `enrich_engine.py`, `exif_engine.py`.
- Grafo: layout e cálculos pesados rodam num Web Worker dentro de `componente_grafo/index.html`.

### Ferramentas de apoio (ativas)
- `gerar_ibge_dados.py` (gera `ibge_dados.py`) e `diagnostico_datas.py`.
- `tools/verificar_assets.py`, `tools/verificar_servico.py`, `tools/gerar_malha.py`, `tools/gerar_criacoes_teste.py`.
- `tools/gerar_banco_demo.py` (banco de demonstração 100% fictício) e `tools/listar_servicos.py` (nomes de
  serviço com contagem e modalidade, somente leitura).

---

## 4. Telas principais

### Centro de Comando (`lcfo_ui/telas/centro_comando.py`)
- Mapa em Canvas ocupando 100% do fundo; dois painéis de vidro flutuantes e retráteis.
- **Painel esquerdo:** evolução mensal, novos alertas, saíram do alerta, composição do mês.
- **Painel direito:** pílulas de filtro por categoria (repintura seletiva no Canvas; os municípios
  fora do filtro ficam em cinza neutro), ranking e estados.
- Clicar num município abre o **funil da praça**, com **triagem por modalidade** (auto/guincho, pet,
  residencial) antes de autuar, para não misturar fraudes distintas num mesmo sketch.
- No modo alerta, o município é destacado pelo contorno (sem bolhas no centroide).

### Mesa do Caso (`lcfo_ui/telas/mesa.py`)
- Splitter ocupando 100% da área útil; seletores de visualização em chips translúcidos flutuantes.
- Mapa do caso com 4 camadas: mancha, círculos/rótulos, anel temporal e **arcos de deslocamento
  improvável** (mesma placa/telefone em municípios distantes: ≥ 300 km no mesmo dia ou ≥ 600 km
  na janela; a base só tem datas, sem hora).
- Grafo: inclusão rápida, colar com detecção, fusão, pivôs, lixeira, menções e tipos customizados.

### Ingestão e Configurações
- `lcfo_ui/telas/ingestao.py`: prévia e importação de planilhas via `lcfo_dominio/ingestao.py`.
- `lcfo_ui/telas/configuracoes.py`: tipos customizados e parâmetros.

---

## 5. Invariantes forenses
1. Dado oficial (cluster/blacklist) é imutável: só pode ser isolado ou anotado.
2. Remoção pelo analista é lógica (lixeira), nunca física.
3. Ids no formato `PREFIXO_valorCanônico`; a normalização é protegida por teste golden (`tests/test_tipos.py`).
4. Fusão nunca é automática, e uma entidade oficial nunca é absorvida.
5. Toda escrita registra um evento.
6. Ingestão só passa por `sanear` em `lcfo_dominio/ingestao.py`.
7. Datas ISO nunca são lidas com dayfirst.
8. Nada pesado num handler do NiceGUI: usar `run.io_bound`.
9. Canvas: desenho via requestAnimationFrame; rótulos desenhados no canvas; gestos via CSS transform;
   coordenadas do ponteiro medidas contra `#quadro`.
10. O protocolo de mensagens iframe↔Python só muda dos dois lados ao mesmo tempo e com teste.
11. LGPD: nenhum CPF em log ou commit; bancos (*.db) e backups/ fora do git.
12. Testes nunca tocam o banco real (`tests/conftest.py` copia o banco para uma pasta temporária e
    aponta LCFO_DB_PATH para a cópia).

---

## 6. Zero-CDN e arquivos vendorizados
- `lib/MANIFESTO.json`: todo arquivo vendorizado, com versão, licença, origem e SHA-256.
- `lib/LEIAME.md`: o que está em uso, o que é legado e como atualizar.
- `tools/verificar_assets.py`: recalcula os hashes e imprime OK, DIVERGE ou AUSENTE (somente leitura,
  offline). **Rodar em cada máquina que usa o app; DIVERGE = não sobrescrever o arquivo e enviar a saída ao responsável.**
- `.gitattributes`: assets ativos marcados `-text` (bytes exatos; o repositório usa `core.autocrlf=true`).
- **Plano B do grafo:** `componente_grafo/index.html` tenta primeiro o arquivo local
  `componente_grafo/vis-network.min.js`; se `vis` não ficar definido, carrega de forma síncrona a
  mesma versão fixada na cdnjs. O aviso `#aviso-vis-ausente` só aparece se os dois falharem e mostra
  os dois endereços tentados. É a única URL externa aceita pelo guarda (lista `FALLBACK_PERMITIDO`).
- Guardas na suíte: `tests/test_zero_cdn.py`, `tests/test_assets_vendorizados.py`,
  `tests/test_html_legado.py` e `tests/test_grafo_navegador.py` (abre o grafo num Chromium headless
  sem internet; só aceita o plano B da CDN quando o arquivo local falha, simulando a resposta; pula sem
  o Playwright de `requirements-dev.txt`).

---

## 7. Testes
- Suíte completa: `python -m pytest` (leva alguns minutos). Rodar antes de concluir qualquer mudança.
- Foco durante o trabalho: `python -m pytest tests/test_<nome>.py -x -q` depois de cada alteração.
- `tests/test_fumaca.py`: fumaça das telas e pipelines. Sem banco, ele é pulado inteiro.
- Com `$env:LCFO_DEMO = "1"`, a suíte usa uma cópia do banco de demonstração (`tools/gerar_banco_demo.py`)
  e o banco real nem é aberto.
- `tests/test_docs_atualizados.py`: anti-deriva da documentação.

---

## 8. Legado (não editar, não importar)
- `appv3.py`, `grafo_component.py`, `lib/vis-9.1.2/`, `lib/tom-select/`, `lib/bindings/` e
  grafo_relacionamento_forense.html (gerado, ignorado pelo git).
- `gerar_rede.py` e `gerar_massa_dados.py`: geradores da época do Streamlit; o app não os usa.
- appv2.py aparece no histórico do projeto, mas não existe neste repositório.
- `gerar_html_grafo` e `obter_vis_js_local` em `graph_engine.py` existem só para o `appv3.py`
  (já sem CDN); numa limpeza futura saem junto com ele.

---

## 9. Histórico de decisões
- **Modularização:** o script monolítico foi quebrado em `lcfo_dominio/` (regras) e `lcfo_ui/` (telas).
- **Carga do radar:** de 112 s para menos de 1 s com rollups mensais e índices compostos.
- **Seguradora fora do grafo como nó:** virou atributo da aresta (evitava o "novelo" artificial).
- **Bug dia/mês:** correção em duas etapas (Simular, com relatório e backup → Aplicar).
- **Âncora IBGE:** grafias históricas ancoradas ao código de 7 dígitos; registros sem código IBGE
  (rodovias, bairros, nulos) seguem com aviso visível.
- **Arcos:** renomeados de "deslocamento impossível" para "deslocamento improvável" (a base não tem hora).
- **Desfazer fusão:** bloqueado fora da ordem inversa.
- **Centro de Comando:** bolhas de centroide do modo alerta removidas; destaque pelo contorno.
- **Zero-CDN:** vis-network 9.1.9 vendorizado, Google Fonts removido, fallback de CDN removido do
  grafo e do HTML legado.
- **Plano B do vis-network (dez/2026):** em algumas máquinas, o arquivo local chega alterado ao
  navegador, mesmo íntegro no disco (provavelmente antivírus ou proxy); o grafo voltou a aceitar a CDN
  fixada (mesma versão) como último recurso, com aviso explícito se ambos falharem. Ver `docs/ROADMAP.md`.
- **Referências externas incorporadas:** arestas paralelas em Bézier, LOD de rótulos, graus de
  confiança (contínua × tracejada), colar inteligente, fusão de nós e física off-thread (Web Worker).

### Travas
1. NÃO mover `database.py`.
2. NÃO reverter o Centro de Comando para uma coluna.
3. NÃO sincronizar automaticamente o clique no grafo com o foco no mapa.
4. Nunca chamar o redesenho do mapa direto em eventos de mouse; sempre requestAnimationFrame.
