# Decisões de arquitetura

Decisões já tomadas e o motivo. Mudar alguma delas é decisão de projeto, não de implementação:
discuta antes.

| Decisão | Motivo |
|---|---|
| **NiceGUI** como interface (FastAPI só por baixo) | Tudo em Python, com estado por sessão e atualização parcial da tela por WebSocket. Substituiu a versão em Streamlit (`appv3.py`, hoje legado). |
| **SQLite em WAL**, banco ao lado de `database.py` | Arquivo único, sem servidor para instalar na máquina corporativa. O WAL deixa a leitura correr durante as gravações longas, como a ingestão e os pivôs. |
| **Canvas 2D em iframes** (`componente_mapa/`, `componente_grafo/`) | Desenho rápido de milhares de municípios e nós, isolado do restante da página. O Python só envia dados e recebe pedidos. |
| **Zero-CDN**, com plano B só para o vis-network | A rede corporativa é restrita. Tudo é servido localmente; o vis-network tem a CDN fixada (mesma versão) como último recurso porque, em algumas máquinas, o arquivo local chega alterado ao navegador mesmo íntegro no disco (provavelmente antivírus ou proxy). |
| **Malha municipal própria** (IBGE) | Sem tiles nem geocodificador externo. O código IBGE de 7 dígitos é a âncora de cada município. |
| **`lcfo_dominio/` sem NiceGUI** | As regras (tipos, sketch, fusão, pivôs, ingestão) ficam testáveis com pytest e reaproveitáveis. A interface só chama. |
| **Ids `PREFIXO_valorCanônico`** (CPF_, TEL_, PLACA_…) | A identidade é o valor normalizado, nunca o rótulo. A normalização é travada por teste golden. |
| **O iframe nunca grava** | O grafo só pede; o Python grava em transação, registra o evento e responde com o estado final. Evita duas fontes da verdade. |
| **Toda escrita do sketch gera evento** | Cadeia de custódia: quem, quando e o quê. |
| **Dado oficial imutável** (cluster, blacklist) | É evidência. Só pode ser isolado ou anotado por cima, nunca editado ou removido. |
| **Fusão sempre manual** | O sistema sugere duplicatas, mas só o analista decide. Uma entidade oficial nunca é absorvida, e o desfazer segue a ordem inversa. |
| **Lixeira com restauração** | Remover é lógico (motivo, autor, lote); restaurar devolve o lote inteiro. Nada é apagado fisicamente. |
| **Seguradora como atributo da aresta, não como nó** | Como nó, ela ligava tudo a tudo e criava um "novelo" artificial. |
| **Arcos de "deslocamento improvável"** (não "impossível") | A base só tem datas, sem hora: o sistema aponta o improvável, não prova o impossível. |
| **Radar pela razão sobre a média histórica** | Mês corrente dividido pela média do município: simples de explicar ao analista (não é z-score). |
| **Multiusuário fora do escopo** (sem login, autenticação nem papéis) | É uma ferramenta de uso pessoal do analista, com banco SQLite local, e no momento não há necessidade de acesso simultâneo (a especificação Flowsint também deixou "multiusuário e papéis" fora do escopo). O autor de cada evento é o usuário do Windows. Consequência conhecida: duas abas no mesmo sketch não são coordenadas (ver `docs/ROADMAP.md`). Decisão a ser reavaliada se o projeto passar a ter mais de um analista usando ao mesmo tempo; isso se liga à decisão em aberto sobre React e API em `docs/ROADMAP.md`. |
| **Testes numa cópia do banco** | O banco real nunca é tocado pelos testes (`tests/conftest.py`). |
| **`database.py` não muda de lugar** | O caminho do banco é calculado a partir dele; movê-lo faria o SQLite criar um banco vazio sem avisar. A variável LCFO_DB_PATH aponta outro arquivo de banco (o app e os testes a obedecem); é assim que se usa o banco de demonstração. |
| **Caminhos de rede mantidos no `database.py`, por enquanto** | Decisão do dono do projeto. O passo 1 do `docs/ROADMAP.md` (tirar os caminhos do código para um arquivo de configuração local) continua em aberto, para ser feito quando o dono autorizar. |
| **Caminhos de rede permanecem no histórico do Git** | O dono aceitou, sem recriar nem reescrever o repositório (é a opção "aceitar, por ser um repositório privado" registrada no roadmap). |
| **Acesso de outra pessoa ao código: ZIP do estado atual** | O ZIP não leva o histórico do Git. Atenção: enquanto o passo 1 do roadmap não for feito, o `database.py` do ZIP ainda tem os caminhos de rede. A política da empresa sobre dar acesso ao código continua uma pergunta aberta (ver `docs/ROADMAP.md`). |
