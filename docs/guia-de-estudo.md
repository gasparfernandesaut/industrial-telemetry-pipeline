# Guia de estudo: pipeline de telemetria industrial

Este guia explica, passo a passo, o que o projeto faz, como os seus componentes
se ligam e como interpretar a análise. Foi escrito para poderes ler o código
com contexto, mesmo que ainda estejas a aprender engenharia de dados.

## 1. A ideia do projeto

O projeto usa o dataset público MetroPT-3, que contém leituras de sensores de
um compressor ferroviário. A fonte tem cerca de 1,5 milhões de linhas e
descreve variáveis como temperatura do óleo, corrente do motor, pressões e
sinais digitais de estado.

O objetivo não é treinar um modelo para prever avarias. O objetivo é construir
um processo repetível que:

1. obtenha os dados de uma fonte conhecida;
2. verifique se os dados têm a estrutura e os valores esperados;
3. os guarde num formato adequado para análise;
4. calcule métricas úteis;
5. apresente os resultados de forma compreensível;
6. teste automaticamente partes importantes do processo.

Este percurso é a parte de **engenharia de dados**. A análise vem depois:
usar os dados transformados para resumir o comportamento do equipamento e
formular observações cuidadosas.

## 2. Conceitos essenciais

### Dados brutos, processados e analíticos

- **Dados brutos (`raw`)**: cópia da fonte, mantida tão próxima do original
  quanto possível. Aqui é o CSV descarregado da UCI.
- **Dados processados (`processed`)**: dados verificados e convertidos para
  tipos coerentes. Aqui é o Parquet tipado.
- **Dados analíticos (`analytics`)**: resultados preparados para responder a
  perguntas, como métricas horárias, resumos de eventos e métricas diárias.

Separar estas camadas permite regressar à origem, repetir transformações e
perceber em que etapa ocorreu um problema. Os ficheiros de dados são criados
localmente e não são incluídos no Git.

### CSV e Parquet

CSV é um formato de texto simples e fácil de partilhar, mas não guarda tipos
de dados de forma rigorosa e é relativamente pesado para leitura analítica.
Parquet é um formato colunar: guarda tipos e permite que motores analíticos
leiam colunas de forma eficiente. Neste projeto, o Parquet de saída usa
compressão Zstandard.

### Perfilamento e validação

- **Perfilamento** pergunta: “Que dados recebi?” e resume a estrutura,
  intervalos, valores em falta e distribuição temporal.
- **Validação** pergunta: “Estes dados cumprem o contrato que espero?” e
  bloqueia a transformação se a estrutura ou os domínios definidos não forem
  respeitados.

Um perfil pode ajudar a descobrir regras; a validação aplica regras que já
foram escolhidas. Não se deve transformar toda a observação do perfil numa
regra automática: por exemplo, o intervalo mais comum entre leituras não
significa que todos os intervalos tenham de ser iguais.

### Agregação

Uma agregação transforma muitas leituras numa linha por grupo. `AVG` calcula
a média, `MAX` o maior valor e `COUNT` conta observações. Uma média calculada
por amostra dá o mesmo peso a cada leitura; não é necessariamente uma média
ponderada pelo tempo.

## 3. O percurso dos dados

```text
Dataset UCI
    -> download do CSV
    -> perfilamento
    -> validação do contrato
    -> Parquet tipado
    -> métricas SQL e modelos dbt
    -> análise de eventos
    -> dashboard
```

O percurso é executado por comandos locais. Não há, nesta versão, um
orquestrador automático como Airflow, nem armazenamento cloud. Para este
projeto, a prioridade foi tornar cada etapa explícita e reproduzível, sem
introduzir serviços que não eram necessários.

### Etapa 1: descarregar a fonte

O módulo `download.py` obtém o arquivo ZIP da UCI, procura especificamente o
CSV esperado e extrai apenas esse ficheiro para `data/raw/`. Os ficheiros
temporários são removidos, e o CSV extraído só substitui o destino depois de
ser escrito com sucesso.

O download não é feito durante os testes nem na CI. Isso evita depender da
disponibilidade do site externo e evita transferir um ficheiro grande em cada
execução automatizada.

### Etapa 2: perceber o conteúdo

`profile.py` percorre o CSV linha a linha, sem carregar o ficheiro completo
para memória. Produz um resumo com:

- número de linhas e colunas;
- linhas com largura diferente da esperada;
- valores em falta ou inválidos;
- mínimos e máximos das colunas numéricas;
- ordem dos timestamps e do índice;
- intervalos temporais mais frequentes e maior intervalo observado.

No ficheiro analisado, o intervalo mais comum entre leituras é de 10 segundos,
mas os intervalos são irregulares. O maior intervalo observado é de 172.918
segundos, cerca de 48 horas. Por isso, o projeto não assume que exista uma
leitura a cada 10 segundos nem inventa leituras durante falhas de amostragem.

### Etapa 3: validar o contrato

`validation.py` aplica regras específicas deste dataset:

- os nomes e a ordem das 17 colunas têm de corresponder ao esperado;
- o índice e o timestamp têm de existir e avançar estritamente;
- timestamps com fuso horário são rejeitados, pois a fonte não define um;
- os sete sinais analógicos têm de conter números finitos;
- os oito sinais digitais têm de assumir apenas `0` ou `1`;
- linhas incompletas, valores em falta e larguras inesperadas são reportados.

Estas regras verificam a forma e os domínios dos dados; não afirmam que cada
valor analógico é fisicamente normal ou saudável. O projeto não inventa
limites de engenharia que não estejam documentados.

Se a validação falhar, a construção do Parquet não avança. Isto é importante:
uma transformação não deve produzir um resultado com aspeto válido quando a
entrada não cumpre o contrato.

### Etapa 4: construir a camada Parquet

`build.py` valida novamente a entrada antes de a converter. O DuckDB lê o
CSV, ordena pela coluna original do índice e converte:

- o índice para inteiro de 64 bits;
- o timestamp para `TIMESTAMP`;
- os sinais analógicos para `DOUBLE`;
- os sinais digitais para inteiros pequenos.

O resultado fica em `data/processed/metropt.parquet`. É escrito primeiro para
um ficheiro temporário e depois movido para o destino, para evitar deixar um
Parquet final parcial se a execução falhar.

Esta camada é uma representação analítica tipada, não uma alteração dos
valores da fonte.

### Etapa 5: calcular métricas com SQL e DuckDB

DuckDB é uma base de dados analítica que funciona localmente e consegue
consultar ficheiros Parquet diretamente. As consultas SQL estão guardadas em
ficheiros separados do código Python, o que torna a lógica analítica mais
fácil de ler, testar e alterar.

`sql_runner.py` é o executor comum para as consultas que escrevem Parquet.
Verifica se os ficheiros de entrada existem, impede que a saída sobrescreva
uma entrada e escreve o resultado de forma temporária antes de o publicar no
caminho final.

#### Métricas horárias

`hourly_compressor_metrics.sql` agrupa as leituras pela hora do timestamp e
calcula:

- contagem e limites temporais das leituras;
- médias de temperatura, corrente e pressões;
- pico observado de corrente;
- percentagem de amostras com determinados sinais digitais ativos;
- intervalo médio e maior intervalo observado entre leituras adjacentes.

`LAG(timestamp)` disponibiliza, em cada linha, o timestamp da leitura
anterior. A diferença entre os dois timestamps dá o intervalo observado.
Depois, o SQL agrupa essas diferenças pela hora.

Só existem horas com leituras. Horas sem observações não são criadas nem
preenchidas com zeros. Um intervalo é atribuído ao grupo da leitura que o
termina; assim, uma lacuna longa aparece na hora da leitura posterior à
lacuna.

Os sinais binários são resumidos como percentagem de amostras ativas. Por
exemplo, 80% significa que 80% das leituras observadas tinham o sinal ativo;
não significa que o equipamento esteve ativo durante 80% do tempo.

#### Janelas de eventos reportadas

`reference/reported_failure_events.csv` mantém quatro intervalos de fugas de
ar indicados pela documentação da UCI, com IDs próprios e referência ao
relatório original. A fonte repete o número `#1`; por isso, o projeto
preserva ambos os registos como eventos distintos.

`reported_failure_event_metrics.sql` associa as leituras aos intervalos
publicados e calcula contagens, primeiro e último timestamp observados,
médias dos sinais disponíveis e percentagem de amostras com o sinal de carga
ativo. O `LEFT JOIN` mantém também um evento na saída se não houver leituras
dentro da janela.

É importante distinguir **janela reportada** de **rótulo confirmado por
leitura**. O intervalo diz que a fonte reportou um evento naquele período;
não confirma que cada leitura dentro dele seja uma leitura de falha.

#### Contexto antes e depois dos eventos

`reported_failure_event_context.sql` calcula, para cada evento, três períodos:

1. `Before`: imediatamente antes, com duração igual à janela reportada;
2. `Reported window`: o intervalo fornecido pela UCI;
3. `After`: imediatamente depois, também com duração igual.

Por exemplo, uma janela reportada com duração de 24 horas recebe um período
anterior e outro posterior, cada um com 24 horas. As fronteiras são
deliberadas: `Before` inclui o início e exclui o fim; a janela reportada
inclui os dois extremos; `After` exclui o início e inclui o fim. Isto evita
contar a mesma leitura em dois períodos.

O SQL resume temperatura, corrente, pressões, sinais de carga e a percentagem
de amostras com `LPS` ativo. Também regista a contagem de leituras, os limites
do intervalo definido e o maior intervalo observado.

Estes períodos são **contexto temporal**, não controlos saudáveis verificados.
Podem conter manutenção, mudanças de operação ou lacunas de amostragem.
Janelas com a mesma duração podem ter contagens de leituras diferentes.

### Etapa 6: modelar os dados diários com dbt

dbt organiza transformações SQL em modelos encadeados e permite documentar
colunas e testar propriedades dos resultados.

- `stg_metropt_readings` é o modelo de staging: seleciona e tipa os sinais do
  Parquet validado.
- `daily_compressor_metrics` calcula uma linha por dia, incluindo contagem,
  médias, maior corrente, percentagem de amostras com carga e maior intervalo
  observado.
- `sources.yml` descreve a fonte e as colunas e declara testes como
  `not_null`, `unique` e `accepted_values`.
- Os testes SQL em `dbt/tests/` verificam que a agregação diária cobre todas
  as leituras e que algumas métricas permanecem em intervalos válidos.

O modelo diário do dbt é uma análise separada das métricas horárias e das
métricas de eventos. A partilha da camada Parquet de entrada não significa que
sejam a mesma tabela ou a mesma agregação.

### Etapa 7: apresentar os dados no dashboard

`dashboard/app.py` usa Streamlit para construir uma interface web local.
Pandas prepara os resultados para os gráficos, e Altair cria gráficos de
comparação. A camada `dashboard_data.py` lê as métricas diárias da base
DuckDB criada pelo dbt e as métricas de eventos do Parquet correspondente.

O utilizador pode:

- escolher um intervalo de datas;
- ver contagens, dias com dados e maior lacuna;
- explorar as médias diárias de temperatura do óleo e corrente do motor e a
  percentagem diária de amostras com carga ativa;
- comparar temperatura e sinais operacionais entre os três períodos de cada
  evento;
- selecionar uma das cinco pressões para comparar e consultar a tabela de
  pressões e o sinal `LPS`.

As tabelas mostram os limites definidos para cada intervalo. Esses limites
não têm de coincidir com o primeiro e o último timestamp que efetivamente
aparecem nos dados desse intervalo.

## 4. O que os resultados permitem concluir

No ficheiro analisado há 1.516.948 leituras e 4.416 horas com pelo menos uma
leitura. A amostragem tem lacunas, incluindo uma de cerca de 48 horas. A
preservação destas lacunas é parte da análise: se fossem preenchidas ou
ignoradas, as métricas poderiam sugerir uma continuidade inexistente.

Nas quatro comparações de janelas reportadas, a média da temperatura do óleo,
a média da corrente do motor e a percentagem de amostras com carga ativa são
maiores na janela reportada do que nos períodos imediatamente antes e depois.
Ainda assim, o máximo amostrado de corrente durante cada evento é inferior ao
máximo de pelo menos um período adjacente.

Na análise de pressão, a média de `TP2` é superior à dos dois períodos
adjacentes em quatro de quatro eventos; `H1` apresenta o padrão inverso.
`LPS` está ativo numa percentagem elevada de amostras durante o evento de
15 de julho, mas pouco ou nada nos outros três.

Estas frases são **descrições do conjunto e das janelas escolhidas**. Não
demonstram que os sinais causem uma fuga, que detetem a falha em tempo real ou
que se generalizem a outros compressores. Para isso seriam necessários
rótulos fiáveis, uma metodologia de avaliação apropriada e validação adicional.

## 5. Como executar e observar cada etapa

Instala o Python numa versão suportada, cria um ambiente virtual na pasta do
projeto e instala as dependências:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,dashboard]"
```

Depois executa as etapas pela ordem abaixo:

```powershell
metropt-download
metropt-profile
metropt-validate
metropt-build
metropt-metrics
metropt-failure-events
metropt-event-context
dbt build --project-dir dbt --profiles-dir dbt
streamlit run dashboard/app.py
```

Em cada etapa, pergunta:

1. **Que ficheiro é lido e qual é produzido?**
2. **Que pressupostos ou verificações são aplicados?**
3. **O que acontece se a entrada estiver em falta ou inválida?**
4. **Como posso confirmar o resultado com um teste ou consulta?**

Para estudar o código, uma boa ordem é:

1. `reference/reported_failure_events.csv` e
   `src/metropt_pipeline/validation.py`: conhecer a fonte e o contrato;
2. `profile.py` e `build.py`: acompanhar observação, validação e conversão;
3. `sql_runner.py` e os três SQL em
   `src/metropt_pipeline/sql/`: entender as transformações;
4. os modelos e testes em `dbt/`: ver como SQL se organiza e verifica;
5. `dashboard_data.py` e `dashboard/app.py`: seguir os resultados até à
   interface;
6. `tests/` e `.github/workflows/tests.yml`: ver como o comportamento é
   verificado localmente e na CI.

## 6. Testes e integração contínua

Os testes Python usam pequenos ficheiros temporários e verificam, entre outros
comportamentos, a validação, os tipos Parquet, os cálculos SQL, a preservação
de eventos sem leituras e a apresentação do dashboard.

O teste do dashboard usa `AppTest` com resultados simulados. Isto permite
confirmar que a aplicação constrói os componentes esperados sem iniciar um
servidor ou depender dos ficheiros locais completos.

O workflow do GitHub Actions executa os testes Python e o `dbt build` em
Python 3.11 e 3.14. Para o dbt, gera um Parquet pequeno e determinístico. A CI
não descarrega nem precisa do dataset completo.

Executar tudo localmente:

```powershell
python -m pytest
dbt build --project-dir dbt --profiles-dir dbt
```

## 7. Vocabulário útil

| Termo | Significado neste projeto |
| --- | --- |
| **Leitura / amostra** | Uma linha com timestamp e valores dos sensores |
| **Sinal analógico** | Valor numérico contínuo, como temperatura, corrente ou pressão |
| **Sinal digital** | Estado discreto representado aqui por `0` ou `1` |
| **Intervalo observado** | Diferença temporal entre dois timestamps consecutivos |
| **Lacuna de amostragem** | Intervalo observado longo; não implica, por si só, uma avaria |
| **Agregação** | Resumo de várias leituras por hora, dia ou janela de evento |
| **Percentagem de amostras** | Fração das leituras com uma condição ativa, não percentagem de duração |
| **Staging** | Camada inicial do dbt que tipa e organiza os dados de origem |
| **CI** | Execução automática de testes e verificações quando há alterações no GitHub |

## 8. O que poderia vir a seguir

Depois de compreenderes o pipeline atual, extensões possíveis seriam:

- comparar visualmente outras métricas de pressão entre `Before`, janela
  reportada e `After`;
- adicionar validações baseadas em regras físicas apenas quando houver
  documentação fiável para essas regras;
- criar uma forma automatizada de executar as etapas pela ordem correta;
- publicar o dashboard se existir um objetivo claro e uma forma sustentável de
  alojar os dados.

Estas extensões não são necessárias para compreender nem executar a versão
atual. O mais importante é conseguires explicar por que cada etapa existe,
que garantias oferece e que conclusões os dados não permitem tirar.
