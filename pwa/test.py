import hashlib, re, secrets, json, threading, http.server, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path('ibov-radar')
Path('site').rename(root)
html=root/'index.html'
original=html.read_text()
test_key=secrets.token_hex(16)
html.write_text(re.sub(r"const devDigest='[a-f0-9]{64}'", "const devDigest='"+hashlib.sha256(test_key.encode()).hexdigest()+"'",original))
try:
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    n=len(json.loads((root/'data/ibov_data.json').read_text())['stocks'])
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=shutil.which('google-chrome'),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':390,'height':844})
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda e: (errors.append(str(e)), print('JS',e)))
        page.goto(f'http://127.0.0.1:{server.server_port}/ibov-radar/')
        page.wait_for_function('!!navigator.serviceWorker.controller && !!market')
        assert page.evaluate("document.querySelector('link[rel=manifest]').href.endsWith('manifest.webmanifest')")
        ctx.set_offline(True)
        page.reload()
        page.wait_for_function("document.querySelector('#sync-state').textContent.includes('salva')")
        assert page.inner_text('#last-update-source')=='Cópia local'
        assert 'h37 (BRT)' in page.inner_text('#next-update-time')
        def check_access(ranks,dev):
            for tab in ['top-fiis','top-acoes']:
                assert page.locator('[data-tab='+tab+']').is_visible()==ranks
            assert page.locator('[data-tab=prompt]').is_visible()==dev
            assert page.locator('#btn-import-json').is_visible()==dev
            assert page.locator('#json-file-input').is_disabled()!=dev
        check_access(False,False)
        page.evaluate("switchTab('prompt');switchTab('top-fiis');switchTab('top-acoes')")
        assert page.evaluate("state.activeTab==='analise' && mergeImportedJson({})===0")
        page.select_option('#mode-select','personal')
        check_access(True,False)
        page.click('[data-tab=top-fiis]')
        page.select_option('#mode-select','edu')
        assert page.locator('#view-analise').is_visible()
        page.select_option('#mode-select','dev')
        page.fill('#dev-key','invalid')
        page.click('#dev-form [type=submit]')
        page.wait_for_selector('#dev-error:not(:empty)')
        page.click('#dev-cancel')
        check_access(False,False)
        # Exercita a interface autorizada sem armazenar credenciais no CI.
        page.select_option('#mode-select','dev')
        page.fill('#dev-key',test_key)
        page.click('#dev-form [type=submit]')
        page.wait_for_selector('#btn-import-json')
        check_access(True,True)
        page.set_input_files('#json-file-input',{'name':'teste.json','mimeType':'application/json','buffer':page.evaluate('JSON.stringify({stocks:{WEGE3:STOCKS.WEGE3}})').encode()})
        page.wait_for_function('!!importedAt')
        page.click('[data-tab=prompt]')
        assert page.locator('#btn-export-json').is_visible()
        page.select_option('#mode-select','personal')
        check_access(True,False)
        assert page.locator('#view-analise').is_visible()
        page.click('[data-tab=fiis]')
        assert not page.locator('#btn-open-fii-prompt').is_visible()
        page.click('[data-tab=analise]')
        print('OK modos Educacional, Pessoal e Dev')
        def ranked(selector,count):
            scores=page.locator(selector).evaluate_all("""els=>els.map(el=>Number(el.lastElementChild.textContent.replace(',','.').replace('—','-1')))""")
            print(selector,len(scores),scores[:5],scores[-3:])
            assert len(scores)==count and scores==sorted(scores,reverse=True)
        ranked('[data-select-ticker]',76)
        page.select_option('#stock-category-select',index=1)
        assert 0<page.locator('[data-select-ticker]').count()<76
        page.select_option('#stock-category-select',index=0)
        page.fill('#ticker-search','WEGE3')
        assert page.inner_text('#stock-price')==page.evaluate('fmtBRL(market.close.WEGE3.price)')
        for tab in ['top-acoes','top-fiis','comparador','simulador','fiis']:
            page.click('[data-tab='+tab+']')
            assert page.locator('#view-'+tab).is_visible()
        assert page.locator('#top-acoes-tbody tr').count()==15
        assert page.locator('#top-fiis-tbody tr').count()==15
        assert page.locator('#compare-table tr').count()>1
        ranked('[data-select-fii]',99)
        assert page.locator('#ifix-catalog-tbody tr').count()==99
        assert page.evaluate('Object.values(reports).length===97 && Object.values(reports).every(f=>Number.isFinite(f.overallScore))')
        assert page.evaluate('Object.values(reports).every(f=>f.filing && f.vpc>0 && filings[f.ticker].verified===filings[f.ticker].cnpj.replace(/[^0-9]/g,""))')
        print('OK fichas CVM',page.evaluate('Object.keys(filings).length'))
        count=page.evaluate('Object.keys(FIIS).length')
        print('OK pareceres distintos',count)
        reviewed=page.evaluate("Object.values(reports).filter(x=>FIIS[x.ticker]?.reviewDate).length")
        print('OK revisões IA com data',reviewed)
        assert reviewed==97
        assert page.evaluate('Object.values(reports).every(x=>FIIS[x.ticker].summary && FIIS[x.ticker].pillars.length===6 && FIIS[x.ticker].scenarios.length===3)')
        print('OK documentos',page.evaluate('Object.values(filings).filter(d=>d.docs?.length).length'))
        page.fill('#fii-search','HGLG11')
        assert page.locator('#filing a[href*="downloadDocumento"]').count()>0
        page.fill('#fii-search','HCTR11')
        if page.evaluate("getFiiForView('HCTR11').pvp===null"):
            assert page.inner_text('#fii-kpi-target-price')=='—'
        assert page.evaluate('Object.values(reports).every(f=>f.pillars.length>=5 && f.scenarios.every(x=>Number.isFinite(x.price)))')
        assert page.evaluate('Object.values(reports).filter(f=>f.reference).every(f=>Math.abs(f.reference.target*f.reference.rate/100-f.reference.annual)<0.001)')
        page.fill('#fii-search','BBIG11')
        assert 'CVM' in page.inner_text('#filing')
        if 'BBIG11' in json.loads((root/'data/ibov_data.json').read_text()).get('fiis',{}):
            assert 'Parecer gerado por IA' in page.inner_text('#filing')
            assert page.locator('#original-report').is_visible()
        page.fill('#fii-search','TRXF11')
        assert '28.548.288/0001-52' in page.inner_text('#filing')
        assert page.locator('#filing').is_visible()
        page.fill('#fii-search','KISU11')
        assert 'liquidação' in page.inner_text('#criteria')
        page.fill('#fii-search','HGLG')
        assert page.inner_text('#fii-ticker')=='HGLG11'
        assert page.inner_text('#fii-price')==page.evaluate('fmtBRL(market.close.HGLG11.price)')
        assert page.inner_text('#fii-sim-cotas')==page.evaluate("Math.floor(state.fiiAporte/market.close.HGLG11.price)+' cotas'")
        page.fill('#ifix-catalog-search','XPML11')
        assert page.locator('#ifix-catalog-tbody tr').count()==1
        page.click('[data-open-fii=XPML11]')
        assert page.inner_text('#fii-ticker')=='XPML11'
        ctx.set_offline(False)
        page.wait_for_function("document.querySelector('#sync-state').textContent.includes('Coleta horária')")
        assert page.inner_text('#fii-price')==page.evaluate('fmtBRL(market.live.XPML11.price)')
        assert not errors,errors
        print('OK',n,'ações, FIIs, ordenação, filtros, comparador, simulação e reconexão')
        browser.close()
finally:
    html.write_text(original)
    root.rename('site')
