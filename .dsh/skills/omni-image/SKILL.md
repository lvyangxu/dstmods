---
name: omni-image
description: 通过中转站（xgapi / Omniall 兼容站）用 OpenAI 或 Gemini 接口生成图片，含本仓库实际用过的两个模型（gpt-image-2.6、gpt-4o-image）的差异与选用建议，以及"给 DST 做帧表美术"的可用提示词模板。Load when the task mentions 生图、出图、AI 画图、gpt-image、gpt-4o-image、nano-banana、中转站、xgapi、omni_image、或者要给 mod 画 sprite/图标/帧带。
---

# 中转站生图（omni-image）

一套"只填一个 API key 就能出图"的最小方案。仓库里原本是 `tools/omni_image.py`，
这里整理成可移植的技能：换一个用户、装这个目录、设一个环境变量即可用。

## 1. 新用户安装（3 步）

1. 把本目录（`omni-image/`）放到 DSH 的 skills 目录：
   ```
   <工作区>\.dsh\skills\omni-image\
       SKILL.md
       gen_image.py
   ```
2. 设 API key（三个变量名任选其一，脚本都认）：
   ```powershell
   $env:OMNI_API_KEY = "sk-..."      # 或者 XGAPI_API_KEY / OPENAI_API_KEY
   ```
   ```bash
   export OMNI_API_KEY="sk-..."
   ```
   想永久生效：`setx OMNI_API_KEY "sk-..."`（重开终端生效）。
3. 自检：
   ```powershell
   python .dsh/skills/omni-image/gen_image.py --list-models
   ```

### 中转站地址

| 项 | 值 |
| --- | --- |
| 默认 base URL | `https://api.omniall.ai` |
| 覆盖方式 | 环境变量 `OMNI_BASE_URL`（或 `XGAPI_BASE_URL`） |
| 例 | `$env:OMNI_BASE_URL = "https://你的中转站域名"` |

脚本会按 `OMNI_BASE_URL` → `XGAPI_BASE_URL` → `OPENAI_BASE_URL` → 默认值 的顺序取。
也就是说：**同一份脚本，指向任何 OpenAI 兼容中转站都能用**，不锁死某一家。

## 2. 两种请求入口（脚本已封装）

### OpenAI 风格（gpt-image-2.6 / gpt-4o-image 走这个）

```http
POST {base}/v1/images/generations
Authorization: Bearer <key>
Content-Type: application/json

{
  "model": "gpt-4o-image",
  "prompt": "...",
  "size": "1536x1024",
  "image": "data:image/png;base64,..."     // 可选：参考图（多数站只认 1 张）
}
```

响应取图有两条路，脚本都处理了：

```json
{"data":[{"b64_json":"..."}]}          // 直接给 base64
{"data":[{"url":"https://..."}]}       // 给链接 —— 下载时必须带 User-Agent: Mozilla/5.0
```

> ⚠ 给 URL 的情况，不带 `User-Agent` 常被 CDN 拒绝（403）。这是踩过的坑。

### Gemini 原生（nano-banana / gemini-3 系列走这个）

```http
POST {base}/v1beta/models/{model}:generateContent
Authorization: Bearer <key>

{
  "contents": [{"parts": [
     {"text": "..."},
     {"inline_data": {"mime_type": "image/png", "data": "<base64>"}}     // 可多张参考图
  ]}],
  "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}
}
```

图片在 `candidates[].content.parts[].inlineData.data`。

## 3. 两个模型（重点：本项目实际用过的就这两个）

这两个都是这个项目里真跑过的，模型 ID 在 2026-11 的中转站上确认可用。

### `gpt-4o-image` —— 项目最终采用的主力

| 项 | 说明 |
| --- | --- |
| 调用 | `--route openai --model gpt-4o-image` |
| 常用尺寸 | `1536x1024`（横版，正好放横向帧带） |
| 速度 | 约 25~35 秒/张 |
| 风格 | **平涂卡通、线条圆润粗一些**，毛是"一簇一簇"的整块，眼睛带白高光 |
| 适合 | 饥荒/美式卡通风格 sprite、物品图标、帧表（strip）、道具 |

**为什么最终用它**：用户看过 `gpt-image-2.6` 的产出后仍不满意（觉得不够贴近饥荒那种简化卡通），
要求换 `gpt-4o-image` 重做，之后就一路沿用到所有猫的动画帧和图标。

### `gpt-image-2.6` —— 精修/写实向

| 项 | 说明 |
| --- | --- |
| 调用 | `--route openai --model gpt-image-2.6` |
| 常用尺寸 | `1024x1024` |
| 风格 | **线条更细、毛丝一根根分明**、耳内粉色更实、细节更多 |
| 适合 | 需要"毛绒质感/精细插画感"的单图、立绘、参考图 |

历史记录里的原话是它解决了三个问题：**毛丝分明、有胡须和眉须**（对比 gemini 那版：云朵状围脖、没胡须、脸很平）。

### 怎么选（一句话）

```text
要"像饥荒游戏里的美术"        → gpt-4o-image
要"毛绒细节好看的单张立绘"     → gpt-image-2.6
要速度快、便宜                → gpt-image-1-mini / gpt-image-2
要 Gemini 系（nano-banana）   → --route gemini --model gemini-3.1-flash-image / nano-banana-2
```

两个模型的同一提示词实测差异（同样的"灰白长毛猫 + 粗墨线 + 平涂"）：

| 维度 | gpt-image-2.6 | gpt-4o-image |
| --- | --- | --- |
| 线条 | 细、边缘碎（锯齿状毛丝） | 圆润、粗一点 |
| 毛 | 一根根分明 | 一簇一簇整块 |
| 眼睛 | 纯黑圆 + 小白点 | 黑圆 + 明显白高光 |
| 整体 | 精细插画 | 简化卡通（更贴 DST） |

中转站上还有 `-vip` / `-exact` / `-flare` / `-sunburst` 之类变体，先不用，用基础名即可。

**实测样图**（同一段提示词"灰白长毛猫、粗墨线、平涂、纯白背景"）就在本目录：

```
samples/model_gpt-image-2.6.png    ← 线条细、毛丝分明
samples/model_gpt-4o-image.png     ← 平涂卡通、线条圆润（更贴 DST）
```

新用户可以直接对比这两张，决定自己项目用哪个。

## 4. 命令用法

```powershell
# 最常用：横版帧带
python gen_image.py --model gpt-4o-image --size 1536x1024 `
  --prompt "画一条横向 5 格的帧表：..." --out dist/strip.png

# 精修单图
python gen_image.py --model gpt-image-2.6 --size 1024x1024 `
  --prompt "..." --out dist/one.png

# 带参考图（--ref 可多张；OpenAI 入口只发第一张，Gemini 入口全发）
python gen_image.py --model gpt-4o-image --ref face.png --ref walk.png `
  --prompt "..." --out dist/x.png

# 一次出多张
python gen_image.py --model gpt-4o-image --count 3 --prompt "..." --out dist/a.png

# Gemini 原生
python gen_image.py --route gemini --model gemini-3.1-flash-image `
  --prompt "..." --out dist/g.png

# 看有哪些模型
python gen_image.py --list-models
```

## 5. 给 DST 画 sprite 的提示词模板（实测有效）

AI 不知道"饥荒风格"是什么，必须把画法规格写死。可复用的骨架：

```text
【画风】粗的深色墨线（《饥荒》南瓜/蜘蛛那种粗描边）+ 平涂色块 + 排线阴影；
       低饱和偏冷偏灰；外轮廓不要白描边；纯白背景；只有这一只猫，不要场景。
【版式】5 格等大、从左到右，宽高比 5:1。
【比例（硬性，所有格子一致）】头宽 : 身长 = 3 : 7；头高 : 全身高 = 1 : 3.2；
       腿长 : 全身高 = 1 : 5；同一张图所有格子一样大。
【第 1 格 = 标准姿势】正面蹲坐、身体朝前、尾巴放身侧贴地。
【脸】扁脸、几乎没有鼻梁、粉色小鼻头紧贴双眼之间、吻部极短；两颊鼓；
       耳朵小而圆、深灰；白色只有窄白鼻梁 + 白口鼻 + 白胸。
【眼睛】白天用竖瞳 / 夜晚用圆瞳 —— 必须显式写出来，否则会照抄参考图。
【禁止】画面里不要有任何食物/道具（游戏里地上会有真实实体，画进去会重叠）。
```

关键经验：

1. **必须写死比例数字**，否则每次头身比都不一样（"头宽:身长 = 3:7"这种）。
2. **每张帧带第 1 格固定一个"标准姿势"**，之后可以拿这一格做跨图比例校准（canon 归一）。
3. **参考图的眼睛形状会被照抄**，要换就得明确写"参考图是竖瞳，你要画成圆瞳"。
4. **不要让它画食物/道具**，只画角色本体。
5. 出图常是 **2×3 网格而不是横条**，要按连通域切，不能按均分格切。
6. 同一段提示词里"所有格子一样大"要重复写，退化成"奶猫"（大头短身）很常见。

## 6. 常见故障

| 现象 | 原因/处理 |
| --- | --- |
| `HTTP 401` | key 没设或名字不对；确认 `OMNI_API_KEY` 在当前终端可见 |
| `HTTP 404 @ /v1beta/models/...` | 走错入口：Gemini 必须 `--route gemini` |
| `HTTP 400 ... size` | 该模型不认这个尺寸；gpt-4o-image 用 `1536x1024`，gpt-image-2.6 用 `1024x1024` |
| 拿到 URL 但下载 403 | 补 `User-Agent: Mozilla/5.0`（脚本已带） |
| 响应里没有图片 | 打印完整响应看 `error` 字段；有时是内容审核拦了 |
| 出图是网格不是横条 | 正常，按连通域切分（见上） |
| 免费额度用完 | 换 key 或换模型（`gpt-image-1-mini` 便宜） |

## 7. 与本仓库的关系

- 原始工具：`tools/omni_image.py`（功能等价，本技能里的 `gen_image.py` 是加强版：
  支持 `--list-models`、`--count`、base URL 环境变量、多种 key 变量名）。
- 产物目录约定：`dist/omni/`（单图）、`dist/sprites/`（切好的帧）、`docs/art/`（对比图）。
- 后续切图/归一化流程见 `dst-mod-dev` 技能（`tools/kanim/*.py`）。
