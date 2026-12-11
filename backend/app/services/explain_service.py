# backend/app/services/explain_service.py
import xgboost as xgb
import pandas as pd

def explain_prediction(bundle, features: dict, top_k: int = 5):
    pipe = bundle["pipeline"]
    cols = bundle["feature_columns"]
    X = pd.DataFrame([features], columns=cols)

    Xt = pipe.named_steps["imputer"].transform(X)
    names = pipe.named_steps["imputer"].get_feature_names_out(cols)
    booster = pipe.named_steps["model"].get_booster()
    contrib = booster.predict(xgb.DMatrix(Xt, feature_names=list(names)),
                              pred_contribs=True)[0][:-1]

    items = sorted(zip(names, Xt[0], contrib), key=lambda t: -abs(t[2]))[:top_k]
    return [
        {"feature": n, "value": float(v),
         # contrib < 0 đẩy về Phishing, > 0 đẩy về Legitimate
         "direction": "phishing" if c < 0 else "legitimate",
         "impact": float(abs(c))}
        for n, v, c in items
    ]