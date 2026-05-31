"""将最新的 CDP Page.captureScreenshot JSON 解码为 PNG。

用法: python tests/_decode_shot.py <输出文件名>
从 ~/.cursor/browser-logs 找到最新的 captureScreenshot 响应并解码。
"""
import base64
import glob
import json
import os
import sys

LOG_DIR = os.path.expanduser(r'~\.cursor\browser-logs')
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'screenshots')


def main():
    out_name = sys.argv[1] if len(sys.argv) > 1 else 'shot.png'
    files = glob.glob(os.path.join(LOG_DIR, 'cdp-response-Page.captureScreenshot-*.json'))
    if not files:
        print('未找到截图响应文件')
        sys.exit(1)
    latest = max(files, key=os.path.getmtime)
    with open(latest, 'r', encoding='utf-8') as fh:
        obj = json.load(fh)
    data = obj.get('data') or (obj.get('result', {}) or {}).get('data')
    if not data:
        print('JSON 中无 data 字段:', list(obj.keys()))
        sys.exit(1)
    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, out_name)
    with open(out_path, 'wb') as fh:
        fh.write(base64.b64decode(data))
    print('已保存:', out_path, os.path.getsize(out_path), 'bytes')


if __name__ == '__main__':
    main()
