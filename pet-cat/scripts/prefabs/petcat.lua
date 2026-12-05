-- 猫咪伙伴：猫本体
--
-- 资源：
--   anim/petcat.zip   自定义 bank + build（由 tools/kanim/make_char.py 生成）
--                     bank = "petcat"，build = "petcat"，单 symbol 逐帧贴图
--                     动画：idle_loop / walk_pre / walk_loop / walk_pst / atk / hit / death / frozen
--   sound/catcoon.fsb 喵叫/嘶吼/攻击音效（沿用原版音效库）
--
-- 不再依赖 catcoon 的骨架：头/身/尾/腿全部烘焙在同一张图里，不会有包边或错位。
--
-- 换皮的产物：anim/petcat_build.zip = 原版 build.bin + 重新上色的 atlas-0.tex。
-- 重新生成方法见 ../docs/pet-cat-plan.md 的「美术」一节与 tools/tex2png.py。
--
-- 对照源码：prefabs/catcoon.lua（战斗+跟随）、prefabs/abigail.lua（打主人正在打的目标）、
--           prefabs/critters.lua（宠物/跟随/legacy 存档）

local brain = require("brains/petcatbrain")

local ASSETS =
{
    Asset("ANIM", "anim/petcat_day.zip"),
    Asset("ANIM", "anim/petcat_night.zip"),
    Asset("SOUND", "sound/catcoon.fsb"),
    -- 自家猫的叫声（FMOD 事件工程 + 采样包，用 FMOD Designer 4.44.64 编译）
    -- 先挂采样包、再挂事件工程：bank 先就位，fev 里的 sounddef 才能找到采样。
    Asset("SOUND", "sound/petcat_meow.fsb"),
    Asset("SOUNDPACKAGE", "sound/petcat_meow.fev"),
}

-- ===== 猫叫 =====
-- 事件路径 = 工程名/事件组/事件名
local MEOW_VIGILANT = "petcat_meow/petcat/vigilant"  -- 发现危险时的长嚎
local MEOW_HURT     = "petcat_meow/petcat/hurt"      -- 挨打时的短叫

local MEOW_WARNED = false
local function PlayMeow(inst, event, volume)
    if inst == nil or inst.SoundEmitter == nil then
        return
    end
    local ok, err = pcall(function()
        inst.SoundEmitter:PlaySound(event, nil, volume or 0.9)
    end)
    if not ok and not MEOW_WARNED then
        MEOW_WARNED = true
        print("[pet-cat] 猫叫音效加载失败: " .. tostring(err))
    end
end

local PREFABS = {}

local DEFAULT_SETTINGS =
{
    health = 200,
    damage = 34,
    aggro_dist = 12,
    respawn_time = 60,
}

local function GetSettings()
    return PETCAT_SETTINGS or DEFAULT_SETTINGS
end

--------------------------------------------------------------------------
-- 目标选择
--------------------------------------------------------------------------
-- 永远不打的东西（玩家、宠物、小动物、隐形/无敌的实体……）
local IGNORE_TAGS =
{
    "player",
    "playerghost",
    "petcat",
    "companion",
    "critter",
    "INLIMBO",
    "notarget",
    "invisible",
    "noattack",
    "flight",
    "FX",
    "NOCLICK",
    "DECOR",
}

local function IsEnemy(inst, guy, leader)
    if guy == nil or not guy:IsValid() then
        return false
    end
    if guy == inst or guy == leader then
        return false
    end

    for i = 1, #IGNORE_TAGS do
        if guy:HasTag(IGNORE_TAGS[i]) then
            return false
        end
    end

    local hp = guy.components.health
    if hp == nil or hp:IsDead() then
        return false
    end

    -- 别打主人的其他跟班（韦伯的蜘蛛、温蒂的阿比盖尔、其它宠物……）
    local guy_follower = guy.components.follower
    if leader ~= nil and guy_follower ~= nil and guy_follower:GetLeader() == leader then
        return false
    end

    return inst.components.combat:CanTarget(guy)
end

-- 优先级：
--   1. 主人正在打的目标（你打谁它打谁）
--   2. 主人附近正在打主人的怪物
--   3. 主人附近的其他怪物（aggro_dist 内，可以把范围调小来只护主）
-- 调试开关从 SETTINGS 里取（modmain 注入，避免 prefab 里读 GLOBAL）
local PETCAT_DEBUG_AGGRO = (GetSettings ~= nil and GetSettings().debug_aggro == true)
-- 游戏内自测开关（同样从 SETTINGS 取，prefab 里不能直接读全局）
local PETCAT_AUTOTEST = (GetSettings ~= nil and GetSettings().autotest == true)

local function RetargetFn(inst)
    -- 调试开关：主动攻击附近任何"可攻击且非友方"的生物
    if PETCAT_DEBUG_AGGRO then
        local radius = 15
        local target = FindEntity(inst, radius, function(guy)
            if guy == inst or not guy:IsValid() then
                return false
            end
            if guy:HasTag("player") or guy:HasTag("petcat") or guy:HasTag("wall") then
                return false
            end
            local combat = guy.components ~= nil and guy.components.combat or nil
            return combat ~= nil and guy.components.health ~= nil and not guy.components.health:IsDead()
        end, { "_combat" }, { "INLIMBO", "notarget", "playerghost" })
        if target ~= nil then
            print("[pet-cat][debug] 主动攻击 " .. tostring(target))
            return target
        end
    end

    local follower = inst.components.follower
    local leader = follower ~= nil and follower:GetLeader() or nil
    if leader == nil then
        return nil
    end

    local leader_combat = leader.components.combat
    local leader_target = leader_combat ~= nil and leader_combat.target or nil
    if IsEnemy(inst, leader_target, leader) then
        return leader_target
    end

    -- 主人正在挨打：直接还手（即使主人自己不反击）
    local leader_attacker = leader_combat ~= nil and leader_combat.lastattacker or nil
    if IsEnemy(inst, leader_attacker, leader) then
        return leader_attacker
    end

    local radius = GetSettings().aggro_dist or 12
    local leader_radius = radius + 6
    local lx, ly, lz = leader.Transform:GetWorldPosition()

    return FindEntity(inst, radius, function(guy)
        if not IsEnemy(inst, guy, leader) then
            return false
        end

        -- 别追到主人身边太远的怪
        if guy:GetDistanceSqToPoint(lx, ly, lz) > leader_radius * leader_radius then
            return false
        end

        local guy_combat = guy.components.combat
        local attacking_leader = guy_combat ~= nil and guy_combat.target == leader
        return attacking_leader or guy:HasTag("monster")
    end, { "_combat" }, IGNORE_TAGS)
end

-- 追太远 / 主人跑太远就放弃目标
local function KeepTargetFn(inst, target)
    local follower = inst.components.follower
    local leader = follower ~= nil and follower:GetLeader() or nil

    if not IsEnemy(inst, target, leader) then
        return false
    end

    if leader ~= nil and leader:GetDistanceSqToInst(target) > 30 * 30 then
        return false
    end

    return true
end

--------------------------------------------------------------------------
-- 死亡：倒地 1.5 秒后消失，然后按配置的时间自己回来（「猫有九条命」）
--------------------------------------------------------------------------
local function OnDeath(inst, data)
    local follower = inst.components.follower
    local leader = follower ~= nil and follower:GetLeader() or nil
    local respawn = GetSettings().respawn_time or 0

    -- 诊断日志：死亡原因 / 凶手 / 复活设置（health 的 death 事件带 cause 和 afflicter）
    print(string.format("[pet-cat] 猫死亡 t=%.1f cause=%s killer=%s respawn=%s",
        GetTime(),
        tostring(data ~= nil and data.cause or nil),
        tostring(data ~= nil and data.afflicter ~= nil and data.afflicter.prefab or nil),
        tostring(respawn)))

    inst:DoTaskInTime(1.5, function(inst)
        if inst:IsValid() then
            print("[pet-cat] 猫已移除（等待复活）")
            inst:Remove()
        end
    end)

    if leader ~= nil and respawn > 0 then
        leader:DoTaskInTime(1.5 + respawn, function(leader)
            if leader:IsValid() and not leader:HasTag("playerghost") and PETCAT_SPAWN ~= nil then
                print(string.format("[pet-cat] 复活计时到，尝试重新生成（%.0f 秒后）", respawn))
                PETCAT_SPAWN(leader)
            end
        end)
    end
end

--------------------------------------------------------------------------
-- prefab
--------------------------------------------------------------------------
local function fn()
    local inst = CreateEntity()

    inst.entity:AddTransform()
    inst.entity:AddAnimState()
    inst.entity:AddSoundEmitter()
    inst.entity:AddNetwork()

    inst.Transform:SetTwoFaced()

    MakeCharacterPhysics(inst, 1, .5)   -- 半径和原版野猫/兔子一致，别让它糊在主人身上

    -- 白天竖瞳 / 夜晚圆瞳：两套 build 动画数据完全一致，只换贴图
    local function EyeBuildName()
        local night = TheWorld ~= nil and TheWorld.state ~= nil and TheWorld.state.isnight
        return night and "petcat_night" or "petcat_day"
    end

    inst.AnimState:SetBank(EyeBuildName())
    inst.AnimState:SetBuild(EyeBuildName())
    inst.AnimState:PlayAnimation("idle_loop")

    -- 昼夜切换：白天竖瞳、夜晚圆瞳（只换 build，动画不变）
    if TheWorld ~= nil then
        local function ApplyEyeBuild(target, phase)
            if target == nil or not target:IsValid() or target.AnimState == nil then
                return
            end
            local name = (phase == "night") and "petcat_night" or "petcat_day"
            if target._eye_build == name then
                return
            end
            local ok = pcall(function()
                local anim = "idle_loop"
                local ok2, cur = pcall(function() return target.AnimState:GetCurrentAnimationName() end)
                if ok2 and cur ~= nil then anim = cur end
                target.AnimState:SetBank(name)
                target.AnimState:SetBuild(name)
                target.AnimState:PlayAnimation(anim)
            end)
            if ok then
                target._eye_build = name
            end
        end

        -- 用闭包捕获本实体，避免依赖事件回调的第一个参数是谁
        inst:ListenForEvent("phasechanged", function(_, phase) ApplyEyeBuild(inst, phase) end, TheWorld)
        inst._eye_build = EyeBuildName()
    end



    -- HUD 用：生命/饱食百分比（net 变量，客户端可读）
    inst._hp_pct_net = net_byte(inst.GUID, "petcat.hp", "petcatpctdirty")
    inst._hunger_pct_net = net_byte(inst.GUID, "petcat.hunger", "petcatpctdirty")
    inst._hp_pct_net:set(100)
    inst._hunger_pct_net:set(100)

    inst:AddTag("petcat")
    inst:AddTag("notraptrigger") -- 不触发陷阱；想让它踩陷阱就删掉这行

    inst.entity:SetPristine()

    if not TheWorld.ismastersim then
        return inst
    end

    local settings = GetSettings()

    inst:AddComponent("inspectable")

    inst:AddComponent("health")
    inst.components.health:SetMaxHealth(settings.health or 200)
    inst.components.health:SetPercent(1)   -- 出生满血（否则只有默认的一小截）
    -- 护甲：health 组件的吸收减免（和玩家护甲同一套），modinfo 里可调 0/25/50/75%
    inst.components.health:SetAbsorptionAmount(settings.armor or 0.5)

    inst:AddComponent("combat")
    inst:ListenForEvent("onattackother", function(inst, data)
        if GetTime() - (inst._tgt_log or -10) > 2 then
            inst._tgt_log = GetTime()
            print("[test] 猫发起攻击 -> " .. tostring(data ~= nil and data.target or nil))
        end
    end)
    inst.components.combat:SetDefaultDamage(settings.damage or 50)
    -- 攻击距离：猫只有 1 格多宽，2.5 格开外挥爪看起来像"打空气"。
    -- 收窄到 1.4/1.8，它会贴到猎物跟前再出手，动画和命中点才连得上。
    inst.components.combat:SetRange(1.4, 1.8)
    inst.components.combat:SetAttackPeriod(2)
    inst.components.combat:SetRetargetFunction(1, RetargetFn)
    inst.components.combat:SetKeepTargetFunction(KeepTargetFn)
    -- 受伤声改由下面的 healthdelta 里按概率播放（自家猫的叫声），
    -- 所以这里不再挂原版 catcoon 的固定挨打音，避免两声叠在一起。
    inst.components.combat:SetHurtSound(nil)

    inst:AddComponent("lootdropper") -- SG 的死亡状态会调用 DropDeathLoot，必须有

    inst:AddComponent("follower")

    -- 主人被打时主动还手（不依赖主人是否反击）
    inst._guard_task = inst:DoPeriodicTask(0.5, function(inst)
        if inst.components ~= nil and inst.components.combat ~= nil
            and inst.components.combat.target == nil
            and inst.components.health ~= nil and not inst.components.health:IsDead() then
            local follower = inst.components.follower
            local leader = follower ~= nil and follower:GetLeader() or nil
            local lc = leader ~= nil and leader.components ~= nil and leader.components.combat or nil
            local attacker = lc ~= nil and lc.lastattacker or nil
            if IsEnemy(inst, attacker, leader) then
                inst.components.combat:SetTarget(attacker)
            end
        end
    end)
    inst.components.follower:KeepLeaderOnAttacked() -- 被打了也不会记恨主人
    inst.components.follower.keepdeadleader = true
    inst.components.follower.neverexpire = true -- 不会因为「忠诚时间」到了就不跟

    inst:AddComponent("locomotor")
    inst.components.locomotor.walkspeed = 5 -- 玩家 4；略快一点能跟上，再高就像幽灵步
    inst.components.locomotor:SetAllowPlatformHopping(true)

    -- 和 catcoon 一样支持上船（细节可在 v2 调整）
    inst:AddComponent("embarker")
    inst.components.embarker.embark_speed = inst.components.locomotor.walkspeed + 2
    inst:AddComponent("drownable")

    inst:SetBrain(brain)
    inst:SetStateGraph("SGpetcat")

    inst:ListenForEvent("death", OnDeath)

    -- ===== 危险警戒喵：锁定到新敌人的那一刻叫一声 =====
    -- 冷却默认 8 秒（GetSettings().meow_cd 可覆盖），避免被一群怪围着时连环叫。
    inst._meow_vigilant_cd = 0
    inst._meow_prev_target = nil
    inst:DoPeriodicTask(0.5, function(inst)
        if inst.components == nil or inst.components.combat == nil then
            return
        end
        if inst.components.health ~= nil and inst.components.health:IsDead() then
            return
        end
        local target = inst.components.combat:GetTarget()
        local prev = inst._meow_prev_target
        inst._meow_prev_target = target
        if target ~= nil and target ~= prev and GetTime() >= (inst._meow_vigilant_cd or 0) then
            inst._meow_vigilant_cd = GetTime() + (GetSettings().meow_cd or 8)
            PlayMeow(inst, MEOW_VIGILANT, 1)
        end
    end)

    -- ===== petcat_food_logic: 饥饿值 / 分级提示 / 饿跑 / 攻击力随饱食度 =====
    local BASE_DAMAGE = GetSettings().damage or 50
    local HUNGER_MAX = 300          -- 吃饱约管 3 天（1 天 480s，速率下面算）
    local HUNGER_RATE = HUNGER_MAX / (3 * 480)
    local LEAVE_TIME = 240          -- 饿跑了多久回来（游戏半天）

    local function IsMeatFood(item)
        if item == nil or not item:IsValid() or item.components.edible == nil then
            return false
        end
        if item:HasTag("spoiled") then
            return false
        end
        if item:HasTag("meat") then
            return true
        end
        return item.components.edible.foodtype == FOODTYPE.MEAT
    end

    local function UpdateDamage(inst)
        if inst.components.combat == nil or inst.components.hunger == nil then
            return
        end
        -- 攻击力随饱食度：30% ~ 100%
        local pct = inst.components.hunger:GetPercent()
        inst.components.combat:SetDefaultDamage(BASE_DAMAGE * (0.3 + 0.7 * pct))
    end

    local function Speak(inst, text)
        if inst.components.talker ~= nil then
            inst.components.talker:Say(text)
        end
    end

    local function EatItem(inst, item)
        local edible = item ~= nil and item.components.edible or nil
        local hunger_gain = 25
        local health_gain = 5
        if edible ~= nil then
            hunger_gain = edible.hunger or 25
            health_gain = edible.health or 5
        end
        if inst.components.hunger ~= nil then
            inst.components.hunger:DoDelta(hunger_gain)
        end
        if inst.components.health ~= nil then
            inst.components.health:DoDelta(health_gain, true)
        end
        if item ~= nil and item:IsValid() then
            item:Remove()
        end
        if inst.sg ~= nil and not inst.sg:HasStateTag("busy") then
            inst.sg:GoToState("eat")
        end
        -- 消化一会儿再拉（参考猪人：不是吃完立刻）
        inst._pending_poop = (inst._pending_poop or 0) + 1
        inst:DoTaskInTime(math.random(15, 25), function(inst)
            if inst == nil or not inst:IsValid() then
                return
            end
            if inst._pending_poop == nil or inst._pending_poop <= 0 then
                return
            end
            inst._pending_poop = inst._pending_poop - 1
            if inst.components.health ~= nil and inst.components.health:IsDead() then
                return
            end
            local px, py, pz = inst.Transform:GetWorldPosition()
            local poop = SpawnPrefab("poop")
            if poop ~= nil then
                local offset = FindWalkableOffset(Vector3(px, 0, pz), math.random() * 2 * math.pi, 0.6, 4, true)
                poop.Physics:Teleport(px + (offset and offset.x or 0), 0, pz + (offset and offset.z or 0))
            end
        end)
        UpdateDamage(inst)
        inst._last_hunger_tier = nil      -- 吃完重新评估提示等级
    end

    local function FindGroundFood(inst, radius, want_meat)
        return FindEntity(inst, radius, function(guy)
            if guy == inst or guy.components == nil or guy.components.edible == nil then
                return false
            end
            if not guy:HasTag("_inventoryitem") then
                return false
            end
            if guy.components.inventoryitem ~= nil and guy.components.inventoryitem:IsHeld() then
                return false
            end
            local is_meat = IsMeatFood(guy)
            return want_meat and is_meat or (not want_meat and not is_meat)
        end, { "_inventoryitem" }, { "INLIMBO", "FX" })
    end

    -- 饿到 0：喊一声然后跑出地图，半天后满饱食度回来
    local function LeaveForFood(inst)
        if inst._leaving then
            return
        end
        inst._leaving = true
        Speak(inst, "喵呜……我饿坏了，自己去找点吃的！")
        if inst.components.combat ~= nil then
            inst.components.combat:SetTarget(nil)
        end
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:Stop()
        end
        inst:Hide()
        inst:DoTaskInTime(LEAVE_TIME, function(inst)
            if inst == nil or not inst:IsValid() then
                return
            end
            inst._leaving = false
            inst:Show()
            local leader = inst.components.follower ~= nil and inst.components.follower:GetLeader() or nil
            if leader ~= nil and leader:IsValid() then
                local x, y, z = leader.Transform:GetWorldPosition()
                local ang = math.random() * 2 * math.pi
                inst.Transform:SetPosition(x + math.cos(ang) * 3, y, z + math.sin(ang) * 3)
            end
            inst.components.hunger:SetPercent(1)
            UpdateDamage(inst)
            Speak(inst, "喵～吃饱回来了！")
            inst._last_hunger_tier = nil
        end)
    end

    -- 饱食度分级提示
    local function CheckHungerTier(inst)
        if inst._leaving then
            return
        end
        local pct = inst.components.hunger:GetPercent()
        local tier
        if pct >= 0.8 then
            tier = nil
        elseif pct >= 0.5 then
            tier = 1
        elseif pct >= 0.25 then
            tier = 2
        elseif pct > 0 then
            tier = 3
        else
            tier = 4
        end
        if tier == inst._last_hunger_tier then
            return
        end
        inst._last_hunger_tier = tier
        if tier == 1 then
            Speak(inst, "喵…有点饿了。")
        elseif tier == 2 then
            Speak(inst, "喵！我想吃东西。")
        elseif tier == 3 then
            Speak(inst, "喵呜…快饿死了！")
        elseif tier == 4 then
            LeaveForFood(inst)
        end
    end

    -- 玩家主动喂食：trader 组件让"给予"提示出现（和猪人一致）
    inst:AddComponent("inventory")
    inst:AddComponent("talker")
    inst:AddComponent("trader")
    inst.components.trader:SetAcceptTest(function(inst, item)
        return IsMeatFood(item)
    end)
    inst.components.trader.onaccept = function(inst, giver, item)
        EatItem(inst, item)
    end
    inst.components.trader.onrefuse = function(inst, giver, item)
        if inst.sg ~= nil and not inst.sg:HasStateTag("busy") then
            inst.sg:GoToState("refuse")
        end
    end

    inst:AddComponent("hunger")
    inst.components.hunger:SetMax(HUNGER_MAX)
    -- SetRate 在部分版本里名字不同，做个兜底
    local ok_rate = pcall(function() inst.components.hunger:SetRate(HUNGER_RATE) end)
    if not ok_rate then
        inst.components.hunger.rate = HUNGER_RATE
    end
    inst.components.hunger:SetPercent(1)

    inst._eat_task = inst:DoPeriodicTask(1.0, function(inst)
        if inst.components == nil or inst.components.hunger == nil then return end
        if inst.components.health ~= nil and inst.components.health:IsDead() then return end
        if inst._leaving then return end

        CheckHungerTier(inst)

        local combat = inst.components.combat
        if combat ~= nil and combat.target ~= nil then return end       -- 战斗中不闲逛
        if inst.sg ~= nil and inst.sg:HasStateTag("busy") then return end

        -- 低于 80% 就主动找肉吃
        if inst.components.hunger:GetPercent() < 0.8 then
            local meat = FindGroundFood(inst, 8, true)
            if meat ~= nil then
                if inst:GetDistanceSqToInst(meat) <= 4 then
                    EatItem(inst, meat)
                elseif inst.components.locomotor ~= nil then
                    inst.components.locomotor:GoToPoint(meat:GetPosition())
                end
                return
            end
        end

        -- 附近有非肉食物：偶尔嫌弃一下（10 秒最多一次）
        local now = GetTime()
        if inst._last_refuse == nil or now - inst._last_refuse > 10 then
            local bad = FindGroundFood(inst, 4, false)
            if bad ~= nil then
                inst._last_refuse = now
                if inst.sg ~= nil and not inst.sg:HasStateTag("busy") then
                    inst.sg:GoToState("refuse")
                end
            end
        end
    end)

    inst:ListenForEvent("hungerdelta", function(inst) UpdateDamage(inst) end)
    UpdateDamage(inst)
    -- ===== /petcat_food_logic =====


    -- ===== petcat_sleep_logic：脱战+主人静止 20 秒后睡觉回血 =====
    local SLEEP_DELAY = 20          -- 脱战且主人静止多久后睡
    local SLEEP_HEAL_RATE = 2       -- 每秒回血
    local WAKE_DIST = 18            -- 主人离得超过这个距离就醒

    inst._last_combat_time = GetTime()
    inst._last_leader_move_time = GetTime()
    inst._last_leader_pos = nil

    inst:ListenForEvent("healthdelta", function(inst, data)
        if data ~= nil and data.amount ~= nil and data.amount < 0 then
            inst._last_combat_time = GetTime()
            -- 受伤喵：大伤害(>=8)必响，小擦伤 65% 响，0.35 秒内不重复
            local dmg = -data.amount
            local now = GetTime()
            if now >= (inst._meow_hurt_cd or 0) and (dmg >= 8 or math.random() < 0.65) then
                inst._meow_hurt_cd = now + 0.35
                PlayMeow(inst, MEOW_HURT, 0.85)
            end
            if inst._sleeping then
                inst._sleeping = false
                if inst.sg ~= nil and inst.sg:HasStateTag("sleeping") then
                    inst.sg:GoToState("idle")
                end
            end
        end
    end)

    inst._sleep_task = inst:DoPeriodicTask(0.5, function(inst)
        if inst.components == nil or inst.components.health == nil then return end
        if inst._leaving then return end
        if inst._banished then
            if inst.components.follower ~= nil and inst.components.follower:GetLeader() ~= nil then
                inst.components.follower:SetLeader(nil)
            end
            return
        end
        local hp = inst.components.health
        if hp:IsDead() then return end

        local now = GetTime()
        local leader = inst.components.follower ~= nil and inst.components.follower:GetLeader() or nil
        local combat = inst.components.combat

        -- 记录主人是否移动
        if leader ~= nil and leader:IsValid() then
            local lx, ly, lz = leader.Transform:GetWorldPosition()
            if inst._last_leader_pos == nil then
                inst._last_leader_pos = { x = lx, y = ly, z = lz }
            else
                local p = inst._last_leader_pos
                if (lx - p.x) ^ 2 + (lz - p.z) ^ 2 > 0.25 then
                    inst._last_leader_move_time = now
                    p.x, p.y, p.z = lx, ly, lz
                end
            end
        end

        -- 睡觉中
        if inst._sleeping then
            local lx, ly, lz = inst.Transform:GetWorldPosition()
            local too_far = false
            if leader ~= nil and leader:IsValid() then
                local px, py, pz = leader.Transform:GetWorldPosition()
                too_far = (px - lx) ^ 2 + (pz - lz) ^ 2 > WAKE_DIST * WAKE_DIST
            end
            if too_far or (combat ~= nil and combat.target ~= nil) then
                inst._sleeping = false
                if inst.sg ~= nil and inst.sg:HasStateTag("sleeping") then
                    inst.sg:GoToState("idle")
                end
                if too_far and leader ~= nil and leader:IsValid() then
                    if inst.components.locomotor ~= nil then
                        inst.components.locomotor:GoToPoint(leader:GetPosition())
                    end
                end
                return
            end
            -- 回血
            hp:DoDelta(SLEEP_HEAL_RATE * 0.5)
            if hp:GetPercent() >= 1 then
                inst._sleeping = false
                if inst.sg ~= nil and inst.sg:HasStateTag("sleeping") then
                    inst.sg:GoToState("idle")
                end
            end
            return
        end

        -- 判定是否可以睡
        if hp:GetPercent() >= 1 then return end
        if combat ~= nil and combat.target ~= nil then return end
        if inst.components.hunger ~= nil and inst.components.hunger:GetPercent() <= 0 then return end
        if now - inst._last_combat_time < SLEEP_DELAY then return end
        if now - inst._last_leader_move_time < SLEEP_DELAY then return end
        if inst.sg ~= nil and (inst.sg:HasStateTag("busy") or inst.sg:HasStateTag("attack")) then return end

        inst._sleeping = true
        if inst.sg ~= nil then
            inst.sg:GoToState("sleep")
        end
    end)
    -- ===== /petcat_sleep_logic =====


    -- ===== petcat_boat_helpers：船 / 陆地的判定（water_guard 和 stuck_guard 共用）=====
    local function GetPlatformAt(x, z)
        local map = TheWorld ~= nil and TheWorld.Map or nil
        return map ~= nil and map:GetPlatformAtPoint(x, z) or nil
    end

    local function IsOnLand(x, z)
        local map = TheWorld ~= nil and TheWorld.Map or nil
        if map == nil then
            return false
        end
        return map:IsPassableAtPoint(x, 0, z)
            and not map:IsOceanAtPoint(x, 0, z)
            and not map:IsImpassableTileAtPoint(x, 0, z)
            and map:GetPlatformAtPoint(x, z) == nil
    end

    -- 主人上了船、猫还在岸上：跳上同一条船（embarker 会把它挪到登船点）
    local function TryBoardLeaderBoat(inst, leader)
        local embarker = inst.components.embarker
        if embarker == nil or leader == nil or not leader:IsValid() then
            return false
        end
        local lx, ly, lz = leader.Transform:GetWorldPosition()
        local boat = GetPlatformAt(lx, lz)
        if boat == nil or not boat:IsValid() then
            return false
        end
        if inst:GetDistanceSqToInst(boat) > 64 then      -- 8 格内才值得跳
            return false
        end
        local ok = pcall(function()
            embarker:SetEmbarkable(boat)
            embarker:Embark()
        end)
        if ok then
            print("[pet-cat] 猫跟着跳上了主人的船")
        end
        return ok
    end
    -- ===== /petcat_boat_helpers =====


    -- ===== petcat_water_guard：被挤到水上/不可通行处时自己回到主人身边 =====
    inst._water_guard = inst:DoPeriodicTask(2.0, function(inst)
        if inst.components == nil or inst.components.health == nil then return end
        if inst.components.health:IsDead() or inst._leaving or inst._banished then return end
        if inst._fleeing or inst._summoning then return end
        local x, y, z = inst.Transform:GetWorldPosition()
        if GetPlatformAt(x, z) ~= nil then return end      -- 在船上：这是正常站位
        if IsOnLand(x, z) then return end
        local leader = inst.components.follower ~= nil and inst.components.follower:GetLeader() or nil
        if leader == nil or not leader:IsValid() then return end
        local lx, ly, lz = leader.Transform:GetWorldPosition()
        if IsOnLand(lx, lz) then
            inst.Transform:SetPosition(lx, 0, lz)
            if inst.components.locomotor ~= nil then
                inst.components.locomotor:Stop()
            end
        else
            TryBoardLeaderBoat(inst, leader)
        end
    end)
    -- ===== /petcat_water_guard =====


    -- 每秒把生命/饱食同步到 net 变量（HUD 读）
    inst._stat_sync_task = inst:DoPeriodicTask(1.0, function(inst)
        if inst._hp_pct_net ~= nil and inst.components.health ~= nil then
            inst._hp_pct_net:set(math.floor(inst.components.health:GetPercent() * 100))
        end
        if inst._hunger_pct_net ~= nil and inst.components.hunger ~= nil then
            inst._hunger_pct_net:set(math.floor(inst.components.hunger:GetPercent() * 100))
        end
    end)


    -- ===== petcat_stuck_guard：卡住检测（"想走过去、但一直没进展"才算）=====
    -- 为什么不能只用"离主人多远"判断：
    --   * 打架时会站着不动            -> 看 combat.target
    --   * 睡觉 / 吃饭 / 挨打 / 挥爪    -> 看 SG 状态
    --   * 主人在船上、猫在岸上        -> 看脚底下是不是船（该上船，不是卡住）
    --   * 刚停下还没下令              -> 看 locomotor 有没有目的地
    -- 只有「有目的地 + 该动 + 连续 3 秒位移 < 0.15 格」才判定卡住。
    local STUCK_MIN_MOVE_SQ = 0.15 * 0.15
    local STUCK_TRIGGER = 3        -- 连续 3 秒没动 -> 判定卡住，先自救
    -- 自救后 10 秒内又卡住 = 挪一下没用 -> 直接传送到主人身边（前提：主人在陆地）
    local STUCK_IDLE_STATES = { sleep = true, eat = true, refuse = true, attack = true, hit = true }

    inst._stuck_last = nil
    inst._stuck_n = 0
    inst._stuck_task = inst:DoPeriodicTask(1.0, function(inst)
        if inst.components == nil or inst.components.health == nil then return end
        if inst.components.health:IsDead() or inst._leaving or inst._banished
            or inst._fleeing or inst._summoning then
            inst._stuck_n = 0
            inst._stuck_last = nil
            return
        end

        local x, y, z = inst.Transform:GetWorldPosition()
        local last = inst._stuck_last
        inst._stuck_last = { x = x, z = z }

        local follower = inst.components.follower
        local leader = follower ~= nil and follower:GetLeader() or nil
        if leader == nil or not leader:IsValid() then
            inst._stuck_n = 0
            return
        end

        local sg = inst.sg
        local state_name = sg ~= nil and sg.currentstate ~= nil and sg.currentstate.name or nil
        if (state_name ~= nil and STUCK_IDLE_STATES[state_name])
            or (sg ~= nil and sg:HasStateTag("busy")) then
            inst._stuck_n = 0
            return
        end

        local combat = inst.components.combat
        if combat ~= nil and combat.target ~= nil
            and inst:GetDistanceSqToInst(combat.target) <= 36 then
            inst._stuck_n = 0          -- 正打得起劲（或正要出手）
            return
        end

        if inst:GetDistanceSqToInst(leader) <= 9 then
            inst._stuck_n = 0          -- 已经在主人 3 格内
            return
        end

        local lx, ly, lz = leader.Transform:GetWorldPosition()
        local on_boat = GetPlatformAt(x, z) ~= nil
        local leader_on_boat = GetPlatformAt(lx, lz) ~= nil
        if not on_boat and (leader_on_boat or not IsOnLand(lx, lz)) then
            inst._stuck_n = 0          -- 主人在船上/海上：该做的是等船或上船
            TryBoardLeaderBoat(inst, leader)
            return
        end

        local loco = inst.components.locomotor
        if loco == nil or not loco:HasDestination() then
            inst._stuck_n = 0          -- 没在寻路（follow_task 会在需要时下令）
            return
        end

        if last ~= nil and (x - last.x) ^ 2 + (z - last.z) ^ 2 >= STUCK_MIN_MOVE_SQ then
            inst._stuck_n = 0          -- 动过了
            return
        end

        inst._stuck_n = (inst._stuck_n or 0) + 1
        if inst._stuck_n == STUCK_TRIGGER then
            -- 先试着自救；如果刚试过（10 秒内）又卡住，说明挪一下没用 -> 直接回主人身边
            local now = GetTime()
            local recent_try = (now - (inst._stuck_try_time or -100)) < 10
            inst._stuck_try_time = now

            if recent_try and IsOnLand(lx, lz) then
                local offset = FindWalkableOffset(Vector3(lx, 0, lz), math.random() * 2 * math.pi, 3, 8, true)
                if offset ~= nil then
                    inst.Transform:SetPosition(lx + offset.x, 0, lz + offset.z)
                    print("[pet-cat] 猫卡住太久，已传送到主人身边")
                end
            elseif IsOnLand(x, z) then
                -- 清掉旧路径，原地找一块能站的地方迈出去（夹在树/火堆/墙缝里最有效）
                loco:Stop()
                local offset = FindWalkableOffset(Vector3(x, 0, z), math.random() * 2 * math.pi, 1.5, 8, true)
                if offset ~= nil then
                    inst.Transform:SetPosition(x + offset.x, 0, z + offset.z)
                    print("[pet-cat] 猫卡住了，先自己挪出来（1.5 格）")
                end
            elseif IsOnLand(lx, lz) then
                local offset = FindWalkableOffset(Vector3(lx, 0, lz), math.random() * 2 * math.pi, 3, 8, true)
                if offset ~= nil then
                    inst.Transform:SetPosition(lx + offset.x, 0, lz + offset.z)
                    print("[pet-cat] 猫卡在不可通行的地方，已传送到主人身边")
                end
            else
                print("[pet-cat] 猫卡住了，但主人不在陆地，跳过传送")
            end
        end
    end)
    -- ===== /petcat_stuck_guard =====


    -- ===== petcat_follow_task：直接驱动跟随（行为树的 Follow 实测没生效）=====
    -- 停靠点相对主人的偏移（PARK_DX 是"画面下方"方向，见下面 _follow_task 的注释）
    local PARK_DX, PARK_DZ = 0.55, 0
    inst._follow_task = inst:DoPeriodicTask(0.5, function(inst)
        if inst.components == nil or inst.components.health == nil then return end
        if inst.components.health:IsDead() then return end
        if inst._banished or inst._leaving or inst._summoning or inst._fleeing then return end
        if inst._hugging then return end   -- 撒娇中不要抢 locomotor
        local combat = inst.components.combat
        if combat ~= nil and combat.target ~= nil then return end   -- 战斗中交给战斗逻辑
        local follower = inst.components.follower
        local leader = follower ~= nil and follower:GetLeader() or nil
        if leader == nil or not leader:IsValid() then return end
        local loco = inst.components.locomotor
        if loco == nil then return end
        -- 站位稍微偏「画面下方」半格（世界 +x）：
        -- DST 的世界实体是按 z 排深度的，猫和主人同深度时会输给主人（被挡住一部分），
        -- 让它默认停在主人身前一点，既不会糊在主人身上，遮挡顺序也稳定。
        local lx, ly, lz = leader.Transform:GetWorldPosition()
        local px, py, pz = inst.Transform:GetWorldPosition()
        local tx, tz = lx + PARK_DX, lz + PARK_DZ
        local d2 = (px - tx) ^ 2 + (pz - tz) ^ 2
        if d2 > 16 then                       -- 超过 4 格才跟
            -- 关键：已有目的地就不要反复下令（反复 GoToPoint 会重算路径 -> 抖/闪）
            if not loco:HasDestination() then
                loco:GoToPoint(Vector3(tx, 0, tz))
            end
        elseif d2 < 4 then                    -- 2 格内停住，避免贴脸抽搐
            if loco:HasDestination() then
                loco:Stop()
            end
        end
    end)
    -- ===== /petcat_follow_task =====


    -- ===== petcat_tailhug：主人站着不动 → 猫跑过来用尾巴卷腿撒娇 =====
    -- 设计见 docs/pet-cat-tailhug-plan.md
    -- 三条新动画（tailhug_pre / tailhug_loop / tailhug_pst）还没画，所以先关掉；
    -- char_full.json 加好这三条、重新打包 petcat_day/night.zip 之后，把 true 打开即可。
    local TAILHUG_ANIM_READY = true   -- 先用现成 idle 帧（坐姿）上线，尾巴钩美术后补
    local HUG_STILL_TIME = 8         -- 主人静止多少秒后想撒娇
    local HUG_STILL_EPS = 0.35       -- 0.5 s 内位移小于这个算"没动"
    local HUG_NEAR_DIST = 1.2        -- 走到这么近就直接抱住
    local HUG_MAX_DIST = 12          -- 太远就不专程跑过来了
    local HUG_COOLDOWN = 20          -- 两次撒娇之间的间隔

    if TAILHUG_ANIM_READY then
        inst._hug_still = 0
        inst._hug_last_pos = nil
        inst._hug_cd_until = 0

        inst._hug_task = inst:DoPeriodicTask(0.5, function(inst)
            if inst.components == nil or inst.components.health == nil then return end
            if inst.components.health:IsDead() then return end
            if inst._banished or inst._leaving or inst._summoning or inst._fleeing then return end
            local follower = inst.components.follower
            local leader = follower ~= nil and follower:GetLeader() or nil
            if leader == nil or not leader:IsValid() or leader:HasTag("playerghost") then return end

            -- 静止检测：只看主人自己的位移
            local lx, _, lz = leader.Transform:GetWorldPosition()
            local last = inst._hug_last_pos
            inst._hug_last_pos = { x = lx, z = lz }
            if last == nil then return end
            if (lx - last.x) ^ 2 + (lz - last.z) ^ 2 > HUG_STILL_EPS * HUG_STILL_EPS then
                inst._hug_still = 0
                if inst._hugging and inst.sg ~= nil then
                    inst.sg:GoToState("hug_pst")
                end
                return
            end
            inst._hug_still = (inst._hug_still or 0) + 0.5

            if inst._hugging then return end
            if inst._hug_still < HUG_STILL_TIME then return end
            if GetTime() < (inst._hug_cd_until or 0) then return end

            local combat = inst.components.combat
            if combat ~= nil and combat.target ~= nil then return end
            if inst.sg ~= nil and inst.sg:HasStateTag("busy") then return end   -- 睡觉/进食/攻击中让路
            local d2 = inst:GetDistanceSqToInst(leader)
            if d2 > HUG_MAX_DIST * HUG_MAX_DIST then return end

            local loco = inst.components.locomotor
            if loco == nil then return end
            if d2 > HUG_NEAR_DIST * HUG_NEAR_DIST then
                -- 走到主人脚前（+x 是画面下方，深度上压在主人之前）
                if not loco:HasDestination() then
                    loco:GoToPoint(Vector3(lx + 0.55, 0, lz))
                end
                return
            end
            if loco:HasDestination() then
                loco:Stop()
            end
            inst._hug_cd_until = GetTime() + HUG_COOLDOWN
            inst.sg:GoToState("hug")
        end)
    end
    -- ===== /petcat_tailhug =====


    -- ===== petcat_autotest：游戏内自测（零输入，结果写日志）=====
    -- 测三件事：真实移动速度、闪烁(位置跳变/可见性翻转)、跟随是否生效
    if PETCAT_AUTOTEST then
        local AT = { t0 = GetTime() }
        inst._at = AT
        AT.t0 = GetTime()

        local function p(msg) print("[autotest] " .. msg) end
        p("启动，开始采样")

        inst._at_task = inst:DoPeriodicTask(0.1, function(inst)
            local a = inst._at
            if a == nil or a.done then return end
            local x, y, z = inst.Transform:GetWorldPosition()
            local now = GetTime()

            if a.last ~= nil then
                local dt = now - a.last.t
                local dx, dz = x - a.last.x, z - a.last.z
                local d = math.sqrt(dx * dx + dz * dz)
                if dt > 0.001 then
                    local sp = d / dt
                    if sp > (a.maxspeed or 0) then a.maxspeed = sp end
                    -- 瞬移判定：单次采样位移 > 3 格
                    if d > 3 then
                        a.jumps = (a.jumps or 0) + 1
                        if (a.jumps or 0) <= 5 then
                            p(string.format("位置跳变 %.2f 格 (dt=%.2f)", d, dt))
                        end
                    end
                end
            end
            a.last = { x = x, z = z, t = now }

            -- 可见性翻转
            local vis = true
            pcall(function() vis = inst.entity:IsVisible() end)
            if a.last_vis ~= nil and vis ~= a.last_vis then
                a.vis_flips = (a.vis_flips or 0) + 1
            end
            a.last_vis = vis

            local el = now - a.t0

            -- 8 秒：把主人挪开 15 格，测跟随
            if a.follow_phase == nil and el >= 8 then
                a.follow_phase = "start"
                local leader = inst.components.follower ~= nil and inst.components.follower:GetLeader() or nil
                if leader ~= nil and leader:IsValid() then
                    local lx, ly, lz = leader.Transform:GetWorldPosition()
                    local ang = math.random() * 2 * math.pi
                    local tx, tz = lx + math.cos(ang) * 15, lz + math.sin(ang) * 15
                    a.player_from = { x = lx, z = lz }
                    a.player_to = { x = tx, z = tz }
                    leader.Transform:SetPosition(tx, 0, tz)
                    a.dist_before = math.sqrt((x - tx) ^ 2 + (z - tz) ^ 2)
                    p(string.format("跟随测试：主人瞬移到 15 格外，猫距主人 %.1f 格", a.dist_before))
                else
                    p("跟随测试：没有主人，跳过")
                end
            end

            -- 12 秒：跟随结果
            if a.follow_phase == "start" and el >= 12 then
                a.follow_phase = "done"
                local leader = inst.components.follower ~= nil and inst.components.follower:GetLeader() or nil
                if leader ~= nil and leader:IsValid() then
                    local lx, ly, lz = leader.Transform:GetWorldPosition()
                    local d2 = math.sqrt((x - lx) ^ 2 + (z - lz) ^ 2)
                    local moved = (a.dist_before or 0) - d2
                    p(string.format("跟随结果：猫距主人 %.1f 格（缩短了 %.1f 格）→ %s",
                        d2, moved, moved > 3 and "PASS" or "FAIL"))
                end
            end

            -- 16 秒：总报告
            if el >= 16 and not a.done then
                a.done = true
                local maxsp = a.maxspeed or 0
                p(string.format("总报告：最高速度 %.1f 格/秒（合理 4~8）→ %s",
                    maxsp, (maxsp <= 9 and maxsp >= 0.1) and "PASS" or "FAIL"))
                p(string.format("总报告：位置跳变 %d 次（0~1 合理）→ %s",
                    a.jumps or 0, (a.jumps or 0) <= 1 and "PASS" or "FAIL"))
                p(string.format("总报告：可见性翻转 %d 次（0~2 合理）→ %s",
                    a.vis_flips or 0, (a.vis_flips or 0) <= 2 and "PASS" or "FAIL"))
                local sg = "?"
                pcall(function() sg = inst.sg ~= nil and inst.sg.currentstate ~= nil and inst.sg.currentstate.name or "?" end)
                p("当前状态机: " .. tostring(sg))
                p("自测结束")
            end
        end)
    end
    -- ===== /petcat_autotest =====

    return inst
end


return Prefab("petcat", fn, ASSETS, PREFABS)
