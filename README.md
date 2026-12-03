# LCFO — Forensic Intelligence Cockpit

Ferramenta interna de inteligência forense para analistas de fraude em seguros e assistências 24h.

> **Uso interno.** Não redistribuir. O banco, os backups e as planilhas contêm dados pessoais (CPF,
> telefone, placa) e nunca devem ir para o Git nem ser compartilhados (LGPD).

## O problema

Seguradoras e empresas de assistência oferecem assistência 24h (guincho, chaveiro, encanador,
atendimento veterinário, atendimento médico…). Cada acionamento registra titular, CPF ou CNPJ, telefone,
placa, serviço e município. O LCFO ajuda a procurar dois tipos de fraude: o uso indevido da assistência
(por exemplo, guincho para vários veículos, muitas assistências pet direcionadas ao mesmo prestador,
atendimentos residenciais repetidos) e o reembolso forçado (uma falta de prestador provocada para que a
assistência vire um pedido de reembolso). O ponto em comum é que toda fraude passa pela criação de uma
assistência, mesmo quando termina em reembolso. O app cruza a Blacklist (base oficial de suspeitos) com
as Criações Diárias (novas assistências). No Centro de Comando, o radar compara cada município com a
própria média histórica; no funil da praça, o analista autua. Na Mesa do Caso, investiga a rede no grafo
e no mapa e registra um parecer. O dado oficial nunca é alterado e toda ação fica registrada. Hoje o
score e os mapas se baseiam no uso de serviços; a análise de reembolsos é uma evolução planejada. A
análise completa de um caso usa fontes que o app não vê (ver o guia).

## O que o LCFO faz hoje

- **Centro de Comando:** mapa do Brasil com o radar de anomalias por município (volume acima da média
  histórica). Clicar num município abre o funil da praça, com triagem por modalidade antes de autuar.
  O mapa pode ser baixado em PNG.
- **Mesa do Caso:** grafo de vínculos e mapa do caso. No grafo: incluir entidades na hora, criar
  vínculos à mão, fundir duplicatas, expandir a rede por pivôs e remover com lixeira e restauração.
- **Casos e pareceres:** pareceres técnicos com menções clicáveis a entidades e municípios.
- **Base Mestra** (entidades monitoradas) e **Watchlist** (municípios de alto risco).
- **Ingestão** de planilhas com prévia antes de gravar, e **Configurações** para tipos de entidade
  customizados.
- **Busca global** com Ctrl+J.

Alguns itens da especificação ainda estão parciais; a lista fica em `docs/ESTADO_ESPECIFICACAO.md`.

## Requisitos

- Windows e Python 3.12 ou mais novo.
- Pacotes: `requirements.txt` (app) e, para os testes, `requirements-dev.txt`.
- Funciona sem internet. A única exceção é o grafo, que usa a internet como plano B se o arquivo
  local da biblioteca do grafo falhar.

## Como rodar

Comandos para o PowerShell, na pasta do projeto. Em máquinas já configuradas, pule os passos 1 a 3.

1. **Obter o código:** clone o repositório do GitHub (é privado; o acesso é dado pelo dono do projeto).
2. **Ambiente virtual:** `python -m venv .venv` e, para ativar, `.venv\Scripts\Activate.ps1`
   (no Prompt de Comando: `.venv\Scripts\activate.bat`). A pasta .venv/ é ignorada pelo Git.
   Se o PowerShell bloquear o script, rode antes
   `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` (vale só para aquela janela).
3. **Instalar:** `python -m pip install -r requirements.txt` (e, para os testes,
   `python -m pip install -r requirements-dev.txt`).
4. **Banco de demonstração** (só para desenvolvimento; não use em máquinas com o banco real):
   `python tools/gerar_banco_demo.py` e `$env:LCFO_DB_PATH = "demo\banco_demo.db"`
   (veja "Banco e backups").
5. **Abrir o app:** `python app_nicegui.py`. Ele sobe na porta 8501 e abre o navegador sozinho; se não
   abrir, acesse http://localhost:8501.
6. **Encerrar:** Ctrl+C no terminal onde o app está rodando.

## Banco e backups

- O banco real é um arquivo SQLite chamado banco_fraudes.db, na mesma pasta do `database.py`. Ele tem
  dados pessoais e fica só nas máquinas autorizadas; não é entregue a quem chega ao projeto.
- **Para desenvolver, use o banco de demonstração**, com dados 100% fictícios:
  `python tools/gerar_banco_demo.py` grava o arquivo na pasta demo/ (ignorada pelo Git).
  - Para abrir o app com ele (PowerShell): `$env:LCFO_DB_PATH = "demo\banco_demo.db"` e depois
    `python app_nicegui.py`.
  - Para os testes: `$env:LCFO_DEMO = "1"` e depois `python -m pytest`.
- Sem banco nenhum, o app cria um banco vazio (banco_fraudes.db) na primeira execução e abre sem dados.
- Cópias de segurança automáticas (antes de migrações e correções) ficam na pasta backups/, ao lado
  do banco.

## Pastas principais

| Pasta | Conteúdo |
|---|---|
| `lcfo_dominio/` | Regras do negócio (tipos de entidade, sketch, fusão, pivôs, ingestão) |
| `lcfo_ui/` | Telas e componentes da interface |
| `componente_grafo/` | O grafo, que roda no navegador |
| `componente_mapa/` | O mapa territorial, que roda no navegador |
| `tools/` | Ferramentas de apoio rodadas à mão, entre elas `tools/gerar_banco_demo.py` (banco de demonstração fictício) e `tools/listar_servicos.py` (nomes de serviço com contagem e modalidade, só leitura) |
| `tests/` | Testes automáticos |
| `docs/` | Documentação |

## Glossário

| Termo | Significado |
|---|---|
| Autuar | Abrir um caso a partir de um alerta |
| Batismo | Dar um nome ao caso; os filtros "Nomeados" e "Não Batizados" separam casos com e sem nome |
| Blacklist | Base oficial de CPF, telefone e placa suspeitos; dela saem as células |
| Célula | Grupo de entidades (CPF, telefone, placa) ligadas entre si na Blacklist; cada célula pode virar um caso |
| Cluster | O mesmo que célula (nome usado no código) |
| Criações diárias | Planilha diária de novas assistências; o radar calcula sobre ela, e ela é cruzada com a Blacklist para achar entidades já conhecidas |
| Flowsint | Ferramenta de investigação em grafo, de outro projeto; a análise dela inspirou a especificação de 13 itens |
| Funil (da praça) | Painel do município com as entidades que mais se repetem e a triagem por modalidade antes de autuar |
| Fusão | Junção de duas entidades duplicadas, sempre por decisão do analista |
| Hub | Entidade ligada a muitas outras; não é expandida por padrão |
| Isolar | Esconder do sketch uma entidade oficial, sem apagá-la |
| Lixeira | Onde fica o que foi removido do sketch, com motivo; pode ser restaurado |
| Modalidade | Frente de serviço: auto/guincho, pet ou residencial |
| Parecer | Texto técnico do caso |
| Pivô | Expansão da rede a partir de uma entidade; cada execução fica registrada e pode ser desfeita |
| Praça | Município |
| Quadrilha | Nome da operação ou quadrilha que o analista associa a um caso ou a uma entidade monitorada |
| Radar | Compara o volume do mês de cada município com a média histórica dele e marca alertas |
| Rail | Barra fixa de ícones à esquerda, com as telas principais |
| Sketch | O grafo de trabalho dentro de um caso |
| Teste golden | Teste que confere que a normalização de CPF, telefone e placa não muda nenhum valor já gravado no banco |
| Watchlist | Municípios de alto risco cadastrados pelo analista; aparecem em alerta no radar |

## Limitações conhecidas

- Um usuário por vez: multiusuário está fora do escopo.
- Duas abas abertas no mesmo sketch podem sobrescrever o trabalho uma da outra sem aviso.
- Registros sem código IBGE do município não aparecem no mapa.
- Planilhas muito grandes são lidas inteiras na memória durante a ingestão.

## Perguntas frequentes

- **O app abriu vazio.** Sem banco, o app cria um banco vazio na primeira execução. Gere o banco de
  demonstração (`python tools/gerar_banco_demo.py`) e abra o app com a variável LCFO_DB_PATH apontando
  para ele (veja "Banco e backups").
- **O grafo mostra o aviso "vis-network não encontrado".** Recarregue com Ctrl+F5. Se continuar,
  confira o arquivo `componente_grafo/vis-network.min.js` (tamanho e hash em `lib/MANIFESTO.json`)
  e se há internet para o plano B.
- **Onde estão os backups?** Na pasta backups/, ao lado do banco.
- **Como atualizar uma máquina sem Git?** Veja a seção "PC do trabalho" do `CLAUDE.md`.

## Como contribuir

- Trabalhe numa branch própria, com um commit por assunto.
- Antes de pedir revisão, rode a suíte com o banco de demonstração (`$env:LCFO_DEMO = "1"` e depois
  `python -m pytest`). Sem banco, os testes que dependem de dados são pulados, inclusive o teste de
  fumaça inteiro, e a interface fica sem conferência.
- O que entra na main é revisado pelo dono do projeto.
- Nunca commite banco, planilha, backup ou log.

## Documentos

- `docs/GUIA_DE_ENTRADA.md`: ambiente, mapa das pastas, regras que não podem ser quebradas e atalhos.
- `docs/LCFO_CONTEXTO_GERAL.md`: arquitetura, invariantes e histórico.
- `docs/DECISOES.md`: decisões de arquitetura e seus motivos.
- `docs/ROADMAP.md`: próximos passos, decisões em aberto e ideias.
- `docs/REGRAS_DE_RISCO.md`: como o app calcula alertas, scores e sinais de risco, e como calibrar.
- `docs/MODALIDADES_E_SERVICOS.md`: como o serviço vira modalidade (auto/guincho, pet, residencial).
- `docs/LCFO_especificacao_flowsint.pdf`: especificação dos 13 itens inspirados no Flowsint.
- `docs/ESTADO_ESPECIFICACAO.md`: o que da especificação está feito, parcial ou pendente.
- `docs/CODIGO_LEGADO.md`: o que é legado e se pode ser removido.
- `lcfo_ui/README_ARQUITETURA.md`: onde fica cada parte da interface.
- `lib/LEIAME.md`: arquivos de terceiros guardados no projeto.
- `CLAUDE.md`: instruções para o Claude Code.
