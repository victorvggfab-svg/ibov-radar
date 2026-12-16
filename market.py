"""Séries de mercado independentes dos pareceres de IA."""
import json, math, re, time
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import yfinance as yf

tz=ZoneInfo('America/Sao_Paulo')
now=datetime.now(tz)
path=Path('data/market.json')
html=Path('index.html').read_text()
stocks=sum(json.loads(re.search(r'const groups = (.*);',html)[1]).values(),[])
funds=re.findall(r"ticker: '([A-Z0-9]+)'",html.split('const IFIX_CATALOG = [')[1].split('];')[0])
symbols=stocks+funds
assert len(set(symbols))==len(symbols)==175
db=json.loads(path.read_text()) if path.exists() else {'live':{},'close':{}}

def clean(v):
    return round(float(v),4) if math.isfinite(v) else None

def record(frame, at, fund):
    end=frame.index[-1].date()
    year=frame[frame.index.date> end-timedelta(days=365)]
    value=float(frame.Close.iloc[-1])
    if not math.isfinite(value) or value<=0: raise ValueError('preço inválido')
    out=dict(price=round(value,2),day=end.isoformat(),at=at,
             min52=clean(year.Low.min()),max52=clean(year.High.max()))
    for k,d in [('var30d',30),('var12m',365)]:
        past=frame[frame.index.date<=end-timedelta(days=d)]
        if len(past) and past.Close.iloc[-1]>0:
            out[k]=clean(100*(value/past.Close.iloc[-1]-1))
    if 'Dividends' in year:
        div=year.Dividends[year.Dividends>0]
        if len(div):
            out.update(lastDiv=clean(div.iloc[-1]),divDate=div.index[-1].date().isoformat(),
                       dy12m=clean(100*div.sum()/value))
    if fund:
        # Risco de preço, sem reinvestimento de proventos. Exclui o dia parcial do volume.
        full=year.iloc[:-1] if at else year
        if len(full)>=60:
            out['volatility']=clean(full.Close.pct_change().std()*math.sqrt(252)*100)
            out['drawdown']=clean(100*(full.Close/full.Close.cummax()-1).min())
            out['turnover']=clean((full.Close*full.Volume).tail(60).median())
        if 'Dividends' in frame and frame.index[0].date()<=end-timedelta(days=365):
            # Doze meses civis encerrados, com meses sem registros explicitados.
            month=end.year*12+end.month
            paid=frame.Dividends.groupby(frame.index.year*12+frame.index.month).sum()
            out['income']=[clean(paid.get(i,0)) for i in range(month-12,month)]
    return out

def collect(tk):
    # Fundos com liquidação comunicada permanecem no catálogo, sem cotação artificial.
    if tk in {'KISU11','SNFF11'}: return tk,None,None
    for attempt in range(2):
        try:
            frame=yf.Ticker(tk+'.SA').history(period='2y',interval='1d',auto_adjust=False,timeout=10,raise_errors=True)
            frame=frame.dropna(subset=['Close']).sort_index()
            frame=frame[(frame.index.date<=now.date()) & (frame.Close>0)]
            if frame.empty: raise ValueError('sem negociação')
            day=frame.index[-1].date()
            if (now.date()-day).days>10: raise ValueError('série desatualizada '+str(day))
            closed=frame if now.hour>=18 and (now.hour>18 or now.minute>=20) else frame[frame.index.date<now.date()]
            final=record(closed,None,tk in funds) if len(closed) else None
            live=record(frame,now.strftime('%H:%M') if day==now.date() and day not in closed.index.date else None,tk in funds)
            return tk,live,final
        except Exception as exc:
            if attempt: print('::warning::'+tk+' '+str(exc)[:110])
            else: time.sleep(2)
    return tk,None,None

if __name__=='__main__':
    ok=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for tk,current,final in pool.map(collect,symbols):
            if current is None: continue
            ok.append(tk)
            for key,item in [('live',current),('close',final)]:
                if item and item['day']>=db[key].get(tk,{}).get('day',''):
                    db[key][tk]=item
    print('Ações',len(set(ok)&set(stocks)),'FIIs',len(set(ok)&set(funds)),'fechamentos',len(db['close']))
    if not ok: raise SystemExit('Sem cotações válidas. Mantida a última publicação.')
    db['missing']=sorted(set(symbols)-set(ok))
    db['checked']=now.isoformat(timespec='minutes')
    db['stale']=sorted(tk for tk,q in db['live'].items() if q['day']<max(v['day'] for v in db['live'].values()))
    print('Última negociação anterior à sessão mais recente:',db['stale'])
    path.write_text(json.dumps(db,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n')
