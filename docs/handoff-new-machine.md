# 换机继续：环境与当前进度（2026-12-05）

## 1. 仓库里有什么

```
pet-cat/                猫伙伴 mod（源码，唯一真源）
  scripts/              prefab / brain / stategraph
  anim/petcat_day.zip   动画包（bank+build+atlas，16 条动画）
  anim/petcat_night.zip 夜晚换皮动画包
  sound/petcat_meow.fev 自家猫叫的事件工程
  sound/petcat_meow.fsb 采样包（含 vigilant / hurt 两个事件）
  art-archive/v1..v15/  历次美术快照（含可回滚的 zip）
docs/                   设计与排障记录（先读这两份）
  cat-voice-pipeline.md     音效：视频→fev/fsb 全流程 + 自动化测试
  pet-cat-tailhug-plan.md   尾巴撒娇：设计 + 落地
tools/
  kanim/*.py             build.bin / anim.bin 解析与编码、打包、GIF 预览
  anim-render/           node + @driftee/dstjs 离线渲染
  rebuild_from_atlas.py  ★ 从现有 build 的 atlas 直接抠帧再重打包（保真）
  prep_edit_frame.py     把 AI“只改尾巴”的产出扣底、缩放成 build 尺寸
  sound_selftest.py      ★ 音效自动验收（结构 + 真机回声测试）
  tex2png.py / build_atlas.py / sync-mods.ps1
```

## 2. 新机器上要装/配的东西

| 依赖 | 用途 | 备注 |
| --- | --- | --- |
| Python 3.12 + `numpy` `Pillow` `opencv-python-headless` `luaparser` `imageio-ffmpeg` `pyaudiowpatch` | 全部工具链 | `luaparser` 只用来查 Lua 语法 |
| Node + `tools/anim-render/node_modules` | 离线渲染/预览 | `pnpm install`（在 anim-render 目录） |
| **Don't Starve Mod Tools**（Steam，appid 245930） | 提供 `TextureConverter.exe` | `make_char.py` 会自动在 C:/D:/E: 的 Steam 库找；也可设 `DST_TEXCONV` 指定 |
| 游戏本体 | 测试 | 路径随机器，同步用 `tools/sync-mods.ps1 <mod>` 或 robocopy |

> 旧的 SKILL.md 里写的是 `E:\dev\dstmods` + `E:\SteamLibrary`，那是上一台机器；**路径以实际为准**，
> 脚本里唯一写死过路径的 `make_char.py` 已经改成自动探测。

## 3. 当前进度

| 项 | 状态 |
| --- | --- |
| 猫本体 / 跟随 / 战斗 / 饥饿 / 睡觉 / 项圈 | ✅ 已完成并进过游戏 |
| 自家猫叫音效（警戒 + 挨打） | ✅ 已进游戏；`sound_selftest.py` 结构+出声双 PASS |
| 尾巴撒娇（hug 状态 + 触发逻辑） | ✅ 逻辑在跑，`TAILHUG_ANIM_READY = true` |
| `tailhug_pre/loop/pst` 三帧美术 | ✅ 已进 build（各 1 帧，单帧定格） |
| 中间过渡帧（让钩尾巴动起来） | ⬜ 待补 2–3 帧 |
| 夜视图的 hug 帧（现在借用了白天帧，夜里是竖瞳） | ⬜ 待补 |

## 4. 已知的坑（重要）

1. **不要用“渲染回 PNG 再整体重打包”**：渲染画布带透明边距，会让帧的世界尺寸/脚底锚点偏掉，
   游戏里表现为猫变小、浮空、位置不对。正确做法是 `rebuild_from_atlas.py`（按 UV 矩形直接从 atlas 抠帧）。
2. **UV 约定**：`v = y / 4096`（以解码后的 atlas 为准）；TextureConverter 的输入 PNG 需要**上下翻转**。
3. **hug 状态播的是 `tailhug_*`**，如果要退回旧行为就把 `SGpetcat.lua` 里改成 `idle_loop`。
4. 音效切片 **`-ss` 必须放在 `-i` 前面**，否则 `afade` 按整段计时，切出来全是静音（详见文档）。

## 5. 常用命令

```powershell
# 打包（从现有 build 抠帧 + 追加 hug 三帧）
python tools\rebuild_from_atlas.py pet-cat\anim\petcat_day.zip dist\srcframes_day dist\char_day.json dist\day.zip petcat_day

# 出白天/夜晚两套 GIF
python tools\kanim\preview_gif.py pet-cat\anim\petcat_day.zip dist\gifs_day --scale 2
python tools\kanim\preview_gif.py pet-cat\anim\petcat_night.zip dist\gifs_night --scale 2

# 音效自动验收（会真的放两声）
python tools\sound_selftest.py --mod-dir "C:\...\Don't Starve Together\mods\pet-cat"

# 同步进游戏
tools\sync-mods.ps1 pet-cat
```
