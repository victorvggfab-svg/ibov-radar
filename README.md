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

### 4. Publique o site gratuitamente (GitHub Pages ou Vercel)
- **Pelo GitHub Pages (mais rápido)**:
  1. Em **Settings → Pages**, em *Build and deployment → Source*, selecione **Deploy from a branch**.
  2. Em *Branch*, escolha **main** e pasta **/ (root)** e clique em **Save**.
  3. Em 1 a 2 minutos, o GitHub exibirá o link público do seu site (`https://seu-usuario.github.io/ibov-radar/`).
- **Ou pela Vercel**:
  1. Acesse [vercel.com](https://vercel.com), conecte sua conta GitHub, importe o repositório `ibov-radar` e clique em **Deploy**.

### 5. Execute a primeira atualização manual
1. No repositório do GitHub, clique na aba **Actions**.
2. No menu lateral, clique em **Atualizar Dados IBOV Radar**.
3. Clique no botão **Run workflow** (você pode deixar em branco para atualizar os 15 principais ativos do IBOVESPA ou digitar tickers específicos, como `PETR4 VALE3 ITUB4 WEGE3 SUZB3`).
4. Assim que o check verde aparecer, recarregue o link do seu site: os novos ativos estarão carregados automaticamente!

---

*Aviso Legal: Projeto de caráter estritamente informativo e educacional. Não constitui recomendação oficial de compra ou venda de valores mobiliários nos termos da Resolução CVM nº 20/2021.*
