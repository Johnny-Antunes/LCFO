# Instruções Operacionais — Projeto LCFO (Claude Code)

Engenheiro sênior no LCFO: cockpit de inteligência forense contra fraude em seguros e assistências 24h.
Histórico e invariantes: `docs/LCFO_CONTEXTO_GERAL.md`. Entrada: `docs/GUIA_DE_ENTRADA.md`. Decisões:
`docs/DECISOES.md`. Legado: `docs/CODIGO_LEGADO.md`. Especificação: `docs/LCFO_especificacao_flowsint.pdf`.

## Regras de ouro
1. **Zero-CDN:** o app não carrega nada de fora (script, CSS, fonte, ícone, imagem, fetch); todo arquivo de
   terceiros é local e consta em `lib/MANIFESTO.json`. Única exceção, o plano B do vis-network: o grafo tenta
   o arquivo local e, só se falhar, a CDN (cdnjs, versão fixada em `lib/MANIFESTO.json`). `tools/` pode usar
   internet. Guarda: `tests/test_zero_cdn.py`.
2. **Caminhos:** NÃO mova `database.py` nem reestruture pastas sem autorização (o banco é resolvido a partir
   dele, a menos que LCFO_DB_PATH aponte outro arquivo; o app e os testes obedecem essa variável).
3. **Padrão visual:** fundo `#18181A`, bordas `#2B2B2F`, vidro `backdrop-blur-md bg-[#18181A]/90`, destaque
   `#FF7300`. Centro de Comando e Mesa sem rolagem de página (`h-screen overflow-hidden`); Ingestão,
   Configurações e telas de formulário/lista rolam num contêiner interno.
4. **Testes:** teste focado após cada mudança; suíte completa antes de concluir (inclui `tests/test_fumaca.py`,
   que é pulado inteiro sem banco: use LCFO_DEMO=1 com `tools/gerar_banco_demo.py`).
   Sempre numa CÓPIA do banco (`tests/conftest.py`). `tests/test_grafo_navegador.py` pula sem o Playwright
   (`requirements-dev.txt`). Teste que precisa de dados pula com "banco sem dados ingeridos"; teste que grava
   no sketch apaga só o que criou; protocolo iframe↔Python muda dos dois lados e com teste.
5. **Fluxo:** plano curto, um commit por assunto, diff antes de refatorar; sem amend, reset ou force push;
   manter o autor dos commits anteriores (ver `git log`).
   - Ao concluir tarefa que altera arquivos do app: listar cada um com tamanho, SHA-256 e caminho no github.com.
   - Push: conferir `git log origin/main..HEAD` e `git diff --name-only`; tentar uma vez; se bloqueado por
     permissão, parar e pedir que o usuário envie. Se o usuário disser que envia, nem tentar.
   - Mais de uma pessoa: cada uma em branch própria; a main é revisada pelo dono do projeto.
   - Item da especificação concluído ou mudado: atualizar `docs/ESTADO_ESPECIFICACAO.md` no mesmo commit.
   - Este arquivo não registra contagens, datas nem hashes de commit.
6. **Nunca ao GitHub:** banco (*.db e afins), planilhas (*.csv, *.xlsx), backups/, logs, pastas _payloads/ ou
   qualquer arquivo com dados; conferir com `git diff --name-only` antes do push. LGPD: nenhum CPF em log ou commit.

**Nunca tocar:** o local do `database.py`; o banco real; arquivos vendorizados sem atualizar o manifesto; o dado
oficial (só isolar ou anotar); os valores dos caminhos de rede do `database.py` (nunca copiar para documentos,
commits ou mensagens); a tag `trabalho` sem confirmação do usuário.

## Comandos e armadilhas
- Testes: `python -m pytest tests/test_<nome>.py -x -q` (focado) e `python -m pytest` (completo).
- App: `python app_nicegui.py`. Assets: `python tools/verificar_assets.py`. Serviços: `python tools/listar_servicos.py`.
- Hash como o GitHub entrega: `git show HEAD:<arquivo> | sha256sum`. Com core.autocrlf=true, o hash do arquivo
  no disco difere do baixado; para "tamanho e SHA-256" vale o conteúdo do Git.
- Nunca importar `sketch_repo` ou `pivos` de dentro do `database.py` (import circular; esquema em
  `lcfo_dominio/schema.py`). pandas: itertuples renomeia colunas com "_" inicial; use o prefixo ctl_.
- Navegador guarda os arquivos dos componentes por até 1 hora (Ctrl+F5). Console cp1252: ✓ e afins quebram a saída.

## Arquitetura ativa
- `app_nicegui.py` (NiceGUI; FastAPI só por baixo), Python 3.12+. Domínio sem NiceGUI: `lcfo_dominio/`. Interface:
  `lcfo_ui/` (serviços em `lcfo_ui/servicos.py`). Canvas 2D em iframes: `componente_mapa/` e `componente_grafo/`.
- Centro de Comando: Canvas ao fundo com painéis de vidro retráteis. Mesa do Caso: splitter em tela cheia com
  grafo e mapa do caso. Antes de editar qualquer um, leia "4. Telas principais" em `docs/LCFO_CONTEXTO_GERAL.md`.
- Antes de planejar ou propor trabalho novo, leia `docs/ESTADO_ESPECIFICACAO.md` e `docs/ROADMAP.md`.
- Antes de alterar cálculo de risco ou modalidade, leia e atualize no mesmo commit `docs/REGRAS_DE_RISCO.md` e `docs/MODALIDADES_E_SERVICOS.md`.

## PC do trabalho (sem Git nem ZIP; cópia arquivo a arquivo)
A tag local `trabalho` marca o último ponto copiado (`git diff --name-status trabalho HEAD`). Baixar pelo
"Download raw file" do github.com (repositório privado, com login); só arquivos do app; grandes ou vendorizados
inteiros, conferidos por tamanho e SHA-256. Mover a tag (`git tag -f trabalho`) só após o usuário confirmar a
cópia. `trabalho` nunca vai ao GitHub; as demais tags só se o usuário pedir.

## Legado
Não editar nem importar. NÃO remover `gerar_ibge_dados.py` (regera o `ibge_dados.py` que o app usa) nem
`diagnostico_datas.py`. Antes de remover ou mexer em arquivo antigo, leia `docs/CODIGO_LEGADO.md`.

## Ao responder ao dono do projeto
Português e linguagem simples; só dizer "validado" sobre o que foi executado; separar sempre o TESTADO
AUTOMATICAMENTE do que depende de conferência visual.
