"""66–68. Đo DOM chỉ trên các trang mẫu cục bộ."""
import argparse
import csv
from pathlib import Path

# Không nhận HTML bên ngoài để đưa vào trình duyệt.
CASES = {
    "student_portal": ('<main id="root"></main>', '<h1>Đăng ký học phần</h1><button>Xem lịch học</button>'),
    "spa": ('<div id="root">Đang tải</div>', '<h1>Lịch công tác</h1><img alt="Logo">'),
    "account": ('<div id="root"></div>', '<h1>Tài khoản</h1><button>Đăng nhập</button>'),
    "deep_link": ('<div id="root"></div>', '<h1>Hồ sơ người dùng</h1><p>© 2026</p>'),
    "minimal": ('<main>Thông báo</main>', None),
    "empty_shell": ('<div id="root"></div><script></script>', None),
}


def render(path, executable):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        args = dict(executable_path=executable) if executable else {}
        browser = pw.chromium.launch(**args)
        context = browser.new_context(offline=True, service_workers="block")
        context.route("**/*", lambda route: route.abort())
        with path.open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["case","stage","body"],lineterminator="\n")
            writer.writeheader()
            for key, (body, content) in CASES.items():
                if content:
                    body += f"""<script>document.title='Cổng thông tin';
                    document.getElementById('root').innerHTML='{content}';</script>"""
                page = context.new_page()
                page.set_content(body)
                for stage, value in [('static',body),('rendered',page.content())]:
                    writer.writerow(dict(case=key,stage=stage,body=value.replace("\n"," ")))
                page.close()
        browser.close()


def measure(path):
    from backend.app.services.feature_pipeline_v3 import from_snapshot
    from .candidate import compare
    with path.open(encoding='utf8') as stream:
        for item in csv.DictReader(stream):
            url = 'https://example.org/' + ('profile/'*30 if item['case']=='deep_link' else '')
            row = from_snapshot(url, '2026-01-01T00:00:00Z', page=dict(body=item.pop('body'),
                                status=200, content_type='text/html',history=[]))
            result = compare(row)
            yield dict(**item, limited=row.quality['limited_content'],
                       v32_page=result['v32']['verdict'],v33_page=result['v33']['verdict'],
                       **{k:row.features[k] for k in
                       ['NoOfImage','HasTitle','HasSubmitButton','HasCopyrightInfo','NoOfJS']})


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('file',type=Path)
    cli.add_argument('--chromium')
    cli.add_argument('--measure',type=Path)
    opts = cli.parse_args()
    if opts.measure:
        rows = list(measure(opts.file))
        with opts.measure.open("w",encoding='utf8',newline='') as stream:
            writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        render(opts.file,opts.chromium)
