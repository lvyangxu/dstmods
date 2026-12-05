---
name: dst-mod-dev
description: Working on Don't Starve Together (DST) mods in this repo — repo layout, copying a mod into the game for testing, enabling it in the world-creation screen, publishing to Steam Workshop, and the DST art/anim pipeline. Load when the task mentions 饥荒 or DST mods, pet-cat, pumpkin-lantern, workshop publishing, the game mods folder, or anim/build assets.
---

# DST mod 开发约定（本仓库）

用户已明确选定：**保持"源码一份 + 游戏目录一份"两份副本，不用目录联接，测试时由用户自己在创建世界/模组菜单里勾选。** 不要擅自改成 junction、不要用 `ForceEnableMod`、不要把 Steam 工坊目录当工作目录。

## 1. 两份副本

| 角色 | 路径 | 说明 |
| --- | --- | --- |
| 源码（唯一真源） | `E:\dev\dstmods\<mod-name>\` | git 管这里；所有修改都在这里做 |
| 测试副本 | `E:\SteamLibrary\steamapps\common\Don't Starve Together\mods\<mod-name>\` | 由源码复制而来，随时可被覆盖 |
| 工坊副本（可选） | `E:\SteamLibrary\steamapps\workshop\content\322330\<itemid>\` | 用户订阅了自己发布的 mod 才会存在 |

- 本地副本和工坊副本会同时出现在游戏模组列表里（**同名两行**），这是正常的：DST 按文件夹名识别 mod（`pumpkin-lantern` vs `workshop-<id>`）。
- 规则：**创建世界时只勾选一份**，不要两份同时启用。
- `mods\workshop-*`（2024 年的旧目录）是上次安装的残留，和 `steamapps\workshop\content` 里的内容重复；不确定时先问用户，别直接删。

## 2. 改完代码后的同步

游戏关闭状态下，从仓库同步到游戏目录：

```powershell
# 单个 mod
E:\dev\dstmods\tools\sync-mods.ps1 pumpkin-lantern

# 全部 mod
E:\dev\dstmods\tools\sync-mods.ps1 -All
```

- 脚本用 `robocopy /MIR`（会删除目标里多余的文件，例如 `preview.jpg`），并自动跳过 `mods\` 下的联接/符号链接。
- 手工等价命令：
  ```powershell
  robocopy "E:\dev\dstmods\<mod>" "E:\...\Don't Starve Together\mods\<mod>" /MIR /XD .git
  ```
- `.gitignore` 忽略 `*.zip / *.log` 等；`.dsh/` 不被忽略（本 skill 会跟仓库走）。
- 不要往游戏目录里放 junction：删除时容易误删源码，且 Steam 校验可能清掉。

## 3. 测试

- 启用方式：游戏主菜单「模组」或**创建世界时勾选**（用户自己勾；不要改 `mods/modsettings.lua` 加 `ForceEnableMod`）。
- 服务器端实体类 mod（如 pet-cat）必须 `all_clients_require_mod = true`，客机也要装。
- 调试日志：`C:\Users\anshi\Documents\Klei\DoNotStarveTogether\client_log.txt`（专用服务器另在集群目录 `Master\server_log.txt`）。
- 控制台：`~`；`c_spawn("petcat")`、`c_spawn("spider")`、`c_find("petcat")`。

## 4. 发布

1. 改 `<mod>/modinfo.lua` 的 `version`（和必要时 description）。
2. 用 `E:\SteamLibrary\steamapps\common\Don't Starve Mod Tools\ModUploader.exe`，**指向仓库目录**（不是游戏 mods 目录，更不是工坊目录）。
3. 发布后不要从工坊目录再次发布，也不要在工坊目录里改代码。
4. 若用户想验证"玩家视角"：临时订阅自己的 item，测完取消订阅。

## 5. 环境事实（2026-11 核对）

- 游戏：`E:\SteamLibrary\steamapps\common\Don't Starve Together\`，build **762172**。
- 当前脚本源码：`data\databundles\scripts.zip`（可直接 unzip 查阅；本地 `mods\scripts` 是 2026-04 的旧快照，**不要当权威**）。
- Mod Tools：`E:\SteamLibrary\steamapps\common\Don't Starve Mod Tools\`（`ModUploader.exe`、`mod_tools\autocompiler.exe`、`Spriter\Spriter.exe`、`tools\bin\TextureConverter.exe`）。
- 专用服务器（无人值守自测）：`bin64\dontstarve_dedicated_server_nullrenderer_x64.exe`，需要 **workdir = bin64** 才能挂载 `databundles`；集群放临时目录 + `modoverrides.lua` 才能启用 mod。

## 6. 美术/动画要点

- `anim/*.zip` = `anim.bin`（bank，动作）+ `build.bin` + `atlas-0.tex`（build，贴图）。
- 野猫 `catcoon`：`catcoon_basic.zip` 有 `idle_loop / walk_pre|loop|pst`；**`atk / hit / death / jump_atk` 在 `catcoon_actions.zip`**（漏挂会丢战斗动画）；贴图在 `catcoon_build.zip`。
- 换皮 = 只换 build（贴图），动作不动；PNG 宽高必须是 4 的倍数。
- 详细方案见 `docs/pet-cat-plan.md`。

## 7. 别做

- 不要用 junction/符号链接接 `mods\`（用户明确否掉）。
- 不要为省事把工坊下载目录当开发目录（Steam 会覆盖）。
- 不要同时启用本地和工坊两份同名 mod。
- 不要用 `Remove-Item -Recurse` 删 `mods\` 下的链接。

## 8. 网络 / git 规则（用户明确要求）

**绝对不要让 git 弹出 GitHub 登录框**。用户已经被弹过多次，非常反感。

原因：对**不存在或私有**的 GitHub 仓库执行 `git ls-remote` / `clone` / `fetch` 时，GitHub 返回 401/404，git 会转向凭据管理器（GCM），弹出选账号/登录窗口。

已做的全局防护（2026-11 已设置，重装系统后要重设）：

```powershell
git config --global credential.helper ""      # 清空凭据助手
git config --global core.askPass ""           # 禁止弹出 askpass
setx GIT_TERMINAL_PROMPT 0                    # 禁止终端交互提示
setx GCM_INTERACTIVE never                    # 禁止 GCM 交互
```

行为约定：

- 所有 git 命令默认加 `-c credential.helper= -c core.askPass=`，并确保 `GIT_TERMINAL_PROMPT=0`；
- **不要**拿 GitHub URL 去"试探仓库是否存在"（`ls-remote` 也会触发）。要确认仓库是否存在，先用 `web_search` / `web_fetch` 查证，再决定是否 clone；
- 需要从 GitHub 取代码时：优先用 `gitcode.com/gh_mirrors/<x>/<repo>` 镜像，或走代理 `http://127.0.0.1:7897`，并且命令里显式禁用凭据；
- 一旦看到 `could not read Username` 就说明防护生效，**不要**为了"继续"而去关闭防护或让用户登录；
- 需要下载大文件（>1GB）先问用户。

## 9. 素材与预览

- 官方 Mod Tools **没有**动画播放器：只有 `TextureViewer.exe`（看贴图）、`scml.exe`（scml 打包成 anim/build）、`Spriter\Spriter.exe`（动画编辑/播放）。
- `mod_tools\scripts\ds_to_spriter.py` 只吃 build 的 **XML**（不是 anim.bin），不能直接反编译游戏动画。
- 自建离线预览（本项目已实现，直接用）：
  - `tools/anim-render/`（node + `@driftee/dstjs`）解析 anim.bin/build.bin/tex 并渲染任意帧；
  - `tools/kanim/preview_gif.py <zip> <out_dir> --scale 2` 生成每个动作的 GIF，交给用户看，不必进游戏；
  - `tools/kanim/{build_bin,anim_bin}.py` 是我们自己写的 build/anim 解析+编码器（往返逐字节一致），改自定义 bank 时用它们校验；
  - `tools/kanim/{slice_strip,normalize_frames,make_char}.py` 是 AI 帧带 → 单帧 → 图集 → bank 的流水线。

## 10. 生图调用预算（用户授权）

用户明确授权：**单轮不超过 5 次中转站（Omni）请求时，不用先问，直接调用**。

- 超过 5 次，或单次调用可能花很多钱（如批量几十张）时，仍要先说明再执行；
- 每次调用后记录：用了哪个模型、几张、大致用途（回报给用户时顺带说明）；
- 优先"一次请求出整条帧带"（横向多格），而不是逐帧生成；
- 抠图/切帧/对齐/打包全部本地完成，不消耗请求。

## 11. pet-cat 项目当前状态（2026-11-14）

### 已完成的架构

`pet-cat` 不再套用 catcoon 骨架，改为**自定义 bank**：

| 项 | 值 |
| --- | --- |
| bank / build / symbol | 全部叫 `petcat` |
| 资源 | `pet-cat/anim/petcat.zip`（anim.bin + build.bin + atlas-0.tex，约 2.4 MB） |
| 贴图 | 2048/4096 图集，单 symbol，**每帧一整只猫烘焙在一起**（当前方案） |
| 动画 | `idle_loop`(4帧) / `walk_loop`(6) / `walk_pre`(1) / `walk_pst`(1) / `atk`(3) / `hit`(1,占位) / `death`(2,占位) / `frozen`(1,占位) / `frozen_loop_pst` / `electrocute` |
| prefab | `SetBank("petcat")` + `SetBuild("petcat")` + `SetTwoFaced()` + `AnimState:SetSortOrder(1)` |
| 音效 | 沿用 `sound/catcoon.fsb` |

### 关键脚本（都在 `tools/kanim/`）

```powershell
# 1) AI 帧带 -> 单帧（--rembg 用 u2net；不加则用"边框连通白"）
python tools/kanim/slice_strip.py <strip.png> <cols> <out_dir> <prefix> [--rembg]

# 2) 统一体型与锚点（按头部中心对齐、同动画共用缩放）
python tools/kanim/normalize_frames.py --target-height 500 --out <dir> <png...>

# 3) 跨动画色调统一（LAB 均值/方差匹配到参考帧）
python tools/kanim/match_tone.py <ref.png> <out_dir> <png...>

# 4) 打包成自定义 bank
python tools/kanim/make_char.py <char.json> <out.zip> --uv 1

# 5) 生成 GIF 预览（给用户看，不必进游戏）
python tools/kanim/preview_gif.py <zip> dist/gifs --scale 2

# 6) 同步进游戏
tools\sync-mods.ps1 pet-cat
```

`char_full.json` 描述每个动画用哪些帧、fps、缩放（`scale=2.6` 左右；越小角色越大）。

### 踩过的坑（不要重复）

1. **贴图白边**：不是 AI 画的，是 u2net 的 mask 比角色大 1-3px；或 `slice_strip` 里 alpha 阈值太松。现在用"二值化 alpha + 向内蚀"处理。
2. **GIF 花屏**：多帧 GIF 必须**共用一套调色板**，否则只有第一帧正确。
3. **斜线**：预览渲染器 `dstjs` 用 SVG `clipPath` 逐三角形裁剪，公共边会留 ~10% 透明细线（实测 alpha 226~232）；游戏 GPU 光栅化整块四边形，**不会出现**。
4. **走路像狗**：提示词必须写"低姿、小步、贴地、尾巴接近水平、身体不上下弹跳"，否则 AI 默认画成大跨步。
5. **品种**：是**蓝白曼康基长毛猫**（矮脚+长毛），不是波斯。必须强调"腿短、身体长而低"。
6. **身体晃动**：单 symbol 逐帧方案下，AI 每帧重画整只猫导致身体略有差异。已用 `normalize_frames.py`
   的"头部条带包围盒中心 + 按头宽归一化"压到 <2 游戏单位；`check_ship.py` 的漂移指标可验收。
7. **部件拼装会违和（重要结论）**：把 AI 分别画的头/身/尾拼起来，关节处必然对不上（AI 不知道要接在一起），
   人眼一眼看出不自然。**结论：整只猫逐帧生成 + 本地对齐/检查，优于部件拼装。**
   尾巴拆 3 节做 FK 也会露接缝（位图刚性旋转）。要"软"只能让 AI 直接画多张不同弯曲的尾巴。
8. **SetSortOrder 会破坏深度排序**：`inst.AnimState:SetSortOrder(1)` 让实体恒排在其它实体之前，
   在怪物/树后面时会出现"猫压在上面"的错误遮挡。同 y 闪烁应该用世界坐标微调（y 差 0.01），不要用 sort order。
9. **动态影子会暴露原点问题**：`inst.entity:AddDynamicShadow()` + `SetSize` 会把椭圆画在实体原点；
   如果精灵原点不在脚底，影子就跑到头顶。排查顺序：先注释掉影子确认它是不是元凶，再修坐标。

### 生产流程（当前）

```text
AI 出整只猫的横向帧带（严格提示词：除尾巴外一模一样、尾巴连着身体）
  → slice_strip.py        切帧 + 抠图 + 清除 <2% 的碎块
  → normalize_frames.py   头带包围盒中心对齐 + 头宽归一化 + 脚底对齐
  → match_tone.py         跨动画色调统一
  → make_char.py --uv 1   单 symbol 整帧打包
  → check_ship.py         对成品逐帧检查：连通块数 + 头部锚点漂移
  → preview_gif.py        出 GIF 给用户看
  → sync-mods.ps1         同步进游戏
```


### 新对话如何继续

1. 先读本文件（skill 会自动加载），再看 `docs/pet-cat-plan.md`；
2. 跑 `python tools/kanim/preview_gif.py pet-cat/anim/petcat.zip dist/gifs --scale 2` 看当前效果；
3. 素材分目录：`dist/sprites/{idle,walk,atk,n_idle,n_walk,n_atk,t_idle,t_walk,t_atk}`，`char_full.json` 指向 `t_*`；
4. 改完 `petcat.zip` 后务必 `tools\sync-mods.ps1 pet-cat`，并告诉用户"重进世界生效"。

10. **攻击伤害时机必须落在动画内**：`TimeEvent(N * FRAMES, DoAttack)` 的 N 超过动画帧数时伤害永不结算
    （表现为"猫挥爪但不掉血"）。正确做法：按 `AnimState:GetCurrentAnimationLength()` 动态排程，
    想更跟手就排到 `length - 1*FRAMES`。
11. **随从护主要用 lastattacker**：`leader.components.combat.target` 只在主人主动攻击时才有值；
    主人被动挨打时用 `leader.components.combat.lastattacker`，再配合定时轮询/事件立即 SetTarget。

## 12. 交付规则：每次都要发全部动画 GIF（用户明确要求）

只要这一轮改了美术/动画，**必须把下面所有动画的 GIF（白天 + 夜晚，共 2 套）都发给用户**，
不要只发改过的那一条：

```
idle_loop / walk_loop / atk / eat / refuse      （至少这 5 个，白天+夜晚 = 10 个）
```

`preview_gif.py` 会按 build 里的动画名批量产出，白天在 `dist/gifs_day/`、夜晚在 `dist/gifs_night/`。
单条消息最多 4 个附件，所以分 3 条发送。发送时按"白天一组、夜晚一组"排版，方便对比。

12. **`locomotor:GoToPoint(pt, bufferedaction, ...)` 第二个参数是 action，不是数字**：
    传 `1` 会报 `attempt to index local 'bufferedaction' (a number value)`。只想走过去就只传点。
13. **自定义 SG 状态必须真的注册**：`states["xxx"] = State{...}` 要在 `StateGraph(...)` 之前；
    报 `TRIED TO GO TO INVALID STATE xxx` 就是状态没进表（常见于补丁误删了中间代码）。
14. **让玩家能"给予"食物**：给实体加 `inventory` + `trader`，
    `trader:SetAcceptTest(fn)` 过滤可接受物品，`onaccept/onrefuse` 处理结果——和猪人一致。

## 13. pet-cat 的饥饿系统（2026-11-15 加入）

- `hunger` 组件：max=300，rate=300/(3*480) → 吃饱约管 3 个游戏日
- 分级提示（读 `hunger:GetPercent()`，每 1s 检查一次，只在跨级时说话）：
  80% 以上不说话 / 50~80% "有点饿" / 25~50% "想吃东西" / 0~25% "快饿死" / ≤0 触发饿跑
- 饿跑：`inst:Hide()`，`DoTaskInTime(240)` 后 `Show()` + 传送到主人附近 + 饱食度回满 + 说话
- 攻击力：`BASE_DAMAGE * (0.3 + 0.7 * hunger_pct)`（不再和生命挂钩）
- 进食：`hunger:DoDelta(edible.hunger)`，同时 `health:DoDelta(edible.health)`
- 主动找食：hunger < 80% 且非战斗，8 格内找肉 → 走过去（`GoToPoint(pt)`，不传 action）→ 触发 `eat`
- 玩家喂食：`inventory` + `trader` + `SetAcceptTest(IsMeatFood)`

## 14. 睡觉回血（2026-11-15）

- 触发：`hp < 100%` 且 **脱战 20s** 且 **主人静止 20s**（主人位移 > 0.5 单位算移动）
- 状态：SG 里 `sleep`（循环播 `sleep` 动画，4fps 3 帧）
- 回血：每 0.5s 任务里 `hp:DoDelta(2 * 0.5)`，满血自动醒
- 唤醒：主人距离 > 18 单位（被落在视野外）或自己被打 → 醒 + 跑回主人
- 受伤事件（`healthdelta` 且 amount<0）会立刻中断睡眠
- 与饥饿联动：饿到 0 不睡（要先找吃的）

## 15. 猫项圈 petcat_token（2026-11-15）

- 参考原版 **眼骨 chester_eyebone**：物品在谁背包谁就是主人
- `onputininventory` → 认主；`ondropped` → `_banished`，猫跑到 45 格外并清 leader
- 认主后猫从 28 格外的随机方向 `GoToPoint` 跑向主人
- 世界第一次有玩家落地时，在入口生成一个项圈（`G.__PETCAT_TOKEN_SPAWNED` 保证只生成一次）
- 不再自动送猫：猫由项圈召唤（`G.PETCAT_SPAWN`）
- 属性显示复用原版：
  * `inst:AddComponent("healthbar")` → 猫头顶世界空间血条（`SetValue(pct)`）
  * `inspectable.getstatus` → 检查项圈时实时显示「生命 x% / 饱食 y%」
  * 原版还有 `pethealthbar` 组件 + `pethungerbadge` HUD（critter 宠物条），要做常驻 HUD 可走这套
- 美术是占位：复用眼骨的 `anim/chester_eyebone.zip` + `INV_IMAGE chester_eyebone`

## 16. 吃完拉屎（2026-11-15）

- `EatItem` 里吃完后 `SpawnPrefab("poop")`，在猫脚边 0.6 格内随机偏移处 `Physics:Teleport`
- 参考猪人行为；玩家喂食和地上捡食都会触发

## 17. HUD 宠物徽章（2026-11-15）

- 原版两个宠物徽章槽：`PetHealthBadge` 只给温蒂（column4, y=-100）、`PetHungerBadge` 只给沃尔特（column5, y=+20）
- 其他角色这两格是空的 → 我们用 `AddClassPostConstruct("widgets/statusdisplays")` 往 `column5` 的 y=-40 / y=-100 塞两个徽章
- 数值走背包里项圈的 `net_byte`（服务端每秒同步）
- 拖动：Widget 没有内置拖拽，自己实现 `OnMouseButtonDown` 记起点 + `StartUpdating()` 里按 `(screen/1280)*TheFrontEnd:GetHUDScale()` 换算位移 + `StopUpdating()`
- 位置持久化：`TheSim:SetPersistentString` / `GetPersistentString`（**异步回调**，不能同步读）

## 18. 自动化测试要点（2026-11-18）

- **DPI**：脚本必须先 `SetProcessDpiAwareness(2)`，否则窗口坐标被缩放（3840 宽会被读成 2575），
  截图只截到左上角、点击全部错位。加了这个之后窗口真实尺寸 3862x2122。
- **启动**：必须走 Steam（`steam://rungameid/322330`），直接跑 exe 可能没账号登录。
- **进存档路径**：主菜单 → 创建游戏 → 第一个世界 → 回到世界 → 选角色 → 箭头 → 出发！
  （主菜单里没有"开始游戏/继续"）
- **硬币被出生传送门挡住**：看不到硬币时按 **空格** 会自动拾取最近物品（用户提示，实测有效）。
- **视角**：Q / E 旋转。
- 模拟输入会误触 UI（曾点进图鉴/商店/打死角色），非必要不要盲点；优先用"自检日志 + 读存档文件"验证。

- **自动测试时直接关游戏**（用户明确授权）：`Get-Process *dontstarve* | Stop-Process -Force`，
  不用询问、不用 Alt+F4 走存档流程；然后 `Start-Process "steam://rungameid/322330"` 重开。
- 每轮自动流程结束后调用 `python tools/focus_dsh.py` 把 DSH 切前台，作为"跑完了"的信号。

## 19. 背包槽位显示数值（2026-11-18，替代 HUD 方案）

- 原版 `ItemTile:Refresh` 会把 `perishable` / `finiteuses` / `fueled` / `armor` 的百分比画在槽位右下角
  —— **只支持一个数字**。
- 落地方式：给项圈加 `finiteuses`，把 percent 绑到猫的饱食度（服务端每秒 `SetPercent`）。
- 生命值走 `AddClassPostConstruct("widgets/itemtile")` 包 `GetDescriptionString`，悬停时追加一行。
- 拿走/放回误判：`ondropped` 后延迟 0.25s 检查 `inventoryitem.owner`，还在背包就取消遣散。
- HUD 小徽章方案已弃用（`PETCAT_HUD_ENABLED = false`）。

### 输入模拟的两个坑（2026-11-18 实测）

1. **搜狗等中文输入法会吞掉合成按键**：`keybd_event('W')` 会变成输入法候选（屏幕上出现 `w` 候选栏），
   游戏收不到移动指令。`ImmAssociateContext(hwnd, 0)` 对 DST 的 SDL 窗口无效（返回 0）；
   `PostMessage(WM_INPUTLANGCHANGEREQUEST)` 能切到 en-US（`GetKeyboardLayout` 变成 0x409），
   但用户再次点击窗口/输入法可能重新挂回，不可靠。
2. **结论：自动化不要用键盘**，用**左键点地面**让角色走路（DST 原生支持），完全绕开输入法。
3. 合成键鼠仍可能触发 UI（曾点进图鉴/商店/把角色打死），非必要不要盲点。

## 20. ⛔ 禁止事项：合成输入会搞坏用户键鼠（2026-11-20 事故）

**事故**：用 `Interception` 驱动 + `keybd_event` 自动点 DST 菜单，导致用户键盘完全失灵，必须重启电脑才恢复。

**根因（两个都成立）**：
1. `Interception` 驱动注入：`interception_create_context()` 后未正常 `destroy_context`（进程被中断/超时杀掉）
   会残留设备级过滤，**键盘输入被吞掉**，只能重启恢复。
2. `keybd_event` 发送 Alt+Enter / Alt+F4 时若 keyup 丢失，会**卡住修饰键**，之后所有按键都当组合键，表现为键盘失灵。

**硬性规则（不再例外）**：
- **禁止**使用 Interception / 驱动级注入。
- **禁止**向用户桌面发送合成键盘输入（keybd_event / SendInput / 任何 scancode 注入）。
- 模拟鼠标点击也要避免；非要点，只允许**一次一个、点完立刻截图验证**，且不得连点菜单。
- 正确的测试方式：**让用户手动进游戏**，agent 只做 `截图（只读）` + `读日志（只读）` + 静态代码检查。
- 如果必须自动化 UI，先确认游戏处于**窗口模式**（全屏下坐标会被 DPI 缩放），且每一步都有截图验证。

**教训**：为了"替用户省一步"而接管输入设备，可能让用户付出重启的代价，绝对不划算。

## 21. 进游戏的可靠路径（2026-11-21 实测）

**鼠标注入在本版本失效**（试过 SetCursorPos+mouse_event、SendInput 绝对/相对、Interception 驱动、
PostMessage WM_LBUTTON），光标能移动但点击不生效；相对移动还会被系统加速放大。

**键盘导航可靠**，用它进游戏：

```powershell
# 主菜单 -> 世界列表
Down, Down, Enter

# 世界列表 -> 世界设置
Enter

# 世界设置：焦点在"玩家"行后，Down x8 直到"回到世界"高亮，再 Enter
Down x8, Enter
```

到达的世界设置页顶部会显示 `模组 (N)`，可确认 mod 已启用。

**唯一需要鼠标的一步**：衣柜页右下角的「出发！」（Tab/Down 都到不了），需要真人点一下。

**窗口模式**：把 `client.ini` 的 `windowed_width/height` 改成 2560x1440、
`window_x/y` 改 100，重启游戏即可得到普通窗口（截图 1:1，无缩放误差）。
配置文件：`%USERPROFILE%\Documents\Klei\DoNotStarveTogether\<userid>\client.ini`（改前先备份）。

## 22. 换机实测：鼠标 + 控制台都能用（2026-11-21，`C:\SteamLibrary` 安装、1920x1080@125%）

上一节（§20/§21）的结论要按机器区分。这台机器上 **`SetCursorPos` + `mouse_event` 左键点击是有效的**，
`keybd_event` 发普通按键（方向键/Enter/Q/E/空格）也有效；只有 **`~`（反引号）会被中文输入法吞掉**。

### 22.1 现成脚本（仓库里，直接跑）

```powershell
python tools/dst_io.py state                 # 窗口矩形 / 是否前台
python tools/dst_io.py shot out.png          # 截图（1:1，含标题栏；坐标就用截图坐标，无偏移）
python tools/dst_io.py click X Y             # 左键（rclick 右键 / hover 悬停看 tooltip）
python tools/dst_io.py key down enter        # 按键
python tools/dst_console.py "print([[hi]])"  # 控制台执行一行 Lua
```

### 22.2 控制台怎么打开（关键）

```text
keybd_event(VK_OEM_3)                  -> 打不开（输入法吃掉）
PostMessage(WM_KEYDOWN, 0xC0, 0x00290001) + WM_KEYUP -> 稳定打开"日志+输入框"面板
```

打开后逐字符 `PostMessage(hwnd, WM_CHAR, ord(ch), 1)` 输入，`WM_KEYDOWN VK_RETURN` 执行（面板自动关）。
**`"` 会被吞掉**，字符串一律写 `[[...]]`（`tools/dst_console.py` 已封装好）。

控制台是**服务端**上下文：`c_find`、`SpawnPrefab`、`ThePlayer`（真身，不是镜像）都能用。

### 22.3 进世界的坑：大厅按钮被手柄模式隐藏

`LobbyScreen` 里如果 `TheInput:ControllerAttached()` 为真（虚拟手柄/远控软件都可能触发），
「返回」「出发！」两个按钮会被 `Hide()` —— 截图里根本看不到，"出发!"点不到不是坐标问题。

```lua
TheFrontEnd.screenstack[1].next_button:onclick()   -- 翻页，一直翻到衣柜页
```

衣柜页右下角「出发！」(~1154,711) 用鼠标点即可进世界。

### 22.4 其他实测技巧

- **变鬼自救**：`ThePlayer:PushEvent([[respawnfromghost]], {})`（会打一条"复活自: 恶作剧"，物品清空）。
- **喂食/战斗测试**（不用配方）：
  ```lua
  local c=c_find([[petcat]]) local x,y,z=c.Transform:GetWorldPosition()
  local m=SpawnPrefab([[meat]]) m.Transform:SetPosition(x+0.5,0,z)     -- 喂
  local s=SpawnPrefab([[spider]]) s.Transform:SetPosition(x+2,0,z)     -- 打
  ```
- **项圈丢弃**：`ThePlayer.components.inventory:DropItem(那件物品)` 比鼠标拖更快，1.2s 后判定遣散。
- **昼夜眼睛**：夜里看不见猫，直接 `c.AnimState:SetBuild([[petcat_night]])` 对比贴图即可。
- **`ms_setclocksegs` 改昼夜不持久**：世界设置页/世界重生成会把 `day` 覆盖回 `default`，
  运行时 Push 也只能维持一小会儿，别指望它做"永久白天"。
- **失焦自动暂停**：日志出现 `Server Autopaused` 时游戏时间不走，凡是"等 N 秒"的判定都要
  用 `GetTime()` 差值算，别用墙钟。
- **测"护主"要把自动索敌关掉**：`RetargetFn` 的优先级是 ① 主人当前目标 ② 主人的 `lastattacker` ③ 自己 12 格内的敌人，
  所以猫只要靠近怪就会自己去打，看不出是不是护主。做法：控制台 `PETCAT_SETTINGS.aggro_dist = 1`（关掉 ③），
  把猫 `Transform:SetPosition` 到 20 格外，再放蜘蛛咬主人，看猫的 `combat.target` 何时变成蜘蛛（约 0.5~1 秒内）。
  测完记得改回 `12`。负向对照：猫身边放兔子/鸟，`target` 应保持 nil。
- **`widgets/itemtile` 自绘槽位 UI 不可靠**：`AddClassPostConstruct("widgets/itemtile")` 能跑、
  客户端 `item._hp_pct` 也有值（用 `displaynamefn` 能读到就说明有），但自绘图标/数字会被物品图压住、
  64px 格子里挤不下，而且原版 `SetPercent` 会把百分比重新显示出来。**数值放物品名字里最省事**。
- **宠物"层级不对"先查深度排序**：DST 世界实体是按**世界 z**（不是屏幕深度）排的，同 z 时先创建的实体赢。
  所以宠物和主人并排站时会被主人挡住。最省事的修法是让跟随停靠点偏 `(0.55, 0)`（世界 +x = 画面下方），
  让宠物深度永远比主人靠前一点；顺手把碰撞半径跟原版对齐（`MakeCharacterPhysics(inst, 1, .5)`），不然它会钻到主人身体里。
- **挥爪"打空气"三个原因**：攻击距离太远（`combat:SetRange(2.5,3)` → 改 `1.4,1.8`）、
  伤害排在动画最前面（atk 只有 3 帧，`TimeEvent(1*FRAMES)` 等于没抬手就结算）、出手前不转身。
  正解：自己写 attack 状态，`onenter` 里 `FacePoint(target)`，
  伤害用 `GetCurrentAnimationLength() * 0.55` 定时触发（在 onupdate 里比时间），别用固定帧。
- **给非玩家生物加护甲**：`inst.components.health:SetAbsorptionAmount(0.0~1.0)` 就是玩家的那套减伤，
  实测 `DoDelta(-40)` 在 0.5 时只掉 20。
- **宠物"卡住"别用距离判断**：`locomotor` 被物理碰撞顶住时 `HasDestination()` 仍是 true、SG 还在 `walk`，
  但位移是 0。正确做法：1 秒采样，只在「有目的地 + 该动（不在 sleep/eat/attack/hit/busy、没有近处目标、
  离主人 >3 格）+ 位移 < 0.15 格」连续 3 次时才算卡住。恢复阶梯：先 `FindWalkableOffset` 原地挪 1.5 格，
  10 秒内又卡再传到主人身边（**必须确认主人脚下是陆地**）。
- **船的判定**：`TheWorld.Map:GetPlatformAtPoint(x, z)` 返回脚下的船（没有就是陆地/海）。
  主人上船时不要让猫传送，改成 `inst.components.embarker:SetEmbarkable(boat)` + `:Embark()` 跳上去；
  `Map:IsOceanAtPoint` 只表示"这片是海"，站在船上也会是 true，所以要先用 GetPlatformAtPoint 排除。
