from pathlib import Path
from shutil import copytree, copyfile
site=Path('site')
root=Path('android/src/main')
icons=root/'res/drawable-nodpi'
icons.mkdir(parents=True,exist_ok=True)
copyfile(site/'icon-512.png',icons/'radar.png')
copytree(site,root/'assets',dirs_exist_ok=True)
p=root/'assets/index.html'
s=p.read_text().replace("if('serviceWorker' in navigator){","offlineReady=true;if(false){")
s=s.replace('</head>','<style>#install-app,#btn-import-json,#btn-export-json{display:none!important}</style></head>')
s=s.replace("a.target='_blank'","a.target='_self'").replace('target="_blank"','target="_self"')
s=s.replace("if(matchMedia('(display-mode: standalone)').matches || navigator.standalone) hide();","hide();")
s=s.replace('if(navigator.onLine && localData && !retryTimer)','if(navigator.onLine && localData && !retryTimer)')
p.write_text(s)
