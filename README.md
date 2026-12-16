# IBOV Radar — Guia de Publicação Automática (GitHub Pages + GitHub Actions)

[Abrir o IBOV Radar](https://victorvggfab-svg.github.io/ibov-radar/). As abas de análise ordenam os ativos pela nota decrescente, com desempate pelo código. As seleções Top 15 mantêm a ordem do arquivo de dezembro de 2026.

## O que vem neste pacote
- O painel importa os pareceres, traz busca e filtros, compara ações e FIIs e simula renda. O gráfico compara apenas ativos da mesma classe.
- `ibov_pipeline.py`: Script Python que consulta B3 (`yfinance`), Banco Central (Selic/IPCA/Dólar), notícias RSS e gera o JSON estruturado via Gemini API.
- O GitHub Actions separa as cotações dos pareceres gerados pelo Gemini.
- `requirements.txt`: Lista de bibliotecas Python instaladas automaticamente pelo robô.
- `data/ibov_data.json`: Arquivo onde as análises atualizadas ficam salvas.

---

## Passo a passo (cerca de 5 minutos)

### 1. Pegue sua chave gratuita da API do Gemini
1. Acesse [Google AI Studio](https://aistudio.google.com/apikey).
2. Clique em **Create API key** e copie a chave gerada.

### 2. Crie um repositório no GitHub e envie os arquivos
1. Acesse [GitHub](https://github.com/new) e crie um repositório (ex.: `ibov-radar`).
2. Descompacte este arquivo `.zip` no seu computador.
3. Envie **todos os arquivos e pastas** (incluindo a pasta oculta `.github/workflows/atualizar.yml`) para a raiz do repositório.
   - *Dica*: Se usar o upload pelo navegador no GitHub, verifique se a pasta `.github` foi incluída. Se não aparecer no explorador do computador, habilite "Itens ocultos" no Windows ou pressione `Cmd + Shift + .` no Mac.

### 3. Cadastre sua chave com segurança (Secrets)
1. No seu repositório do GitHub, clique em **Settings** (Configurações).
2. No menu lateral esquerdo, vá em **Secrets and variables → Actions**.
3. Clique em **New repository secret**:
   - **Name**: `GEMINI_API_KEY`
   - **Secret**: cole sua chave do Google AI Studio.
4. Clique em **Add secret**. *(Opcional: se tiver conta na brapi.dev, adicione também `BRAPI_TOKEN`).*

### 4. Publicação no GitHub Pages

Em **Settings → Pages → Source**, escolha **GitHub Actions**. O fluxo `publicar.yml` publica o painel e o JSON após cada atualização bem-sucedida ou alteração do site na branch main.

### 5. Escopo e atualização

O fluxo Atualizar Dados IBOV Radar usa top15 para as ações de hora em hora entre 10h37 e 18h37 de Brasília. Às sextas, às 20h, usa ibov para revisar as 76 ações. Para os FIIs, o fluxo de documentos começa às 19h15 e o lote de IA às 19h45. São 13 ou 14 fundos por dia, mais até três pendências. Os sete lotes percorrem os 97 códigos uma vez por semana. As tentativas dependem da disponibilidade, cota e tarifação da API. Falhas preservam os pareceres anteriores. Em Actions → Atualizar Dados IBOV Radar → Run workflow, escolha lote, core, top15, ibov, ifix15, ifix ou all. Para substituir a seleção, informe códigos separados por espaço e escolha auto, stock ou fii.

O catálogo segue a lista fornecida em dezembro de 2026, com EMBJ3 para Embraer. A composição é fixa até a próxima revisão. A análise e o comparador oferecem filtros por categoria. O simulador agrupa os ativos no seletor.

| Categoria | Ativos | Códigos |
|---|---:|---|
| Bancos, Serviços Financeiros e Seguros | 11 | ITUB4, BBDC4, BBDC3, BPAC11, BBAS3, SANB11, B3SA3, ITSA4, BBSE3, CXSE3, PSSA3 |
| Energia Elétrica e Saneamento | 13 | AXIA3, ENEV3, EQTL3, CPLE3, CMIG4, ENGI11, EGIE3, ISAE4, TAEE11, CPFE3, AURE3, SBSP3, CSMG3 |
| Petróleo, Gás, Biocombustíveis e Distribuição | 7 | PETR4, PETR3, PRIO3, BRAV3, VBBR3, UGPA3, CSAN3 |
| Mineração, Siderurgia e Papel & Celulose | 9 | VALE3, CMIN3, BRAP4, GGBR4, GOAU4, CSNA3, USIM5, SUZB3, KLBN11 |
| Indústria, Bens de Capital, Logística e Mobilidade | 7 | WEGE3, EMBJ3, POMO4, RENT3, RAIL3, MOTV3, VAMO3 |
| Varejo, Consumo, Alimentos e Bebidas | 11 | ABEV3, MBRF3, BEEF3, RADL3, ASAI3, LREN3, NATU3, VIVA3, AZZA3, MGLU3, CEAB3 |
| Construção Civil e Shoppings | 8 | CYRE3, CURY3, TEND3, DIRR3, MRVE3, ALOS3, MULT3, IGTI11 |
| Saúde, Bem-Estar e Educação | 7 | RDOR3, FLRY3, HYPE3, HAPV3, SMFT3, COGN3, YDUQ3 |
| Telecomunicações e Tecnologia | 3 | VIVT3, TIMS3, TOTS3 |

*Aviso Legal: Projeto de caráter estritamente informativo e educacional. Não constitui recomendação oficial de compra ou venda de valores mobiliários nos termos da Resolução CVM nº 20/2021.*

## Cotações de ações e FIIs

O fluxo Mercado IBOV e FIIs roda todos os dias, de hora em hora entre 10h37 e 18h37 (horário de Brasília) e permite execução manual. A coleta de 18h37 já inclui o pregão do dia se a fonte o disponibilizar. Antes das 18h20 usa-se a última barra diária de sessão anterior para a cópia de fechamento. Os registros são do Yahoo Finance via yfinance, com possíveis atrasos e revisões. A hora da coleta não é a da última negociação. Ausências preservam o último valor válido e a data de origem.

O aplicativo busca a publicação ao abrir, ao reconectar e no minuto 47 de cada hora, das 10h47 às 18h47 de Brasília, enquanto ativo. Retoma a sincronização ao voltar ao primeiro plano. Sem rede usa os fechamentos já salvos. Um aparelho desconectado ou suspenso não recebe novas publicações. Os horários do GitHub Actions podem sofrer atrasos.

O arquivo data/market.json contém os preços, variações, extremos e proventos disponíveis. A publicação agrega esses dados ao JSON do PWA. Variações usam preços de fechamento sem ajuste por dividendos, com referência na última sessão disponível até 30 ou 365 dias antes. O DY histórico soma as distribuições registradas nos últimos 365 dias e divide pelo preço. Os retornos projetados recalculam o potencial até os alvos originais, mantendo o valor projetado de proventos por unidade. Os pareceres e fundamentos não são gerados a cada consulta.

## Notas dos fundos

O catálogo contém 99 códigos. KISU11 e SNFF11 estão em liquidação e ficam sem nota. Cada fundo com dados suficientes recebe uma nota de mercado. Para cada indicador, o cálculo usa 10 × (quantidade de resultados piores + metade dos demais empatados) / (quantidade de registros válidos − 1). A média simples exige pelo menos cinco indicadores e é arredondada a uma casa decimal.

Entram DY e variação da cota em 12 meses, meses com distribuição nos 12 meses civis anteriores, mediana do volume financeiro de 60 pregões, volatilidade anualizada e queda máxima. Menor volatilidade e quedas menos profundas favorecem a nota. O comparativo inclui segmentos diferentes. A nota não considera o risco de crédito nem a qualidade da gestão.

## Documentos e premissas

As fichas cruzam o cadastro da B3 com os informes mensais e trimestrais da CVM pelo CNPJ. O sistema busca novas versões diariamente e mantém a competência, a data de entrega e o identificador. O informe mensal é a fonte do patrimônio, do VP por cota, das obrigações e das exposições. O trimestral fornece os imóveis acabados para renda, a vacância ponderada pela área informada e a maior posição entre os títulos de valor positivo. A vacância por área superior a 40% é retida para conferência de preenchimento, sem assumir que seja incorreta. Não há cálculo de vacância financeira a partir da física.

A consulta diária ao Fundos.NET procura fatos relevantes e relatórios gerenciais dos últimos 100 dias. O coletor tenta extrair trechos do último relatório legível para apoiar a revisão semanal. Bloqueios, documentos digitalizados ou campos ausentes podem impedir a leitura. Notícias do Google Notícias são listadas separadamente com título, data e link. A ausência de uma notícia ou documento na ficha não significa que o evento não ocorreu.

A estimativa de valor por renda usa o menor entre os proventos de 12 meses civis e o dobro dos últimos seis. Divide-se esse valor pelo DY mediano de fechamento de pelo menos quatro outros fundos da mesma categoria, expresso em fração. A variação potencial é a razão entre referência e preço menos um. O valor de referência usa o fechamento, enquanto a variação acompanha a cotação. Na ausência de parecer, os cenários alteram em ±10% a renda anual com o DY exigido constante. P/VP inferior a 0,2 ou superior a 3 suspende a referência até conferência de unidades. Esses limites são escolhas de triagem. Esta sensibilidade não mede valor intrínseco nem garante renda futura.

A nota de mercado, a ficha documental, a seleção mensal do arquivo e o parecer de IA têm naturezas e datas diferentes. Para confirmar um fato, consulte o documento original.

- [Informes mensais](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal)
- [Informes trimestrais](https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/)
- [Fundos.NET](https://fnet.bmfbovespa.com.br/fnet/publico/abrirGerenciadorDocumentosCVM)
