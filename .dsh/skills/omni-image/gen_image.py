"""通过中转站（xgapi / Omniall 兼容站）生成图片。

只需一个 API key，就能用 gpt-image-2.6 / gpt-4o-image 等模型出图，支持多张参考图。

环境变量（任选其一命名都可）：
    OMNI_API_KEY   或  XGAPI_API_KEY   或  OPENAI_API_KEY    —— 必填
    OMNI_BASE_URL  或  XGAPI_BASE_URL                       —— 选填，默认 https://api.omniall.ai

用法：
    # 最常用：gpt-4o-image，出横向帧带（DST 风格美术）
    python gen_image.py --model gpt-4o-image --size 1536x1024 \
        --prompt "画一条横向 5 格的帧表：..." --out out/strip.png

    # 精修单图 / 毛丝质感更好
    python gen_image.py --model gpt-image-2.6 --size 1024x1024 \
        --prompt "..." --out out/one.png

    # 带参考图（可多张，顺序即提示词里的"参考图1/2/3"）
    python gen_image.py --model gpt-4o-image --ref face.png --ref walk.png \
        --prompt "..." --out out/x.png

    # Gemini 原生入口（nano-banana 等）
    python gen_image.py --route gemini --model gemini-3.1-flash-image \
        --prompt "..." --out out/g.png

    # 列出中转站支持的模型
    python gen_image.py --list-models
"""

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "https://api.omniall.ai"

# 项目里实际用过的两个模型（详见 SKILL.md「两个模型」一节）
MODEL_FINELINE = "gpt-image-2.6"   # 线条细、毛丝分明
MODEL_FLAT = "gpt-4o-image"        # 平涂卡通、更接近饥荒原画


def api_base():
    for name in ("OMNI_BASE_URL", "XGAPI_BASE_URL", "OPENAI_BASE_URL"):
        v = os.environ.get(name)
        if v:
            return v.rstrip("/")
    return DEFAULT_BASE


def api_key():
    for name in ("OMNI_API_KEY", "XGAPI_API_KEY", "OPENAI_API_KEY"):
        v = os.environ.get(name)
        if v:
            return v
    raise SystemExit(
        "缺少 API key。请先设置环境变量，例如：\n"
        "  PowerShell:  $env:OMNI_API_KEY = \"sk-...\"\n"
        "  cmd:         set OMNI_API_KEY=sk-...\n"
        "  bash:        export OMNI_API_KEY=sk-..."
    )


def mime_of(path):
    low = str(path).lower()
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if low.endswith(".webp"):
        return "image/webp"
    if low.endswith(".gif"):
        return "image/gif"
    return "image/png"


def _request(path, payload=None, method=None, timeout=600, extra_headers=None):
    url = api_base() + path
    headers = {"Authorization": "Bearer " + api_key(),
               "User-Agent": "Mozilla/5.0"}
    if extra_headers:
        headers.update(extra_headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")
        raise SystemExit("HTTP %d @ %s\n%s" % (e.code, path, body[:1200]))
    except urllib.error.URLError as e:
        raise SystemExit("网络错误 @ %s: %s" % (path, e))


def _b64_of_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return base64.b64encode(r.read()).decode()


def _save(b64, out_path):
    d = os.path.dirname(out_path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(base64.b64decode(b64))
    size = os.path.getsize(out_path)
    print("saved %s (%d bytes)" % (out_path, size))


def cmd_list_models():
    data = _request("/v1/models", method="GET", timeout=60)
    ids = sorted(m.get("id", "") for m in data.get("data", []))
    print("共 %d 个模型" % len(ids))
    for kw in ("gpt-image", "gpt-4o-image", "gemini", "nano-banana", "flux", "seedream", "seedance"):
        hits = [i for i in ids if kw in i]
        if hits:
            print("\n[%s] %d 个" % (kw, len(hits)))
            for h in hits:
                print("  " + h)


def route_openai(model, prompt, size, out, refs, count):
    payload = {"model": model, "prompt": prompt, "size": size}
    if count and count > 1:
        payload["n"] = count
    if refs:
        # 中转站多数只认单张参考图（image 字段），多张时取第一张
        with open(refs[0], "rb") as f:
            payload["image"] = "data:%s;base64,%s" % (
                mime_of(refs[0]), base64.b64encode(f.read()).decode())
        if len(refs) > 1:
            print("注意：该入口只发送第 1 张参考图（%s）" % refs[0])

    t0 = time.time()
    data = _request("/v1/images/generations", payload)
    dt = time.time() - t0
    items = data.get("data") or []
    if not items:
        raise SystemExit("响应里没有图片: " + json.dumps(data)[:800])
    for idx, item in enumerate(items):
        b64 = item.get("b64_json")
        if not b64 and item.get("url"):
            b64 = _b64_of_url(item["url"])
        if not b64:
            continue
        path = out if idx == 0 else out.rsplit(".", 1)[0] + "_%d.png" % idx
        _save(b64, path)
    print("用时 %.1fs" % dt)


def route_gemini(model, prompt, out, refs):
    parts = [{"text": prompt}]
    for rp in refs or []:
        with open(rp, "rb") as f:
            parts.append({"inline_data": {
                "mime_type": mime_of(rp),
                "data": base64.b64encode(f.read()).decode()}})
    payload = {"contents": [{"parts": parts}],
               "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    t0 = time.time()
    data = _request("/v1beta/models/%s:generateContent" % model, payload)
    dt = time.time() - t0

    saved = 0
    urls = []
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                path = out if saved == 0 else out.rsplit(".", 1)[0] + "_%d.png" % saved
                _save(inline["data"], path)
                saved += 1
            fd = part.get("fileData") or part.get("file_data")
            if fd:
                u = fd.get("fileUri") or fd.get("file_uri")
                if u:
                    urls.append(u)
            for token in (part.get("text") or "").split():
                if token.startswith("http") and token.lower().split("?")[0].endswith(
                        (".jpg", ".jpeg", ".png", ".webp")):
                    urls.append(token)
    for url in urls:
        path = out if saved == 0 else out.rsplit(".", 1)[0] + "_%d.png" % saved
        try:
            raw = _b64_of_url(url)
        except Exception as e:
            print("下载失败:", url, e)
            continue
        _save(raw, path)
        saved += 1
    if saved == 0:
        raise SystemExit("响应里没有图片: " + json.dumps(data)[:900])
    print("用时 %.1fs" % dt)


def main():
    ap = argparse.ArgumentParser(description="中转站生图（gpt-image-2.6 / gpt-4o-image / gemini）")
    ap.add_argument("--route", choices=["openai", "gemini"], default="openai")
    ap.add_argument("--model", default=MODEL_FLAT,
                    help="默认 %s；精细线条用 %s" % (MODEL_FLAT, MODEL_FINELINE))
    ap.add_argument("--prompt", default=None)
    ap.add_argument("--size", default="1536x1024",
                    help="gpt-4o-image 常用 1536x1024；gpt-image-2.6 常用 1024x1024")
    ap.add_argument("--ref", nargs="+", default=None, help="参考图，可多张")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--out", default=None)
    ap.add_argument("--list-models", action="store_true")
    args = ap.parse_args()

    if args.list_models:
        cmd_list_models()
        return 0
    if not args.prompt or not args.out:
        ap.error("--prompt 和 --out 必填（或使用 --list-models）")

    if args.route == "openai":
        route_openai(args.model, args.prompt, args.size, args.out, args.ref, args.count)
    else:
        route_gemini(args.model, args.prompt, args.out, args.ref)
    return 0


if __name__ == "__main__":
    sys.exit(main())
