# Stable Diffusion 本地安装（GTX 1070 Ti / 8GB）

目标：装一个**能被脚本调用**的 SD1.5 + ControlNet，用来批量生成 91 帧贴图。

- 显卡：GTX 1070 Ti（Pascal，8GB，无 Tensor Core）→ **必须用 fp32**（`--no-half`），SD1.5 完全够用，SDXL 不推荐。
- 全部装到 **E 盘**（262GB 空闲）。C 盘只剩 12GB，别装 C。
- 你的网络直连 HuggingFace 不通（实测），下面统一用 **hf-mirror.com** 镜像。

预计占用：环境 3GB + 底模 4GB + ControlNet 2×1.4GB + 依赖缓存 2GB ≈ **11GB**。

---

## 第 0 步：确认已有工具

```powershell
git --version        # 有就行，装 A1111 要用
curl.exe --version   # Win10 自带，用来下载大文件
```

没有 git 的话：https://git-scm.com/download/win

---

## 第 1 步：Python 3.10

A1111 官方只支持 **Python 3.10**（3.11/3.12 会出各种依赖错误）。

推荐装 3.10.11（华为镜像，国内快）：

```
https://mirrors.huaweicloud.com/python/3.10.11/python-3.10.11-amd64.exe
```

安装时：
- 勾选 **Add python.exe to PATH**
- 自定义安装到 `E:\Python310`（别装 C 盘）

装完验证：

```powershell
E:\Python310\python.exe -V
```

> 备选：你机器上已有 `D:\miniconda3\envs\sd-webui\python.exe`（3.10.6），也可以在下面的 bat 里把
> `set PYTHON=` 指向它，省一次安装。但 conda 环境偶尔会和 A1111 的 venv 打架，出问题就换回官方 Python。

---

## 第 2 步：下载 A1111 WebUI

```powershell
git clone https://github.com/AUTOMATIC1111/stable-diffusion-webui.git E:\sd-webui
```

GitHub 慢的话，用镜像：

```powershell
git clone https://gitclone.com/github.com/AUTOMATIC1111/stable-diffusion-webui.git E:\sd-webui
```

或者直接下 Release 页的 **Source code (zip)**：
https://github.com/AUTOMATIC1111/stable-diffusion-webui/releases

---

## 第 3 步：下载底模（SD1.5）

放到：`E:\sd-webui\models\Stable-diffusion\`

```powershell
curl.exe -L -o "E:\sd-webui\models\Stable-diffusion\v1-5-pruned-emaonly.safetensors" `
  "https://hf-mirror.com/stable-diffusion-v1-5/stable-diffusion-v1-5/resolve/main/v1-5-pruned-emaonly.safetensors"
```

- 大小约 **3.97 GB**，下完核对一下体积。
- 这是官方原版底模，画风偏写实；后面若想更接近 DST 的墨线风，可以在 Civitai / LiblibAI 另找“插画/厚涂”类 SD1.5 模型，放进同一个目录即可（选一个用）。

---

## 第 4 步：装 ControlNet 扩展

```powershell
git clone https://github.com/Mikubill/sd-webui-controlnet.git E:\sd-webui\extensions\sd-webui-controlnet
```

---

## 第 5 步：下载 ControlNet 模型（只需 2 个）

放到：`E:\sd-webui\extensions\sd-webui-controlnet\models\`

```powershell
curl.exe -L -o "E:\sd-webui\extensions\sd-webui-controlnet\models\control_v11p_sd15_lineart.pth" `
  "https://hf-mirror.com/lllyasviel/ControlNet-v1-1/resolve/main/control_v11p_sd15_lineart.pth"

curl.exe -L -o "E:\sd-webui\extensions\sd-webui-controlnet\models\control_v11p_sd15_canny.pth" `
  "https://hf-mirror.com/lllyasviel/ControlNet-v1-1/resolve/main/control_v11p_sd15_canny.pth"
```

- 每个约 **1.4 GB**。
- 仓库里还有 seg/depth/openpose 等十几个，**不用下**。

---

## 第 6 步：配置启动参数

编辑 `E:\sd-webui\webui-user.bat`，改成：

```bat
@echo off
set PYTHON=E:\Python310\python.exe
set GIT=
set VENV_DIR=E:\sd-webui\venv
set PIP_CACHE_DIR=E:\pipecache
set HF_HOME=E:\hfhome
set PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
set COMMANDLINE_ARGS=--api --no-half --precision full --opt-sdp-attention --autolaunch
call webui.bat
```

几个参数为什么这么写：

| 参数 | 原因 |
| --- | --- |
| `--api` | 让脚本能通过 HTTP 调用（**这是我能接管的关键**） |
| `--no-half --precision full` | 1070 Ti 是 Pascal，fp16 会慢 1/64 且容易出黑图，强制 fp32 |
| `--opt-sdp-attention` | PyTorch 自带加速，比 xformers 在 Pascal 上稳 |
| `PIP_INDEX_URL` | 清华源，torch 2.5GB 从官方源下会很慢 |
| `PIP_CACHE_DIR` / `HF_HOME` | 别让缓存写满 C 盘 |

---

## 第 7 步：第一次启动

双击 `E:\sd-webui\webui-user.bat`。

首次会下载 PyTorch 等依赖（约 2.5GB），**15~40 分钟**，期间不要关窗口。成功的话最后会出现：

```
Running on local URL:  http://127.0.0.1:7860
```

浏览器打开 http://127.0.0.1:7860 ，随便生成一张 512×512 的图，能出图就算通了。

---

## 第 8 步：让我自检接口

启动后跟我说一声，我会跑这几条确认：

```powershell
curl.exe http://127.0.0.1:7860/sdapi/v1/sd-models    # 看模型有没有被识别
curl.exe http://127.0.0.1:7860/sdapi/v1/options      # 看当前参数
```

然后我写批量脚本（`tools/sd_batch.py`）：逐帧 `img2img + ControlNet lineart`，输出到 `dist/sd_out/`，我检查后贴回图集。

---

## 常见问题

| 现象 | 处理 |
| --- | --- |
| `Torch is not able to use GPU` | 驱动太旧；你已是 560.94，正常。仍报错就删掉 `E:\sd-webui\venv` 重装 |
| 生成出来是**全黑图** | 就是 fp16 问题，确认 `--no-half --precision full` 生效 |
| `CUDA out of memory` | 先关掉 DST（它现在占 2.3GB 显存）；还不行加 `--medvram` |
| 启动卡在 `Installing torch` | 换清华源；或手动 `pip install torch --index-url https://pypi.tuna.tsinghua.edu.cn/simple` |
| 模型列表里没有底模 | 文件名必须是 `.safetensors`/`.ckpt`，且放在 `models\Stable-diffusion\` 根目录 |
| ControlNet 标签页是空的 | 模型没放对目录，或需要点 “Reload” 刷新 |
| 想省事不上 ControlNet | 不行，没有它生不出“贴合原版轮廓”的帧，等于白跑 |

---

## 装好之后的分工

- **我**：写脚本批量调 `/sdapi/v1/img2img`（带 ControlNet），逐帧生成 → 自动抠底/对齐/缩放 → 贴回图集 → 重新打包 tex → 同步到游戏。
- **你**：偶尔看几张验收、定风格；其余时间不用管。

按这个流程，91 帧一轮大概 **15~20 分钟**（8~12 秒/张），可以反复试参数。
