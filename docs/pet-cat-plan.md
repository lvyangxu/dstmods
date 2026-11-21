# 饥荒联机版「宠物猫」Mod — 调研与开发方案

> 目标：把现实里的宠物猫做成 DST 里的宠物：跟着你、帮你打怪。
> 本文记录本机环境实测结论、需要写的代码、原版源码依据，以及美术（你担心的卡点）的可落地路线。

---

## 0. 一句话结论

**能做，而且第一步不需要解决美术。** 原版就有一只带完整战斗动画的猫——野猫 `catcoon`（`anim/catcoon_basic.zip` + `catcoon_build.zip`，含 idle/walk/attack/hit/death 四方向动画）。先用它把「跟随 + 帮打」跑通，再只换贴图（不改动画）把你家猫的花色套上去，是最省力的路径。

真正卡住进度的其实是两件事：

1. **游戏现在没装**（只有残留目录），没法实测；
2. 换皮/新动画需要走 `scml → anim.bin/build.bin + atlas-0.tex` 的打包链（工具本机都有）。

---

## 1. 本机环境实测

| 项目 | 状态 | 说明 |
| --- | --- | --- |
| DST 客户端 | **未安装** | `E:\SteamLibrary\steamapps\common\Don't Starve Together\` 只剩 `mods/`、`cached_mods/`、`cached_mod_manifests/`、`data/images/`；没有 `bin64/dontstarve_steam_x64.exe`；Steam 库里也没有 `appmanifest_322330.acf`。2026-11-03 目录被清空过，2026-04-25 的 `client_log.txt` 里还有启动记录。 |
| 游戏脚本 | **本地有快照** | `...\Don't Starve Together\mods\scripts\` 是 2026-04 的完整脚本（含 `prefabs/`、`brains/`、`stategraphs/`、`components/`）。可以当源码书看；**但比线上版本旧**，改代码前要按当前版本再核对。 |
| Mod Tools | 已安装 | `E:\SteamLibrary\steamapps\common\Don't Starve Mod Tools\`，含 `mod_tools/autocompiler.exe`、`scml.exe`、`png.exe`、`Spriter/`、`Spriter/Spriter.exe`、`tools/bin/TextureConverter.exe`、`tools/scripts/buildanimation.py`、`sample_build/build.scml`。 |
| 工作区 | `E:\dev\dstmods` | 已有 `pumpkin-lantern/`；README 里写的「目录联接(junction)」目前**不存在**，`mods\pumpkin-lantern` 是一份实体副本。 |

### 1.1 已订阅的创意工坊 Mod（`mods/workshop-*`）

| ID | 名称 | 参考价值 |
| --- | --- | --- |
| 1079538195 | Moving Box | 有 `anim/` 资源，可参考「mod 的 anim zip 长什么样」 |
| 362175979 | Wormhole Marks | 客户端/UI 型，纯 modmain + 自定义贴图 |
| 460972875 | Chinese | 汉化 + 小地图图标，有大量字符串注入写法 |
| 462372013 | Always fresh | 纯 prefab postinit，最简单的入口范例 |
| 463292274 | 全图 | 纯 modmain |
| 572538624 | Chinese Plus | 大型汉化，`priority = -9999`，`client_only_mod = true` |
| 661253977 | Don't Drop Everything | 玩家死亡逻辑，`player_common` 事件写法可参考 |
| 367546858 / 378160973 | （仅 `cached_mods` 缓存，目录已删） | 无 |

> 结论：**你订阅的都是便利/汉化类，没有宠物类 Mod**，所以宠物实现只能以原版源码为范本——这反而更可靠。真正值得抄的"宠物 Mod"是原版的温蒂（阿比盖尔）、沃尔特（沃比）、韦伯（蜘蛛）和原版小动物系统。

---

## 2. 需要哪些东西（技术清单）

| 文件 | 作用 | 难度 |
| --- | --- | --- |
| `modinfo.lua` | 元信息、配置项、`all_clients_require_mod = true`（猫是服务器实体，客机必须有 mod） | 低 |
| `modmain.lua` | 注册 prefab、加字符串、读配置、玩家出生时把猫挂到 `petleash` 上 | 低 |
| `scripts/prefabs/petcat.lua` | 猫本体：Tag / 物理 / 动画 / 生命 / 战斗 / 跟随 / 目标选择 / 死亡复活 | 中 |
| `scripts/brains/petcatbrain.lua` | 行为树：打架 → 跟随 → 溜达 | 中 |
| `scripts/stategraphs/SGpetcat.lua` | 状态机：idle / walk / attack / hit / death（+冻结、电击） | 中 |
| 美术 | `bank`（anim.bin，动作）+ `build`（build.bin + atlas-0.tex，贴图） | **高（唯一真卡点）** |
| 可选 · 猫铃/猫窝 | 可召唤、收回的配方（`AddRecipe2` + 可部署物品/自定义 action） | 中 |
| 可选 · 血条 | 复用 `components/pethealthbar.lua`（阿比盖尔那套，玩家 HUD 上显示宠物血条） | 中 |
| 可选 · 命令 | 「去打那只 / 回来」，参考 `prefabs/wobycommon.lua`、`woby_commands_classified.lua`、`behaviours/controlminions.lua` | 高 |

---

## 3. 原版源码依据（省力路线）

| 需求 | 原版现成的东西 | 位置 |
| --- | --- | --- |
| 宠物跟人、存档、玩家退出清理 | `petleash: SpawnPetAt / LinkPet / OnSave / OnLoad` | `components/petleash.lua` |
| 玩家自带宠物位 | `inst:AddComponent("petleash")`，`SetMaxPets(1)`；Walter 是 0（沃比占位） | `prefabs/player_common.lua:2742` |
| 猫不挤掉原版小动物 | `SetMaxPetsForPrefab("petcat", 1)`，按 prefab 单独计数 | `components/petleash.lua:71` |
| 走太远自动瞬移追人 | `TryPorting`：距离 > 40 时传送到主人附近 | `components/follower.lua:75` |
| 打怪 | `SetRetargetFunction` / `SetKeepTargetFunction` / `TryAttack → PushEvent("doattack")` | `components/combat.lua` |
| 宠物 AI 模板 | `ChaseAndAttack + Follow`（野猫）；「只打主人附近」的判定（阿比盖尔） | `brains/catcoonbrain.lua`、`brains/abigailbrain.lua` |
| 带战斗的猫动画 | `SGcatcoon`：`idle_loop / walk_pre|loop|pst / attack / hit / death` | `stategraphs/SGcatcoon.lua` |
| 状态机样板 | `CommonStates.AddIdle / AddWalkStates / AddCombatStates`（默认动画名正好匹配 catcoon） | `stategraphs/commonstates.lua` |
| 原版"宠物猫" | `critter_kitten`（动画名 `kittington`，build `kittington_build`）——可爱但**没有攻击动画**，只能当纯观赏宠 | `prefabs/critters.lua` 末尾 |
| 宠物血条 | `pethealthbar` 组件（温蒂/薇洛在用） | `components/pethealthbar.lua`、`prefabs/abigail.lua:415` |

一句话总结实现方式：**猫 = catcoon 的美术 + 自己的 brain/SG + 挂在玩家 `petleash` 上的 follower + 一个"优先打主人目标"的 retarget 函数。**

---

## 4. 美术（重点）

### 4.1 DST 的动画资源到底是什么

一个可动画的实体由两部分组成（`anim/*.zip` 内部结构实测：`anim.bin` + `build.bin` + `atlas-0.tex`，如 `mods/workshop-1079538195/anim/box.zip`）：

- **bank（动作）**：`anim.bin`，里面有动画名、帧、每个元素（symbol）在每帧的变换。`AnimState:SetBank("catcoon")`。
- **build（贴图）**：`build.bin` 定义 symbol/帧的图集 UV 和裁切，`atlas-0.tex` 是图集。`AnimState:SetBuild("catcoon_build")`。

野猫这一套要注意：一个 bank 被拆成了两个包——`catcoon_basic.zip`（`idle_loop` / `walk_pre|loop|pst` 等）和 `catcoon_actions.zip`（`atk` / `hit` / `death` / `jump_atk` 等）。**两个都要挂进 assets**，否则一打架就缺动画（第一版就踩了这个坑，已修）。

所以「换皮」= 换 build（贴图），动作完全不用动；「新动作」才需要重做 bank。

### 4.2 三档方案

| 档 | 做法 | 工作量 | 风险 |
| --- | --- | --- | --- |
| **A. 零美术（当前脚手架）** | 直接 `SetBank("catcoon") + SetBuild("catcoon_build")` | 0 | 猫长得像野猫 |
| **B. 换皮（推荐先做）** | 保留 catcoon 的骨骼/动作，只把 `atlas-0.tex` 换成你家猫的花色（橘猫/狸花/奶牛猫…） | 半天~2 天 | 图集 UV / 裁切对不齐会"错位" |
| **C. 全动画** | Spriter 重做四方向 idle/walk/attack/hit/death | 1~2 周业余 | 工作量 + 反复进游戏对位 |

**B 档具体步骤（已在 pet-cat 上跑通，可直接复用）**

`powershell
# 0) 取原始 build（游戏资源是散包，直接拷）
cp "data\anim\catcoon_build.zip" C:\Users\anshi\AppData\Local\Temp\art\
cd C:\Users\anshi\AppData\Local\Temp\art; Expand-Archive catcoon_build.zip -DestinationPath catcoon_build

# 1) tex -> png（仓库自带工具，处理了 KTEX 头和 mipmap）
python tools\tex2png.py catcoon_build\atlas-0.tex atlas.png

# 2) 用 Photoshop / Aseprite 改图，别改尺寸（2048x2048，保持 2 的幂）

# 3) 关键：转 tex 前要**垂直翻转**，TextureConverter 写的是 GL 朝向，不翻游戏里会上下颠倒
python -c "from PIL import Image;Image.open('atlas.png').transpose(Image.FLIP_TOP_BOTTOM).save('atlas_flip.png')"

# 4) png -> tex（必须 bc3 + mipmap + premultiply，和原版一致）
"...\Don't Starve Mod Tools\mod_tools\tools\bin\TextureConverter.exe" -f bc3 -p opengl --mipmap --premultiply -o atlas-0.tex -i atlas_flip.png

# 5) 打包：原 build.bin + 新 atlas-0.tex
#    用任何 zip 工具即可，压缩包里只放这两个文件，tex 必须叫 atlas-0.tex

# 6) prefab 里 SetBuild("petcat_build")，assets 加 Asset("ANIM", "anim/petcat_build.zip")
`

验证方法：把生成的 tex 再用 `tex2png.py` 解回来，和改完的 png 对比，RGB/alpha 平均差应 < 1（只有 DXT 压缩噪声）。

> 关键坑：`build.bin` 里的 symbol 名必须和 `anim.bin`（bank）里用到的元素名一致。**只改颜色不动结构**时直接沿用原 `build.bin` 最稳；一旦要加/删部位（比如加个铃铛），就必须用 krane 从 `.scml` 重新生成 build。

### 4.3 完整工具链（官方 Mod Tools 已具备）

- **autocompiler**：把 mod 目录里的 `anim/*.scml` 自动编译成 zip（输出到 mod 的 `exported/`，再复制回 `anim/`）。它由游戏启动时调用，所以**必须先装 Don't Starve Mod Tools**；`mod_tools/scml.txt` 里配置的输出目录就是 `exported`。
- **`scml.exe` / `tools/scripts/buildanimation.py`**：`.scml + PNG` → `anim.bin` / `build.bin`（格式版本注释就在 `buildanimation.py` 开头）。
- **`Spriter/Spriter.exe`**：官方随包附带的免费版 Spriter；`mod_tools/sample_build/build.scml` 是一个可动的官方示例工程（`torso/headbase/leg/...` 分部位 PNG）。
- **`TextureConverter.exe`**：PNG → TEX。
- **贴图硬规则**：PNG 宽高必须是 **4 的倍数**（`compiler_scripts/image_build.py` 里有 assert）；图集单张默认最大 2048；默认 `bc3/opengl`。
- 参考链接：
  - Klei 官方支持页：[Modding Don't Starve and Don't Starve Together](https://support.klei.com/hc/en-us/articles/360029555992-Modding-Don-t-Starve-and-Don-t-Starve-Together)
  - 中文社区教程（prefab/brain/美术分章）：[atjiu/dstmod-tutorial](https://github.com/atjiu/dstmod-tutorial)
  - 动作节点速查：[dstmod.com/brain_action](http://www.dstmod.com/brain_action/)
  - 从游戏里提取动画的偏门做法（仅参考，注意版权）：[How to extract animations from the game](https://dontstarve.fandom.com/wiki/How_to_extract_animations_from_the_game)

### 4.4 不想画画的替代方案

- `catcoon`：**有攻击动画**，直接可用（推荐）。
- `kittington`（原版小猫）：只有 idle/walk/emote，没有攻击/受击动作，打架时会很怪。
- 也可以先只换**头部/花纹**（build 里同一 symbol 换图），身体沿用 catcoon，工作量最小。

---

## 5. 仓库里已经给了什么

```
pet-cat/
├── modinfo.lua                     配置项（生命/攻击/攻击范围/复活时间）
├── modmain.lua                     注册 prefab、中文名、玩家出生挂钩、生成逻辑
├── README.md                       安装/测试/换皮说明
└── scripts/
    ├── prefabs/petcat.lua          猫本体
    ├── brains/petcatbrain.lua      行为树
    └── stategraphs/SGpetcat.lua    状态机
docs/pet-cat-plan.md                本文
```

设计要点：

- 猫通过 `player.components.petleash:SpawnPetAt(...)` 生成 → 存档、跟随、玩家退出清理全部由原版接管；
- `SetMaxPetsForPrefab("petcat", 1)` → 猫占自己的名额，**不会挤掉原版小动物**；
- 目标选择优先级：你正在打的目标 > 附近正在打你的怪 > 附近的其他怪（`aggro_dist` 可调）；
- 死亡 1.5 秒后消失，按配置时间自动回到你身边（「猫有九条命」）。

### 测试步骤（需要先重装游戏）

1. Steam 重新安装 Don't Starve Together（约 3 GB）；
2. 从仓库复制到游戏 mods 目录：`tools\sync-mods.ps1 pet-cat`（或 `robocopy` 手工拷，不用目录联接）；
3. 开新世界（或进已有存档）勾选「猫咪伙伴」；
4. 进游戏约 1 秒会自动出现一只猫；控制台（`~`）也可以 `c_spawn("petcat")`；
5. 测三件事：跟着你跑 / 你打蜘蛛它帮忙 / 你被猎犬咬它护主；
6. 出错看 `Documents\Klei\DoNotStarveTogether\client_log.txt`。

---

## 6. 已知风险与坑

1. **客户端必须装 mod**（`all_clients_require_mod = true`），否则客机看不到猫甚至报错。
2. **Walter 也能拿到猫**（实测源码：`SetMaxPetsForPrefab` 走的是「按 prefab 单独计数」，绕过 `maxpets` 上限）；如果哪天把这个调用删掉，Walter 才会因为宠物位为 0 拿不到猫。
3. **存档归属**：`petleash` 会把宠物 `persists = false` 并把记录塞进玩家存档 → 猫跟着玩家数据走，不在地图存档里。玩家死亡→复活时可能重复生成一只，需要实测（原版小动物也有同样机制）。
4. **跨世界/上船**：已按 catcoon 挂了 `embarker/drownable`，但洞穴/地面切换、月岛传送、船上的跟随都没实测。
5. **版本漂移**：本地脚本是 2026-04 快照，线上版本可能改了 API。改之前最好重新从 `data/databundles/scripts.zip` 解包当前脚本。
6. **编码**：仓库现有的 `pumpkin-lantern` 是 **GBK**，新文件我写成了 **UTF-8**（游戏内中文必须 UTF-8，否则乱码）。混用时注意编辑器别把新文件转回 GBK。
7. **平衡性**：200 血 + 34 攻击 ≈ 白送一个长矛宠物；已做成配置项，进别人服务器前建议调低。
8. **兼容性**：别的 mod 如果也改 `petleash` / `player_common`，可能冲突。

---

## 7. 建议的推进顺序

1. 重装游戏，实测脚手架跑通（半小时）；
2. 调手感：跟随距离、攻击欲望、放弃距离、走路速度；
3. 加「猫铃铛/猫窝」配方 + 血条 + 「回来/去打」命令；
4. 换皮（B 档）：把 catcoon 图集改成你家猫；
5. 发布：`ModUploader.exe`（Mod Tools 自带）+ 一张 `modicon`（可直接抄 `pumpkin-lantern/modicon.*` 的做法）。
