# IBOV Radar — Guia de Publicação Automática (GitHub Pages + GitHub Actions)

Este pacote contém tudo o que você precisa para colocar o **IBOV Radar** no ar 24h por dia, atualizando automaticamente os ativos do IBOVESPA com a API do Gemini, sem precisar deixar seu computador ligado.

## O que vem neste pacote
- `index.html`: Interface web completa (já vem com 7 ativos de dez/2026 embutidos e carrega automaticamente `data/ibov_data.json` assim que publicado).
- `ibov_pipeline.py`: Script Python que consulta B3 (`yfinance`), Banco Central (Selic/IPCA/Dólar), notícias RSS e gera o JSON estruturado via Gemini API.
- `.github/workflows/atualizar.yml`: Robô agendado no GitHub Actions (roda toda sexta-feira às 18h BRT e também sob demanda).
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

O agendamento de sexta-feira às 18h de Brasília usa `ibov` (76 ativos). Em **Actions → Atualizar Dados IBOV Radar → Run workflow**, escolha `top15` (padrão manual) ou `ibov`. Uma lista de códigos separados por espaços, como `PETR4 VALE3`, prevalece sobre a seleção. A atualização parcial preserva as demais análises. Confira a data individual e os erros no registro da execução, pois um resultado parcial também pode ser publicado.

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

O arquivo data/market.json contém os preços, variações, extremos e proventos disponíveis. A publicação agrega esses dados ao JSON do PWA. Variações usam preços de fechamento sem ajuste por dividendos, com referência na última sessão disponível até 30 ou 365 dias antes. O DY histórico soma as distribuições registradas nos últimos 365 dias e divide pelo preço. Os retornos projetados recalculam o potencial até os alvos originais, mantendo o valor projetado de proventos por unidade. Os pareceres e fundamentos não são gerados a cada consulta. O fluxo semanal de IA cobre apenas ações. Os três pareceres de FIIs continuam manuais.
