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
    path=next(p for p in z.namelist() if p.split("fii_")[1][:-9]==name)
    yield from csv.DictReader(io.TextIOWrapper(z.open(path),encoding='latin1'),delimiter=';')
def key(x):return x['CNPJ_Fundo_Classe'],x['Data_Referencia'],int(x['Versao'])
def code(s):return re.sub(r'\D','',s)
base='https://fnet.bmfbovespa.com.br/fnet/publico/'
def session():
    s=requests.Session()
    a=s.get(base+'abrirGerenciadorDocumentosCVM',timeout=15)
    m=re.search(r'name="_csrf" content="([^"]+)"|csrf_token ?= ?["\x27]([^"\x27]+)',a.text)
    if m:s.headers['CSRFToken']=m[1] or m[2]
    s.headers['X-Requested-With']='XMLHttpRequest'
    return s
def docs(s,cnpj):
    params={'o[0][dataEntrega]':'desc','idCategoriaDocumento':0,'idTipoDocumento':0,'idEspecieDocumento':0,'cnpj':cnpj,'cnpjFundo':cnpj,'s':0,'l':100,'situacao':'A','dataInicial':(today-dt.timedelta(days=100)).strftime('%d/%m/%Y'),'dataFinal':today.strftime('%d/%m/%Y')}
    r=s.get(base+'pesquisarGerenciadorDocumentosDados',params=params,timeout=15)
    r.raise_for_status()
    return r.json()['data']
def listed():
    a={}
    for n in range(1,12):
        r=b3('GetListFunds',language='pt-br',typeFund='FII',pageNumber=n,pageSize=100)
        a.update({i['acronym']+'11':i for i in r['results']})
        if n>=r['page']['totalPages']:break
    return a
def detail(i):
    return b3('GetDetailFund',language='pt-br',idFNET=i['id'],idCEM=i['acronym'],typeFund='FII')
try:
    ds=docs(session(),'11728688000147')
    print('RESULT',len(ds),str(ds[0])[:850])
    for d in ds:
        if 'gerencial' in str(d).lower(): print('RESULT',str(d)[:800]);break
except Exception as e:print('RESULT',e)
a=listed()
print('RESULT',len(a),set(symbols)-a.keys())
for k in ['PMLL11','TVRI11','PSEC11','PCIP11']:
    if k in a:print('RESULT',k,str(detail(a[k]))[:700])
q=archive('inf_trimestral',today.year)
print('RESULT',next(x for x in table(q,'imovel') if code(key(x)[0])=='11728688000147'))
