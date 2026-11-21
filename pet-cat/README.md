# 猫咪伙伴 / Pet Cat

把猫做成 DST 的宠物：跟着你、帮你打怪、死了会自己回来。

初版**不使用任何新增美术**，直接复用原版野猫 `catcoon` 的动画/贴图/音效；玩法跑通后再换皮成你家猫的花色（见 `../docs/pet-cat-plan.md` 第 4 节）。

## 安装

1. 从仓库复制到游戏 mods 目录（开发时改完仓库再拷一次即可，不要用目录联接）：
   ```powershell
   E:\dev\dstmods\tools\sync-mods.ps1 pet-cat
   ```
   手工等价命令：
   ```powershell
   robocopy "E:\dev\dstmods\pet-cat" "E:\SteamLibrary\steamapps\common\Don't Starve Together\mods\pet-cat" /MIR /XD .git
   ```
   目标目录：`...\SteamLibrary\steamapps\common\Don't Starve Together\mods\pet-cat\`
2. 启动游戏 → 模组 → 启用「猫咪伙伴 / Pet Cat」（或在创建世界时勾选）。
3. 进世界约 1 秒后会自动出现一只猫；控制台也可以 `c_spawn("petcat")`。

> 这是服务器端实体，**联机时所有客户端都要装**（`all_clients_require_mod = true`）。
>
> 如果你订阅了自己发布的版本，模组列表里会同时出现本地副本和 `workshop-<id>` 两行（同名）。创建世界时**只勾一份**。

## 配置项（游戏内「模组配置」）

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| 猫咪生命 | 200 | 120 / 200 / 350 / 600 |
| 猫咪攻击力 | 34 | 15 / 25 / 34 / 50（原版野猫 25，长矛 34） |
| 主动攻击范围 | 12 | 6（只护主）/ 12 / 18 |
| 死亡后复活 | 60 秒 | 0 = 不复活 / 30 / 60 / 120 |

## 文件结构

```
pet-cat/
├── modinfo.lua                     元信息 + 配置项
├── modmain.lua                     注册 prefab、中文名、生成逻辑
└── scripts/
    ├── prefabs/petcat.lua          猫本体（战斗/跟随/目标选择/死亡复活）
    ├── brains/petcatbrain.lua      行为树：打架 → 跟随 → 溜达
    └── stategraphs/SGpetcat.lua    状态机：idle/walk/attack/hit/death
```

## 行为逻辑

- **跟随**：挂在玩家的 `petleash` 组件上（和原版小动物同一套系统），走太远由 `follower` 组件自动瞬移追上。
- **帮打**：优先级 = 你正在打的目标 > 附近正在打你的怪 > 附近的其他怪（`monster` 标签）。不打玩家、宠物、小动物。
- **不抢小动物名额**：`SetMaxPetsForPrefab("petcat", 1)`，猫和原版小动物可以同时存在。
- **死亡**：倒地 1.5 秒后消失，按配置时间回到主人身边。

## 换成自家猫的美术（换皮）

当前仓库里的 `anim/petcat_build.zip` 就是换皮产物：原版 `catcoon_build` 的贴图被改成了灰猫配色。

重新做一遍的完整命令（已在本机验证，RGB/alpha 往返误差 < 1）：

`powershell
# 1) tex -> png
python tools\tex2png.py <catcoon_build>\atlas-0.tex atlas.png

# 2) 改图（Photoshop / Aseprite），不要改尺寸 2048x2048

# 3) 转 tex 前必须垂直翻转（TextureConverter 写 GL 朝向）
python -c "from PIL import Image;Image.open('atlas.png').transpose(Image.FLIP_TOP_BOTTOM).save('flip.png')"

# 4) png -> tex
"...\Don't Starve Mod Tools\mod_tools\tools\bin\TextureConverter.exe" -f bc3 -p opengl --mipmap --premultiply -o atlas-0.tex -i flip.png

# 5) build.bin 里的内部名字必须改成 petcat_build（否则 SetBuild 找不到）
#    压缩包内只放 build.bin + atlas-0.tex，tex 必须叫 atlas-0.tex
`

> 想恢复野猫原版外观：把 `scripts/prefabs/petcat.lua` 里的 `SetBuild("petcat_build")` 改回 `SetBuild("catcoon_build")`，
> assets 里换成 `Asset("ANIM", "anim/catcoon_build.zip")` 即可。

想要真正属于自己猫的动画（而不是换色），需要 Spriter 重做四方向动作，工作量大，建议放到玩法确认之后。

## 调试

- 报错看 `Documents\Klei\DoNotStarveTogether\client_log.txt`。
- `c_spawn("petcat")` 手动生成；`c_find("petcat")` 找到场上的猫。
- 想让它主动打某只怪：先用角色打一下，猫会在 1 秒内接手。
