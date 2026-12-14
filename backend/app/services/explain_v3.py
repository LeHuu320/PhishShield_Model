"""TreeSHAP cho đầu ra gốc của mô hình cây nhị phân V3."""
import math
import numpy as np
import pandas as pd
from scipy.special import expit
import xgboost as xgb

from .profile_v3 import LABELS

FEATURE_LABELS = LABELS | {
    "DomainAgeDays":"Tuổi tên miền (ngày)", "DomainUpdatedAgeDays":"Số ngày sau lần cập nhật",
    "DomainExpirationDays":"Số ngày đến hạn", "HasRegistrar":"Có nhà đăng ký",
    "RDAPNameServerCount":"Máy chủ tên miền theo RDAP", "DomainStatusCount":"Số trạng thái miền",
    "HasDNSSEC":"Có DNSSEC", "NumberOfIPv4":"Số địa chỉ IPv4", "NumberOfIPv6":"Số địa chỉ IPv6",
    "DNSNameServerCount":"Số bản ghi NS", "MXRecordCount":"Số bản ghi MX",
    "TXTRecordCount":"Số bản ghi TXT", "CNAMERecordCount":"Số bản ghi CNAME", "AverageTTL":"TTL trung bình",
    "HasTitle":"Có tiêu đề", "HasFavicon":"Có biểu tượng trang", "Robots":"Có thẻ robots",
    "IsResponsive":"Có thẻ viewport", "HasDescription":"Có mô tả", "NoOfPopup":"Số lệnh mở cửa sổ",
    "NoOfiFrame":"Số iframe", "HasExternalFormSubmit":"Biểu mẫu gửi ra ngoài miền",
    "HasSocialNet":"Có liên kết mạng xã hội", "HasSubmitButton":"Có nút gửi",
    "HasHiddenFields":"Có trường ẩn", "HasPasswordField":"Có ô mật khẩu",
    "Bank":"Từ khóa ngân hàng", "Pay":"Từ khóa thanh toán", "Crypto":"Từ khóa tiền mã hóa",
    "HasCopyrightInfo":"Có thông tin bản quyền", "NoOfImage":"Số ảnh",
    "NoOfCSS":"Số thành phần CSS", "NoOfJS":"Số thẻ script",
    "URLLength": "Độ dài URL", "DomainLength": "Độ dài hostname",
    "IsDomainIP": "Địa chỉ IP", "TLDLength": "Độ dài hậu tố miền",
    "NoOfSubDomain": "Số cấp tên miền phụ", "HasObfuscation": "Có ký tự mã hóa",
    "NoOfObfuscatedChar": "Độ dài phần mã hóa", "ObfuscationRatio": "Tỷ lệ phần mã hóa",
    "NoOfLettersInURL": "Số chữ cái", "LetterRatioInURL": "Tỷ lệ chữ cái",
    "NoOfDegitsInURL": "Số chữ số", "DegitRatioInURL": "Tỷ lệ chữ số",
    "NoOfEqualsInURL": "Số dấu bằng", "NoOfQMarkInURL": "Số dấu hỏi",
    "NoOfAmpersandInURL": "Số dấu &", "NoOfOtherSpecialCharsInURL": "Số ký tự đặc biệt khác",
    "SpacialCharRatioInURL": "Tỷ lệ ký tự đặc biệt khác", "IsHTTPS": "Sử dụng HTTPS",
}


def explain(bundle, frame, raw_phishing, top_k=8):
    pipe = bundle["pipeline"]
    transformed = pipe["imputer"].transform(frame)
    names = list(pipe["imputer"].get_feature_names_out(bundle["feature_columns"]))
    values = np.asarray(transformed)[0]
    model = pipe["model"]
    if isinstance(model, xgb.XGBClassifier):
        matrix = xgb.DMatrix(transformed, feature_names=names, nthread=1)
        phi = model.get_booster().predict(matrix, pred_contribs=True)[0]
    elif hasattr(model, "booster_"):
        phi = model.booster_.predict(transformed, pred_contrib=True, num_threads=1)[0]
    else:
        raise ValueError("Chưa hỗ trợ TreeSHAP cho mô hình này")
    if len(phi) != len(names)+1 or not np.isfinite(phi).all():
        raise ValueError("Sai số lượng đóng góp hoặc giá trị không hữu hạn")
    total = math.fsum(phi)
    if not math.isclose(float(expit(total)), 1-raw_phishing, abs_tol=1e-5):
        raise ValueError("Tổng TreeSHAP không khớp mô hình")
    items = []
    for index in np.argsort(-np.abs(phi[:-1]), kind="stable")[:top_k]:
        name = str(names[index])
        contribution = float(phi[index])
        missing = bool(pd.isna(frame[name].iloc[0]))
        items.append(dict(feature=name, display_name=FEATURE_LABELS.get(name, name),
                          observed=None if missing else float(frame[name].iloc[0]),
                          input_used=float(values[index]), imputed=missing, contribution=contribution,
                          direction="legitimate" if contribution > 0 else
                          "phishing" if contribution < 0 else "neutral"))
    return dict(explanation=items, explanation_method="TreeSHAP", base_value=float(phi[-1]),
                other_contributions=total-float(phi[-1])-math.fsum(i["contribution"] for i in items),
                raw_phishing_probability=raw_phishing,
                explanation_note="Đóng góp theo log-odds lớp hợp pháp trước hiệu chỉnh. "
                                 "Dấu âm hướng về phishing. Không biểu thị quan hệ nhân quả.")
