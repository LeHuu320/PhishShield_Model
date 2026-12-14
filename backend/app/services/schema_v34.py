"""Cấu hình nghiên cứu V3.4. URL chỉ được đánh giá ngoại tuyến."""
from .multisource_v3 import HOST, NET, PROFILES as V33

PROFILES = {**V33, "network": HOST + NET, "url": HOST}
VERSION = "3.4.0"
