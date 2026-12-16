"""Primeira cobertura de fichas sem parecer. Nunca sobrescreve um parecer existente."""
import json, os, time, threading, subprocess
from concurrent.futures import ThreadPoolExecutor
import ibov_pipeline as api
from pathlib import Path

path=Path('data/ibov_data.json')
db=json.loads(path.read_text())
docs=json.loads(Path('data/fundos.json').read_text())
quotes=json.loads(Path('data/market.json').read_text())['close']
pending=sorted((api.IFIX_SET & docs.keys() & quotes.keys())-db.setdefault('fiis',{}).keys()-{'KISU11','SNFF11'})
if not pending:raise SystemExit(0)
assert os.getenv('GEMINI_API_KEY')
macro=api.fetch_macro_brasil()
lock=threading.Lock()
after=0
stop=threading.Event()
def review(k):
    global after
    d=docs[k]
    q=quotes[k]
    vp=d['vp']
    price=q['price']
    ratio=price/vp
    blocked=not .2<=ratio<=3
    if not q.get('dy12m') or not d.get('verified'):return
    info=dict(ticker=k,name=d['name'],price=price,last_date=q['day'],historico=q,informe=d,
              vp_per_share=vp,p_vp=ratio,last_monthly_div_brl=q.get('lastDiv'),dy_12m_pct=q['dy12m'],
              aviso='P/VP extremo. Destaque necessidade de conferir a unidade e eventos societários. Não presuma desconto realizável.' if blocked else '')
    with lock:
        time.sleep(max(0,after-time.monotonic()))
        if stop.is_set():return
        after=time.monotonic()+5.2
    try:
        a=api.analyze_fii_with_gemini(api.genai.Client(),macro,info,d.get('news',[]))
        a.update(ticker=k,database=q['day'],price=price,vpc=vp,pvp=ratio,lastDiv=q.get('lastDiv'),
                 dy12m=q['dy12m'],liquidity=api.format_brl_billions(q.get('turnover'))+'/dia',
                 reviewDate=api.now_brt_strings()[0][:10],reportDate=d['date'])
        if len(a['pillars'])!=6 or len(a['scenarios'])!=3:raise ValueError('Estrutura incompleta')
        json.dumps(a,allow_nan=False)
        return k,a
    except Exception as exc:
        print('RESULT pendente',k,type(exc).__name__)
        if getattr(exc,'code',None)==429 and 'per minute' not in str(exc).lower():stop.set()

with ThreadPoolExecutor(4) as pool:
    for start in range(0,len(pending),20):
        if stop.is_set():break
        updated=dict(x for x in pool.map(review,pending[start:start+20]) if x)
        if not updated:break
        db['fiis'].update(updated)
        db['updated_at'],db['updated_at_brt']=api.now_brt_strings()
        db['initial_coverage']={'updated_at':db['updated_at'],'count':len(db['fiis'])}
        path.write_text(json.dumps(db,ensure_ascii=False,indent=2,allow_nan=False))
        print('RESULT pareceres',len(db['fiis']))
        for cmd in [['add',str(path)],['commit','-m','Integra lote de pareceres documentais dos FIIs'],['pull','--rebase','origin','main'],['push','origin','HEAD:main']]:
            subprocess.run(['git',*cmd],check=True)
if set(pending)-db['fiis'].keys():print('::warning::Há fichas pendentes para a revisão semanal.')
