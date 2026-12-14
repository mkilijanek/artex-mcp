import json
from pathlib import Path
from playwright.sync_api import sync_playwright

html = Path('input').read_text(encoding='utf-8-sig')
policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">"""
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path='/opt/chrome-headless-shell-linux64/chrome-headless-shell',
                                 headless=True, timeout=12000)
    try:
        ctx = browser.new_context(java_script_enabled=False, offline=True,
                                  service_workers='block', viewport={'width': 1280, 'height': 720})
        ctx.route('**/*', lambda route: route.abort())
        page = ctx.new_page()
        page.set_default_timeout(5000)
        page.set_content('<!doctype html>'+policy+html, wait_until='domcontentloaded')
        result = page.evaluate("""() => {
            const h = document.querySelectorAll('h1,h2,h3,h4,h5,h6');
            if(h.length > 1024) throw Error('Heading limit');
            return {playwright_layout:[{title:document.title.slice(0,200),
                width:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight}],
                playwright_headings:Array.from(h).filter(e=>e.checkVisibility({visibilityProperty:true}))
                    .map(e=>({level:e.tagName,text:e.innerText.slice(0,256)}))};
        }""")
        if page.url != 'about:blank':
            raise ValueError('Unexpected navigation')
        Path('result.json').write_text(json.dumps(result))
    finally:
        browser.close()
