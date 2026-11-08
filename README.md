# DST Mods

饥荒联机版（Don't Starve Together，DST）模组合集。仓库里每个子目录都是一个独立的 mod，**文件夹名即游戏内的 mod 目录名**，可以单独复制到游戏的 `mods/` 目录使用。

## Mod 列表

| 目录 | 名称 | 版本 | 简介 |
| --- | --- | --- | --- |
| [`pumpkin-lantern/`](pumpkin-lantern/) | 永久无敌南瓜灯 | 1.0.0 | 南瓜灯无法被攻击摧毁，新鲜度永久保持 100% |

## 安装（从源码使用）

1. 打开游戏的 mods 目录（Steam 库右键游戏 → 管理 → 浏览本地文件）：
   `...\steamapps\common\Don't Starve Together\mods\`
2. 把需要的 mod 子目录整个复制进去，例如 `mods\pumpkin-lantern\`
3. 启动游戏，主菜单 → 模组 → 启用对应 mod（服务器端 mod 需要重启世界生效）

> 注意：**不要**把整个仓库放进 `mods\`。DST 会把 `mods\` 下每个子目录都当成一个 mod，没有 `modinfo.lua` 的目录会报错。

## 开发

推荐用目录联接（junction）把仓库里的 mod 目录挂到游戏 mods 目录，这样在仓库里改代码，游戏直接读取，不用反复复制：

```powershell
# 以管理员身份运行 PowerShell（首次创建联接需要）
$repo   = "E:\dev\dstmods"
$mods   = "E:\SteamLibrary\steamapps\common\Don't Starve Together\mods"
New-Item -ItemType Junction -Path "$mods\pumpkin-lantern" -Target "$repo\pumpkin-lantern"
```

- 修改 `modmain.lua` 后需要**重新加载世界 / 重启服务器**才会生效。
- 删除联接只会删掉链接本身，不会影响仓库里的文件：`Remove-Item "$mods\pumpkin-lantern"`（不要加 `-Recurse`）。

## 目录结构

```
dstmods/
└── pumpkin-lantern/     # 一个 mod 一个目录
    ├── README.md        # mod 说明
    ├── modinfo.lua      # mod 元信息（名称、版本、兼容性、配置项）
    ├── modmain.lua      # mod 逻辑入口
    ├── modicon.png      # 仓库内预览用图（GitHub 上能直接看到）
    ├── modicon.tex      # 游戏内实际使用的图标（纹理）
    └── modicon.xml      # 图标图集
```
