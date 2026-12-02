# LCFO — Forensic Intelligence Cockpit

Ferramenta interna de inteligência forense para analistas de fraude em seguros e assistências 24h.

> **Uso interno.** Não redistribuir. O banco, os backups e as planilhas contêm dados pessoais (CPF,
> telefone, placa) e nunca devem ir para o Git nem ser compartilhados (LGPD).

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

1. `python -m pip install -r requirements.txt` (em máquinas já configuradas, não é necessário)
2. Na pasta do projeto: `python app_nicegui.py`
3. Abra no navegador o endereço que aparecer no terminal.

## Banco e backups

- O banco real é um arquivo SQLite chamado banco_fraudes.db, na mesma pasta do `database.py`. Ele tem
  dados pessoais e fica só nas máquinas autorizadas; não é entregue a quem chega ao projeto.
- **Para desenvolver, use o banco de demonstração**, com dados 100% fictícios:
  `python tools/gerar_banco_demo.py` grava o arquivo na pasta demo/ (ignorada pelo Git).
  - Para abrir o app com ele (PowerShell): `$env:LCFO_DB_PATH = "demoanco_demo.db"` e depois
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
| `tools/` | Ferramentas de apoio rodadas à mão |
| `tests/` | Testes automáticos |
| `docs/` | Documentação |

## Glossário

| Termo | Significado |
|---|---|
| Praça | Município |
| Blacklist | Base oficial de CPF, telefone e placa suspeitos |
| Criações diárias | Planilha diária de novas assistências |
| Cluster | Grupo de entidades ligadas entre si |
| Autuar | Abrir um caso a partir de um alerta |
| Sketch | O grafo de trabalho dentro de um caso |
| Pivô | Expansão da rede a partir de uma entidade; cada execução fica registrada e pode ser desfeita |
| Fusão | Junção de duas entidades duplicadas, sempre por decisão do analista |
| Isolar | Esconder do sketch uma entidade oficial, sem apagá-la |
| Lixeira | Onde fica o que foi removido do sketch, com motivo; pode ser restaurado |
| Hub | Entidade ligada a muitas outras; não é expandida por padrão |
| Parecer | Texto técnico do caso |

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
- `docs/CODIGO_LEGADO.md`: o que é legado e se pode ser removido.
- `docs/LCFO_especificacao_flowsint.pdf`: especificação dos 13 itens inspirados no Flowsint.
- `lcfo_ui/README_ARQUITETURA.md`: onde fica cada parte da interface.
- `lib/LEIAME.md`: arquivos de terceiros guardados no projeto.
- `docs/ESTADO_ESPECIFICACAO.md`: o que da especificação está feito, parcial ou pendente.
- `docs/ROADMAP.md`: próximos passos, decisões em aberto e ideias.
- `CLAUDE.md`: instruções para o Claude Code.
