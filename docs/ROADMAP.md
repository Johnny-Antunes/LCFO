# Roadmap

**Regra de manutenção:** quando uma decisão em aberto for tomada, ela sai daqui e entra em
`docs/DECISOES.md`, com o motivo. Quando um passo for concluído, ele sai daqui; se for item da
especificação, atualize também `docs/ESTADO_ESPECIFICACAO.md`.

Esforço: P até 2 dias, M até 1 semana, G mais de 1 semana.

## 1. Próximos passos (em ordem de prioridade)

| # | Passo | Motivo | Esforço | Risco |
|---|---|---|---|---|
| 1 | Tirar os caminhos de rede do `database.py`: no código, só um padrão neutro (pasta local ou vazio); os caminhos reais ficam só num arquivo de configuração local, fora do Git (coberto pelo `.gitignore`), criado uma vez em cada máquina que precisar deles; um arquivo de exemplo, sem valores reais, fica versionado | Os endereços das pastas de rede da empresa estão escritos no código versionado. Deve ser feito antes de dar a qualquer outra pessoa acesso ou um ZIP do código | P | Baixo. Sem o arquivo de configuração, o app usa o padrão neutro e as pastas de rede não são encontradas |
| 2 | Filtro de tipos da Base Mestra lido do registro de tipos (`lcfo_ui/telas/base_mestra.py`) | A lista está fixa no código; tipos novos e customizados não aparecem, contra o critério do item 1 da especificação | P | Baixo |
| 3 | Guarda Zero-CDN cobrindo também os motores da raiz (`database.py`, `utils.py` e os demais) | Hoje o teste não confere esses arquivos; nenhum tem endereço de internet, e o teste garante que continue assim | P | Baixo (só teste) |
| 4 | Validar na base real da empresa: teste golden, migração dos sketches e `tools/verificar_servico.py` | Tudo foi testado só na base local; a base da empresa tem dados que a local não tem | P | Baixo (leitura e cópia de segurança) |
| 5 | Auditoria dos dados já ingeridos: ferramenta somente leitura (auditar_ingestao.py, a criar em `tools/`) que verifica datas no futuro ou fora de faixa plausível, datas dentro do campo de serviço, registros sem código IBGE, duplicatas, nulos por coluna e a distribuição mensal, imprimindo só contagens, nunca identificadores. Reaproveita `diagnostico_datas.py` e `tools/verificar_servico.py` | Meses futuros foram observados na linha do tempo, e a causa ainda precisa de diagnóstico. Uma data no futuro faz o radar avaliar o mês errado (ver `docs/REGRAS_DE_RISCO.md`) | P a M | Baixo (só leitura) |
| 6 | Radar não avaliar mês no futuro: ignorar ou sinalizar datas depois de hoje | Uma única linha com data no futuro faz o radar avaliar um mês quase vazio e esconder os alertas reais (`docs/REGRAS_DE_RISCO.md`, seção 1) | P | Médio (muda o mês avaliado; o radar e a linha do tempo precisam continuar idênticos) |
| 7 | Tratar linhas sem cidade ou UF na ingestão, em vez de usar o valor padrão do código | Hoje a linha recebe a cidade e a UF padrão e infla o volume desse município | P | Médio (mexe na ingestão; muda contagens e o que é rejeitado) |
| 8 | Normalizar acentos na classificação de modalidade (ELÉTRICA, HIDRÁULICA) | Nomes acentuados não casam com os trechos e deixam de contar como residencial (`docs/MODALIDADES_E_SERVICOS.md`) | P | Médio (muda contagens e alertas; o cache do agregado precisa ser refeito) |
| 9 | Testes de regra para os 6 pilares do score, sem alterar regras | O score não tem teste por regra; os testes vêm antes de qualquer calibragem (`docs/REGRAS_DE_RISCO.md`, seção 4) | M | Baixo (só testes) |
| 10 | Calibrar falsos positivos com base em `docs/REGRAS_DE_RISCO.md` | As regras têm riscos conhecidos de falso positivo e negativo, e o score não tem teste por regra. Medir as contagens antes e depois. Depende dos passos 4, 5 e 9 (testes dos pilares) | M | Médio (muda alertas e a ordem da fila) |
| 11 | Decidir se unifica os critérios de deslocamento improvável e de residencial entre score, mapa e radar | Hoje o score não vê pares no mesmo dia e usa 350 km, o mapa usa 300 e 600 km, e o padrão de residencial do score difere do radar (`docs/REGRAS_DE_RISCO.md`) | P para decidir, M para implementar | Médio |
| 12 | Tratamento de "CONSULTA" e dos serviços médicos na modalidade, junto com a decisão "Assistência médica" | Todo serviço com "CONSULTA" no nome fica fora do radar, o que incluiria consultas médicas; serviços médicos hoje contam como auto/guincho | M | Médio (depende da decisão de LGPD) |
| 13 | Funil da praça com histórico limitado ao mês do alerta ou a uma janela | Hoje o funil usa o histórico inteiro do município e pode trazer usuários antigos sem relação com o pico (`docs/REGRAS_DE_RISCO.md`, seção 2) | P | Baixo a médio (muda o que o analista vê e leva para o caso) |
| 14 | Revisar a cobertura do score: hoje só as 100 maiores células recebem score | As demais aparecem com 0 e nível BAIXO na fila, mesmo com sinais fortes (`docs/REGRAS_DE_RISCO.md`, seção 4) | P a M | Médio (desempenho ao calcular todas) |
| 15 | Aposentar a tabela antiga de posições (`caso_layout_posicoes`), depois de migrar o que restar nela | O grafo já grava só em `sketch_posicoes`, mas ainda lê a antiga como reserva, e as funções antigas escondem erros. Depende do passo 4 | P | Médio |
| 16 | Tirar a coluna antiga `nos_extras_json` e as funções sem uso `salvar_nos_extras_sketch` e `carregar_nos_extras_sketch` | Fecha a migração do item 5 da especificação, que previa manter a coluna só por um tempo. Depende do passo 4 | P | Médio (mexe no esquema do banco) |
| 17 | Testes no navegador dos itens 2, 3, 8 e 12 (quick-add, vínculo manual, posições, filtros) | Hoje só a carga do grafo é testada no navegador; o resto depende de conferência manual | M | Baixo (só testes) |
| 18 | Limpeza do código legado, conforme `docs/CODIGO_LEGADO.md` | Menos código morto para manter e um script (`gerar_rede.py`) que contraria o Zero-CDN | P | Baixo, com a tag `antes-da-limpeza` como ponto de retorno |
| 19 | Aviso de conflito entre duas abas no mesmo sketch | Hoje uma aba pode sobrescrever o trabalho da outra sem aviso | M | Médio (mexe em todas as gravações do sketch) |
| 20 | "Criar sketch da seleção" e "criar sketch com o que está visível" | Ganho direto para o analista: recortar uma célula num caso novo; fecha o item 12 | M | Baixo |
| 21 | Ingestão de planilhas grandes em partes | Hoje a planilha é lida inteira na memória; só vale se os arquivos forem realmente grandes | M | Médio (mexe na leitura, onde já houve o bug de datas) |
| 22 | Layout "força" no grafo | Completa o item 8; árvore e leque já atendem | G | Médio |
| 23 | Dividir `componente_grafo/index.html` em partes | Arquivo grande e difícil de mudar com segurança. Só depois do passo 17 | G | Alto (regressões no grafo) |
| 24 | Medir as metas de desempenho da especificação | Só parte das metas tem teste (por exemplo, carregar as entidades do sketch) | M | Baixo (só testes) |

**Validação pendente:** os limites absolutos do radar (15, 6, 12 e 5) e as hipóteses de falso positivo e
de falso negativo listadas em `docs/REGRAS_DE_RISCO.md` dependem de validação com dados reais, numa máquina autorizada,
antes de qualquer calibragem.

### Passos pequenos que dependem do dono do projeto (conferência visual)

| Passo | Motivo | Esforço | Risco |
|---|---|---|---|
| Conferir as menções nos pareceres no Chrome e no Edge (colar e formatar texto com menções) | Risco registrado no item 11 da especificação: o editor pode apagar as menções | P | Baixo |
| Descrever o que difere no mapa do Radar entre duas máquinas que rodam o mesmo código | A investigação está parada à espera dessa descrição | P | Baixo |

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

### Por que o arquivo local do vis-network falha em algumas máquinas
- **O que se sabe:** o arquivo no disco tem o mesmo hash do repositório, mas o navegador acusa erro
  de sintaxe no início do arquivo (linha 4), onde só há comentário. Isso indica que o conteúdo que
  chega ao navegador não é o do disco. Suspeita: algo no caminho, como antivírus ou proxy.
- **Opções:** manter o plano B pela CDN (custo zero, mas depende de internet); investigar lá, abrindo
  o endereço direto do arquivo e comparando o conteúdo recebido nas ferramentas do navegador (P);
  pedir à TI uma exceção, se a causa for o antivírus (a definir).
- **Quem decide:** o dono do projeto; a TI da empresa, se for preciso mudar antivírus ou proxy.

### Análise de reembolsos
- **O que se sabe:** toda fraude passa pela criação de uma assistência, mas hoje o score e os mapas
  olham só o uso de serviços. Não há no app nenhuma base de reembolsos.
- **A definir:** se existe uma base de planilhas de reembolsos pagos; quais colunas ela traria; e que
  chave a ligaria à assistência de origem (por exemplo, o número da assistência).
- **Custo:** a definir, depois de conhecer a base.
- **Quem decide:** o dono do projeto, com a área que detém os dados de reembolso.

### Assistência médica
- **O que se sabe:** os serviços médicos já estão na base e hoje contam como auto/guincho (ver
  `docs/MODALIDADES_E_SERVICOS.md`).
- **A definir:** os nomes reais desses serviços (levantar com `tools/listar_servicos.py`) e a conversa
  com a empresa sobre dados de saúde (LGPD), antes de criar uma modalidade própria.
- **Custo:** M para a modalidade, depois de decidido.
- **Quem decide:** a empresa (LGPD) e o dono do projeto.

### Dois caminhos de ingestão
- **O que se sabe:** o diálogo rápido (`lcfo_ui/dialogos.py`) grava sem prévia; a tela Ingestão grava
  com prévia. Os dois passam pela mesma sanitização.
- **Opções:** manter os dois; tirar o diálogo rápido; ou fazer o diálogo rápido levar à tela com
  prévia (inclinação atual).
- **Custo:** P, risco baixo.
- **Quem decide:** o dono do projeto, porque muda o hábito do analista.

### Retenção dos backups
- **O que se sabe:** cada migração e cada correção de datas grava uma cópia inteira do banco em
  backups/. Nada apaga essas cópias, e elas contêm CPF.
- **Opções:** manter todas; guardar só as mais recentes; ou definir um prazo de guarda.
- **Custo:** P para implementar, depois de decidido.
- **Quem decide:** a definir com a empresa (LGPD) e o dono do projeto.

### Política da empresa sobre o código no GitHub e o acesso de outras pessoas
- **Opções:** manter o repositório privado só com o dono; dar acesso a outras pessoas; ou levar o
  código para um repositório da empresa.
- **Custo:** a definir.
- **Quem decide:** a empresa (área responsável por segurança da informação) e o dono do projeto.
- **Decidir junto:** os caminhos de rede já estão no histórico do Git. Mesmo depois do passo 1, eles
  continuam nos commits antigos. Opções: aceitar, por ser um repositório privado; reescrever o
  histórico, com autorização expressa; ou recriar o repositório sem o histórico.

## 3. Ideias sem prioridade

- Ajuste da sensibilidade e dos limites do zoom no grafo, se houver queixa real.
- Editar o rótulo de um vínculo direto sobre a linha (hoje o duplo clique abre o menu de edição).
- No mapa, acrescentar a versão aos arquivos carregados, para o navegador nunca misturar arquivos
  antigos e novos depois de uma cópia.
- Mostrar a versão do app num canto do mapa, para conferir se duas máquinas rodam a mesma.
- Quebrar as funções muito longas: `_montar_cockpit` (`lcfo_ui/telas/centro_comando.py`),
  `criar_sidebar` e `sidebar_container` (`lcfo_ui/sidebar.py`), `render` (`lcfo_ui/telas/mesa.py`) e
  `garantir_schema_db` (`database.py`). Esforço M, risco médio; só depois dos testes no navegador.
- Registrar num log, sem CPF, os erros hoje engolidos em silêncio fora dos saneadores de dados.
  Esforço P a M, risco baixo.
- Testes dos diálogos de fusão, pivôs, detalhes, Configurações e Base Mestra, hoje só abertos pelo
  teste de fumaça. Esforço M, risco baixo.
- Teste no navegador do mapa (hoje só o grafo tem). Esforço M, risco baixo.
- Padronizar o idioma da interface: há textos em inglês (Investigations, Cases, Entities, Properties,
  Neighbors, Relations). Esforço P, risco baixo.
- O `database.py` cria as pastas casos_duplicidade/ e base_criacao/ sempre que é importado,
  inclusive nos testes. Esforço P, risco baixo.
