import json, threading, http.server, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path('ibov-radar')
Path('site').rename(root)
try:
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    n=len(json.loads((root/'data/ibov_data.json').read_text())['stocks'])
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=shutil.which('google-chrome'),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':390,'height':844})
        page=ctx.new_page()
        page.on('pageerror',lambda e: print('Erro JS',e))
        page.goto(f'http://127.0.0.1:{server.server_port}/ibov-radar/')
        page.wait_for_function("n=>document.querySelectorAll('[data-select-ticker]').length===n",arg=n)
        page.wait_for_function('!!navigator.serviceWorker.controller')
        assert page.locator('#category option').count()==10
        assert page.evaluate("document.querySelector('link[rel=manifest]').href.endsWith('manifest.webmanifest')")
        ctx.set_offline(True)
        page.reload()
        page.wait_for_function("n=>document.querySelectorAll('[data-select-ticker]').length===n",arg=n)
        page.wait_for_function("document.querySelector('#sync-state').textContent.includes('salva')")
        page.select_option('#category',index=1)
        assert page.locator('[data-select-ticker]').count()==11
        page.click('[data-tab=comparador]')
        assert page.locator('#compare-table').is_visible()
        page.click('[data-tab=simulador]')
        assert page.locator('#sim-ticker-select optgroup').count()==9
        print(f'OK offline: {n} ativos, categorias, comparador e simulador')
        browser.close()
finally:
    root.rename('site')
