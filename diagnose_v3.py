"""Kiểm tra Backend V3 cục bộ, chỉ cần thư viện chuẩn Python."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

SITES = ("tienphong.vn", "steamcommunity.com",
         "www.google.com", "www.youtube.com", "chatgpt.com", "dantri.com.vn",
         "dkmh.tdmu.edu.vn", "tdmu.edu.vn", "github.com", "www.wikipedia.org")
EXTENDED = SITES + tuple("""
www.python.org nodejs.org www.mozilla.org www.microsoft.com www.apple.com
www.lenovo.com www.dell.com www.intel.com www.amd.com www.nvidia.com
www.adobe.com www.ibm.com www.oracle.com www.samsung.com www.sony.com
www.cloudflare.com www.fastly.com www.akamai.com www.cisco.com www.redhat.com
www.debian.org ubuntu.com www.kernel.org www.gnu.org www.apache.org
www.w3.org www.ietf.org www.icann.org www.iana.org www.un.org
www.who.int www.unesco.org www.nasa.gov www.esa.int www.nist.gov
www.mit.edu www.stanford.edu www.harvard.edu www.ox.ac.uk www.cam.ac.uk
vnexpress.net tuoitre.vn thanhnien.vn vietnamnet.vn vtv.vn
""".split()) + (
    "dkmh.tdmu.edu.vn/#/home", "pcsupport.lenovo.com/vn/en/",
    "github.com/LeHuu320/PhishShield_Model", "docs.python.org/3/library/urllib.parse.html",
    "www.youtube.com/feed/trending", "en.wikipedia.org/wiki/Machine_learning",
)
FIELDS = ("baseline", "v34", "quality", "preliminary", "model_verdict", "configuration", "model_version", "feature_count", "inputs", "collection",
          "verdict", "phishing_probability", "threshold", "review_threshold",
          "explanation_method", "explanation")


def request(port, host=None):
    with closing(HTTPConnection("127.0.0.1", port, timeout=40)) as conn:
        if host is None:
            conn.request("GET", "/api/health")
        else:
            body = json.dumps({"url": "https://" + (host if "/" in host else host + "/")})
            conn.request("POST", "/api/v3/predict-url", body, {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        data = json.loads(response.read(1_000_000))
        if not isinstance(data, dict):
            raise ValueError("Sai định dạng phản hồi")
        return data


def save(path, report):
    # Tạo bản mới hoàn chỉnh trước khi thay thế để luôn giữ được lần ghi trước.
    with NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    Path(f.name).replace(path)


def coverage(rows):
    scored = [r for r in rows if r.get("phishing_probability") is not None and not r.get("error")]
    decisions = sum(r.get("verdict") in ("below", "alert") for r in scored)
    return dict(total=len(rows), scored=len(scored), decisions=decisions,
                score_rate=len(scored)/len(rows) if rows else None,
                decision_rate=decisions/len(rows) if rows else None)


def diagnose(port, folder, fetch=request, *, extended=False):
    sites = EXTENDED if extended else SITES
    now = datetime.now(timezone.utc)
    path = folder / f"PhishShield_Diagnostic_{now:%Y%m%d_%H%M%S_%f}.json"
    report = dict(started_utc=now.isoformat(), port=port, status="starting", results=[])
    save(path, report)
    print(f"JSON: {path}", flush=True)
    try:
        health = fetch(port)
        report["version"] = health.get("version")
        if health.get("status") != "healthy" or not str(health.get("version")).startswith(("3.3.", "3.4.", "3.5.")):
            raise RuntimeError("Cần Backend PhishShield V3.3, V3.4 hoặc V3.5 trên cổng đã chọn.")
        report["status"] = "running"
        save(path, report)
        for i, host in enumerate(sites, 1):
            print(f"[{i}/{len(sites)}] {host}", flush=True)
            row = {"host": host.split("/")[0], "target": host}
            try:
                result = fetch(port, host)
                row.update({k: result.get(k) for k in FIELDS})
                if row["verdict"] == "insufficient_data":
                    reason = (row.get("collection") or {}).get("html", "unknown")
                    raise RuntimeError(f"Không thể chấm điểm. HTML = {reason}")
                if not isinstance(row["collection"], dict) or row["configuration"] not in (
                        "main", "page", "network") or row["phishing_probability"] is None:
                    raise RuntimeError("Thiếu dữ liệu thu thập hoặc kết quả dự đoán.")
            except (OSError, HTTPException, ValueError, RuntimeError) as exc:
                row["error"] = f"{type(exc).__name__}: {exc}"
            report["results"].append(row)
            save(path, report)
            print("  ", row.get("error") or row["configuration"], flush=True)
        report["status"] = "partial" if any("error" in r for r in report["results"]) else "finished"
        report["main_count"] = sum(r.get("configuration") == "main" for r in report["results"])
        report["coverage"] = coverage(report["results"])
        if report["version"].startswith(("3.4.", "3.5.")):
            report["baseline_coverage"] = coverage([r.get("baseline") or {} for r in report["results"]])
        if report["version"].startswith("3.5."):
            report["v34_coverage"] = coverage([r.get("v34") or {} for r in report["results"]])
        print("Độ phủ:", report["coverage"])
        print(f"MAIN: {report['main_count']}/{len(sites)}")
    except (OSError, HTTPException, ValueError, RuntimeError, KeyboardInterrupt) as exc:
        report["status"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
        report["error"] = f"{type(exc).__name__}: {exc}"
        print(report["error"], file=sys.stderr)
    save(path, report)
    print(f"JSON: {path}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8310)
    parser.add_argument("--extended", action="store_true", help="Thêm trang chủ và liên kết sâu công khai")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Cổng không hợp lệ")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    try:
        data = diagnose(args.port, Path(__file__).resolve().parent, extended=args.extended)
    except OSError as exc:
        sys.exit(f"Không ghi được JSON. Hãy đặt tệp Python ở thư mục có quyền ghi. {exc}")
    sys.exit(0 if data["status"] == "finished" else 1)
