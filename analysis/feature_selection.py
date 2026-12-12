"""Tổng hợp kết quả Task 01–04 với quyết định nghiên cứu của Task 05."""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.services.phishshield_feature_extractor import (
    ALL_FEATURE_COLUMNS, URL_FEATURE_COLUMNS, HTML_FEATURE_COLUMNS, RDAP_DNS_FEATURE_COLUMNS,
)

AUDIT = ROOT / "results/audit"
GROUPS = {"URL": URL_FEATURE_COLUMNS, "HTML": HTML_FEATURE_COLUMNS,
          "RDAP": RDAP_DNS_FEATURE_COLUMNS[:8], "DNS": RDAP_DNS_FEATURE_COLUMNS[8:]}
# Mỗi cột có một hành động ưu tiên. Yêu cầu kiểm định theo nhóm vẫn áp dụng.
POLICY = {
    "KEEP": [
        ("DomainLength", "Đếm được từ hostname", "Kiểm tra cổng, IDN và dấu chấm cuối"),
        ("NoOfEqualsInURL", "Đếm ký tự trực tiếp", "Đối chiếu trước và sau giải mã"),
        ("NoOfQMarkInURL", "Đếm trực tiếp trên URL", "Kiểm tra nhiều dấu hỏi và fragment"),
        ("IsHTTPS", "Scheme có thể quan sát trực tiếp", "Kiểm tra URL thiếu scheme và chuyển hướng"),
        ("HasDNSSEC", "Đọc cờ delegationSigned", "Phân biệt false với thiếu secureDNS"),
        ("DomainStatusCount", "Đếm danh sách trạng thái", "Kiểm tra danh sách rỗng và thiếu phản hồi"),
        ("DNSNameServerCount", "Đếm bản ghi NS", "Kiểm tra hostname con và miền gốc riêng"),
        ("NumberOfIPv4", "Đếm kết quả A", "Phân biệt không có A và lỗi truy vấn"),
        ("NumberOfIPv6", "Đếm kết quả AAAA", "Phân biệt không có AAAA và lỗi truy vấn"),
        ("MXRecordCount", "Giữ thông tin số lượng MX", "So với phiên bản chỉ dùng cờ MX"),
        ("TXTRecordCount", "Giữ thông tin số lượng TXT", "So với phiên bản chỉ dùng cờ TXT"),
        ("CNAMERecordCount", "Giữ số đếm đại diện cặp trùng", "Kiểm tra trường hợp không có CNAME"),
    ],
    "RECOMPUTE": [
        ("URLLength", "Phép trừ một không ổn định theo lớp", "Chốt chuỗi chuẩn rồi tính lại độ dài"),
        ("NoOfLettersInURL", "Không khớp lớp hợp pháp", "Quy định Unicode, scheme và www"),
        ("LetterRatioInURL", "Cả tử và mẫu đều cần tính lại", "Đồng nhất phạm vi đếm chữ và độ dài"),
        ("NoOfDegitsInURL", "Quy ước loại tiền tố ảnh hưởng số đếm", "Chốt phạm vi và tập chữ số"),
        ("DegitRatioInURL", "Phụ thuộc độ dài và số chữ số", "Kiểm tra mẫu số và độ làm tròn"),
        ("NoOfAmpersandInURL", "Sai lệch khi đếm ký tự", "Kiểm tra ký tự gốc và thực thể HTML"),
        ("NoOfOtherSpecialCharsInURL", "Phụ thuộc chuỗi sau bỏ tiền tố", "Định nghĩa rõ tập ký tự loại trừ"),
        ("SpacialCharRatioInURL", "Phụ thuộc hai cột tính lại", "Kiểm tra cùng phạm vi tử và mẫu"),
        ("NoOfObfuscatedChar", "Phải thống nhất đơn vị đếm", "Chốt số token hay số ký tự mã hóa"),
        ("LargestLineLength", "Nhạy với định dạng HTML", "Chốt encoding và quy tắc xuống dòng"),
        ("HasTitle", "Title bằng 0 có ngoại lệ", "Dùng thẻ title trên snapshot thay cho chuỗi thay thế"),
        ("HasFavicon", "Chưa xác minh tiêu chí icon", "Kiểm tra rel nhiều giá trị trên snapshot"),
        ("IsResponsive", "Viewport chỉ là chỉ báo", "Định nghĩa rõ phép đo bằng thẻ viewport"),
        ("HasDescription", "Chưa phân biệt content trống", "Kiểm tra meta rỗng và trùng lặp"),
        ("NoOfiFrame", "Phụ thuộc HTML ban đầu", "Đếm iframe trên cùng loại snapshot"),
        ("HasExternalFormSubmit", "Phụ thuộc ranh giới website", "Kiểm tra action tương đối và hostname sau chuyển hướng"),
        ("HasSubmitButton", "Có nhiều kiểu phần tử gửi", "Kiểm tra button mặc định và input"),
        ("HasHiddenFields", "Phụ thuộc nguồn HTML", "Kiểm tra input ẩn trên snapshot"),
        ("HasPasswordField", "Trường có thể được tạo động", "Phân biệt HTML gốc với DOM đã render"),
    ],
    "MODIFY": [
        ("IsDomainIP", "Kiểm tra chuỗi con dễ nhầm", "So khớp toàn hostname IPv4 và IPv6"),
        ("TLDLength", "Nhãn cuối khác hậu tố nhiều cấp", "Chốt nghĩa TLD và trường hợp IP"),
        ("NoOfSubDomain", "Đếm dấu chấm bỏ qua hậu tố nhiều cấp", "Dùng cùng phiên bản PSL và quy tắc IP"),
        ("Robots", "Đang gộp meta và phản hồi robots.txt", "Tách nguồn và lưu trạng thái thu thập"),
        ("NoOfURLRedirect", "CSV chỉ thấy 0 và 1", "Chốt cờ hay số lần bằng lịch sử HTTP"),
        ("NoOfSelfRedirect", "So host theo hậu tố chưa nhất quán", "Dùng cùng ranh giới miền và lịch sử HTTP"),
        ("DomainAgeDays", "Dễ lệch thời điểm gán nhãn", "Tính theo thời điểm quan sát có chứng cứ"),
        ("DomainUpdatedAgeDays", "Lẫn sự kiện cập nhật và có tuổi âm", "Tách sự kiện, kiểm tra UTC và mốc tham chiếu"),
        ("DomainExpirationDays", "Có mốc âm và vượt 100 năm", "Kiểm tra sự kiện gốc trước khi xử lý ngoại lệ"),
    ],
    "ABLATION": [
        ("HasObfuscation", "Tương quan cao với số ký tự", "So cờ với số đếm sau chuẩn hóa"),
        ("ObfuscationRatio", "Gần đồng biến với số đếm", "So tỷ lệ với số đếm trên cùng URL"),
        ("LineOfCode", "Phân tách mạnh theo quy mô trang", "Bỏ riêng và bỏ nhóm quy mô HTML"),
        ("NoOfExternalRef", "Phân phối lệch mạnh theo lớp", "Bỏ riêng, bỏ ba liên kết và bỏ nhóm quy mô"),
        ("NoOfSelfRef", "Có thể thay thế tín hiệu liên kết ngoài", "So sánh khi bỏ ba cột liên kết"),
        ("NoOfEmptyRef", "Phụ thuộc quy ước href trống", "So sánh khi bỏ ba cột liên kết"),
        ("NoOfImage", "Nhạy với trang tải động", "Bỏ nhóm quy mô và đánh giá trang tải động"),
        ("NoOfJS", "Phụ thuộc cách đóng gói script", "Bỏ nhóm quy mô và đánh giá ứng dụng web"),
        ("NoOfCSS", "Nhạy với CSS nội tuyến", "Bỏ nhóm quy mô và so theo kiểu trang"),
        ("HasSocialNet", "Phụ thuộc danh sách nền tảng", "So theo loại website và phiên bản danh sách"),
        ("HasCopyrightInfo", "Phụ thuộc ngôn ngữ và mẫu trang", "So theo ngôn ngữ"),
        ("NoOfPopup", "Regex tĩnh không phản ánh hành vi thực", "Đo lợi ích trên HTML đã lưu"),
        ("Bank", "Từ khóa phụ thuộc ngôn ngữ", "Đo cảnh báo sai trên báo chí và tài chính"),
        ("Pay", "Khớp chuỗi con dễ nhiễu", "Đo cảnh báo sai theo ngôn ngữ"),
        ("Crypto", "Tín hiệu theo chủ đề", "Đo lợi ích trên tập đa chủ đề"),
        ("HasRegistrar", "Tương quan mạnh với RDAPSuccess", "So riêng trong nhóm RDAP thành công"),
        ("RDAPNameServerCount", "Liên quan trạng thái RDAP", "So trong nhóm có phản hồi hợp lệ"),
        ("RDAPSuccess", "Chênh lệch trạng thái theo nhãn", "Bỏ hai cờ và kiểm tra chỉ báo thiếu"),
        ("DNSSuccess", "NoAnswer vẫn có thể thành công", "So theo trạng thái từng loại DNS"),
        ("AverageTTL", "Trạng thái thiếu phân tách mạnh", "So TTL và chỉ báo thiếu trên cùng tập đánh giá"),
        ("HasMXRecord", "Có thể suy ra từ số đếm MX", "Bỏ cờ khi giữ MXRecordCount"),
        ("HasTXTRecord", "Có thể suy ra từ số đếm TXT", "Bỏ cờ khi giữ TXTRecordCount"),
    ],
    "DROP_CANDIDATE": [
        ("CharContinuationRate", "Backend luôn trả None", "Chỉ xét lại sau khi có công thức dùng chung"),
        ("DomainTitleMatchScore", "Không khớp điểm dương kể cả khi nhân 100", "Xây dựng và kiểm định lại trên snapshot"),
        ("URLTitleMatchScore", "Không khớp điểm dương kể cả khi nhân 100", "Kiểm định token và thang điểm trên snapshot"),
        ("HasCNAME", "Trùng CNAMERecordCount trên Train", "Xác nhận quan hệ trên V3 và so khi bỏ cờ"),
    ],
}

EXPERIMENTS = {
    "external": ["NoOfExternalRef"],
    "links": ["NoOfExternalRef", "NoOfSelfRef", "NoOfEmptyRef"],
    "html_size": ["LineOfCode", "NoOfExternalRef", "NoOfSelfRef", "NoOfImage", "NoOfJS", "NoOfCSS"],
    "network_flags": ["RDAPSuccess", "DNSSuccess"],
    "network": RDAP_DNS_FEATURE_COLUMNS,
}
GATES = {
    "URL": "Tính lại từ URL bằng module dùng chung, kiểm tra chuẩn hóa độc lập với nhãn",
    "HTML": "Cần snapshot cùng thời điểm, quy tắc DOM và trạng thái thu thập",
    "RDAP": "Cần mốc quan sát, PSL và trạng thái phản hồi RDAP",
    "DNS": "Cần mốc quan sát và trạng thái truy vấn từng loại bản ghi",
}


def read(name):
    with (AUDIT / (name + ".csv")).open(encoding="utf8", newline="") as file:
        return list(csv.DictReader(file))


def indexed(rows, expected):
    result = {r["feature"]: r for r in rows}
    if len(result) != len(rows) or set(result) != set(expected):
        raise ValueError("Thiếu, trùng hoặc sai tên cột trong kết quả kiểm định")
    return result


def build():
    names = ALL_FEATURE_COLUMNS
    policy = [{"feature": n, "decision": action, "reason": why, "next_check": check}
              for action, choices in POLICY.items() for n, why, check in choices]
    actions = indexed(policy, names)
    meta = [json.loads((AUDIT / f).read_text(encoding="utf8")) for f in (
        "feature_parity_metadata.json", "html_metadata.json", "rdap_dns_metadata.json")]
    if len({m["sha256"] for m in meta}) != 1:
        raise ValueError("Khác bản CSV giữa các báo cáo")
    report = json.loads((AUDIT / "data_leakage_report.json").read_text(encoding="utf8"))
    raw = (ROOT / meta[0]["dataset"]).read_bytes()
    if (hashlib.sha256(raw).hexdigest() != meta[0]["sha256"] or
            hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
            != report["dataset_sha256_crlf"]):
        raise ValueError("CSV khác dữ liệu kiểm định")
    scores = indexed(read("train_feature_separation"), names)
    parity = [r for key in ("url", "title") for r in read(key + "_feature_parity") if r["group"] == "all"]
    parity = indexed(parity, URL_FEATURE_COLUMNS + ["DomainTitleMatchScore", "URLTitleMatchScore"])
    html = indexed([r for r in read("html_feature_statistics") if r["group"] == "all"], HTML_FEATURE_COLUMNS)
    net = indexed([r for r in read("rdap_dns_missing_analysis")
                   if r["group"] == r["status"] == "all"], RDAP_DNS_FEATURE_COLUMNS)
    peers = {k: [] for k in names}
    for r in read("train_redundancy"):
        a, b = r["first"], r["second"]
        peers[a].append(b + "=" + r["rho"])
        peers[b].append(a + "=" + r["rho"])
    matrix = []
    for group, columns in GROUPS.items():
        for n in columns:
            s, p = scores[n], parity.get(n, {})
            missing = (net[n]["missing"] if n in net else html[n]["missing"]
                       if n in html else p["missing_csv"])
            matrix.append(dict(group=group, **actions[n], group_requirement=GATES[group],
                               csv_missing=int(missing), compared=p.get("compared", ""),
                               backend_missing=p.get("missing_backend", ""),
                               exact_rate=p.get("exact_rate", ""), mae=p.get("mae", ""),
                               html_status=html.get(n, {}).get("status", ""),
                               train_observed=int(s["observed"]), train_auc=s["auc"],
                               train_missing_phishing=s["missing_phishing"],
                               train_missing_legitimate=s["missing_legitimate"],
                               train_missing_auc=s["missing_auc"], train_high_rho=" | ".join(peers[n])))
    if [r["feature"] for r in matrix] != list(names):
        raise ValueError("Thứ tự đặc trưng khác Backend")
    by_action = {a: [n for n in names if actions[n]["decision"] == a] for a in POLICY}
    config = dict(stage="research_only", deployment_ready=False, dataset_sha256=meta[0]["sha256"],
                  feature_order=names, by_action=by_action, group_requirements=GATES,
                  v2_ablation_exclusions=EXPERIMENTS,
                  v3_candidate_pool=[n for n in names if n not in by_action["DROP_CANDIDATE"]])
    return matrix, config


def write(root=ROOT):
    rows, config = build()
    path = root / "results/audit/feature_decision_matrix.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    config["matrix_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    target = root / "config/feature_candidates.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    for key in GROUPS:
        print(key, Counter(r["decision"] for r in rows if r["group"] == key))


if __name__ == "__main__":
    write()
