"""
调用 Omniall 中转站生图（支持 OpenAI 风格与 Gemini 原生两种入口）。

用法：
    set OMNI_API_KEY=sk-...
    python tools/omni_image.py --route openai --model gpt-image-2.6 --prompt "..." --out dist/omni/out.png
    python tools/omni_image.py --route gemini --model gemini-3.1-flash-image --prompt "..." --ref photo.jpg

说明：
- OpenAI 路线：POST /v1/images/generations。
- Gemini 原生：POST /v1beta/models/{model}:generateContent，parts 里用 inline_data 传参考图。
- 结果统一保存成 PNG。
"""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.omniall.ai"


def mime_of(path):
    low = str(path).lower()
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if low.endswith(".webp"):
        return "image/webp"
    return "image/png"


def _post(path, payload, key, timeout=600):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")
        raise SystemExit("HTTP %d: %s" % (e.code, body[:800]))


def _save(b64, out_path):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(base64.b64decode(b64))
    print("saved", out_path)


def openai_route(key, model, prompt, size, out_path, ref):
    payload = {"model": model, "prompt": prompt, "size": size}
    refs = ref if isinstance(ref, (list, tuple)) else ([ref] if ref else [])
    if refs:
        with open(refs[0], "rb") as f:
            payload["image"] = "data:%s;base64,%s" % (mime_of(refs[0]), base64.b64encode(f.read()).decode())
    data = _post("/v1/images/generations", payload, key)
    items = data.get("data") or []
    if not items:
        raise SystemExit("no image in response: " + json.dumps(data)[:600])
    item = items[0]
    b64 = item.get("b64_json")
    if not b64 and item.get("url"):
        req = urllib.request.Request(item["url"], headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as r:
            b64 = base64.b64encode(r.read()).decode()
    _save(b64, out_path)


def gemini_route(key, model, prompt, out_path, ref):
    parts = [{"text": prompt}]
    refs = ref if isinstance(ref, (list, tuple)) else ([ref] if ref else [])
    for rp in refs:
        with open(rp, "rb") as f:
            parts.append({
                "inline_data": {
                    "mime_type": mime_of(rp),
                    "data": base64.b64encode(f.read()).decode(),
                }
            })
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }
    data = _post("/v1beta/models/%s:generateContent" % model, payload, key)
    saved = 0
    urls = []
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                path = out_path if saved == 0 else out_path.replace(".png", "_%d.png" % saved)
                _save(inline["data"], path)
                saved += 1
            fd = part.get("fileData") or part.get("file_data")
            if fd and (fd.get("fileUri") or fd.get("file_uri")):
                urls.append(fd.get("fileUri") or fd.get("file_uri"))
            txt = part.get("text") or ""
            for token in txt.split():
                if token.startswith("http") and token.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png", ".webp")):
                    urls.append(token)
    for url in urls:
        path = out_path if saved == 0 else out_path.replace(".png", "_%d.png" % saved)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                img = r.read()
        except Exception as e:
            print("download failed:", url, e)
            continue
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(img)
        print("downloaded", url, "->", path)
        saved += 1
    if saved == 0:
        raise SystemExit("no image in response: " + json.dumps(data)[:800])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", choices=["openai", "gemini"], default="openai")
    ap.add_argument("--model", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--size", default="1024x1024")
    ap.add_argument("--ref", default=None, nargs="+", help="参考图路径（可多张）")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    key = os.environ.get("OMNI_API_KEY")
    if not key:
        raise SystemExit("请先设置环境变量 OMNI_API_KEY")

    if args.route == "openai":
        openai_route(key, args.model, args.prompt, args.size, args.out, args.ref)
    else:
        gemini_route(key, args.model, args.prompt, args.out, args.ref)


if __name__ == "__main__":
    sys.exit(main())
