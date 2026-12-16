#!/usr/bin/env python3
"""
IBOV Radar — Pipeline de Coleta de Dados e Análise Fundamentalista com IA
=========================================================================
Coleta dados reais de mercado (B3 via yfinance / brapi.dev), indicadores macro
(API oficial do Banco Central - SGS) e notícias recentes (Google News RSS),
envia o pacote para a API do Gemini com Saída Estruturada (Pydantic JSON) e
salva o resultado em `data/ibov_data.json` no formato exato consumido pelo
protótipo `ibov_radar.html`.

Instalação das dependências:
    pip install yfinance requests google-genai pydantic

Configuração de variáveis de ambiente:
    export GEMINI_API_KEY="sua_chave_gemini"
    export BRAPI_TOKEN="opcional_token_brapi"   # opcional

Exemplos de uso:
    python ibov_pipeline.py --tickers PETR4 VALE3 ITUB4 WEGE3
    python ibov_pipeline.py --preset top15
    python ibov_pipeline.py --tickers BBSE3 CXSE3 --output data/ibov_data.json
"""

from __future__ import annotations

import argparse
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import requests
import yfinance as yf
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# Principais papéis líquidos do IBOVESPA (você pode expandir para toda a carteira teórica da B3)
IBOV_TOP15 = [
    "VALE3", "PETR4", "ITUB4", "BBDC4", "BBAS3",
    "WEGE3", "B3SA3", "ABEV3", "AXIA3", "RENT3",
    "SUZB3", "PRIO3", "BBSE3", "CXSE3", "RADL3",
]

CATEGORIES = {
  "Bancos, Serviços Financeiros e Seguros": [
    "ITUB4",
    "BBDC4",
    "BBDC3",
    "BPAC11",
    "BBAS3",
    "SANB11",
    "B3SA3",
    "ITSA4",
    "BBSE3",
    "CXSE3",
    "PSSA3"
  ],
  "Energia Elétrica e Saneamento": [
    "AXIA3",
    "ENEV3",
    "EQTL3",
    "CPLE3",
    "CMIG4",
    "ENGI11",
    "EGIE3",
    "ISAE4",
    "TAEE11",
    "CPFE3",
    "AURE3",
    "SBSP3",
    "CSMG3"
  ],
  "Petróleo, Gás, Biocombustíveis e Distribuição": [
    "PETR4",
    "PETR3",
    "PRIO3",
    "BRAV3",
    "VBBR3",
    "UGPA3",
    "CSAN3"
  ],
  "Mineração, Siderurgia e Papel & Celulose": [
    "VALE3",
    "CMIN3",
    "BRAP4",
    "GGBR4",
    "GOAU4",
    "CSNA3",
    "USIM5",
    "SUZB3",
    "KLBN11"
  ],
  "Indústria, Bens de Capital, Logística e Mobilidade": [
    "WEGE3",
    "EMBJ3",
    "POMO4",
    "RENT3",
    "RAIL3",
    "MOTV3",
    "VAMO3"
  ],
  "Varejo, Consumo, Alimentos e Bebidas": [
    "ABEV3",
    "MBRF3",
    "BEEF3",
    "RADL3",
    "ASAI3",
    "LREN3",
    "NATU3",
    "VIVA3",
    "AZZA3",
    "MGLU3",
    "CEAB3"
  ],
  "Construção Civil e Shoppings": [
    "CYRE3",
    "CURY3",
    "TEND3",
    "DIRR3",
    "MRVE3",
    "ALOS3",
    "MULT3",
    "IGTI11"
  ],
  "Saúde, Bem-Estar e Educação": [
    "RDOR3",
    "FLRY3",
    "HYPE3",
    "HAPV3",
    "SMFT3",
    "COGN3",
    "YDUQ3"
  ],
  "Telecomunicações e Tecnologia": [
    "VIVT3",
    "TIMS3",
    "TOTS3"
  ]
}
IBOV_ALL = [tk for group in CATEGORIES.values() for tk in group]

SYSTEM_PROMPT = """Você é um Analista de Investimentos Sênior (perfil CNPI / Gestor Long-Only) especializado em empresas listadas no IBOVESPA (B3).
Sua missão é analisar o cenário macroeconômico brasileiro, os dados financeiros reais fornecidos e as notícias recentes de uma empresa para produzir um diagnóstico fundamentalista rigoroso nos 6 pilares:
1. Saúde Financeira (dívida, liquidez ou sinistralidade/Basileia para financeiras/seguradoras)
2. Lucratividade (margens, ROE, ROIC, geração de caixa)
3. Alocação & CAPEX (investimentos, M&A, payout e dividendos)
4. Vantagens (Moat) (poder de precificação, escala, barreiras de entrada)
5. Governança (segmento B3, alinhamento, risco regulatório/estatal)
6. Valuation (múltiplos atuais frente ao histórico e pares)

REGRAS OBRIGATÓRIAS:
- Use EXCLUSIVAMENTE os números fornecidos no contexto de entrada; não invente receitas, lucros ou cotações.
- Seja independente e cético: destaque tanto Bandeiras Verdes quanto Bandeiras Vermelhas.
- Calcule preços-alvo (12 meses), zona de compra (com margem de segurança), ponto de invalidação (stop) e 3 cenários coerentes (Pessimista, Base, Otimista).
- Escreva todo o conteúdo em português do Brasil, de forma objetiva e profissional.
"""


# ==================== ESQUEMA JSON (EXATO PARA ibov_radar.html) ====================
class MultipleItem(BaseModel):
    label: str
    value: str


class NewsItem(BaseModel):
    date: str
    text: str


class PillarItem(BaseModel):
    name: Literal[
        "Saúde Financeira",
        "Lucratividade",
        "Alocação & CAPEX",
        "Vantagens (Moat)",
        "Governança",
        "Valuation",
    ]
    score: float = Field(ge=0.0, le=10.0)
    detail: str


class ScenarioItem(BaseModel):
    name: Literal["Pessimista", "Base", "Otimista"]
    prem: str
    price: float
    upside: float
    dy: float
    total: float


class SimDefaults(BaseModel):
    lpa: float
    lpaMin: float
    lpaMax: float
    pl: float
    plMin: float
    plMax: float
    payout: int
    margin: int


class CompareMetrics(BaseModel):
    pl: str
    pvp: str
    roe: str
    dy: str


class StockAnalysis(BaseModel):
    ticker: str
    name: str
    sector: str
    governanceTag: str
    database: str
    price: float
    var30d: float
    var12m: float
    min52: float
    max52: float
    marketCap: str
    overallScore: float = Field(ge=0.0, le=10.0)
    verdictPersonal: Literal["Compra Forte", "Compra", "Neutro (Manter)", "Venda"]
    verdictEdu: Literal["Perfil Muito Atrativo", "Perfil Atrativo", "Perfil Equilibrado", "Cautela"]
    verdictTone: Literal["emerald", "amber", "rose"]
    buyZone: str
    buyMin: float
    buyMax: float
    buyStatus: str
    targetPrice: float
    baseUpside: float
    baseDY: float
    baseTotalReturn: float
    stopPrice: str
    stopNote: str
    summary: str
    multiples: list[MultipleItem]
    news: list[NewsItem]
    pillars: list[PillarItem]
    greenFlags: list[str]
    redFlags: list[str]
    methodology: str
    scenarios: list[ScenarioItem]
    bullTriggers: list[str]
    bearTriggers: list[str]
    profile: str
    sim: SimDefaults
    compareMetrics: CompareMetrics


# ==================== 1. COLETA MACRO (BANCO CENTRAL + IBOV) ====================
def fetch_bcb_sgs(series_id: int) -> dict | None:
    """Consulta o último valor de uma série oficial no SGS do Banco Central."""
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados/ultimos/1?formato=json"
    try:
        resp = requests.get(url, timeout=12)
        resp.raise_for_status()
        data = resp.json()
        return data[0] if data else None
    except Exception as exc:
        print(f"[AVISO] Falha ao consultar BCB SGS {series_id}: {exc}")
        return None


def fetch_macro_brasil() -> dict:
    """Coleta Selic (432), IPCA 12m (13522), PTAX Dólar (1) e pontuação do IBOVESPA."""
    selic = fetch_bcb_sgs(432)
    ipca12m = fetch_bcb_sgs(13522)
    ptax = fetch_bcb_sgs(1)

    ibov_points = None
    try:
        ibov_hist = yf.Ticker("^BVSP").history(period="5d")
        if not ibov_hist.empty:
            ibov_points = round(float(ibov_hist["Close"].iloc[-1]), 2)
    except Exception as exc:
        print(f"[AVISO] Falha ao consultar IBOVESPA (^BVSP): {exc}")

    return {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "ibovespa_pontos": ibov_points,
        "selic_meta_aa": float(selic["valor"]) if selic else None,
        "selic_data": selic["data"] if selic else None,
        "ipca_12m_pct": float(ipca12m["valor"]) if ipca12m else None,
        "dolar_ptax": float(ptax["valor"]) if ptax else None,
        "dolar_data": ptax["data"] if ptax else None,
    }


# ==================== 2. COLETA DE DADOS DO ATIVO (B3) ====================
def format_brl_billions(value: float | None) -> str:
    if not value:
        return "N/D"
    if abs(value) >= 1e9:
        return f"R$ {value / 1e9:,.2f} bi".replace(",", "X").replace(".", ",").replace("X", ".")
    if abs(value) >= 1e6:
        return f"R$ {value / 1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fetch_stock_market_data(ticker: str) -> dict:
    """Coleta cotação, variações e indicadores fundamentalistas via yfinance (e brapi opcional)."""
    clean_ticker = ticker.upper().replace(".SA", "").strip()
    yf_ticker = yf.Ticker(f"{clean_ticker}.SA")
    info = yf_ticker.info or {}
    hist = yf_ticker.history(period="1y")

    if hist.empty:
        raise ValueError(f"Sem histórico de negociação na B3 para {clean_ticker}.SA")

    closes = hist["Close"].dropna()
    last_price = float(closes.iloc[-1])
    last_date = closes.index[-1].strftime("%d/%m/%Y")

    # Variação ~30 dias corridos (~21 pregões) e 12 meses
    idx_30d = max(0, len(closes) - 22)
    var_30d = ((last_price / float(closes.iloc[idx_30d])) - 1.0) * 100.0
    var_12m = ((last_price / float(closes.iloc[0])) - 1.0) * 100.0

    min_52 = float(hist["Low"].min())
    max_52 = float(hist["High"].max())

    # Dados extras opcionais via brapi.dev se o usuário configurar BRAPI_TOKEN
    brapi_extra = {}
    brapi_token = os.getenv("BRAPI_TOKEN")
    if brapi_token:
        try:
            r = requests.get(
                f"https://brapi.dev/api/quote/{clean_ticker}",
                params={"fundamental": "true", "dividends": "true", "token": brapi_token},
                timeout=12,
            )
            if r.ok and r.json().get("results"):
                brapi_extra = r.json()["results"][0]
        except Exception as exc:
            print(f"[AVISO] Falha opcional na brapi.dev para {clean_ticker}: {exc}")

    return {
        "ticker": clean_ticker,
        "name": info.get("longName") or info.get("shortName") or clean_ticker,
        "sector": info.get("sector") or "B3 / IBOVESPA",
        "industry": info.get("industry") or "",
        "last_date": last_date,
        "price": round(last_price, 2),
        "var30d_pct": round(var_30d, 2),
        "var12m_pct": round(var_12m, 2),
        "min52": round(min_52, 2),
        "max52": round(max_52, 2),
        "market_cap_brl": info.get("marketCap"),
        "market_cap_fmt": format_brl_billions(info.get("marketCap")),
        "pe_trailing": info.get("trailingPE"),
        "pe_forward": info.get("forwardPE"),
        "price_to_book": info.get("priceToBook"),
        "ev_to_ebitda": info.get("enterpriseToEbitda"),
        "dividend_yield_pct": round(info["dividendYield"] * 100, 2) if info.get("dividendYield") else None,
        "payout_ratio_pct": round(info["payoutRatio"] * 100, 2) if info.get("payoutRatio") else None,
        "roe_pct": round(info["returnOnEquity"] * 100, 2) if info.get("returnOnEquity") else None,
        "roa_pct": round(info["returnOnAssets"] * 100, 2) if info.get("returnOnAssets") else None,
        "profit_margin_pct": round(info["profitMargins"] * 100, 2) if info.get("profitMargins") else None,
        "ebitda_margin_pct": round(info["ebitdaMargins"] * 100, 2) if info.get("ebitdaMargins") else None,
        "gross_margin_pct": round(info["grossMargins"] * 100, 2) if info.get("grossMargins") else None,
        "total_revenue": format_brl_billions(info.get("totalRevenue")),
        "net_income": format_brl_billions(info.get("netIncomeToCommon")),
        "total_debt": format_brl_billions(info.get("totalDebt")),
        "total_cash": format_brl_billions(info.get("totalCash")),
        "current_ratio": info.get("currentRatio"),
        "trailing_eps": info.get("trailingEps"),
        "forward_eps": info.get("forwardEps"),
        "beta": info.get("beta"),
        "target_mean_analyst": info.get("targetMeanPrice"),
        "brapi_available": bool(brapi_extra),
    }


# ==================== 3. COLETA DE NOTÍCIAS RECENTES (RSS) ====================
def fetch_recent_news(ticker: str, company_name: str, limit: int = 6) -> list[dict]:
    """Busca manchetes recentes no Google News RSS em português para o ativo."""
    query = urllib.parse.quote(f"{ticker} OR {company_name.split()[0]} B3 ações")
    url = f"https://news.google.com/rss/search?q={query}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    items: list[dict] = []
    try:
        resp = requests.get(url, timeout=12)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            items.append({"date": pub_date[:16], "title": title})
    except Exception as exc:
        print(f"[AVISO] Falha ao buscar notícias RSS para {ticker}: {exc}")
    return items


# ==================== 4. ANÁLISE ESTRUTURADA VIA GEMINI API ====================
def analyze_with_gemini(
    client: genai.Client,
    macro_data: dict,
    stock_data: dict,
    news_list: list[dict],
    model_name: str = "gemini-3.5-flash-lite",
) -> dict:
    """Envia os dados reais coletados para o Gemini e garante saída JSON no esquema do frontend."""
    user_payload = {
        "cenario_macro_brasil": macro_data,
        "dados_mercado_e_fundamentos": stock_data,
        "noticias_recentes": news_list,
    }

    prompt = (
        "Com base exclusivamente no pacote JSON de dados reais abaixo, produza a análise "
        "fundamentalista completa para o frontend IBOV Radar.\n"
        "Garanta coerência matemática entre cotação atual, preços-alvo, upside (%), DY (%) e retorno total (%).\n\n"
        f"DADOS DE ENTRADA:\n{json.dumps(user_payload, ensure_ascii=False, indent=2)}"
    )

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=StockAnalysis,
        ),
    )

    parsed = StockAnalysis.model_validate_json(response.text)
    return parsed.model_dump()


# ==================== 5. ORQUESTRADOR & CACHE INCREMENTAL ====================
def run_pipeline(tickers: list[str], output_path: Path, model_name: str, delay: float) -> None:
    if not os.getenv("GEMINI_API_KEY"):
        print("[ERRO] Defina a variável de ambiente GEMINI_API_KEY antes de executar.")
        sys.exit(1)

    client = genai.Client()

    # Carrega cache existente para atualização incremental
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        try:
            db = json.loads(output_path.read_text(encoding="utf-8"))
        except Exception:
            db = {"updated_at": "", "macro": {}, "stocks": {}}
    else:
        db = {"updated_at": "", "macro": {}, "stocks": {}}

    print("-> Coletando cenário macroeconômico (Banco Central / IBOVESPA)...")
    macro_data = fetch_macro_brasil()
    db["macro"] = macro_data
    db["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    gate = Lock()
    next_call = 0.0

    def process(tk):
        nonlocal next_call
        market_data = fetch_stock_market_data(tk)
        news = fetch_recent_news(tk, market_data["name"])
        for attempt in range(7):
            with gate:
                time.sleep(max(0, next_call - time.monotonic()))
                next_call = time.monotonic() + max(5, delay)
            try:
                analysis = analyze_with_gemini(client, macro_data, market_data, news, model_name)
                break
            except Exception as exc:
                code = getattr(exc, "code", None)
                if code == 429 and "per minute" in str(exc).lower() and attempt < 6:
                    with gate:
                        next_call = max(next_call, time.monotonic()+62)
                    continue
                if code not in (500, 502, 503, 504) or attempt == 6:
                    raise
                time.sleep(min(40, 5 * 2**attempt))
        analysis.update(ticker=tk, price=market_data["price"], database=market_data["last_date"])
        analysis["category"] = next((name for name, group in CATEGORIES.items() if tk in group), "Outros")
        return analysis

    updated = 0
    futures = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for idx, raw in enumerate(tickers):
            tk = raw.upper().removesuffix(".SA").strip()
            if idx and delay > 0:
                time.sleep(delay)
            futures[pool.submit(process, tk)] = tk
        for future in as_completed(futures):
            tk = futures[future]
            try:
                analysis = future.result()
                db["stocks"][tk] = analysis
                # Salva após cada ativo para não perder progresso em execuções longas
                output_path.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
                updated += 1
                print(
                    f"   OK: {tk} | Cotação R$ {analysis['price']:.2f} | "
                    f"Nota {analysis['overallScore']:.1f} | Alvo R$ {analysis['targetPrice']:.2f} "
                    f"({analysis['verdictPersonal']})"
                )
            except Exception as exc:
                print(f"   [ERRO] Falha ao processar {tk}: {exc}")
    
    for tk, row in db["stocks"].items():
        row["category"] = next((name for name, group in CATEGORIES.items() if tk in group), "Outros")
    if updated:
        output_path.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    if not updated:
        raise SystemExit("Nenhum ativo atualizado.")
    print(f"Ativos atualizados: {updated}/{len(tickers)}")
    print(f"\nConcluído! Base salva em: {output_path.resolve()}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline Python para alimentar o IBOV Radar com ativos reais da B3."
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        help="Lista de tickers da B3 (ex: PETR4 VALE3 ITUB4 WEGE3).",
    )
    parser.add_argument(
        "--preset",
        choices=["top15", "ibov"],
        help="Usa a lista dos 15 mais líquidos (top15) ou toda a carteira do IBOVESPA (ibov - 76 ativos).",
    )
    parser.add_argument(
        "--output",
        default="data/ibov_data.json",
        help="Caminho do arquivo JSON de saída (padrão: data/ibov_data.json).",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.5-flash-lite",
        help="Modelo Gemini utilizado na geração estruturada (padrão: gemini-3.5-flash-lite).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Intervalo em segundos entre requisições para respeitar limites de API.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.tickers:
        selected = args.tickers
    elif args.preset == "ibov":
        selected = IBOV_ALL
    elif args.preset == "top15":
        selected = IBOV_TOP15
    else:
        selected = ["WEGE3", "BBSE3", "CXSE3"]
    run_pipeline(
        tickers=selected,
        output_path=Path(args.output),
        model_name=args.model,
        delay=args.delay,
    )