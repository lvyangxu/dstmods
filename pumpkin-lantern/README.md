# 永久无敌南瓜灯（pumpkin-lantern）

让南瓜灯（Pumpkin Lantern）变成永久光源：不会被攻击摧毁、不会腐烂、不会烧毁，也不能用锤子拆掉。

## 功能

| 原版问题 | 本 mod 的处理 |
| --- | --- |
| 南瓜灯会腐烂，耐久掉光就消失 | `perishable:StopPerishing()`，新鲜度锁定 100%，腐烂回调改为空操作 |
| 放到地上 / 捡起会把腐烂计时重新启动 | 重写 `inventoryitem` 的 `OnDropped` / `OnPutInInventory`，每次交互后重新停止腐烂 |
| 被武器 / 怪物打掉 | 血量设为无敌并锁满，移除 `combat` 组件，加 `notarget` 标签，怪物不会主动攻击 |
| 掉在地上被火点燃、烧毁 | `burnable:MakeNonBurnable()` |
| 被锤子拆掉 | `workable.enabled = false` |
| 夜晚放下后灯不亮 | 夜里放下时手动 `Light:Enable(true)` 并设置亮度 / 半径 / 颜色、切到 `idle_night_loop` 动画 |

## 安装

1. 把整个 `pumpkin-lantern` 目录复制到游戏的 mods 目录：
   `...\steamapps\common\Don't Starve Together\mods\`
2. 启动游戏，主菜单 → 模组 → 启用「永久无敌南瓜灯」，然后重新进入世界。

## 兼容性

- 目标版本：饥荒联机版（DST），`api_version = 10`
- `all_clients_require_mod = true`：联机时客户端也需要安装本 mod
- 只改 `pumpkin_lantern` 预制体，不覆盖原版素材，和其他 mod 冲突概率低

## 说明

- 控制台会打印 `[无敌南瓜灯]` 前缀的调试日志，方便排查；不需要时可以把 `print` 删掉。
- 本 mod 只做「增强」不做「新增」：世界里已有的南瓜灯同样生效（预制体级后置注入）。

## 版本

- **1.0.0** — 首个版本：永久耐久、无敌、防火、防拆除、夜间自动点亮
