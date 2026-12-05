# 撒娇：猫用尾巴卷住主人（设计稿）

需求（用户 2026-11-22）：主人站着不动一段时间后，猫主动跑过来，用尾巴卷住主人的腿撒娇。
「卷两条腿」比卷一条更容易看出效果。

---

## 1. 绕不开的视觉限制（先定取舍）

猫是**独立实体**（`petcat` prefab），动画里**画不出玩家的腿**——玩家的模型、动画、位置都在另一个实体上。
所以"尾巴卷住腿"只能是**视觉错觉**，靠三件事凑出来：

1. **站位**：猫停在玩家脚前偏"画面下方"（世界 `+x` 0.55，和现有 `PARK_DX` 一致）。
   这样猫整体画在玩家之前（DST 按世界 z 排深度），尾巴天然压在腿的前面。
2. **尾巴形状**：尾巴画成**半环/螺旋**，环的中心留一块空白（就是"腿"的位置），
   环从身体右后方绕出、跨过腿的正面、再收回。**不要画腿**，也不要画接触阴影。
3. **尾巴高度**：环的中心大概在猫肩高 × 0.6 处，对应玩家小腿/膝盖的位置。

⚠️ 做不到的：尾巴"绕到腿后面"的那一段（被腿挡住的部分）。
单 symbol 逐帧方案里，整只猫是一张贴图，没法让一部分在玩家后面、一部分在前面。
所以最终读作「尾巴搭在腿上/半圈卷住」，而不是「完整绕一圈」。这在 2D 俯视角下足够可爱，
真要"绕一圈"得上多 symbol 分层，会带来接缝和排序问题，本轮不做（见 §6 备选）。

---

## 2. 动画清单（bank 里新增 3 条）

| 动画名 | 帧数 | fps | 内容 |
| --- | --- | --- | --- |
| `tailhug_pre` | 3 | 8 | 走到位 → 屁股坐低 → 尾巴抬起、朝腿的方向甩出 |
| `tailhug_loop` | 5 | 6 | 尾巴贴住腿的**半环**姿态循环；身体轻微呼吸起伏，尾尖小幅摆动 1–2 px |
| `tailhug_pst` | 2 | 8 | 尾巴松开收回到身体侧，起身 |

规格要求（和现有动画一致，别破坏体型）：

- 单 symbol 整只猫烘焙（和 `char_full.json` 现有做法一致）
- 画布/比例/锚点走 `tools/kanim/normalize_frames.py --target-height 500`（按头带对齐 + 脚底对齐）
- 三条动画**共用同一缩放**，夜视图自动跟随（build 换皮不影响 anim）
- 尾巴弧度在 `tailhug_loop` 的 5 帧之间**变化要小**（AI 每帧重画，弧度跳变最扎眼）

---

## 3. 触发逻辑

```
每 0.5 s 采样主人世界坐标
  ├─ 位移 > 0.35 格 → 丢掉"静止计时"，清零；若正在 hug 且位移 > 1.2 格 → 结束 hug
  └─ 位移 ≤ 0.35   → 静止计时累加

静止计时 ≥ 8 s 且满足下面全部条件 → 进入"想撒娇"：
  · 猫不在战斗（combat.target == nil）
  · 不在 sleep / eat / 离开 / 被遣散 / 召唤中
  · 与主人距离 < 12 格（太远就别跑过来了）
  · 撒娇冷却已过（默认 20 s，一次撒娇结束后才开始计时）
  · 主人还活着、不在鬼魂状态

"想撒娇"之后：
  走到主人脚前 (lx + 0.55, lz)；距离 ≤ 1.2 格 → sg:GoToState("hug")

hug 中任意一条成立 → 立刻结束（播 tailhug_pst 再回 idle）：
  · 主人位移 > 1.2 格（走了）
  · combat.target 出现（有怪）
  · 持续时间 > 45 s（防止一直挂着）
  · 自己被打（CommonHandlers.OnAttacked 会打断 busy 状态）
```

**为什么"静止 8 秒"再触发**：太短（2–3 s）会在玩家站着看背包、合成、打字时频繁触发，变成烦人；
8 s 是"站着发呆/挂机"和"短暂停顿"的分界。可调。

---

## 4. 状态机（`scripts/stategraphs/SGpetcat.lua`）

```lua
states["hug"] = State{
    name = "hug",
    tags = { "busy", "hugging" },   -- busy: 其它逻辑（找食/睡觉/跟随）会让路
    onenter: FacePoint(主人) → PlayAnimation("tailhug_pre") → 记 pre 结束时间
    onupdate: 每帧检查 4 个退出条件；pre 播完 → PlayAnimation("tailhug_loop", loop=true)
    events: animover（pre 播完切 loop）
}
```

- 用 `GetTime()` 差值判断阶段，不用 `TimeEvent`（帧数会随美术调整变）
- 退出时先播 `tailhug_pst`，再 `GoToState("idle")`
- 状态里**不要**调 `locomotor:GoToPoint`（会让猫边走边抱）

---

## 5. 代码落点

| 文件 | 改动 |
| --- | --- |
| `scripts/prefabs/petcat.lua` | 加 `petcat_tailhug` 段落：静止检测 + 触发 + 靠近（复用 `PARK_DX` 思路）；`_follow_task` 里 `if inst._hugging then return end` |
| `scripts/stategraphs/SGpetcat.lua` | 加 `hug` 状态 |
| `char_full.json` | 加 `tailhug_pre/loop/pst` 三条动画的帧列表 |
| `anim/petcat_day.zip` | 重新打包（`make_char.py`） |

**开关**：`petcat.lua` 里 `TAILHUG_ANIM_READY = false`。美术没到位前逻辑完全不激活（不会出现
"播不存在的动画"报错）；三条动画进 bank 后改成 `true` 即可，一行切换。

---

## 6. 美术生产流程（下一步做的事）

```text
omni-image 出横向帧带（严格提示词）
  → tools/kanim/slice_strip.py        切帧 + 抠图
  → tools/kanim/normalize_frames.py   头带对齐 + 脚底对齐（三条动画共用缩放）
  → tools/kanim/match_tone.py         和现有 idle/walk 帧统一色调
  → 尾尖锚点检查（新增）：量 tailhug_loop 5 帧的尾尖坐标抖动，超 3 px 就重画
  → tools/kanim/make_char.py --uv 1   打包进 petcat_day/night.zip
  → tools/kanim/preview_gif.py        出 GIF 给你看（白天+夜晚两套）
  → tools\sync-mods.ps1 pet-cat       同步进游戏
```

提示词要点（蓝白曼康基长毛猫、矮脚）：

- 「侧面/四分之三侧视角，猫坐低身子，**尾巴从身体右后方绕出一道半圆弧**，弧的中央留空（不画任何物体）」
- 「尾巴蓬松、弧线平滑、尾尖轻轻翘起；身体贴地、腿很短」
- 「**不要**画腿、不要画人手、不要画地面阴影、不要看向镜头」
- 帧带里 5 格必须除尾巴外完全一致（否则会"抖"）

**风险**：AI 不擅长"精确的弧形"，很可能出现 5 帧弧度不一致。
缓解：先只生成 `tailhug_loop` 的 5 帧做 GIF 验证，弧度稳定了再补 pre/pst。

---

## 7. 备选方案（如果单 symbol 效果不好）

把尾巴拆成独立 symbol + `SetSortOrder` 分层，让尾巴能在玩家之上、身体之下。
**不建议**：位图刚性旋转的尾巴会露接缝（见 SKILL.md §11 第 7 条），而且 `SetSortOrder`
会破坏全局深度排序（第 8 条），代价远大于收益。


---

## 8. 实际落地（2026-12-05）

最终走的路线和上面 §1/§6 的设想不同，记录如下（避免下次再踩）：

1. **美术**：不再整只重画。把游戏里现成的 `walk_loop` 帧喂给图像**编辑**模型
   （`gpt-image-2.6` + `--ref`），提示词只描述尾巴，要求“其余一个像素都不要改”，
   产出 3 张：尾巴笔直竖起 / 竖起后大半径弯成近水平 / 弯下松开。
   → 脸、眼睛、身体、四条腿、描边全部沿用原画，风格不漂。

2. **入包**：`tools/prep_edit_frame.py` 扣背景 + 按眼睛尺寸缩放到 build 的像素密度；
   `tools/rebuild_from_atlas.py` 用 build.bin 的 UV 矩形**直接从 atlas 抠出原有 29 帧**，
   连同 3 张新帧一起 `make_char` 重打包（scale = 1.4350 = atlas 像素/世界单位）。
   验收：重打包后 `idle_loop` 与原始 build 渲染差异 **mean 0.06**（BC3 重压缩误差）。

3. **状态机**：`hug` = `tailhug_pre`(0.35s) → `tailhug_loop`(循环) → 退出时 `tailhug_pst`；
   触发为“主人静止 8s”，中断为“主人位移 >1.2 / 有敌人 / 超 45s”。

4. **遗留**：三条动画各只有 **1 帧**（定格姿态），要更顺需补 2–3 张中间帧（同样用“只改尾巴”的编辑法）；
   夜视图当前借用白天帧（竖瞳），需要时用 night 帧再编辑一次。
