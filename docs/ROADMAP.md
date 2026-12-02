# Roadmap

**Regra de manutenção:** quando uma decisão em aberto for tomada, ela sai daqui e entra em
`docs/DECISOES.md`, com o motivo. Quando um passo for concluído, ele sai daqui; se for item da
especificação, atualize também `docs/ESTADO_ESPECIFICACAO.md`.

Esforço: P até 2 dias, M até 1 semana, G mais de 1 semana.

## 1. Próximos passos (em ordem de prioridade)

| # | Passo | Motivo | Esforço | Risco |
|---|---|---|---|---|
| 1 | Validar na base real da empresa: teste golden, migração dos sketches e `tools/verificar_servico.py` | Tudo foi testado só na base local; a base da empresa tem dados que a local não tem | P | Baixo (leitura e cópia de segurança) |
| 2 | Testes no navegador dos itens 2, 3, 8 e 12 (quick-add, vínculo manual, posições, filtros) | Hoje só a carga do grafo é testada no navegador; o resto depende de conferência manual | M | Baixo (só testes) |
| 3 | Limpeza do código legado, conforme `docs/CODIGO_LEGADO.md` | Menos código morto para manter e um script (`gerar_rede.py`) que contraria o Zero-CDN | P | Baixo, com a tag `antes-da-limpeza` como ponto de retorno |
| 4 | Aviso de conflito entre duas abas no mesmo sketch | Hoje uma aba pode sobrescrever o trabalho da outra sem aviso | M | Médio (mexe em todas as gravações do sketch) |
| 5 | "Criar sketch da seleção" e "criar sketch com o que está visível" | Ganho direto para o analista: recortar uma célula num caso novo; fecha o item 12 | M | Baixo |
| 6 | Ingestão de planilhas grandes em partes | Hoje a planilha é lida inteira na memória; só vale se os arquivos forem realmente grandes | M | Médio (mexe na leitura, onde já houve o bug de datas) |
| 7 | Layout "força" no grafo | Completa o item 8; árvore e leque já atendem | G | Médio |
| 8 | Dividir `componente_grafo/index.html` em partes | Arquivo grande e difícil de mudar com segurança. Só depois do passo 2 | G | Alto (regressões no grafo) |
| 9 | Medir as metas de desempenho da especificação | Só parte das metas tem teste (por exemplo, carregar as entidades do sketch) | M | Baixo (só testes) |

## 2. Decisões em aberto

### Migração da interface para React
- **Opções:** manter o NiceGUI; migrar para React com uma camada de API (FastAPI) sobre
  `lcfo_dominio/`; ou migrar só partes (as telas mais pesadas).
- **Custo:** G. Exigiria uma API para tudo o que hoje as telas chamam direto em Python, tratar sessão
  e estado no navegador, reescrever as telas e manter o build local (Zero-CDN). A separação entre
  `lcfo_dominio/` e `lcfo_ui/` reduz, mas não elimina, esse custo.
- **O que justificaria:** a definir (por exemplo, um limite real do NiceGUI em desempenho, uso por
  várias pessoas ao mesmo tempo, ou a equipe que vai manter o projeto).
- **Quem decide:** o dono do projeto.

### Por que o arquivo local do vis-network falha no PC do trabalho
- **O que se sabe:** o arquivo no disco tem o mesmo hash do repositório, mas o navegador acusa erro
  de sintaxe no início do arquivo (linha 4), onde só há comentário. Isso indica que o conteúdo que
  chega ao navegador não é o do disco. Suspeita: algo no caminho, como antivírus ou proxy.
- **Opções:** manter o plano B pela CDN (custo zero, mas depende de internet); investigar lá, abrindo
  o endereço direto do arquivo e comparando o conteúdo recebido nas ferramentas do navegador (P);
  pedir à TI uma exceção, se a causa for o antivírus (a definir).
- **Quem decide:** o dono do projeto; a TI da empresa, se for preciso mudar antivírus ou proxy.

### Política da empresa sobre o código no GitHub e o acesso de outras pessoas
- **Opções:** manter o repositório privado só com o dono; dar acesso a outras pessoas; ou levar o
  código para um repositório da empresa.
- **Custo:** a definir.
- **Quem decide:** a empresa (área responsável por segurança da informação) e o dono do projeto.

## 3. Ideias sem prioridade

- Ajuste da sensibilidade e dos limites do zoom no grafo, se houver queixa real.
- Editar o rótulo de um vínculo direto sobre a linha (hoje o duplo clique abre o menu de edição).
- No mapa, acrescentar a versão aos arquivos carregados, para o navegador nunca misturar arquivos
  antigos e novos depois de uma cópia.
- Mostrar a versão do app num canto do mapa, para conferir se duas máquinas rodam a mesma.
