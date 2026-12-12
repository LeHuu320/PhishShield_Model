"""Task 18. Dùng các miền khác nhau để hiệu chỉnh và chọn ngưỡng."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss

from backend.app.services.calibration_v3 import logits, calibrated
from .dataset import COLUMNS, save, sha
from .splits import load
from .train import winner, working_dir, metrics


def choose(y, p, limit=.01):
    # Chỉ xét cuối từng nhóm cùng điểm, quy ước cảnh báo khi p >= ngưỡng.
    order = np.argsort(-p)
    scores = p[order]
    positive = np.asarray(y)[order] == 0
    tp = np.cumsum(positive)
    fp = np.cumsum(~positive)
    f1 = 2*tp/(tp+fp+positive.sum())
    eligible = np.flatnonzero(np.r_[scores[:-1] != scores[1:], True] &
                              (fp <= limit*(~positive).sum()) & (tp > 0))
    if not len(eligible):
        raise ValueError("Không có ngưỡng thỏa FPR")
    idx = eligible[np.argmax(f1[eligible])]
    return float(scores[idx] if idx == len(scores)-1 else (scores[idx]+scores[idx+1])/2)


def reliability(labels, p):
    y = np.asarray(labels) == 0
    return dict(brier=float(brier_score_loss(y, p)), log_loss=float(log_loss(y, p)))


def run(work):
    model = winner(work)
    data = load()
    cal, selection = [data[data.split == key] for key in ("calibrate", "threshold")]
    raw = model.predict_proba(cal[list(COLUMNS)])[:, 0]
    reg = LogisticRegression(C=1, random_state=42).fit(logits(raw)[:, None], cal.label.eq(0))
    params = dict(slope=float(reg.coef_[0, 0]), intercept=float(reg.intercept_[0]))
    if params["slope"] <= 0:
        raise ValueError("Hiệu chỉnh không đồng biến")
    raw = model.predict_proba(selection[list(COLUMNS)])[:, 0].astype(float)
    prob = calibrated(raw, params)
    cutoff = choose(selection.label, prob)
    save("calibration.json", dict(pipeline_sha256=sha(work / "winner.joblib"),
         params=params, fit_rows=len(cal), selection_rows=len(selection), max_fpr=.01,
         before=reliability(selection.label, raw), after=reliability(selection.label, prob),
         selected=metrics(selection.label, prob, cutoff)))


if __name__ == "__main__":
    run(working_dir())
