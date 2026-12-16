from pathlib import Path
import json, os, subprocess, re
from PIL import Image,ImageDraw

site=Path('site')
html=Path('index.html').read_text()
for link,name in zip(re.findall(r'<script src="(https://[^"]+)"',html),['tailwind','chart','lucide'],strict=True):
    dest=site/(name+'.js')
    subprocess.run(['curl','-fsSL','--retry','4','--max-time','60',link,'-o',str(dest)],check=True)
    assert dest.stat().st_size>10000
    html=html.replace(link,'./'+dest.name)
html=re.sub(r' *<link [^>]*https://fonts\.[^>]*>', '', html)
(site/'index.html').write_text(html)
(site/'sw.js').write_text(Path('pwa/sw.js').read_text().replace('BUILD_ID',os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']))
(site/'manifest.webmanifest').write_bytes(Path('pwa/manifest.webmanifest').read_bytes())
assert json.loads((site/'data/ibov_data.json').read_text())['stocks']
im=Image.new('RGB',(1024,1024),'#064e3b')
draw=ImageDraw.Draw(im)
for radius in [230,356]:
    draw.ellipse((512-radius,512-radius,512+radius,512+radius),outline='#138064',width=13)
draw.line([(207,659),(409,458),(539,588),(782,345)],fill='white',width=62,joint='curve')
draw.line([(592,345),(782,345),(782,535)],fill='white',width=62,joint='curve')
draw.ellipse((470,519,608,657),fill='#064e3b')
draw.ellipse((493,542,585,634),fill='#6ee7b7')
for size in (180,192,512):
    im.resize((size,size),Image.Resampling.LANCZOS).save(site/f'icon-{size}.png')

# Publica os dois retratos no mesmo arquivo para sincronização atômica no PWA.
market=Path('data/market.json')
if market.exists():
    path=site/'data/ibov_data.json'
    bundle=json.loads(path.read_text())
    bundle['market']=json.loads(market.read_text())
    assert bundle['market']['live'] and bundle['market']['close']
    path.write_text(json.dumps(bundle,ensure_ascii=False,allow_nan=False))

filings=Path('data/fundos.json')
if filings.exists():
    path=site/'data/ibov_data.json'
    bundle=json.loads(path.read_text())
    docs=json.loads(filings.read_text())
    assert all(d.get('verified') and d['vp']>0 for d in docs.values())
    bundle['filings']=docs
    path.write_text(json.dumps(bundle,ensure_ascii=False,allow_nan=False))
