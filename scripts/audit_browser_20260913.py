import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path(__file__).resolve().parents[1] / 'docs/auditoria_20260913'
out.mkdir(exist_ok=True)
result = {'errors': [], 'http_errors': [], 'pages': []}
with sync_playwright() as p:
    executable = next((Path(os.environ['LOCALAPPDATA'])/'ms-playwright/chromium_headless_shell-1234').rglob('chrome-headless-shell.exe'))
    browser = p.chromium.launch(headless=True, executable_path=str(executable))
    page = browser.new_page(viewport={'width':1440,'height':1000})
    page.on('pageerror', lambda error: result['errors'].append(str(error)))
    page.on('response', lambda r: result['http_errors'].append({'status':r.status,'url':r.url}) if r.status >= 400 else None)
    page.goto('http://127.0.0.1:8876', wait_until='networkidle', timeout=60000)
    page.screenshot(path=str(out/'desktop.png'), full_page=True)
    nav = page.locator('button.navbtn[data-page]').evaluate_all('(els)=>els.map(e=>({id:e.dataset.page,text:e.innerText}))')
    for item in nav:
        before = len(result['errors'])
        try:
            page.locator('button.navbtn[data-page="'+item['id']+'"]').click(timeout=5000)
            page.wait_for_timeout(700)
            item['new_errors'] = result['errors'][before:]
            item['visible_heading'] = page.locator('h1:visible,h2:visible').all_text_contents()[:5]
        except Exception as exc:
            item['failure'] = str(exc)
        result['pages'].append(item)
    page.locator('button.navbtn[data-page="resumo"]').click()
    for width in (375,768):
        page.set_viewport_size({'width':width,'height':900})
        page.wait_for_timeout(300)
        result['width_'+str(width)] = page.evaluate('({viewport:innerWidth,body:document.body.scrollWidth,document:document.documentElement.scrollWidth})')
        page.screenshot(path=str(out/f'viewport_{width}.png'), full_page=True)
    # Same-origin iframe deliberately exercises the preview security header.
    page.evaluate("document.body.innerHTML='<iframe src=\"/api/health\"></iframe>'")
    page.wait_for_timeout(400)
    result['frame_urls'] = [f.url for f in page.frames]
    browser.close()
(out/'browser_snapshot.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True,indent=2))
