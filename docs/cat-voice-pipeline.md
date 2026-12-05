# 猫叫音效：从视频到游戏内事件的完整结论（2026-11-22）

记录这次「把自家猫的叫声做成 DST 音效」的全部结论，包括踩过的坑。
以后再要加/换声音，照这份文档做即可，不用重新摸索。

---

## 1. 素材来源与结论时间点

### 视频 1 `VID_20230222_210607.mp4`（14.28 s，两猫争领地）

| 时间 | 内容 | 备注 |
| --- | --- | --- |
| 1.30–1.60 s | 低频段（<250 Hz）环境/低吼 | 无清晰基频 |
| 1.60–1.66 s | 315–336 Hz 有声段，谐波度 0.60–0.70 | 叫声主体很短 |
| **1.75–1.89 s** | **人声（笑声）**，f0 ≈ 235 Hz，谐波度 0.80 | 与叫声**前后相接、不重叠** → 在 1.72 s 切一刀即可，**不需要做分离** |
| 3.25–3.46 s | 猫叫，f0 380–950 | 短促 |
| 5.33–5.58 s | 猫叫 | |
| 7.70–7.95 s | 猫叫 | |
| 8.82–13.88 s | 长时间对峙长嚎（最响 12.50–13.06，峰值 −5.5 dB）| **当前 `vigilant` 用的就是 12.50–13.06** |

### 视频 2 `video_20261122_225934.mp4`（47.02 s，抱着猫）

| 时间 | 内容 | 备注 |
| --- | --- | --- |
| 23.87–24.91 s | 猫叫（远处，−52 dB） | 太轻，不用 |
| **29.19–30.24 s** | **被挤的抗议叫**，f0 739→505→550 Hz，谐波度 0.93–0.96，**低频噪声占比 0%** | **当前 `hurt` 用的就是这段（切 29.15–30.30）** |
| 43–46 s | 手机/手碰麦的低频砰砰（95% 能量 <250 Hz）+ 宽带摩擦 | 噪声盖住一切，别在这里找 |

---

## 2. ffmpeg 的坑（导致第一版音效包全程静音）

**错**（`-ss` 在 `-i` 之后 = 输出侧裁剪）：

```powershell
ffmpeg -i full.wav -ss 12.50 -to 13.06 -af "...,afade=t=out:st=0.53:d=0.03" out.wav
```

滤镜链先处理**整条 14.28 s**，`afade=out:st=0.53` 在 0.53 s 就把增益淡到 0，
之后才裁出 12.5–13.06 s → **整段全零**。

**对**（输入侧 seek，`afade` 的 `st=0` 对应片段开头）：

```powershell
ffmpeg -ss 12.50 -i full.wav -t 0.56 -af "...,afade=t=out:st=0.53:d=0.03" out.wav
```

**硬性规矩**：每次裁完必须校验电平，`peak == 0` 直接报错，别急着编译音效包。

```powershell
ffmpeg -i out.wav -af volumedetect -f null - 2>&1 | Select-String max_volume
```

---

## 3. DST 音效格式结论

- **不吃 wav / ogg / mp3**。全游戏所有音效都是 FMOD 的 `xxx.fev`（事件工程）+ `xxx.fsb`（采样包）成对出现；
  解包 `data/databundles/scripts.zip` 后搜 `.ogg` 零命中，`preloadsounds.lua` 里也全是 fev/fsb。
- 代码里挂载顺序：**先 `Asset("SOUND", "sound/xxx.fsb")` 再 `Asset("SOUNDPACKAGE", "sound/xxx.fev")`**
  （bank 先就位，fev 里的 sounddef 才找得到采样）。
- 事件路径 = `工程名/事件组/事件名`，例如 `petcat_meow/petcat/vigilant`。
- 原版 hurt/meow 这类"多变体"是在 fev 的一个事件里挂多个采样、由引擎随机挑；
  我们也可以照这个思路给同一事件挂 2–3 个 wav。

## 4. FMOD Designer 4.44.64（唯一能产出 fev 的工具）

| 项 | 值 |
| --- | --- |
| 安装位置 | `D:\dev\dstmods\dist\tools\fmoddesigner\` |
| 安装包 | `dist/tools/fmoddesigner44464win-installer.exe`（Internet Archive，MD5 与档案一致，Defender 扫描无毒，**未签名**） |
| 版本要求 | 必须 **4.44.64**，与 DST 的 `fmodex64.dll 4.44.64` 对齐 |
| 签名/限制 | 程序无数字签名 → 被 Windows 11 **Smart App Control** 拦截；SAC 关闭后才能运行（不可逆，需谨慎） |
| 命令行 | `fmod_designercl.exe -pc <project.fdp>`（GUI 版 `fmod_designer.exe` 完全用不上） |

### 关键发现：`.fdp` 工程文件是纯 XML

```xml
<project>
  <name>petcat_meow</name><guid>{...}</guid><version>4</version>
  <_PC_builddirectory>build</_PC_builddirectory>
  <sounddeffolder><name>master</name>...<sounddef>...</sounddef></sounddeffolder>
  <soundbank><name>petcat_meow</name>...<waveform><filename>cat_threat.wav</filename>...</soundbank>
  <eventgroup><name>petcat</name><event><name>vigilant</name>...</event></eventgroup>
</project>
```

所以**不需要点 GUI**：用 `dist/catvoice/make_fdp.py` 生成工程（克隆 FMOD 自带 `examples.fdp` 的
模板节点，保证字段完整），再命令行编译：

```powershell
$py = "C:\Users\anshi\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py dist\catvoice\make_fdp.py <build_dir>          # 生成 petcat.fdp（事件：vigilant + hurt）
# 把 cat_threat.wav / cat_hurt.wav 放进 <build_dir>
& "D:\dev\dstmods\dist\tools\fmoddesigner\fmod_designercl.exe" -pc petcat.fdp   # 工作目录 = <build_dir>
# 产物：<build_dir>\build\petcat_meow.fev + petcat_meow.fsb
```

### 产物校验（不依赖进游戏）

1. **事件能否解析**：用 DST 自带的 `fmod_event64.dll` 走 ctypes 探针
   （`dist/catvoice/fev_probe.py` 思路）：`EventSystem_Load` → `GetEvent("petcat_meow/petcat/vigilant")`
   返回 `0` 即存在，不存在的名字返回 `89`（对照）。
2. **音频是否真有条目**：解析 fsb5，把每个 sample 的 MPEG 帧切出来存成 `.mp3`，
   用 `ffmpeg -af volumedetect` 看 `max_volume`（必须远大于 −91 dB，−91 dB 就是静音）。

---

## 5. 代码接线（当前状态）

- 音效包：`pet-cat/sound/petcat_meow.fev`（1.3 KB）+ `petcat_meow.fsb`（67.6 KB，MPEG 编码 48k 单声道）
- 事件：
  - `petcat_meow/petcat/vigilant` 0.576 s → 发现敌人时叫一声（8 s 冷却）
  - `petcat_meow/petcat/hurt` 1.152 s → 挨打时叫（≥8 伤害必响 / 小伤 65% / 0.35 s 冷却）
- 位置：`pet-cat/scripts/prefabs/petcat.lua`
  - `MEOW_VIGILANT` / `MEOW_HURT` 常量 + `PlayMeow()`（带 pcall，失败只打印一次）
  - 警戒：`_meow_prev_target` 对比 `combat:GetTarget()` 变化
  - 受伤：`healthdelta` 里按概率播；原版 `SetHurtSound(catcoon/hurt)` 已置 `nil` 避免叠音

---

## 6. 声音处理模型：如果以后真要"剥离"

结论：**单声道 + 同频重叠，数学上欠定**（鸡尾酒会问题）。纯 DSP 只能切频段（高通/陷波/谱减），
要拆重叠必须上源分离模型。分类如下：

| 用途 | 代表模型 | 备注 |
| --- | --- | --- |
| 源分离/拆轨 | **Demucs v4 (htdemucs)**、UVR5（MDX-Net / VR）、SepFormer、TF-GridNet、Bandit | 最对口的"剥离"工具；单声道可用，但都是按音乐/人声训练的，猫叫不保证 |
| 降噪/增强 | DeepFilterNet3、FRCRN、MossFormer2 | 按人声训练，猫叫会被削 |
| 声音事件识别 | **PANNs (CNN14)**、YAMNet、AST、BEATs、CLAP | **最推荐**：AudioSet 有 Cat/Meow 类，可逐帧给概率，替代现在的自相关检测 |
| 音频理解大模型 | Qwen2-Audio、SALMONN、Audio Flamingo、Gemini 音频 | 只能"描述+定位"，**不给分轨音频** |
| 语音识别 | Whisper、FunASR-Paraformer、SenseVoice | 只认人话，喵叫当噪声 |
| 生成 | AudioLDM2、MusicGen | 造声音，不是分离 |

> 注意：**DeepSeek 这类文本模型不能处理音频**——它没有音频输入通道，即便多模态模型，输出也是文字，
> 不是去噪后的音频。本项目里模型的作用是"我写代码调用这些工具"，不是模型自己"听"。

用户决定（2026-11-22）：**暂不安装**。等真遇到"必须拆重叠"的素材再装 PANNs（轻）或 Demucs（重，≈2 GB 依赖）。

---

## 7. 待办 / 可调项

- [ ] `hurt` 1.15 s 偏长，可裁到 0.5–0.6 s（只留最尖那一下）
- [ ] `vigilant` 是否换成视频 1 的 1.30–1.72 s（那声偏"低吼"，主体只有 60 ms）
- [ ] 想加"随机变体"：同一事件挂 2–3 个 wav 即可（改 `make_fdp.py` 的 events 列表 + fsb 里的多个 waveform）
- [ ] 音量/概率/冷却都在 `petcat.lua` 顶部常量里，随时可调

---

## 8. 自动化测试（`tools/sound_selftest.py`）

一条命令跑完"音效包到底能不能响"，不需要人耳听：

```powershell
python tools\sound_selftest.py --mod-dir "C:\SteamLibrary\steamapps\common\Don't Starve Together\mods\pet-cat"
```

| 阶段 | 做什么 | 判定 |
| --- | --- | --- |
| **Part A 结构** | 解析 fsb5 → 抽出每个采样的 MPEG 帧 → ffmpeg 解码测电平；再用 DST 自带 `fmod_event64.dll` 加载 fev、逐个 `getEvent` | 解码后 peak > 0.01；事件返回 0（不存在的名字返回 89） |
| **Part B 出声** | 把 **fsb 里的采样字节**解成 wav → 用系统混音器播放 → WASAPI 环回录音 → 与参考 wav 做滑窗 Pearson 相关 | 录音峰值 > −55 dBFS 且相关度 ≥ 0.6 |

实测：Part A PASS，Part B 相关度 **0.999 / 1.000**（WASAPI 环回是数字直采，所以接近完美）。

### 踩过的坑（都在这个脚本里解决了）

1. `pyaudiowpatch` 用**阻塞 `read()`** 在这台机器上会卡死 → 必须用 `stream_callback` + 看门狗
2. 环回是**立体声**，要 reshape 降成单声道，否则包络相关对不上
3. 互相关**不能全局归一化**（录音里的静音段会把系数拉到 0.3），要**逐窗标准化**（Pearson）
4. DST 自带 `fmodex64.dll` 在这台机器上初始化到了**另一个输出端点**（环回录不到它）→ Part B 改用系统混音器播放；FMOD 能否读包由 Part A 的 `createSound` + `numSubSounds` 覆盖

### 仍然无法自动化的部分

**"猫在游戏里真的叫了"** 这一层：需要在世界里由怪物/伤害触发。可行的半自动方案是
——你进世界后，我读 `client_log.txt` 检查有没有音效加载报错（`[pet-cat] 猫叫音效加载失败`），
再通过控制台 `c_sel().SoundEmitter:PlaySound("petcat_meow/petcat/vigilant")` 触发一次，
同时录环回；这需要你先把角色走进世界（那一步点"出发！"只能人来点）。

