-- 猫咪伙伴 / Pet Cat —— modmain
--
-- 组成：
--   scripts/prefabs/petcat.lua        猫本体（战斗 / 跟随 / 目标选择 / 死亡复活）
--   scripts/brains/petcatbrain.lua    行为树（打架 -> 跟随 -> 溜达）
--   scripts/stategraphs/SGpetcat.lua  状态机（idle / walk / attack / hit / death）
--
-- 关键设计：猫挂在玩家的 petleash 组件上（原版小动物用的同一套系统），
-- 这样「跟随 / 存档 / 玩家退出时清理」都由原版负责，mod 只负责 AI。
--
-- 本地源码核对位置（游戏未安装时用的是 E:\SteamLibrary\...\mods\scripts 快照）：
--   components/petleash.lua, components/follower.lua, components/combat.lua
--   prefabs/catcoon.lua, brains/catcoonbrain.lua, stategraphs/SGcatcoon.lua
--   prefabs/critters.lua, prefabs/abigail.lua

local G = GLOBAL

--------------------------------------------------------------------------
-- 配置：modinfo.lua 里的 configuration_options
-- 这些值通过 GLOBAL.PETCAT_SETTINGS 传给 prefab 文件
-- （modmain 的沙盒环境里没有 STRINGS/TheWorld 这些全局，必须走 GLOBAL）
--------------------------------------------------------------------------
local SETTINGS =
{
    health       = GetModConfigData("petcat_health") or 200,
    damage       = GetModConfigData("petcat_damage") or 34,
    aggro_dist   = GetModConfigData("petcat_aggro_dist") or 12,
    respawn_time = GetModConfigData("petcat_respawn_time") or 60, -- 0 = 不复活
    debug_aggro  = false,
    autotest     = true,   -- 临时：进游戏自动跑自测并写日志
}

G.PETCAT_SETTINGS = SETTINGS

-- 临时调试开关：true = 猫主动攻击附近任何生物（用来快速验证攻击链路）
-- 验证完改回 false 即可
G.PETCAT_DEBUG_AGGRO = true

local PET_PREFAB = "petcat"

-- 本地状态（modmain 沙盒严格模式，不能随便读写 GLOBAL 上的新名字）
local token_spawned_this_session = false

--------------------------------------------------------------------------
-- 文件与字符串
--------------------------------------------------------------------------
PrefabFiles = { "petcat", "petcat_token" }

-- 复用原版资源，所以这里没有额外 Assets；
-- 以后换成自家猫的美术时，把 anim/petcat_build.zip 之类加到 prefab 的 assets 里即可。
Assets = {
    Asset("ATLAS", "images/inventoryimages/petcat_token.xml"),
    Asset("IMAGE", "images/inventoryimages/petcat_token.tex"),
}

G.STRINGS.NAMES.PETCAT = "猫咪"
G.STRINGS.NAMES.PETCAT_TOKEN = "猫项圈"
G.STRINGS.CHARACTERS.GENERIC.DESCRIBE.PETCAT_TOKEN = "上面有只小猫爪印。捡起它，猫咪就会跟着我。"
G.STRINGS.CHARACTERS.GENERIC.DESCRIBE.PETCAT = "一只猫。它好像打定主意要跟着我了。"

--------------------------------------------------------------------------
-- 生成猫咪
--------------------------------------------------------------------------
-- 在玩家身边找个能站人的点（找不到就生成在脚下）
local function FindSpawnPos(player)
    local x, y, z = player.Transform:GetWorldPosition()
    local pt = G.Vector3(x, y, z)

    for _ = 1, 10 do
        local offset = G.FindWalkableOffset(pt, math.random() * 2 * math.pi, 2.5, 8, true)
        if offset ~= nil then
            return x + offset.x, 0, z + offset.z
        end
    end

    return x, 0, z
end

local function SpawnPetCat(player)
    if player == nil or not player:IsValid() then return nil end
    if G.TheWorld == nil or not G.TheWorld.ismastersim then return nil end
    if player:HasTag("playerghost") then return nil end

    local leash = player.components.petleash
    if leash == nil then
        print("[pet-cat] 该角色没有 petleash 组件，无法生成（正常角色都有）")
        return nil
    end

    -- 每个玩家只留一只本 mod 的猫。
    -- 用 GetNumPetsForPrefab 而不是 GetNumPets：猫占自己的名额，不会挤掉原版小动物，
    -- 也不会被「Walter 的宠物位 = 0」这类角色专属设置挡住。
    if leash:GetNumPetsForPrefab(PET_PREFAB) > 0 then
        return nil
    end

    -- 兜底：先确保这个 prefab 有独立名额（玩家 postinit 里已经设过，这里再设一次防意外）
    leash:SetMaxPetsForPrefab(PET_PREFAB, 1)

    local x, y, z = FindSpawnPos(player)
    local pet = leash:SpawnPetAt(x, y, z, PET_PREFAB)

    if pet == nil then
        -- 极端情况（别的 mod 改了 petleash / 名额被占用）：直接生成再挂上去
        pet = G.SpawnPrefab(PET_PREFAB)
        if pet ~= nil then
            pet.Physics:Teleport(x, 0, z)
            if not leash:AttachPet(pet) then
                print("[pet-cat] 生成失败：宠物位已满")
                pet:Remove()
                pet = nil
            end
        else
            print("[pet-cat] 生成失败：SpawnPrefab 返回 nil")
        end
    end

    if pet == nil then
        return nil
    end

    print(string.format("[pet-cat] 生成成功 pet=%s player=%s", tostring(pet), tostring(player)))

    return pet
end

-- 暴露给 prefab（猫死后由它自己安排复活）
G.PETCAT_SPAWN = SpawnPetCat


--------------------------------------------------------------------------
-- 项圈放在「入口」：挂在花哨门廊（multiplayer_portal）身边
-- 这个预制体每个 DST 世界都有，位置固定，不会被玩家身体或传送门挡住。
--------------------------------------------------------------------------
AddPrefabPostInit("multiplayer_portal", function(inst)
    if G.TheWorld == nil or not G.TheWorld.ismastersim then
        return
    end
    if inst._petcatTokenDone then
        return
    end
    inst._petcatTokenDone = true

    inst:DoTaskInTime(0.5, function(inst)
        if inst == nil or not inst:IsValid() then
            return
        end
        local x, y, z = inst.Transform:GetWorldPosition()
        -- 附近已经有项圈（读档/已经生成过）就不重复放
        if #G.TheSim:FindEntities(x, y, z, 10, { "petcat_token" }) > 0 then
            return
        end
        local token = G.SpawnPrefab("petcat_token")
        if token == nil then
            print("[pet-cat] 项圈生成失败")
            return
        end
        local offset = G.FindWalkableOffset(G.Vector3(x, 0, z), math.random() * 2 * math.pi, 3.5, 12, true)
        local tx = x + (offset and offset.x or 3.5)
        local tz = z + (offset and offset.z or 0)
        token.Physics:Teleport(tx, 0, tz)
        print(string.format("[pet-cat] 已在门廊旁放置猫项圈 (%0.1f, %0.1f)", tx, tz))
    end)
end)

--------------------------------------------------------------------------
-- 每个玩家落地时：登记猫的名额 + 没有猫就送一只
--------------------------------------------------------------------------
AddPlayerPostInit(function(inst)
    if G.TheWorld == nil or not G.TheWorld.ismastersim then
        return
    end

    if inst.components.petleash ~= nil then
        -- 给「petcat」单独留 1 个名额，和原版小动物（critter）互不影响
        inst.components.petleash:SetMaxPetsForPrefab(PET_PREFAB, 1)
    end

    -- 不再自动送猫：猫由「猫项圈」召唤。
    -- 每次有人落地时检查：世界/背包里都没有项圈、也没有猫，就补一个。
    inst:DoTaskInTime(1, function(inst)
        if inst == nil or not inst:IsValid() or inst:HasTag("playerghost") then
            return
        end
        if token_spawned_this_session then
            return
        end

        local function PlayerHasToken(p)
            if p == nil or p.components.inventory == nil then
                return false
            end
            return p.components.inventory:FindItem(function(item)
                return item ~= nil and item.prefab == "petcat_token"
            end) ~= nil
        end

        local has_token = false
        for _, p in ipairs(G.AllPlayers or {}) do
            if PlayerHasToken(p) then
                has_token = true
                break
            end
            if not has_token and p:IsValid() then
                local px, py, pz = p.Transform:GetWorldPosition()
                if #G.TheSim:FindEntities(px, py, pz, 200, { "petcat_token" }) > 0 then
                    has_token = true
                end
            end
        end

        if has_token then
            token_spawned_this_session = true
            return
        end
        token_spawned_this_session = true

        local x, y, z = inst.Transform:GetWorldPosition()
        local token = G.SpawnPrefab("petcat_token")
        if token == nil then
            print("[pet-cat] 项圈生成失败：SpawnPrefab 返回 nil")
            return
        end

        -- 直接塞进背包：放在地上容易被出生点的传送门挡住，玩家找不到
        if inst.components.inventory ~= nil and inst.components.inventory:GiveItem(token) then
            print("[pet-cat] 已把猫项圈放进背包")
        else
            -- 没有背包（异常情况）就丢在脚边
            local offset = G.FindWalkableOffset(G.Vector3(x, 0, z), math.random() * 2 * math.pi, 2.5, 8, true)
            token.Physics:Teleport(x + (offset and offset.x or 2), 0, z + (offset and offset.z or 0))
            print("[pet-cat] 已把猫项圈放在脚边")
        end
    end)
end)

--------------------------------------------------------------------------
-- HUD：一枚硬币图标（猫项圈的图标）+ 上方两个小徽章
--   生命 = 原版 status_health（心）
--   饱食 = 原版 status_hunger（胃）
-- 整体可拖动，位置存盘。
-- 注意：AddClassPostConstruct 的回调在受限环境里跑，
--       pcall/require/type/math/string/print 都必须先捕获成 upvalue。
--------------------------------------------------------------------------
local _pcall   = G.pcall
local _require = G.require
local _type    = G.type
local _math    = G.math
local _print   = G.print
local _json    = G.json
local _gettime = G.GetTime
local _input   = G.TheInput
local LMB_CONST = G.MOUSEBUTTON_LEFT or 1
local _tostring = G.tostring

local PETCAT_HUD = nil
local BADGE_SAVE_KEY = "petcat_badge_pos"
local BADGE_POS = {}

local COIN_ATLAS = "images/inventoryimages/petcat_token.xml"
local COIN_TEX = "petcat_token.tex"

local function SaveBadgePos()
    _pcall(function()
        G.TheSim:SetPersistentString(BADGE_SAVE_KEY, _json.encode(BADGE_POS), false)
    end)
end

local function LoadBadgePos(onloaded)
    _pcall(function()
        G.TheSim:GetPersistentString(BADGE_SAVE_KEY, function(success, data)
            if not success or data == nil or data == "" then
                return
            end
            local ok, t = _pcall(function() return _json.decode(data) end)
            if ok and _type(t) == "table" then
                BADGE_POS = t
                if onloaded ~= nil then
                    onloaded()
                end
            end
        end)
    end)
end

--------------------------------------------------------------------------
-- HUD 拖拽（v3）：hover 挂在子控件上（容器本身没有拾取面积），
-- 拖动用原版 Widget:FollowMouse()，松手时从 UITransform 读坐标存盘。
--------------------------------------------------------------------------
local HUD_DRAG = { root = nil, hovering = false, dragging = false }

local function hud_read_pos(root)
    local pos = nil
    _pcall(function() pos = root.inst.UITransform:GetPosition() end)
    if pos ~= nil and pos.x ~= nil then
        return { x = pos.x, y = pos.y }
    end
    return nil
end

local function hud_setup_drag(sources, root, key)
    if root == nil then
        return
    end
    HUD_DRAG.root = root
    HUD_DRAG.key = key or "root"
    HUD_DRAG.last_diag = 0

    local LMB = G.MOUSEBUTTON_LEFT or 1

    local function on_gain(self)
        HUD_DRAG.hovering = true
        HUD_DRAG.hover_time = _gettime()
        _print("[pet-cat][diag] HUD hover = true")
    end
    local function on_lose(self)
        HUD_DRAG.hovering = false
        _print("[pet-cat][diag] HUD hover = false")
    end

    _pcall(function() root:SetClickable(true) end)
    root.OnGainFocus = on_gain
    root.OnLoseFocus = on_lose
    for _, w in ipairs(sources or {}) do
        if w ~= nil then
            _pcall(function() w:SetClickable(true) end)
            w.OnGainFocus = on_gain
            w.OnLoseFocus = on_lose
        end
    end

    root.OnUpdate = function(self)
        local now = _gettime()
        local down = false
        _pcall(function() down = _input:IsMouseDown(LMB_CONST) end)
        local mx, my = 0, 0
        _pcall(function() mx, my = _input:GetScreenPosition():Get() end)

        if now - (HUD_DRAG.last_diag or 0) > 2 then
            HUD_DRAG.last_diag = now
            _print("[pet-cat][diag] hover=" .. _tostring(HUD_DRAG.hovering)
                .. " down=" .. _tostring(down)
                .. " dragging=" .. _tostring(HUD_DRAG.dragging))
        end

        local hover_recent = HUD_DRAG.hover_time ~= nil and (now - HUD_DRAG.hover_time) < 0.5

        if hover_recent and down and not HUD_DRAG.dragging then
            HUD_DRAG.dragging = true
            HUD_DRAG.start_mouse = { x = mx, y = my }
            local pos = BADGE_POS[HUD_DRAG.key] or { x = 0, y = 0 }
            HUD_DRAG.start_pos = { x = pos.x, y = pos.y }
            _print("[pet-cat] HUD 开始拖动")
        elseif HUD_DRAG.dragging then
            if down then
                local pos = BADGE_POS[HUD_DRAG.key]
                if pos == nil or HUD_DRAG.start_pos == nil or HUD_DRAG.start_mouse == nil then
                    return
                end
                local nx = HUD_DRAG.start_pos.x + (mx - HUD_DRAG.start_mouse.x)
                local ny = HUD_DRAG.start_pos.y + (my - HUD_DRAG.start_mouse.y)
                BADGE_POS[HUD_DRAG.key] = { x = nx, y = ny }
                _pcall(function() root:SetPosition(nx, ny, 0) end)
            else
                HUD_DRAG.dragging = false
                SaveBadgePos()
                local pos = BADGE_POS[HUD_DRAG.key]
                _print("[pet-cat] HUD 拖动结束: "
                    .. _tostring(pos ~= nil and pos.x or "?") .. ", "
                    .. _tostring(pos ~= nil and pos.y or "?"))
            end
        end
    end
    root:StartUpdating()
end

-- HUD 方案已弃用（改回背包槽位显示），保留代码但默认关闭
local PETCAT_HUD_ENABLED = false

AddClassPostConstruct("widgets/statusdisplays", function(self)
    if not PETCAT_HUD_ENABLED then
        return
    end
    if self.__petcat_badges_ready then
        return
    end
    self.__petcat_badges_ready = true
    PETCAT_HUD = self

    local ok_badge, BadgeCls = _pcall(_require, "widgets/badge")
    local ok_widget, WidgetCls = _pcall(_require, "widgets/widget")
    local ok_image, ImageCls = _pcall(_require, "widgets/image")
    local Image = ImageCls or G.Image
    if not ok_badge or BadgeCls == nil or not ok_widget or WidgetCls == nil or Image == nil then
        _print("[pet-cat] 缺少所需控件，跳过 HUD")
        return
    end

    local function step(label, fn)
        local ok, err = _pcall(fn)
        if not ok then
            _print("[pet-cat] HUD 步骤失败: " .. label .. " -> " .. _tostring(err))
        end
        return ok
    end

    local created = step("root", function()
        local root = self:AddChild(WidgetCls("petcat_badge_root"))
        root:SetPosition(self.column5 or 0, -40, 0)
        self.petcat_root = root
        BADGE_POS.root = { x = self.column5 or 0, y = -40 }
    end)
        and step("coin", function()
            local coin = self.petcat_root:AddChild(Image(COIN_ATLAS, COIN_TEX))
            coin:SetSize(36, 36)
            coin:SetPosition(0, 0, 0)
            self.petcat_coin = coin
        end)
        and step("health", function()
            -- Badge(anim, owner, tint, iconbuild, circular_meter, use_clear_bg, dont_update_while_paused)
            local hp = self.petcat_root:AddChild(BadgeCls(nil, self.owner,
                { 200 / 255, 70 / 255, 60 / 255, 1 }, "status_health", nil, true, true))
            hp:SetScale(0.38, 0.38, 1)
            hp:SetPosition(16, 26, 0)
            if hp.num ~= nil then hp.num:Show() end
            hp:Hide()
            self.petcat_health = hp
        end)
        and step("hunger", function()
            local hu = self.petcat_root:AddChild(BadgeCls(nil, self.owner,
                { 198 / 255, 198 / 255, 0, 1 }, "status_hunger", nil, true, true))
            hu:SetScale(0.38, 0.38, 1)
            hu:SetPosition(-16, 26, 0)
            if hu.num ~= nil then hu.num:Show() end
            hu:Hide()
            self.petcat_hunger = hu
        end)
        and step("drag", function()
            hud_setup_drag({ self.petcat_coin, self.petcat_health, self.petcat_hunger },
                self.petcat_root, "root")
        end)
        and step("loadpos", function()
            LoadBadgePos(function()
                if BADGE_POS.root ~= nil and self.petcat_root ~= nil then
                    self.petcat_root:SetPosition(BADGE_POS.root.x, BADGE_POS.root.y, 0)
                end
            end)
        end)

    if not created then
        _print("[pet-cat] 猫 HUD 创建失败，跳过")
        return
    end

    -- 找玩家的猫（客户端：靠 "petcat" 标签 + 距离，数值读猫身上的 net 变量）
    local function FindCat()
        local p = self.owner
        if p == nil or p.Transform == nil then
            return nil
        end
        local px, py, pz = p.Transform:GetWorldPosition()
        local cats = G.TheSim:FindEntities(px, py, pz, 40, { "petcat" })
        return cats ~= nil and cats[1] or nil
    end

    -- 自动自检：不依赖任何输入，把真实运行状态写进日志
    self.inst:DoTaskInTime(6, function()
        _print("[test] ===== pet-cat 自检开始 =====")
        _print("[test] HUD 实例: " .. (self ~= nil and "有" or "无"))
        _print("[test] root: " .. (self.petcat_root ~= nil and "有" or "无"))
        if self.petcat_root == nil then
            _print("[test] 结论: HUD 创建失败")
            return
        end
        local root = self.petcat_root
        local px = BADGE_POS.root ~= nil and BADGE_POS.root.x or (self.column5 or 0)
        local py = BADGE_POS.root ~= nil and BADGE_POS.root.y or -40
        _print("[test] 位置: " .. _tostring(px) .. ", " .. _tostring(py))
        _print("[test] 硬币: " .. (self.petcat_coin ~= nil and "有" or "无")
            .. " / 生命徽章: " .. (self.petcat_health ~= nil and "有" or "无")
            .. " / 饱食徽章: " .. (self.petcat_hunger ~= nil and "有" or "无"))
        local clickable = "?"
        _pcall(function() clickable = _tostring(root.inst.entity:IsClickable()) end)
        _print("[test] clickable: " .. clickable)
        _print("[test] 拖拽已挂: " .. _tostring(self.petcat_coin ~= nil and self.petcat_coin.OnGainFocus ~= nil))

        BADGE_POS.root = BADGE_POS.root or { x = self.column5 or 0, y = -40 }
        _print("[test] 记录坐标: " .. _tostring(BADGE_POS.root.x) .. ", " .. _tostring(BADGE_POS.root.y))
        _pcall(function() SaveBadgePos() end)
        _print("[test] 已请求写入存盘 petcat_badge_pos")
        _print("[test] ===== 自检结束 =====")
    end)

    self.inst:DoPeriodicTask(0.5, function()
        if self.petcat_root == nil then
            return
        end
        local cat = FindCat()
        if cat == nil or cat._hp_pct_net == nil then
            self.petcat_root:Hide()
            return
        end
        self.petcat_root:Show()
        self.petcat_health:Show()
        self.petcat_hunger:Show()
        self.petcat_health:SetPercent(cat._hp_pct_net:value() / 100)
        self.petcat_hunger:SetPercent(cat._hunger_pct_net:value() / 100)
    end)
end)

--------------------------------------------------------------------------
-- 自检命令：控制台输入 petcat_debug()
--------------------------------------------------------------------------
G.petcat_debug = function()
    print("========== pet-cat 自检 ==========")
    local hud = PETCAT_HUD
    print("HUD 实例:", hud ~= nil and "有" or "无")
    if hud ~= nil then
        local root = hud.petcat_root
        print("  root:", root ~= nil and "有" or "无")
        if root ~= nil then
            local px = BADGE_POS.root ~= nil and BADGE_POS.root.x or "?"
            local py = BADGE_POS.root ~= nil and BADGE_POS.root.y or "?"
            print("  位置:", _tostring(px), _tostring(py))
            print("  clickable:", _tostring(root.inst.entity:IsClickable()))
            print("  coin/badges:",
                hud.petcat_coin ~= nil and "1" or "0",
                hud.petcat_health ~= nil and "1" or "0",
                hud.petcat_hunger ~= nil and "1" or "0")
            print("  拖拽已挂:", _tostring(hud.petcat_health ~= nil and hud.petcat_health.OnMouseButtonDown ~= nil))
        end
    end
    local p = G.ThePlayer
    if p ~= nil and p.Transform ~= nil then
        local px, py, pz = p.Transform:GetWorldPosition()
        local cats = G.TheSim:FindEntities(px, py, pz, 60, { "petcat" })
        print("附近猫数量:", cats ~= nil and #cats or 0)
        local cat = cats ~= nil and cats[1] or nil
        if cat ~= nil then
            print("  猫:", _tostring(cat))
            print("  生命:", cat._hp_pct_net ~= nil and cat._hp_pct_net:value() or "?",
                  " 饱食:", cat._hunger_pct_net ~= nil and cat._hunger_pct_net:value() or "?")
            local combat = cat.components ~= nil and cat.components.combat or nil
            print("  目标:", _tostring(combat ~= nil and combat.target or nil))
            print("  上次攻击:", _tostring(cat._last_attack_time))
            print("  距主人:", _tostring(math.sqrt(cat:GetDistanceSqToInst(p))))
        end
    end
    print("==================================")
end

--------------------------------------------------------------------------
-- 物品槽自定义 UI：项圈那格画「心形图标 + 生命」和「胃图标 + 饱食」
--   心：status_meter 帧 + OverrideSymbol("icon", "status_health", "icon")
--   胃：status_meter 帧 + OverrideSymbol("icon", "status_hunger", "icon")
--------------------------------------------------------------------------
local _uianim = require("widgets/uianim")
local _text = require("widgets/text")

local _anchor_left = G.ANCHOR_LEFT
local _numberfont = G.NUMBERFONT or G.BODYTEXTFONT

AddClassPostConstruct("widgets/itemtile", function(self)
    if self.__petcat_slot_ui then
        return
    end
    self.__petcat_slot_ui = true

    local _orig_refresh = self.Refresh

    local function build(tile)
        if tile._petcat_ui_built then
            return
        end
        tile._petcat_ui_built = true

        local function make_icon(build_name, x, y)
            local anim = _uianim()
            local st = anim:GetAnimState()
            st:SetBank("status_meter")
            st:SetBuild("status_meter")
            st:PlayAnimation("frame")
            st:OverrideSymbol("icon", build_name, "icon")
            st:Hide("frame")
            anim:SetScale(0.28, 0.28, 1)
            anim:SetPosition(x, y, 0)
            anim:SetClickable(false)
            tile:AddChild(anim)
            return anim
        end

        tile._petcat_hp_icon = make_icon("status_health", -20, -8)
        tile._petcat_hu_icon = make_icon("status_hunger", -20, -26)

        tile._petcat_hp_text = tile:AddChild(_text(_numberfont, 22))
        tile._petcat_hp_text:SetPosition(-8, -8, 0)
        tile._petcat_hp_text:SetHAlign(_anchor_left)
        tile._petcat_hp_text:SetColour(1, 0.85, 0.85, 1)

        tile._petcat_hu_text = tile:AddChild(_text(_numberfont, 22))
        tile._petcat_hu_text:SetPosition(-8, -26, 0)
        tile._petcat_hu_text:SetHAlign(_anchor_left)
        tile._petcat_hu_text:SetColour(1, 1, 0.8, 1)
    end

    self.Refresh = function(tile)
        _orig_refresh(tile)
        local item = tile ~= nil and tile.item or nil
        local ours = item ~= nil and item.prefab == "petcat_token"
            and item._hp_pct ~= nil and item._hunger_pct ~= nil

        if not ours then
            return
        end
        build(tile)
        -- 隐藏原版那串百分比，用我们自己的
        if tile.percent ~= nil then
            tile.percent:Hide()
        end
        local hp = _tostring(item._hp_pct:value())
        local hu = _tostring(item._hunger_pct:value())
        if tile._petcat_hp_text ~= nil then
            tile._petcat_hp_text:SetString(hp)
            tile._petcat_hp_text:Show()
        end
        if tile._petcat_hu_text ~= nil then
            tile._petcat_hu_text:SetString(hu)
            tile._petcat_hu_text:Show()
        end
        if tile._petcat_hp_icon ~= nil then tile._petcat_hp_icon:Show() end
        if tile._petcat_hu_icon ~= nil then tile._petcat_hu_icon:Show() end
    end
end)
