# Código legado ou sem uso ativo

Inventário para uma limpeza futura. **Nada aqui foi removido.** Antes de remover qualquer item, crie
um ponto de retorno (a tag local `antes-da-limpeza` existe para isso), remova um assunto por commit e
rode a suíte completa.

"Importado pelo app" significa alcançável pelos imports a partir de `app_nicegui.py`. Funções sem uso
*dentro* de módulos ativos não foram inventariadas.

**Regra enquanto não houver limpeza:** legado não se edita nem se importa a partir do código ativo.
Itens: `appv3.py`, `grafo_component.py`, `lib/vis-9.1.2/`, `lib/tom-select/`, `lib/bindings/`, as
funções `gerar_html_grafo` e `obter_vis_js_local` de `graph_engine.py` e o HTML gerado
grafo_relacionamento_forense.html (ignorado pelo git). appv2.py aparece no histórico do projeto, mas
não existe neste repositório.

## Resumo

| Arquivo | O que fazia | O app importa? | Teste que cobre | Seguro remover? |
|---|---|---|---|---|
| `appv3.py` | Versão anterior da interface, em Streamlit (mapa com pydeck, grafo em HTML) | Não | Nenhum o executa; `tests/test_html_legado.py` só confere as funções do `graph_engine.py` que ele chama | Sim para o app, junto com os itens marcados "vai junto" |
| `grafo_component.py` | Componente Streamlit do grafo | Não (só o `appv3.py`) | Nenhum | Vai junto com o `appv3.py` |
| `gerar_html_grafo` e `obter_vis_js_local` em `graph_engine.py` | Montavam o HTML do grafo para o `appv3.py` | Não (o resto do `graph_engine.py` é ativo) | `tests/test_html_legado.py` | Vão junto com o `appv3.py`; remover também esse teste |
| `lib/vis-9.1.2/`, `lib/tom-select/`, `lib/bindings/` | Bibliotecas da era pyvis/Streamlit | Não | `tests/test_assets_vendorizados.py` confere o hash deles | Sim, tirando também as entradas do `lib/MANIFESTO.json` |
| `gerar_rede.py` | Monta o HTML grafo_relacionamento_forense.html (ignorado pelo git), que carrega o vis-network de uma CDN sem versão fixada. Lê a planilha base_assistencias_completa.xlsx: se ela já existir, usa o que estiver nela (que pode ser dado real); só cria uma planilha sintética se ela não existir | Não | Nenhum | Sim; não é usado pelo app e viola o Zero-CDN |
| `gerar_massa_dados.py` | Gera uma planilha sintética de casos de duplicidade (feita para o mapa pydeck) | Não | Nenhum | Sim para o app; para massa de teste atual existe `tools/gerar_criacoes_teste.py` |
| `gerar_ibge_dados.py` | Baixa os municípios do IBGE (internet) e regrava `ibge_dados.py` | Não | Nenhum | **Não**: `ibge_dados.py` é ativo (coordenadas usadas por `utils.py`), e este é o jeito de regerá-lo |
| `diagnostico_datas.py` | Diagnóstico somente leitura das datas do banco (bug dia/mês) | Não | Nenhum | **Não recomendado**: ferramenta de apoio útil; poderia ir para `tools/` com autorização |

## Ferramentas de apoio ativas (não são legado)

Rodam à mão, fora do app: `tools/verificar_assets.py` (coberta por teste),
`tools/gerar_criacoes_teste.py` (coberta por teste), `tools/verificar_servico.py` (somente leitura,
sem teste), `tools/gerar_malha.py` (precisa de internet; sem teste), `tools/gerar_banco_demo.py` (banco de
demonstração fictício; coberta por teste) e `tools/listar_servicos.py` (somente leitura; coberta por teste).

## Dependências que só o legado usa

streamlit, pydeck e pyvis aparecem apenas no `appv3.py` e no `grafo_component.py`. O app atual não
precisa delas.

## Ordem sugerida para a limpeza

1. `appv3.py`, `grafo_component.py` e as duas funções legadas do `graph_engine.py`, com o teste delas.
2. `lib/vis-9.1.2/`, `lib/tom-select/`, `lib/bindings/` e as entradas no manifesto.
3. `gerar_rede.py` e `gerar_massa_dados.py`.
4. Atualizar `CLAUDE.md` e `docs/LCFO_CONTEXTO_GERAL.md` (seção de legado).
