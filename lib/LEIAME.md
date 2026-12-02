# Arquivos vendorizados (Zero-CDN)

O LCFO roda em rede corporativa restrita: o app não carrega nada de fora (script, CSS, fonte,
ícone, imagem ou fetch). Todo arquivo de terceiros, ou asset gerado, que o projeto guarda
localmente consta em `lib/MANIFESTO.json`, com versão, licença, origem e SHA-256.

Única exceção, o plano B do vis-network: `componente_grafo/index.html` tenta primeiro o arquivo
local e, só se ele falhar, a mesma versão (9.1.9) fixada na cdnjs. Se os dois falharem, o grafo
mostra um aviso com os dois endereços tentados.

## Em uso pelo app

| Arquivo | O que é | Versão | Licença |
|---|---|---|---|
| `componente_grafo/vis-network.min.js` | vis-network (build standalone UMD) | 9.1.9 | Apache-2.0 OR MIT |
| `componente_mapa/data/brasil.topo.json` | Malha municipal (5.570 municípios), gerada por `tools/gerar_malha.py` | 2026-10-08 | dados públicos do IBGE (citar "Fonte: IBGE") |

Os ícones (Material Icons) e as fontes da interface vêm do próprio pacote NiceGUI, servidos
localmente; não há link para Google Fonts.

## Legado (não usado pelo app; não editar, não importar)

`lib/vis-9.1.2/`, `lib/tom-select/` e `lib/bindings/` vieram da linha de base (era do `appv3.py`
com pyvis). Ficam no repositório, com hash registrado, mas nenhum código ativo os referencia.

## Conferir

```
python tools/verificar_assets.py
```

Recalcula os hashes e imprime OK, DIVERGE ou AUSENTE por arquivo (somente leitura, offline).
O teste `tests/test_assets_vendorizados.py` roda a mesma verificação na suíte.

## Quebras de linha

O repositório usa `core.autocrlf=true`. Os assets ativos estão marcados `-text` no `.gitattributes`
(bytes exatos, hash igual ao publicado). Os legados de `lib/` têm no manifesto o hash do conteúdo
com quebras LF (`"normalizar_eol": true`), igual ao blob do git.

## Atualizar um arquivo

1. Baixe a versão nova fora da máquina corporativa (as ferramentas de apoio podem usar internet;
   o app nunca).
2. Confira o cabeçalho (versão e licença) e a integridade publicada pela origem.
3. Substitua o arquivo, atualize a entrada no `lib/MANIFESTO.json` (versão, origem, bytes, sha256)
   e rode `python tools/verificar_assets.py` e a suíte de testes.
