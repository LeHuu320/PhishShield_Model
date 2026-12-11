# backend/scripts/debug_url.py   (chạy: python -m scripts.debug_url https://www.youtube.com)
import sys
import pandas as pd
import xgboost as xgb
from app.services.model_loader import load_model_bundle
from app.services.phishshield_feature_extractor import extract_all_features

url = sys.argv[1]
bundle = load_model_bundle()
pipe = bundle["pipeline"]
cols = bundle["feature_columns"]

feats = extract_all_features(url)
none_cols = [k for k, v in feats.items() if v is None]
print("Đặc trưng None:", len(none_cols), none_cols)

X = pd.DataFrame([feats], columns=cols)
print("P(phishing) =", round(pipe.predict_proba(X)[0][0], 4))

# Đóng góp từng đặc trưng (dương = đẩy về Legitimate, âm = đẩy về Phishing)
Xt = pipe.named_steps["imputer"].transform(X)
names = pipe.named_steps["imputer"].get_feature_names_out(cols)
booster = pipe.named_steps["model"].get_booster()
contrib = booster.predict(xgb.DMatrix(Xt), pred_contribs=True)[0]
top = sorted(zip(names, Xt[0], contrib[:-1]), key=lambda t: -abs(t[2]))[:10]
for n, v, c in top:
    print(f"{n:30s} value={v:<12.3f} contrib={c:+.3f}")