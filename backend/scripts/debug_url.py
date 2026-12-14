"""Chạy tại backend bằng python -m scripts.debug_url https://example.org/"""
import argparse
import json
from app.services.collect_v3 import predict_public

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    print(json.dumps(predict_public(parser.parse_args().url), indent=2, ensure_ascii=False))
