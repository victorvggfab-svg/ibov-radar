import requests,base64,json,csv,zipfile,io,re,datetime as dt,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
today=dt.datetime.now(ZoneInfo('America/Sao_Paulo')).date()
def fetch(url):
    r=requests.get(url,timeout=20)
    r.raise_for_status()
    return r.content
def b3(route,**params):
    code=base64.b64encode(json.dumps(params,separators=(',',':')).encode()).decode()
    return json.loads(fetch('https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/'+route+'/'+code))
def archive(kind,year):
    url=f'https://dados.cvm.gov.br/dados/FII/DOC/{kind.upper()}/DADOS/{kind}_fii_{year}.zip'
    return zipfile.ZipFile(io.BytesIO(fetch(url)))
html=Path('index.html').read_text().split('const IFIX_CATALOG = [')[1].split('];')[0]
symbols=sorted(set(re.findall("ticker: '([A-Z0-9]+)'",html))-{'SNFF11','KISU11'})
assert len(symbols)==97
def table(z,name):
    path=next(p for p in z.namelist() if p.endswith('_'+name+'_'+p[-8:]))
    yield from csv.DictReader(io.TextIOWrapper(z.open(path),encoding='latin1'),delimiter=';')
def key(x):return x['CNPJ_Fundo_Classe'],x['Data_Referencia'],int(x['Versao'])
def code(s):return re.sub(r'\D','',s)
z=archive('inf_mensal',today.year)
ids={}
for x in table(z,'geral'):
    k=x['Codigo_ISIN'].strip().upper()[2:6]+'11'
    if k in symbols and (k not in ids or key(x)[1:]>key(ids[k])[1:]):ids[k]=x
print('RESULT',len(ids),set(symbols)-ids.keys())
for n in ['complemento','ativo_passivo']:
    print('RESULT',next(x for x in table(z,n) if key(x)==key(ids['HGLG11'])))
for t in ['FII',7]:
    try:
        a=b3('GetListFunds',language='pt-br',typeFund=t,pageNumber=1,pageSize=100)
        print('RESULT',str(a)[:350])
    except Exception as e:print('RESULT',e)
for typ in [7,'FII']:
    try:
        a=b3('GetListedDocuments',identifierFund='HGLG',typeFund=typ,cnpj=code(key(ids['HGLG11'])[0]),dateInitial=str(today-dt.timedelta(days=75)),dateFinal=str(today),pageNumber=1,pageSize=100)
        print('RESULT',str(a)[:800])
    except Exception as e:print('RESULT',e)
q=archive('inf_trimestral',today.year)
print('RESULT',next(x for x in table(q,'imovel') if key(x)[0]==key(ids['HGLG11'])[0]))
