"""Render có điều kiện. Tách tiến trình và giới hạn tổng tải, số lượt, thời gian."""
from concurrent.futures import ThreadPoolExecutor, wait
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import BoundedSemaphore
from time import monotonic
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup

WORKER = Path(__file__).with_name('dom_worker.py')
SLOTS = BoundedSemaphore(2)
ASSETS = ThreadPoolExecutor(max_workers=6, thread_name_prefix='dom-js')
MAX_SCRIPTS = 10
MAX_SCRIPT = 3_000_000
MAX_TOTAL = 6_000_000


def script_urls(url, soup):
    origin = urlsplit(url)
    base = soup.find('base', href=True)
    root = urljoin(url, base['href']) if base else url
    urls = []
    for tag in soup.find_all('script', src=True):
        try:
            target = urldefrag(urljoin(root, tag['src'].strip())).url
            parsed = urlsplit(target)
            if (parsed.scheme != 'https' or parsed.hostname != origin.hostname or
                    parsed.port not in (None,443) or parsed.username is not None or
                    not parsed.path.lower().endswith(('.js','.mjs')) or len(target)>2048):
                continue
        except ValueError:
            continue
        if target not in urls:
            urls.append(target)
        if len(urls) >= MAX_SCRIPTS:
            break
    return urls


def run_worker(payload):
    # Chỉ truyền biến môi trường cần để chạy trình duyệt.
    keys = {'PATH','SYSTEMROOT','WINDIR','TEMP','TMP','TMPDIR','HOME','USERPROFILE',
            'LOCALAPPDATA','APPDATA','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMDATA',
            'PLAYWRIGHT_BROWSERS_PATH','PHISHSHIELD_CHROMIUM','LD_LIBRARY_PATH','LANG'}
    env = {k:v for k,v in os.environ.items() if k.upper() in keys}
    try:
        proc = subprocess.run([sys.executable, '-I', str(WORKER)], env=env,
            input=json.dumps(payload,ensure_ascii=False).encode('utf8'),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=11)
    except OSError:
        return {'status':'unavailable'}
    except subprocess.TimeoutExpired:
        return {'status':'timeout'}
    if proc.returncode:
        return {'status':'unavailable'}
    try:
        return json.loads(proc.stdout)
    except ValueError:
        return {'status':'failed'}


def render(page, fetch):
    if not SLOTS.acquire(blocking=False):
        return {'status':'busy'}
    try:
        url = page['final_url']
        soup = BeautifulSoup(page['body'],'html.parser')
        urls = script_urls(url,soup)
        deadline = monotonic()+3
        jobs = {u:ASSETS.submit(fetch,u,deadline,script=True) for u in urls}
        done, pending = wait(jobs.values(),timeout=max(0,deadline-monotonic()))
        for job in pending:
            job.cancel()
        assets = {}
        total = 0
        for u,job in jobs.items():
            if job not in done or job.exception():
                continue
            js = job.result()
            if not js:
                continue
            total += len(js.encode('utf8'))
            if total > MAX_TOTAL:
                return {'status':'oversize'}
            assets[u] = js
        if not assets and not any(t.get_text(strip=True) for t in soup.find_all('script',src=False)):
            return {'status':'no_scripts'}
        return run_worker(dict(url=url,body=page['body'],scripts=assets,csp=page.get('csp')))
    except Exception:
        return {'status':'failed'}
    finally:
        SLOTS.release()
