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
| 昼夜眼睛 | 白天竖瞳、夜晚圆瞳（两套 build，监听 `phasechanged` 切换 bank/build） | ✅ |
| 猫项圈 | 世界生成时放在出生门廊旁；捡起召唤/认主，丢地上猫走出视野 | ✅ |
| 背包槽位 UI | 项圈所在格子显示「心形图标+生命值 / 胃图标+饱食度」 | ⚠️ 待实机确认 |
| 猫卡住自救 | 不在陆地上 / 超远且连续 3 次未移动 → 传回主人身边 | ✅ |

### 1.3 关键数值（可调）

```lua
-- scripts/prefabs/petcat.lua
walkspeed            = 5      -- 玩家 4，原版小动物 6
SetMaxHealth(200)             -- modinfo 可配
SetAttackPeriod(2)            -- 猪人是 3
BASE_DAMAGE = settings.damage -- 默认 50（猪人 33、长矛 34）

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

### 2.2 待实机确认（**接手后优先做**）

1. **猫的移动观感**：这一版把逐帧 `Transform:SetPosition` 插值全部删除，改用 `locomotor:GoToPoint`
   真正走路（此前"幽灵步 + 闪烁"就是两套移动系统互抢位置导致的）。需要在游戏里确认
   速度与平滑度。
2. **跟随是否生效**：行为树里已移除 `Follow`/`Wander`，统一由 `petcat.lua` 的 `_follow_task`
   驱动，2 格内停、4 格外追。
3. **物品槽双数值 UI**：`modmain.lua` 里的 `AddClassPostConstruct("widgets/itemtile")` 用原版
   `status_meter` 图集 + `OverrideSymbol("icon", "status_health"/"status_hunger", "icon")` 画两个小图标，
   需要确认是否正常显示（此前一版出现过"图标错位/多余文字"）。
4. **项圈丢弃→召回**：丢地上后 `_banished = true` 并清 leader；再次捡起时优先"召回"那只猫
   （主人 60 格内查找），找不到才新建。

### 2.3 已知风险点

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
| 源码（唯一真源） | `E:\dev\dstmods\<mod-name>\` |
| 游戏测试副本 | `E:\SteamLibrary\steamapps\common\Don't Starve Together\mods\<mod-name>\` |

- **不使用 junction / 符号链接**（删除时易误删源码，Steam 校验也可能清掉）。
- 同步：`tools/sync-mods.ps1 pet-cat` 或手工 `robocopy /MIR /XD .git`（退出码 1/3 表示成功）。
- 游戏内只启用**一份**（源码副本与工坊副本同名会出现两行）。

### 4.2 自动化测试（重要结论）

**鼠标注入在 DST 上不可靠**，已系统性验证：

| 方法 | 结果 |
| --- | --- |
| `SetCursorPos` + `mouse_event` | 光标到位，点击无效 |
| `SendInput` 绝对/相对 | 同上；相对位移被系统鼠标加速放大 |
| Interception 驱动级 | 能移动，点击时好时坏；且**曾导致用户键盘失灵需重启**（已禁用） |
| `PostMessage` WM_LBUTTON | 无效 |

根因：DST（SDL）只有在窗口**由真实鼠标操作获得"鼠标焦点"**后才处理鼠标事件；
用 Win32 `SetForegroundWindow`/`AttachThreadInput` 强行切前台只能拿到键盘焦点。

**因此测试走两条路**：

1. **键盘导航**（可靠）：
   ```
   主菜单        Down, Down, Enter  → 世界列表
   世界列表      Enter              → 世界设置
   世界设置      Down ×9, Enter     → 回到世界（开始加载）
   ```
2. **游戏内自测器**（零输入）：`modmain.lua` 里 `autotest = true` 时，猫生成后自动采样
   16 秒并写日志：
   ```
   [autotest] 最高速度 x 格/秒 → PASS/FAIL
   [autotest] 位置跳变 x 次     → PASS/FAIL（闪烁）
   [autotest] 可见性翻转 x 次   → PASS/FAIL（闪烁）
   [autotest] 跟随结果：缩短 x 格 → PASS/FAIL
   ```

控制台调试命令（游戏内按 ` 打开）：

```lua
petcat_debug()          -- 打印 HUD/猫/目标/攻击时间等状态
c_spawn("petcat_token") -- 手动生成一个项圈
```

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
