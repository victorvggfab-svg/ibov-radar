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
def sample():
    for kind in ['inf_mensal','inf_trimestral']:
        try:
            z=archive(kind,today.year)
            for n in z.namelist():
                print('RESULT',n,z.read(n).decode('latin1').splitlines()[0][:1250])
        except Exception as e: print('RESULT',e)
    items=b3('GetListFunds',language='pt-br',typeFund='FII',pageNumber=1,pageSize=1000)['results']
    print('RESULT',len(items))
    x=next(i for i in items if i['acronym']=='HGLG')
    fund=b3('GetDetailFund',language='pt-br',idFNET=x['id'],idCEM='HGLG',typeFund='FII')
    print('RESULT',str(fund)[:800])
    print('RESULT',str(b3('GetListedDocuments',identifierFund='HGLG',typeFund=7,cnpj=fund['cnpj'],dateInitial=str(today-dt.timedelta(days=60)),dateFinal=str(today),pageNumber=1,pageSize=100))[:750])
sample()
