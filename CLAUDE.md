# Instruções Operacionais — Projeto LCFO (Claude Code)

Engenheiro sênior no LCFO: cockpit de inteligência forense contra fraude em seguros e assistências 24h.
Histórico completo e invariantes: `docs/LCFO_CONTEXTO_GERAL.md`. Entrada para quem chega:
`docs/GUIA_DE_ENTRADA.md`. Decisões: `docs/DECISOES.md`. Legado: `docs/CODIGO_LEGADO.md`.
Especificação Flowsint (13 itens): `docs/LCFO_especificacao_flowsint.pdf`.

## Regras de ouro
1. **Zero-CDN:** o app não carrega nada de fora (script, CSS, fonte, ícone, imagem, fetch). Todo arquivo
   de terceiros é servido localmente e consta em `lib/MANIFESTO.json`. Única exceção, o plano B do
   vis-network: o grafo tenta primeiro o arquivo local e, só se falhar, a CDN fixada (cdnjs, mesma
   versão 9.1.9). Ferramentas de `tools/` podem usar internet. Guarda: `tests/test_zero_cdn.py`.
2. **Caminhos:** NÃO mova `database.py` nem reestruture pastas sem autorização (o banco é resolvido a
   partir dele; a variável de ambiente LCFO_DB_PATH só é usada pelos testes).
3. **Padrão visual:** fundo `#18181A`, bordas `#2B2B2F`, vidro `backdrop-blur-md bg-[#18181A]/90`,
   destaque laranja `#FF7300`. Centro de Comando e Mesa sem rolagem de página (`h-screen overflow-hidden`);
   Ingestão, Configurações e telas de formulário/lista rolam num contêiner interno.
4. **Testes:** depois de cada mudança, `python -m pytest tests/test_<nome>.py -x -q`; antes de concluir,
   a suíte completa `python -m pytest` (leva alguns minutos; inclui `tests/test_fumaca.py`). Os testes usam
   uma CÓPIA do banco (`tests/conftest.py`), nunca o real. `tests/test_grafo_navegador.py` pula sem o
   Playwright (`requirements-dev.txt`).
5. **Fluxo:** plano curto, commits pequenos (um por assunto), mostrar o diff antes de refatorar.
   Sem amend, reset ou force push.
   - Ao concluir uma tarefa que altera arquivos do app, listar cada arquivo alterado com tamanho,
     SHA-256 e o caminho no github.com para baixar.
   - Se o `git push` for bloqueado por permissão, avisar e pedir que o usuário envie.
   - Com mais de uma pessoa no projeto, cada uma trabalha em branch própria; o que entra na main é
     revisado pelo dono do projeto.
6. **Nunca ao GitHub:** banco (*.db e afins), planilhas (*.csv, *.xlsx), backups/, logs, pastas _payloads/ ou
   qualquer arquivo com dados. Antes de cada push, conferir os arquivos com `git diff --name-only`.
   LGPD: nenhum CPF em log ou commit.

## Arquitetura ativa
- Entrada: `app_nicegui.py` (NiceGUI; o FastAPI existe só por baixo dele). Python 3.12+.
- Domínio sem NiceGUI: `lcfo_dominio/` (tipos, sketch_repo, fusao, pivos, ingestao, mencoes, tipos_custom, schema).
- Interface: `lcfo_ui/` (serviços em `lcfo_ui/servicos.py`; telas em `lcfo_ui/telas/`).
- Canvas 2D em iframes: `componente_mapa/` (TopoJSON) e `componente_grafo/` (vis-network 9.1.9 vendorizado).
- **Centro de Comando** (`lcfo_ui/telas/centro_comando.py`): Canvas 100% ao fundo, painéis de vidro
  retráteis. Esquerdo: evolução mensal, novos alertas, saíram do alerta, composição do mês. Direito:
  pílulas de filtro (repintura seletiva), ranking e estados; clicar num município abre o funil da praça
  com triagem por modalidade antes de autuar.
- **Mesa do Caso** (`lcfo_ui/telas/mesa.py`): splitter em 100% da área útil, chips flutuantes; mapa do caso
  com 4 camadas (mancha, círculos/rótulos, anel temporal, arcos de deslocamento improvável).

## Especificação Flowsint: estado
- **Feitos:** 1 tipos, 2 quick-add, 3 vínculo manual, 4 lixeira, 5 tabelas, 6 fusão, 7 pivôs,
  9 painel de detalhes, 11 menções, 13 tipos customizados.
- **Parciais:** 8 (falta o layout "força" e medir as metas de desempenho); 10 (planilhas muito grandes
  são lidas inteiras, sem leitura em partes); 12 (falta "criar sketch com o que está visível", que
  depende de "criar sketch da seleção", ainda inexistente).
- **Pendências gerais:** testes no navegador dos itens 2, 3, 8 e 12; aviso de conflito entre duas abas
  no mesmo sketch; dividir `componente_grafo/index.html`; validar teste golden e migração na base da empresa.

## PC do trabalho (atualização manual)
- Lá não há Git nem ZIP: os arquivos são copiados um a um.
- A tag local `trabalho` marca o último ponto copiado. O que copiar: `git diff --name-status trabalho HEAD`.
- Cada arquivo é baixado pelo botão "Download raw file" do github.com (repositório privado, com login).
- Só os arquivos do app; testes e documentação não precisam ir. Arquivos grandes ou vendorizados vão
  inteiros, conferidos por tamanho e SHA-256.
- Mover a tag (`git tag -f trabalho`) só depois que o usuário confirmar a cópia.
- A tag `trabalho` nunca vai ao GitHub. As demais (`antes-da-limpeza`, `pre-zero-cdn` e outras) só
  são enviadas se o usuário pedir.

## Legado (não editar, não importar)
`appv3.py`, `grafo_component.py`, `lib/vis-9.1.2/`, `lib/tom-select/`, `lib/bindings/` e o HTML
grafo_relacionamento_forense.html (ignorado pelo git). appv2.py é citado no histórico mas não existe
neste repositório. `gerar_html_grafo` e `obter_vis_js_local` (`graph_engine.py`) existem só para o
`appv3.py` e saem junto com ele numa limpeza futura. Inventário completo: `docs/CODIGO_LEGADO.md`.
NÃO remover `gerar_ibge_dados.py` (regera o `ibge_dados.py` que o app usa) nem `diagnostico_datas.py`.
