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
    m=re.search(r'name="_csrf"\s+content="([^"]+)"|csrf_token ?= ?["\x27]([^"\x27]+)',a.text)
    if m:s.headers['CSRFToken']=m[1] or m[2]
    s.headers['X-Requested-With']='XMLHttpRequest'
    return s
def docs(s,cnpj):
    params={"d":1,"_":int(time.time()*1000),'o[0][dataEntrega]':'desc','idCategoriaDocumento':0,'idTipoDocumento':0,'idEspecieDocumento':0,'cnpj':cnpj,'cnpjFundo':cnpj,'s':0,'l':100,'situacao':'A','dataInicial':(today-dt.timedelta(days=100)).strftime('%d/%m/%Y'),'dataFinal':today.strftime('%d/%m/%Y')}
    r=s.get(base+'pesquisarGerenciadorDocumentosDados',params=params,timeout=15)
    r.raise_for_status()
    if not r.text.strip().startswith("{"):raise ValueError("Consulta documental indisponível")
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
import math,collections,xml.etree.ElementTree as ET
def num(v):
    try:
        n=float(v.replace(',','.'))
        return n if math.isfinite(n) else None
    except Exception:return None
path=Path('data/fundos.json')
db=json.loads(path.read_text()) if path.exists() else {}
aliases={'PMLL11':'26499833000132','TVRI11':'14410722000129','PSEC11':'35507457000171','PCIP11':'28729197000113'}
def cvm():
    z=archive('inf_mensal',today.year-(today.month==1))
    rows=sorted(table(z,'geral'),key=lambda x:key(x)[1:],reverse=True)
    byid={}
    byisin={}
    for x in rows:
        byid.setdefault(code(key(x)[0]),x)
        byisin.setdefault(x['Codigo_ISIN'].strip().upper()[2:6]+'11',x)
    comp={key(x):x for x in table(z,'complemento')}
    balance={key(x):x for x in table(z,'ativo_passivo')}
    try:a=listed()
    except Exception:a={}
    def verify(k):
        if k not in a:return k,None
        try:
            d=detail(a[k])
            if d["acronym"].strip()==k[:4] and len(code(d["cnpj"]))==14:return k,code(d["cnpj"])
        except Exception:pass
        return k,None
    verified={k:f["verified"] for k,f in db.items() if f.get("verified") and today.day!=1}
    with ThreadPoolExecutor(3) as pool:verified.update(pool.map(verify,set(symbols)-verified.keys()))
    print('RESULT verified',sum(bool(v) for v in verified.values()),[k for k,v in verified.items() if not v])
    for k in symbols:
        cnpj=verified.get(k) or db.get(k,{}).get('verified') or aliases.get(k)
        if not cnpj:
            db.pop(k,None)
            continue
        x=byid.get(cnpj)
        if k in db and code(db[k]['cnpj'])!=cnpj:
            print('RESULT corrigido',k,cnpj)
            del db[k]
        if not x:continue
        i=key(x)
        if i not in comp or i not in balance:continue
        m,b=comp[i],balance[i]
        v=num(m['Valor_Patrimonial_Cotas'])
        if not v or v<=0:continue
        f=db.setdefault(k,{})
        if f.get('date','')>i[1]:continue
        f.update(verified=cnpj,cnpj=i[0],date=i[1],version=i[2],isin=x['Codigo_ISIN'],name=x['Nome_Fundo_Classe'],segment=x['Segmento_Atuacao'],admin=x['Nome_Administrador'],management=x['Tipo_Gestao'],issued=x['Data_Entrega'],vp=v,pl=num(m['Patrimonio_Liquido']),holders=num(m['Total_Numero_Cotistas']),assets=num(m['Valor_Ativo']),listed=k in a)
        for field in ['Total_Passivo','Direitos_Bens_Imoveis','CRI','CRI_CRA','FII','Total_Necessidades_Liquidez','Obrigacoes_Aquisicao_Imoveis','Obrigacoes_Securitizacao_Recebiveis']:
            f[field]=num(b.get(field))
    print('RESULT mensal',len(db),set(symbols)-db.keys())
def quarterly():
    q=archive('inf_trimestral',today.year-(today.month<=4))
    byid={code(f['cnpj']):f for f in db.values()}
    latest={}
    for x in table(q,'geral'):
        i=key(x)
        if code(i[0]) in byid:latest[i[0]]=max(i,latest.get(i[0],i))
    properties=collections.defaultdict(list)
    holdings=collections.defaultdict(list)
    for n,group in [('imovel',properties),('ativo',holdings)]:
        for x in table(q,n):
            i=key(x)
            if i==latest.get(i[0]):group[i].append(x)
    for i in latest.values():
        f=byid[code(i[0])]
        if f.get('quarter','')>i[1]:continue
        items=[x for x in properties[i] if x['Classe']=='Imóveis para renda acabados']
        valid=[x for x in items if num(x['Percentual_Vacancia'])!=None and 0<=num(x['Percentual_Vacancia'])<=1 and (num(x['Area']) or 0)>0]
        size=sum(num(x['Area']) for x in valid)
        vacant=sum(num(x['Area'])*num(x['Percentual_Vacancia']) for x in valid)
        positions=[x for x in holdings[i] if (num(x['Valor']) or 0)>0]
        total=sum(num(x['Valor']) for x in positions)
        if size and vacant/size>.4:print('RESULT anomalia',f['isin'],valid[0]['Percentual_Vacancia'],valid[0]['Percentual_Locado'])
        f.update(quarter=i[1],buildings=len(items),sample=len(valid),vacancy=100*vacant/size if size and vacant/size<=.4 else None,positions=len(positions),largest=100*max(num(x['Valor']) for x in positions)/total if total else None)
def news(k):
    url='https://news.google.com/rss/search?q='+k+'%20when:30d&hl=pt-BR&gl=BR&ceid=BR:pt-419'
    try:
        items=ET.fromstring(fetch(url)).findall('.//item')
        db[k]['news']=[dict(title=x.findtext('title'),date=x.findtext('pubDate')[:16],url=x.findtext('link')) for x in items if k in x.findtext('title').upper()][:3]
        db[k]['newsCheck']=str(today)
    except Exception:pass
def save():
    path.write_text(json.dumps(db,ensure_ascii=False,sort_keys=True,allow_nan=False))
cvm()
quarterly()
save()
def publications():
    s=session()
    failures=0
    for k,f in db.items():
        try:
            data=docs(s,f['cnpj'])
            if not data:continue
            if k==sorted(db)[0]:print('RESULT campos',list(data[0]))
            records=[]
            for item in data:
                label=' '.join(str(item.get(key) or '') for key in ['categoriaDocumento','tipoDocumento','especieDocumento']).strip()
                if not re.search('gerencial|fato relevante|comunicado ao mercado',label,re.I):continue
                doc_id=int(item['id'])
                url=base+'downloadDocumento?id='+str(doc_id)
                records.append(dict(date=str(item.get('dataEntrega',''))[:10],title=label,url=url))
                if 'gerencial' in label.lower() and f.get('pdf')!=url and not any('gerencial' in x['title'].lower() for x in records[:-1]):
                    try:
                        from pypdf import PdfReader
                        pdf=PdfReader(io.BytesIO(fetch(url)))
                        lines=[]
                        for page in pdf.pages[:25]:
                            for line in page.extract_text().splitlines():
                                if re.search(r'vacância|inadimplência|alavancagem|garantias|resultado recorrente|LTV|WAULT',line,re.I) and len(line)<220:
                                    lines.append(line)
                        if lines:f.update(pdf=url,excerpt=lines[:15])
                    except Exception:pass
            f.update(docs=records[:12],docsCheck=str(today))
            time.sleep(.35)
        except Exception as e:
            failures+=1
            if failures>=3:break
    print('RESULT documentos',sum(bool(f.get('docs')) for f in db.values()))
try:publications()
except Exception as e:print('RESULT documentos indisponíveis',type(e).__name__)
with ThreadPoolExecutor(3) as pool:list(pool.map(news,db))
for k in [k for k in db if db[k].get('newsCheck')!=str(today)]:
    time.sleep(.4)
    news(k)
print('RESULT consultas de notícias',sum(f.get('newsCheck')==str(today) for f in db.values()))
save()
