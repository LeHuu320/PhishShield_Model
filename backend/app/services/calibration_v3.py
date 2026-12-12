"""Hiệu chỉnh xác suất lớp 0. Tính với float64 cả khi mô hình trả float32."""
import numpy as np
from scipy.special import expit, logit


def logits(probability):
    return logit(np.clip(np.asarray(probability, dtype=np.float64), 1e-7, 1-1e-7))


def calibrated(probability, params):
    return expit(params["slope"] * logits(probability) + params["intercept"])
