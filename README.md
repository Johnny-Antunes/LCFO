# LCFO — Forensic Intelligence Cockpit

Ferramenta interna de inteligência forense para analistas de fraude em seguros e assistências 24h.
Ela reúne duas visões:

- **Centro de Comando:** mapa do Brasil com o radar de anomalias por município (volume acima da
  média histórica), para decidir onde investigar.
- **Mesa do Caso:** grafo de vínculos entre titulares, telefones, placas e outras entidades, com
  mapa do caso, linha do tempo e pareceres, para montar e documentar a investigação.

Roda num computador corporativo, sem servidor externo. A internet só é usada como plano B, se o
arquivo local de uma biblioteca do grafo falhar.

## Como rodar

1. Python 3.12 ou mais novo, com os pacotes listados em `docs/GUIA_DE_ENTRADA.md`.
2. Na pasta do projeto: `python app_nicegui.py`.
3. Abra no navegador o endereço que aparecer no terminal.

## Banco e backups

- O banco é um arquivo SQLite chamado banco_fraudes.db, na mesma pasta do `database.py`.
- Cópias de segurança automáticas (antes de migrações e correções) ficam na pasta backups/, ao lado
  do banco.
- Banco, backups, planilhas e logs **nunca** vão para o Git: contêm dados pessoais.

## Pastas principais

| Pasta | Conteúdo |
|---|---|
| `lcfo_dominio/` | Regras do negócio (tipos de entidade, sketch, fusão, pivôs, ingestão) |
| `lcfo_ui/` | Telas e componentes da interface |
| `componente_grafo/` | O grafo, que roda no navegador |
| `componente_mapa/` | O mapa territorial, que roda no navegador |
| `tools/` | Ferramentas de apoio rodadas à mão |
| `tests/` | Testes automáticos (`python -m pytest`) |
| `docs/` | Documentação |

## Documentos

- `docs/GUIA_DE_ENTRADA.md`: preparar o ambiente, mapa das pastas e regras que não podem ser quebradas.
- `docs/LCFO_CONTEXTO_GERAL.md`: arquitetura, invariantes e histórico.
- `docs/DECISOES.md`: decisões de arquitetura e seus motivos.
- `docs/CODIGO_LEGADO.md`: o que é legado e se pode ser removido.
- `docs/LCFO_especificacao_flowsint.pdf`: especificação dos 13 itens inspirados no Flowsint.
- `lcfo_ui/README_ARQUITETURA.md`: onde fica cada parte da interface.
- `lib/LEIAME.md`: arquivos de terceiros guardados no projeto.
- `CLAUDE.md`: instruções para o Claude Code, com o estado atual da especificação.
