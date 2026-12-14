"""Khởi động PhishShield V3.3 cục bộ với giao diện và API cùng nguồn."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SUPPORTED = {(3, 12): ".venv-v3", (3, 14): ".venv-v3-py314"}
ENV = ROOT / SUPPORTED.get(sys.version_info[:2], ".venv-v3")
PYTHON = ENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
FRONT = ROOT / "frontend"
DIST = FRONT / "dist"


def verify_python():
    # Đối chiếu trước khi pip thay đổi môi trường đã có trên máy.
    actual = subprocess.check_output(
        [PYTHON, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], text=True
    ).strip()
    expected = "%d.%d" % sys.version_info[:2]
    if actual != expected:
        raise RuntimeError(f"{ENV.name} đang dùng Python {actual}. Đổi tên thư mục này rồi chạy lại --setup với Python {expected}.")


def setup():
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    if not npm or not shutil.which("node"):
        raise SystemExit("Cần Node.js 24 và npm. Cài đặt rồi mở lại Terminal.")
    if not PYTHON.is_file():
        subprocess.run([sys.executable, "-m", "venv", ENV], check=True)
    subprocess.run([PYTHON, "-m", "pip", "install", "-r", ROOT / "requirements.txt"], check=True)
    if not os.environ.get("PHISHSHIELD_CHROMIUM"):
        install = subprocess.run([PYTHON, "-m", "playwright", "install", "chromium", "--only-shell"])
        if install.returncode:
            print("Chưa tải được Chromium. Trên Windows sẽ thử Edge hoặc Chrome. Nếu không có trình duyệt, ứng dụng vẫn dùng HTML ban đầu.")
    for args in (["ci"], ["run", "build"]):
        subprocess.run([npm, *args], cwd=FRONT, check=True)


def local_app(v34=False, v35=False):
    sys.path.insert(0, str(ROOT / "backend"))
    from starlette.applications import Starlette
    from starlette.responses import FileResponse
    from starlette.routing import Mount, Route
    from starlette.staticfiles import StaticFiles
    from app.main import create_app
    app = create_app(v34, v35)
    from app.services.model_loader import load_v3, load_v34, load_v35

    if not (DIST / "index.html").is_file():
        raise RuntimeError("Thiếu giao diện. Chạy lại với --setup.")
    # Nạp trước khi nhận yêu cầu để tách lỗi gói khỏi thời gian dự đoán.
    loader = load_v35 if v35 else load_v34 if v34 else load_v3
    for role in (("main", "page", "network") if v34 or v35 else ("main", "page")):
        if loader(role) is None:
            raise RuntimeError(f"Không tìm thấy cấu hình {role}.")

    async def index(request):
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-store"})

    return Starlette(routes=[
        Route("/", index),
        Mount("/assets", app=StaticFiles(directory=DIST / "assets")),
        Mount("/", app=app),
    ])


def check(app, v34=False, v35=False):
    from starlette.testclient import TestClient
    with TestClient(app) as client:
        client.get("/").raise_for_status()
        health = client.get("/api/health")
        if health.status_code != 200:
            raise RuntimeError("Backend PhishShield không vượt qua kiểm tra dự đoán. Chạy lại với --setup và kiểm tra tệp mô hình.")
        models = health.json()["models"]
        sizes = {"main":37,"page":9}
        if v34:
            sizes["network"] = 18
        if v35:
            sizes = {"main":36,"page":8,"network":17}
        version = "3.5.0" if v35 else "3.4.0" if v34 else "3.3.0"
        for role, count in sizes.items():
            model = models.get(role, {})
            if (model.get("version"), model.get("configuration"), model.get("feature_count")) != (version, role, count):
                raise RuntimeError(f"Backend sai cấu hình {role}.")
    print(f"OK | V{version} | " + " | ".join(f"{k} {v}" for k,v in sizes.items()) + " | TreeSHAP", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="Cài thư viện và biên dịch giao diện")
    parser.add_argument("--check", action="store_true", help="Kiểm tra rồi thoát")
    parser.add_argument("--port", type=int, default=8310)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--v35", action="store_true", help="Chạy nhánh đánh giá V3.5")
    modes.add_argument("--v34", action="store_true", help="Chạy nhánh đánh giá V3.4")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Cổng phải từ 1 đến 65535.")
    if sys.version_info[:2] not in SUPPORTED:
        parser.error("Cần Python 3.12 hoặc 3.14. Trên Windows dùng py -3.14 run_v3.py --setup")
    if PYTHON.is_file() and Path(sys.prefix).resolve() != ENV.resolve():
        verify_python()
    if args.setup:
        setup()
    if Path(sys.prefix).resolve() != ENV.resolve():
        if not PYTHON.is_file():
            parser.error("Chưa có môi trường V3. Hãy chạy thêm --setup lần đầu.")
        options = ["--port", str(args.port)] + (["--check"] if args.check else [])
        if args.v34:
            options.append("--v34")
        if args.v35:
            options.append("--v35")
        return subprocess.call([PYTHON, Path(__file__).resolve(), *options], cwd=ROOT)

    print(f"Python {sys.version.split()[0]} | {ENV.name}", flush=True)
    import uvicorn
    app = local_app(args.v34, args.v35)
    check(app, args.v34, args.v35)
    if args.check:
        from app.services.dom_render import run_worker
        probe = run_worker(dict(url="https://example.org/#/check", scripts={},
            body="<main></main><script>document.querySelector('main').innerHTML='<button>OK</button>'</script>"))
        if probe.get('status') == 'rendered' and '<button>OK</button>' in probe['body']:
            print("OK | DOM | Chromium | ngoại tuyến")
        else:
            print("Chưa dựng được DOM. Kiểm tra cài đặt Chromium. Ứng dụng vẫn dùng HTML ban đầu.")
    else:
        uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ImportError, OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Không thể chạy PhishShield. {exc}")
