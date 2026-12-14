"""Tiến trình riêng. Chỉ phát lại tài liệu và script đã tải, không truy cập mạng."""
import json
import os
import sys
from time import monotonic
from urllib.parse import urldefrag

from playwright.sync_api import sync_playwright, Error

POLICY = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; "
          "connect-src 'none'; form-action 'none'; frame-src 'none'; worker-src 'none'; "
          "object-src 'none'; base-uri 'self'; sandbox allow-scripts allow-same-origin")
MAX_DOM = 1_500_000


def launch(chromium):
    options = dict(chromium_sandbox=True, headless=True, timeout=3500,
                   args=['--disable-background-networking', '--disable-extensions',
                         '--disable-sync', '--disable-quic', '--disable-dns-prefetch',
                         '--host-resolver-rules=MAP * ~NOTFOUND',
                         '--force-webrtc-ip-handling-policy=disable_non_proxied_udp',
                         '--js-flags=--max-old-space-size=160'])
    binary = os.environ.get('PHISHSHIELD_CHROMIUM')
    if binary:
        return chromium.launch(executable_path=binary, **options)
    for channel in ([None, 'msedge', 'chrome'] if sys.platform == 'win32' else [None]):
        try:
            return chromium.launch(channel=channel, **options)
        except Error:
            continue
    return None


def render(browser, data):
    ctx = browser.new_context(offline=True, accept_downloads=False, service_workers='block',
                              permissions=[], java_script_enabled=True)
    page = ctx.new_page()
    page.on('dialog', lambda dialog: dialog.dismiss())
    ctx.on('page', lambda popup: popup.close())
    served = False

    def intercept(route):
        nonlocal served
        req = route.request
        if req.method == 'GET' and req.frame == page.main_frame:
            if not served and req.resource_type == 'document':
                served = True
                policy = POLICY + (', ' + data['csp'] if data.get('csp') else '')
                return route.fulfill(body=data['body'], headers={
                    'Content-Type':'text/html; charset=utf-8', 'Content-Security-Policy':policy})
            if req.resource_type == 'script' and req.url in data['scripts']:
                return route.fulfill(body=data['scripts'][req.url], content_type='text/javascript')
        route.abort()

    ctx.route('**/*', intercept)
    ctx.route_web_socket('**/*', lambda ws: ws.close())
    page.goto(data['url'], wait_until='domcontentloaded', timeout=3500)
    original = urldefrag(page.url).url
    end = monotonic() + 6.5
    previous = None
    stable = 0
    while monotonic() < end:
        page.wait_for_timeout(250)
        if urldefrag(page.url).url != original:
            return {'status':'navigation'}
        state = page.evaluate("""() => {
          const b = document.body;
          if (!b) return null;
          const size = b.innerText.trim().length;
          const controls = b.querySelectorAll('img,button,form,input,textarea,select,a').length;
          return controls || size >= 120 ? [size, controls, document.title, b.childElementCount] : null;
        }""")
        stable = stable + 1 if state and state == previous else 0
        previous = state
        if stable >= 2:
            if page.evaluate('document.documentElement.outerHTML.length') > MAX_DOM:
                return {'status':'oversize'}
            html = page.content()
            if len(html.encode('utf8')) > MAX_DOM:
                return {'status':'oversize'}
            return {'status':'rendered', 'body':html}
    return {'status':'unchanged'}


def main():
    data = json.load(sys.stdin.buffer)
    with sync_playwright() as engine:
        browser = launch(engine.chromium)
        if browser is None:
            return {'status':'unavailable'}
        try:
            return render(browser,data)
        finally:
            browser.close()


if __name__ == '__main__':
    try:
        result = main()
    except Exception:
        result = {'status':'failed'}
    sys.stdout.buffer.write(json.dumps(result,ensure_ascii=False).encode('utf8'))
