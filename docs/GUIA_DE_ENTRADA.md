# Guia de entrada

Para quem vai assumir o LCFO. Leia este guia, depois `docs/DECISOES.md` e `docs/LCFO_CONTEXTO_GERAL.md`.
O que vem pela frente está em `docs/ROADMAP.md`.

## 1. Ambiente

- **Python 3.12 ou mais novo.**
- **Pacotes do app:** `python -m pip install -r requirements.txt` (nicegui, pandas, numpy, networkx,
  openpyxl e Pillow, com as versões fixadas).
- **Pacotes de teste:** `python -m pip install -r requirements-dev.txt` (pytest, pytest-asyncio e
  Playwright). Para o teste de navegador, depois: `python -m playwright install chromium`. Sem o
  Chromium, `tests/test_grafo_navegador.py` é pulado.
- **Rodar o app:** `python app_nicegui.py`. Ele sobe na porta 8501 e abre o navegador sozinho (se não
  abrir, acesse http://localhost:8501); Ctrl+C no terminal o encerra. Passo a passo no `README.md`.
- **Console do Windows (cp1252):** símbolos como ✓ quebram a saída de scripts Python. Antes de rodar,
  `$env:PYTHONIOENCODING = "utf-8"` evita o problema.
- **Banco:** use o banco de demonstração, com dados 100% fictícios: `python tools/gerar_banco_demo.py`
  grava o arquivo na pasta demo/ (ignorada pelo Git). Para o app, aponte a variável LCFO_DB_PATH para
  ele (PowerShell: `$env:LCFO_DB_PATH = "demo\banco_demo.db"`). O banco real (banco_fraudes.db, ao lado
  do `database.py`) tem dados pessoais e fica só nas máquinas autorizadas. Sem banco nenhum, o app cria
  um banco vazio na primeira execução.
- **Testes:** `python -m pytest` roda a suíte completa (leva alguns minutos). Durante o trabalho,
  `python -m pytest tests/test_<nome>.py -x -q`. Os testes trabalham numa cópia do banco, numa pasta
  temporária (`tests/conftest.py`). Com `$env:LCFO_DEMO = "1"`, a cópia vem do banco de demonstração;
  sem banco, os testes que dependem de dados são pulados, **inclusive o teste de fumaça inteiro**.

## 2. Mapa das pastas

| Pasta ou arquivo | Camada | O que tem |
|---|---|---|
| `lcfo_dominio/` | Domínio | Regras sem interface: tipos de entidade, sketch, fusão, pivôs, ingestão, menções, tipos customizados e o esquema do banco. Não importa NiceGUI. |
| `lcfo_ui/` | Interface | NiceGUI: página, sessão, serviços (`lcfo_ui/servicos.py`), diálogos e as telas em `lcfo_ui/telas/`. Detalhes em `lcfo_ui/README_ARQUITETURA.md`. |
| `componente_grafo/` | Navegador | O grafo (vis-network em Canvas) dentro de um iframe. |
| `componente_mapa/` | Navegador | O mapa territorial em Canvas 2D dentro de um iframe, com a malha do IBGE. |
| `database.py` | Dados | Conexão SQLite, ingestão das planilhas, consultas e correção de datas. |
| `graph_engine.py`, `anomalias_engine.py`, `territorio_engine.py`, `correlation_engine.py`, `enrich_engine.py`, `exif_engine.py`, `utils.py` | Motores | Cálculo de redes, radar de anomalias, mapa, correlações e saneamento. |
| `tools/` | Apoio | Ferramentas rodadas à mão: `tools/gerar_banco_demo.py` (banco de demonstração fictício), `tools/listar_servicos.py` (nomes de serviço com contagem e modalidade, só leitura), verificar assets, gerar malha, gerar criações de teste. |
| `lib/` | Terceiros | Manifesto dos arquivos vendorizados e bibliotecas legadas. |
| `tests/` | Testes | pytest, mais um teste de navegador com Playwright. |

O que é legado está em `docs/CODIGO_LEGADO.md`.

## 3. Regras que não podem ser quebradas

- **Zero-CDN, com plano B:** o app não busca nada na internet. A única exceção é o vis-network, que
  tenta o arquivo local e só depois a CDN fixada na mesma versão. Detalhes em
  `docs/LCFO_CONTEXTO_GERAL.md` (seção 6); guarda em `tests/test_zero_cdn.py`.
- **Banco real fora do Git:** nunca commitar banco, planilha, backup, log ou payload. O
  `.gitignore` cobre esses arquivos; confira antes de cada push.
- **`database.py` não muda de lugar:** o caminho do banco é calculado a partir dele.
- **Ingestão:** toda planilha passa por `sanear` em `lcfo_dominio/ingestao.py`. Datas ISO
  (ano-mês-dia) nunca são lidas com "dia primeiro": foi esse erro que inverteu dia e mês numa
  ingestão antiga. A correção é feita em duas etapas (Simular, com relatório e backup → Aplicar);
  `diagnostico_datas.py` e `tools/verificar_servico.py` diagnosticam sem alterar nada.
- **Dado oficial é imutável, remoção é lógica, fusão é manual e toda escrita registra evento:** ver
  `docs/DECISOES.md`.
- **O iframe nunca grava no banco:** ele pede ao Python, que grava e responde.

## 4. Pontos frágeis conhecidos

- **`componente_grafo/index.html`** é o maior arquivo do projeto: todo o JavaScript do grafo num só
  HTML, inclusive o Web Worker embutido. Mudanças nele pedem cuidado e conferência no navegador.
- **Interações do grafo sem teste de navegador:** o teste automático só confere que o grafo carrega.
  Quick-add, vínculo manual, posições e filtros dependem de conferência manual.
- **Funções longas:** `_montar_cockpit` em `lcfo_ui/telas/centro_comando.py`, `criar_sidebar` e
  `sidebar_container` em `lcfo_ui/sidebar.py`, `render` em `lcfo_ui/telas/mesa.py` e
  `garantir_schema_db` em `database.py`.
- **`database.py` grande:** mistura conexão, ingestão antiga, consultas e correção de datas.
- **Dois caminhos de ingestão:** o diálogo rápido (`lcfo_ui/dialogos.py`, sem prévia) e a tela
  Ingestão (com prévia). Os dois passam por `sanear`.
- **Conflito entre abas:** duas abas no mesmo sketch podem sobrescrever o trabalho uma da outra sem aviso.
- **Cache do navegador:** os arquivos dos componentes podem ficar guardados por até uma hora; depois
  de atualizar arquivos, recarregue com Ctrl+F5.
- **Arquivo local do vis-network:** em algumas máquinas, ele pode chegar alterado ao navegador, mesmo
  íntegro no disco (provavelmente antivírus ou proxy). O grafo usa então a CDN fixada, se houver
  internet, ou mostra o aviso. Para diagnosticar, abra o endereço do arquivo no navegador e compare com
  o disco; ver `docs/ROADMAP.md`.
- **Pendências da especificação Flowsint:** lista em `docs/ESTADO_ESPECIFICACAO.md`;
  o texto completo está em `docs/LCFO_especificacao_flowsint.pdf`.

## 5. Atalhos de teclado

| Onde | Atalho | O que faz |
|---|---|---|
| Qualquer tela | Ctrl+J | Busca global (casos, entidades, municípios e comandos) |
| Qualquer tela | Ctrl+B | Mostra ou esconde o painel lateral |
| Mesa do Caso | Ctrl+L | Mostra ou esconde as notas da mesa |
| Grafo | N (ou duplo clique no fundo) | Incluir uma entidade; Tab alterna o tipo, Enter confirma, Esc cancela |
| Grafo | Ctrl+V | Colar uma lista de entidades, com detecção do tipo |
| Grafo | Alt+arrastar de um nó a outro | Criar um vínculo; Enter grava, Esc descarta |
| Grafo | S (segurar) | Seleção por área enquanto a tecla estiver pressionada |
| Grafo | Ctrl+A | Selecionar tudo o que está visível |
| Grafo | Shift+clique | Acrescentar ou tirar um nó da seleção |
| Grafo | Delete | Pedir a remoção da seleção (ou do nó aberto), com motivo; vai para a lixeira |
| Mapa | / | Buscar estado ou município |
| Mapa | + e - | Aproximar e afastar |
| Mapa | Esc | Fechar a busca ou subir um nível |

## 6. Tags locais

As tags do projeto ficam só na máquina do dono do projeto: **quem clona do GitHub não as recebe**
(`git tag -l` mostra as que você tem). A tag `trabalho` nunca vai ao GitHub; as demais só se o dono
pedir.

| Tag | Marca | Commit (mensagem) |
|---|---|---|
| `trabalho` | Último ponto copiado para uma máquina atualizada sem Git | Muda a cada cópia |
| `antes-da-limpeza` | Ponto de retorno antes de remover o código legado | "testes: anti-deriva cobre todos os documentos do projeto" |
| `pre-zero-cdn` | Estado antes da mudança Zero-CDN (vis-network vendorizado, fontes e CDNs removidas) | "Item 13 completo: tipos customizados com estados, versão, checksum e JSON" |

Com a tag: `git diff --stat antes-da-limpeza HEAD` compara, e `git show antes-da-limpeza:<caminho>`
mostra um arquivo antigo. Sem a tag, ache o commit pela mensagem e use o código dele no lugar do nome:
`git log --oneline --grep "anti-deriva cobre todos"`.

## 7. O que o app não vê

O app mostra o que está nas planilhas de assistência. O parecer de um caso consolida a análise do
analista, que também usa fontes fora do app e que não estão nas planilhas: documentos como notas
fiscais e recibos, metadados de fotos, escuta de ligações e registros de comunicação do sistema
interno da empresa.

- Em casos de **reembolso**, o analista avalia esses documentos e as ligações.
- Em serviços que **seguem normalmente**, as ligações ajudam a entender o padrão de comportamento.

Por isso um alerta ou um score alto no app não fecha um caso sozinho, e um caso pode ser confirmado com
base em evidências que o app não registra. As regras de risco que o app calcula estão em
`docs/REGRAS_DE_RISCO.md`.
