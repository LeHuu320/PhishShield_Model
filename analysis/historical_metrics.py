"""Hàm đối chiếu các bảng thống kê cũ, không nạp mô hình."""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v2"
SEED, REPEATS = 42, 3
MODELS = ["XGBoost", "LightGBM", "Random Forest"]


def metrics(y, prob, threshold):
    phishing = y == 0
    flagged = prob >= threshold
    fp = int((flagged & ~phishing).sum())
    fn = int((~flagged & phishing).sum())
    tp, tn = int(phishing.sum()) - fn, int((~phishing).sum()) - fp
    f1 = tp / (2 * tp + fp + fn) + tn / (2 * tn + fp + fn)
    return dict(f1_macro=f1, fp=fp, fn=fn, fpr=fp / (tn + fp), fnr=fn / (tp + fn))


def parent(name):
    return name.removeprefix("missingindicator_")


def permute(x, indices, order):
    result = x.copy()
    result[:, indices] = x[np.ix_(order, indices)]
    return result


def outcomes(y, prob, threshold):
    return np.where(prob >= threshold, np.where(y == 0, "TP", "FP"), np.where(y == 1, "TN", "FN"))


def merge_indicators(phi, names):
    cols = list(names[:66])
    merged = phi[:, :66].copy()
    for j, key in enumerate(names[66:], 66):
        merged[:, cols.index(parent(key))] += phi[:, j]
    return merged
