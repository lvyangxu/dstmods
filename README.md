# DST Mods — 饥荒联机版模组合集

饥荒联机版（Don't Starve Together，DST）模组与配套工具链。仓库里每个 mod 子目录都是独立 mod，**文件夹名即游戏内的 mod 目录名**，可单独复制到游戏的 `mods/` 目录使用。

| 目录 | 名称 | 版本 | 简介 |
| --- | --- | --- | --- |
| [`pet-cat/`](pet-cat/) | 猫咪伙伴 / Pet Cat | 1.1.0 | 把现实里的猫做成可喂养、会饿、会睡觉、会护主的战斗宠物 |
| [`pumpkin-lantern/`](pumpkin-lantern/) | 永久无敌南瓜灯 | 1.0.0 | 南瓜灯无法被攻击摧毁，新鲜度永久 100% |

---

## 一、猫咪伙伴（pet-cat）

### 1.1 定位

把用户的真实宠物猫（**蓝白曼康基长毛猫**：扁脸、琥珀眼、白手套、白尾尖）做成 DST 里的跟随宠物。
美术全部由 AI 生成后经本仓库的管线切图、归一化、打包成 `build.bin + anim.bin + atlas-0.tex`。

### 1.2 功能清单

| 功能 | 说明 | 状态 |
| --- | --- | --- |
| 跟随主人 | 主人在 4 格外就跟随；2 格内 `Stop()` 防贴脸抖动 | ✅ |
| 战斗 | 有目标时追打；冷却期绕目标走位（不站桩） | ✅ |
| 护主 | 主人被攻击（`combat.lastattacker`）+ 0.5s 兜底轮询，主人不还手也会护主 | ✅ |
| 饥饿值 | 上限 300，约 3 个游戏日耗尽；分级台词提醒（80% / 50% / 25% / 0） | ✅ |
| 饿跑 | 饿到 0 说话后 `Hide()`，游戏半天（240s）后满饱食度回到主人身边 | ✅ |
| 主动觅食 | 饱食度 < 80% 时在 8 格内找肉，走过去吃（复用食物本身的 hunger/health 数值） | ✅ |
| 只吃肉 | 用 `HasTag("meat")` 判断，排除 `spoiled`（腐烂）与素菜；非肉会播"嫌弃"动画 | ✅ |
| 玩家喂食 | `inventory` + `trader` 组件，手持肉对猫出现"给予"；接受走同一套进食逻辑 | ✅ |
| 进食动画 | 3 帧：咬 → **腮帮子鼓** → 吞咽；**画面里不画食物**（地面已有真实实体） | ✅ |
| 进食排泄 | 消化 15~25s 后在原地拉一坨 `poop` | ✅ |
| 睡觉回血 | 脱战 20s + 主人静止 20s 才睡；每 0.5s 回 1 血；主人跑远/挨打/满血即醒 | ✅ |
| 攻击力 | `50 × (0.3 + 0.7 × 饱食度%)`，即满饱 50、饿到 0 约 15（**不再和生命挂钩**） | ✅ |
| 护甲 | `health:SetAbsorptionAmount`，默认减免 50%（modinfo 可调 0/25/50/75%），实测 40 点伤害只掉 20 血 | ✅ |
| 昼夜眼睛 | 白天竖瞳、夜晚圆瞳（两套 build，监听 `phasechanged` 切换 bank/build） | ✅ |
| 猫项圈 | 世界生成时放在出生门廊旁；捡起召唤/认主，丢地上猫走出视野 | ✅ |
| 背包槽位 UI | 项圈所在格子显示「心形图标+生命值 / 胃图标+饱食度」 | ⚠️ 待实机确认 |
| 猫卡住自救 | 判定「想走过去但 3 秒没进展」（不是按距离）：先原地挪 1.5 格，10 秒内再卡就直接传回主人；主人上船时改为跳上同一条船 | ✅ |

### 1.3 关键数值（可调）

```lua
-- scripts/prefabs/petcat.lua
walkspeed            = 5      -- 玩家 4，原版小动物 6
SetMaxHealth(200)             -- modinfo 可配
SetAttackPeriod(2)            -- 猪人是 3
SetRange(1.4, 1.8)            -- 贴到猎物跟前再挥爪（原来是 2.5/3，看起来像打空气）
SetAbsorptionAmount(0.5)      -- 护甲：50% 减伤，modinfo 可配
BASE_DAMAGE = settings.damage -- 默认 50（猪人 33、长矛 34）

-- 跟随停靠点（相对主人）：偏"画面下方"半格，避免和主人同深度时被挡住
PARK_DX, PARK_DZ = 0.55, 0

-- scripts/stategraphs/SGpetcat.lua
ATTACK_HIT_FRAC = 0.55        -- 伤害落在 atk 动画 55% 处（爪子拍到目标那一帧）

-- scripts/prefabs/petcat.lua（饥饿/睡觉）
HUNGER_MAX  = 300
HUNGER_RATE = HUNGER_MAX / (3 * 480)   -- 3 个游戏日
LEAVE_TIME  = 240                      -- 饿跑时长（游戏半天）
SLEEP_DELAY = 20; SLEEP_HEAL_RATE = 2; WAKE_DIST = 18

-- scripts/prefabs/petcat_token.lua
SPAWN_DIST  = 6      -- 召唤时出现在主人 6 格内
BANISH_DIST = 40     -- 丢地上后走出 40 格再隐藏
```

### 1.4 代码结构

```
pet-cat/
├── modinfo.lua                     # 元信息 + 配置项（生命/攻击/索敌距离/复活时间）
├── modmain.lua                     # 世界生成项圈、玩家落地检测、物品槽 UI、调试命令
├── anim/
│   ├── petcat_day.zip              # 白天（竖瞳）bank/build = petcat_day
│   └── petcat_night.zip            # 夜晚（圆瞳）bank/build = petcat_night
├── images/inventoryimages/         # 猫项圈 64×64 图标（png + tex + xml）
└── scripts/
    ├── prefabs/petcat.lua          # 猫本体：战斗/饥饿/睡觉/回血/卡住自救/自测器
    ├── prefabs/petcat_token.lua    # 猫项圈：召唤/遣散/召回/状态 net 变量
    ├── brains/petcatbrain.lua      # 行为树：只保留 ChaseAndAttack（移动统一由 prefab 驱动）
    └── stategraphs/SGpetcat.lua    # 状态机：idle/walk/attack/eat/refuse/sleep/hit/death
```

动画名（bank 内）：`idle_loop` `walk_loop` `walk_pre` `walk_pst` `atk` `hit` `death` `eat` `refuse` `sleep`

### 1.5 地图与动画资产

- 一帧一图、逐帧烘焙（`make_char.py`），**单 symbol**，避免多 symbol 绑定导致的错位。
- `atlas-0.tex` 4096²，DXT5/BC3 + premultiply + mipmap。
- 白天/夜晚两套 build **动画数据完全相同**，只有瞳孔不同，保证身体/比例/线条一致。

---

## 二、当前进度与已知问题（换机后从这里接手）

### 2.1 已验证可用

- ✅ 所有动画已产出并打包（13 个动画 × 昼夜两套，`check_ship.py` 0 失败）
- ✅ 背包槽位百分比/图标 UI 代码已就位
- ✅ 战斗、护主、饥饿分级、饿跑、觅食、喂食、排泄、睡觉逻辑均已实现
- ✅ 键盘导航进游戏全流程（见 4.2）

### 2.2 实机验证结果（2026-11-21，build 762172，`C:\SteamLibrary` 安装）

**这些已经进游戏跑过、有日志/截图证据**（原「待实机确认」4 项全部落地）：

| 项 | 结果 | 证据 |
| --- | --- | --- |
| 移动速度/平滑度 | ✅ 最高 5.0 格/秒、位置跳变 0 次、可见性翻转 0 次 | `[autotest]` 三份报告全 PASS |
| 跟随 | ✅ 主人瞬移 15 格外 → 猫从 11.8~13.4 格缩短到 0.9~1.9 格 | `[autotest]` + GIF |
| 物品槽双数值 UI | ✅ 槽位右下角显示饱食度百分比；悬停名字显示「猫项圈（生命 55% ／ 饱食 93%）」。原生 `itemtile` 双图标方案已删（见 2.3） | 截图 + 日志 |
| 项圈丢弃→召回 | ✅ 丢地 1.2s 后 `_banished=true`，跑到 ~24 格外 `IsVisible()=false`；捡回打日志「召回被遣散的猫」，猫回到 3 格内 | 控制台取值 |

其余实测通过的功能：

- ✅ 落地生成项圈 → 空格拾取 → 生成猫（`[pet-cat] 已在门廊旁放置猫项圈`）
- ✅ 战斗：`c_spawn("spider")` 后 3 击打死 100 血蜘蛛（饱食 86% 时伤害≈46，与公式吻合），掉落怪物肉
- ✅ 进食：饱食 45% 时地上放肉 → 自动走过去吃，`DoDelta` 实测 0.50 → 0.58（+8%/块），播 eat 动画（腮帮鼓）
- ✅ 排泄：吃完 15~25s 后原地生成 `poop`（实测 2 坨）
- ✅ 饥饿分级台词：`喵…有点饿了。` / `喵！我想吃东西。` 实测触发
- ✅ 饿跑：饱食归 0 → `_leaving=true` + `Hide()`；约 4 分钟后 `Show()` 且饱食回满
- ✅ 睡觉回血：受伤后在主人静止时进 `sleep`，`_sleeping=true`，HP 70% → 100%
- ✅ 死亡/复活：`[pet-cat] 猫死亡 t=1999.4 cause=frog killer=frog respawn=60` → `猫已移除（等待复活）` → 60s 后新猫生成并再跑一次 autotest（全 PASS）
- ✅ 昼夜眼睛：白天竖瞳 / 夜晚圆瞳，两套 build 切换后贴图正确
- ✅ 饱食度速率：实测 0.215/秒（≈2.9 游戏日耗尽），与 `HUNGER_RATE` 设计一致

### 2.3 还没验 / 已知问题（下一轮做）

1. **`itemtile` 双图标方案已废弃**（2026-11-21）：实机确认 `AddClassPostConstruct("widgets/itemtile")` 会跑、
   `item._hp_pct` 在客户端也有值，但自绘的心/胃图标和数字会被物品图标挡住/挤在 64px 的格子里看不清，
   原版百分比还会被 `SetPercent` 重新显示出来。已删掉这段代码，数值改由**物品名字**承载：
   `猫项圈（生命 x% ／ 饱食 y%）`（`petcat_token.lua` 的 `displaynamefn`），槽位保留原版百分比。
2. **护主已验证**（2026-11-21，`debug_aggro = false`）：
   * 负向对照：猫身边 2.5 格放兔子 → 猫不攻击（`target` 一直是 nil）；
   * 护主：把 `PETCAT_SETTINGS.aggro_dist` 临时改成 1（关掉"附近自动索敌"），猫放到 20 格外，
     蜘蛛咬主人一口（HP 100% → 91.3%）→ 猫立刻把蜘蛛设为目标并冲上去打（日志 `[test] 猫发起攻击 -> spider`）。
   * 注意 `debug_aggro = true` 会盖掉这一切，只在验证攻击链路时临时开。
3. **真实夜晚没看到猫**：夜晚漆黑，只能靠控制台 `SetAnimState:SetBuild("petcat_night")` 对比贴图；
   `phasechanged` 钩子只有代码审查。
4. **数值平衡**：护甲默认 50% 之后，普通青蛙已经打不死猫了；还想更硬就调 `petcat_health` 或 `petcat_armor`。
5. 测试残留：`save/session_bak_*`（我手动挪开的旧世界）可以删。

### 2.3.1 2026-11-21 第二轮修复（护甲 / 攻击手感 / 层级）

| 问题 | 原因 | 改法 |
| --- | --- | --- |
| 太脆，被青蛙打死 | 没有任何减伤 | `health:SetAbsorptionAmount(0.5)` + modinfo 新增「猫咪护甲」0/25/50/75%（默认 50%）。实测 40 点伤害只掉 20 血 |
| 挥爪像打空气、不跟手 | ① 攻击距离 2.5/3 太远，猫站两个身位外就出手；② 伤害由固定帧 `TimeEvent(1*FRAMES)` 触发，atk 只有 3 帧，等于爪子没抬起来伤害就结算了；③ 出手前不转身 | ① `SetRange(1.4, 1.8)`，贴到猎物跟前再打；② 自己写 attack 状态，用 `GetCurrentAnimationLength() * 0.55` 定时结算（在动画里"拍中"的那一刻）；③ 出手前 `FacePoint(target)` |
| 站在人面前却被挡住一部分 | DST 世界实体按**世界 z** 排深度（不是屏幕深度），猫和主人同深度时输给先创建的主人；猫体型宽，视觉上"在人群前"和排序不一致 | ① 跟随停靠点改成主人 + `(0.55, 0)`，默认站到"画面下方"半格，深度永远比主人靠前一点；② 碰撞半径 0.4 → 0.5（和原版野猫/兔子一致），不再能钻到主人身体里 |

验证方式：控制台 `print(c.components.health.absorb)`、`c.components.combat.attackrange`、跟随停稳后截图对比遮挡；
攻击手感用连拍 GIF 看"猫贴到蜘蛛身上 → 挥爪 → 蜘蛛被打退"。

### 2.3.2 卡住检测（2026-11-21，为什么不按距离判断）

实机复现：猫以 `state=walk` + `HasDestination()=true` 顶着两个火堆夹缝原地"走"了 5 秒，位置只动了 0.01 格——
`locomotor` 不会发现自己被物理碰撞卡住，旧的 `_stuck_task` 又要求"离主人 >16 格"，所以永远救不了。

**判定规则**（`_stuck_task`，1 秒采样一次，连续 3 次才动手）：

| 条件 | 为什么 |
| --- | --- |
| 有主人、没死、不在 banished/leaving/summoning/fleeing | 这些状态是"故意待着" |
| SG 不在 sleep/eat/refuse/attack/hit，且没有 busy 标签 | 站着不动是正常的 |
| 没有 6 格内的战斗目标 | 打架时本来就会停 |
| 离主人 > 3 格 | 已经在身边就不用管 |
| **脚底下不是船，且主人不在船上/海上** | 主人开船走了，猫该做的是等/上船，不是"卡住" |
| `locomotor:HasDestination()` 为真 | 没在寻路说明 follow_task 还没下令 |
| 1 秒位移 < 0.15 格 | 真的没动（绕路走位会有明显位移，不会误判） |

**恢复**：第 1 次 → 清路径 + 原地 `FindWalkableOffset` 挪 1.5 格（钻出夹缝）；10 秒内又卡 → 直接传送到主人身边，
但**先检查主人脚下是陆地**（船/海上不传送，避免把猫丢进海里）。另外 `_water_guard` 也改了：脚下是 `GetPlatformAtPoint`
（船）就不救；主人不在陆地时改为 `embarker:SetEmbarkable(boat)` + `Embark()` 跳上主人的船。

实测：用 4 个火堆把猫围住 → 日志出现 `[pet-cat] 猫卡住了，先自己挪出来（1.5 格）`，随后自己绕出来回到主人身边；
正常停在主人旁边不动时不会误报。

### 2.4 已知风险点

- `SGpetcat.lua` 的攻击结算用 `TimeEvent(1 * FRAMES, DoAttack)`；若把 atk 动画改到 <2 帧需同步调整。
- 猫的 `hero` 类动画没有 run 状态，`ChaseAndAttack(..., walk=true)` 必须以走路方式追击。
- 昼夜切换靠 `TheWorld.state.isnight` + `phasechanged`；DST 没有更细的光照 API。
- 修改 `modmain.lua` / 贴图后必须**重启世界**才生效。

---

## 三、美术管线（AI 生图 → 可用 sprite）

### 3.1 生图

通过中转站（OpenAI 兼容 / Gemini 原生两种入口）调用，详见技能
[`omni-image`](.dsh/skills/omni-image/SKILL.md)（含可移植脚本 `gen_image.py`）。

本项目实际用过两个模型：

| 模型 | 特点 | 用途 |
| --- | --- | --- |
| `gpt-4o-image` | 平涂卡通、线条圆润，最贴近饥荒原画 | **最终主力**（所有帧与图标） |
| `gpt-image-2.6` | 线条细、毛丝分明、细节多 | 精修单图 / 参考图 |

原工具：`tools/omni_image.py`

### 3.2 切图与归一化

```
tools/kanim/
├── slice_strip.py        # 帧带 → 单帧（连通域切分 + 去背景 + 保留大块）
├── canon_normalize.py    # 按"标准姿势"格做跨图比例校准（关键！）
├── normalize_frames.py   # 按躯干高度统一缩放 + 脚底对齐
├── match_tone.py         # LAB 均值/方差把不同批次色调拉齐
├── fix_eyes.py           # 瞳孔重绘（round / slit / repaint）
├── make_char.py          # 单 symbol 烘焙：atlas + build.bin v6 + anim.bin + tex → zip
├── preview_gif.py        # 把 build 渲染成 GIF（共享调色板）
├── check_ship.py         # 校验已打包 zip：连通域数量 + 主体漂移
└── tex2png.py            # KTEX → PNG 解码
```

**核心经验**：不同批次 AI 出图的"头身比"不一致，单纯按高度缩放会把头放大或把身体拉长。
本仓库的解法是**每张帧带第 1 格固定画一个"标准姿势"**，用这一格做跨图比例基准（canon 校准）。

### 3.3 关键坑（都踩过）

| 现象 | 原因 / 解法 |
| --- | --- |
| 帧带被切成网格（2×3）而不是横条 | 按连通域切，不能均分格 |
| 尾巴被切断 / 内部空洞 | 用 `cut_flood` 填充 + `keep_large_components`，不要全局白阈值 |
| 白色描边、毛边发白 | 贴图需 premultiply alpha；PNG 先垂直翻转再编码 |
| 夜晚瞳孔漂移 | 不要用固定坐标画眼；改用逐帧检测 + 中位数兜底 |
| 同一角色不同动画大小不一致 | 用 canon 标准姿势格校准 |
| `build.bin` 只有 1 帧时动画长度为 0 | 至少 2 帧 |
| 物品图标显示空白 | 必须同时设 `inventoryitem.atlasname` 与 `imagename` |
| 物品图标上下颠倒 | 图标图集**不要**垂直翻转（与 build 图集相反） |

---

## 四、开发环境

### 4.1 目录约定

| 角色 | 路径 |
| --- | --- |
| 源码（唯一真源） | `D:\dev\dstmods\<mod-name>\`（本机；旧文档写的是 `E:\dev\dstmods`） |
| 游戏测试副本 | `C:\SteamLibrary\steamapps\common\Don't Starve Together\mods\<mod-name>\`（本机装在 C 盘，E 盘只剩一个空壳目录） |

- **不使用 junction / 符号链接**（删除时易误删源码，Steam 校验也可能清掉）。
- 同步：`tools/sync-mods.ps1 pet-cat` 或手工 `robocopy /MIR /XD .git`（退出码 1/3 表示成功）。
- 游戏内只启用**一份**（源码副本与工坊副本同名会出现两行）。

### 4.2 自动化测试（2026-11-21 更新：鼠标和控制台都能用了）

**这台机器（build 762172、1920×1080@125%）上 `SetCursorPos` + `mouse_event` 是有效的**，
菜单、物品栏、地面走路、按钮都能点（旧结论「鼠标注入无效」只适用于更早的环境，别照抄）。
配套脚本：

```powershell
python tools/dst_io.py state                 # 窗口位置/是否前台
python tools/dst_io.py shot out.png          # 截图（1:1，含标题栏，坐标直接用截图坐标）
python tools/dst_io.py click X Y             # 左键；rclick / hover 同理
python tools/dst_io.py key down enter        # 键盘
python tools/dst_console.py "print([[hi]])"  # 游戏内控制台（见下）
```

**进世界流程**（创建游戏 → 世界列表 → 世界设置 → 回到世界）：
注意大厅页（`LobbyScreen`）如果被识别成手柄模式，会把「返回/出发！」按钮隐藏，点不到；
用控制台 `TheFrontEnd.screenstack[1].next_button:onclick()` 翻页，翻到衣柜页再点右下「出发！」。

**控制台怎么打**：`~` 用 `keybd_event` 会被输入法吞掉；必须用 `PostMessage` 发
`WM_KEYDOWN VK_OEM_3`，再用 `WM_CHAR` 逐字符输入、`VK_RETURN` 执行（`tools/dst_console.py` 已封装）。
注意 `"` 会被吞，字符串一律写 `[[...]]`。

**游戏内自测器**（零输入）：`modmain.lua` 里 `autotest = true` 时，猫生成后自动采样
16 秒并写日志：

```
[autotest] 最高速度 x 格/秒 → PASS/FAIL
[autotest] 位置跳变 x 次     → PASS/FAIL（闪烁）
[autotest] 可见性翻转 x 次   → PASS/FAIL（闪烁）
[autotest] 跟随结果：缩短 x 格 → PASS/FAIL
```

常用控制台命令：

```lua
petcat_debug()                          -- 打印 HUD/猫/目标/攻击时间等状态
c_spawn("petcat_token")                 -- 手动生成一个项圈
local c=c_find([[petcat]]) print(c.components.hunger:GetPercent())
local c=c_find([[petcat]]) local x,y,z=c.Transform:GetWorldPosition()
    local m=SpawnPrefab([[meat]]) m.Transform:SetPosition(x+0.5,0,z)   -- 喂食测试
ThePlayer:PushEvent([[respawnfromghost]], {})   -- 变鬼后自救
```

**注意**：`TheWorld` 会因窗口失焦自动暂停（日志 `Server Autopaused`），此时游戏时间不走，
"等 20 秒再判定"之类的测试会被拉长。

### 4.3 调试开关

```lua
-- modmain.lua 的 SETTINGS
debug_aggro = false   -- true = 主动攻击附近任何生物（验证战斗链路用）
autotest    = true    -- true = 猫生成后自动跑 16s 自测并写日志
```

---

## 五、工具清单

```
tools/
├── omni_image.py           # 中转站生图（OpenAI / Gemini 两条路由）
├── sync-mods.ps1           # 仓库 → 游戏 mods 目录（robocopy /MIR）
├── dst_io.py               # 截图 / 点击 / 按键（本机可用，坐标=截图坐标）
├── dst_console.py          # 往游戏控制台发 Lua 命令（PostMessage + WM_CHAR）
├── gui_probe.py            # 截图 + 鼠标准星 + 坐标换算（排查 UI 定位用）
├── interception_mouse.py   # 驱动级鼠标（⚠ 仅备用，会干扰真实键鼠）
├── focus_dsh.py            # 把 DSH 窗口切前台（任务完成信号）
├── kanim/                  # 切图/归一化/打包/校验（见 3.2）
└── anim-render/            # 用 dstjs 渲染 build → PNG（render.mjs）
```

---

## 六、技能文档（给 AI 助手看）

本仓库的两个技能文档记录了完整踩坑经验，接手时**先读**：

| 技能 | 内容 |
| --- | --- |
| [`.dsh/skills/dst-mod-dev/SKILL.md`](.dsh/skills/dst-mod-dev/SKILL.md) | DST mod 开发全流程：双副本、同步、动画管线、物品槽 UI、合成输入禁令、进游戏路径等 21 节 |
| [`.dsh/skills/omni-image/SKILL.md`](.dsh/skills/omni-image/SKILL.md) | 中转站生图：环境变量、两种路由、两个模型对比、DST 提示词模板 |

---

## 七、换机后如何继续

```powershell
# 1. 克隆
git clone https://github.com/lvyangxu/dstmods.git E:\dev\dstmods

# 2. 装依赖（渲染预览用）
cd E:\dev\dstmods\tools\anim-render
pnpm install          # 或 npm install

# 3. 同步到游戏目录
E:\dev\dstmods\tools\sync-mods.ps1 pet-cat

# 4. 游戏里启用 mod、进世界，猫生成后看日志里的 [autotest]
#    日志: %USERPROFILE%\Documents\Klei\DoNotStarveTogether\client_log.txt
```

生图需要设置 API key（见 `omni-image` 技能）：

```powershell
$env:OMNI_API_KEY = "sk-..."
```

---

## 八、网络与 git 约定

**任何 git 操作都不允许弹出 GitHub 登录框。**

- 已默认关闭凭据交互：`credential.helper ""`、`core.askPass ""`、
  `GIT_TERMINAL_PROMPT=0`、`GCM_INTERACTIVE=never`。
- 确认仓库是否存在先用 `web_search` / `web_fetch`，不要拿 git 试探。
- 取外部代码优先走镜像或本地代理，并在命令里显式禁用凭据。
- 看到 `could not read Username` 说明防护生效，不要为了继续而关闭它。

---

## 九、美术与动画管线速查

- `anim/*.zip` = `anim.bin`（动作）+ `build.bin`（帧/符号）+ `atlas-0.tex`（贴图）。
- 换皮只换 build；悬空/换 bank 需同步改 `SetBank`/`SetBuild`。
- PNG 宽高建议 4 的倍数；编码：
  `TextureConverter.exe -f bc3 -p opengl --mipmap --premultiply -i x.png -o x.tex`
- 官方 Mod Tools **没有动画播放器**，只能用本仓库的 `anim-render/render.mjs` 预览。
