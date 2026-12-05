-- 猫咪伙伴：状态机
--
-- 只做最必要的状态：idle / walk_start / walk / walk_stop / attack / hit / death
-- 动画全部来自原版 anim/catcoon_basic.zip（bank = "catcoon"）：
--   idle_loop / walk_pre / walk_loop / walk_pst / atk / hit / death（冻结、电击用 CommonStates 默认动画）
--
-- 对照源码：stategraphs/SGcatcoon.lua（这里删掉了睡觉、打毛球、回家等野猫专属状态）

require("stategraphs/commonstates")

local actionhandlers = {}

local events =
{
    CommonHandlers.OnAttacked(),
    CommonHandlers.OnDeath(),
    CommonHandlers.OnFreeze(),
    CommonHandlers.OnElectrocute(),

    -- 不做 "run" 状态：OnLocomote(can_run = false, can_walk = true)
    CommonHandlers.OnLocomote(false, true),

    EventHandler("doattack", function(inst, data)
        if inst.components.health ~= nil
            and not inst.components.health:IsDead()
            and not inst.sg:HasStateTag("busy")
            and data ~= nil
            and data.target ~= nil
        then
            inst.sg:GoToState("attack", data.target)
        end
    end),
}

local states = {}

CommonStates.AddIdle(states)
CommonStates.AddWalkStates(states)

-- 不传 anims：使用 CommonStates 的默认动画名（attack="atk" / hit="hit" / death="death"），
-- 与 SGcatcoon 的做法一致——原版野猫的 bank 里就是这几个名字。
-- 如果以后换成自己的 bank，再在这里用 { attack = "xxx", hit = "xxx", death = "xxx" } 覆盖。
CommonStates.AddCombatStates(states,
    {
        deathtimeline =
        {
            TimeEvent(1 * FRAMES, function(inst)
                inst.SoundEmitter:PlaySound("dontstarve_DLC001/creatures/catcoon/death")
            end),
        },
    })

--------------------------------------------------------------------------
-- 攻击状态：自己写一份，替换掉 CommonStates 的默认版
--   默认版有两个问题（实机验证过）：
--     1) 伤害由 timeline 固定帧触发，而我们的 atk 只有 3 帧 ——
--        排在第 1 帧结算时爪子还没抬起来，看起来"动画没打到人，血却掉了"；
--     2) onenter 不转身，猫可能背对着目标挥爪。
--   现在：先转身 -> 播 atk -> 到动画 55% 处（爪子拍到目标的那一帧附近）结算伤害。
--------------------------------------------------------------------------
local ATTACK_HIT_FRAC = 0.55

local petcat_attack = State{
    name = "attack",
    tags = { "attack", "busy" },

    onenter = function(inst, target)
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:StopMoving()
        end
        inst.AnimState:PlayAnimation("atk")
        if inst.components.combat ~= nil then
            inst.components.combat:StartAttack()
        end
        if inst.SoundEmitter ~= nil then
            inst.SoundEmitter:PlaySound("dontstarve_DLC001/creatures/catcoon/swipe")
        end

        if target ~= nil and target:IsValid() then
            inst:FacePoint(target:GetPosition())
            inst.sg.statemem.target = target
        end

        local len = inst.AnimState:GetCurrentAnimationLength()
        inst.sg.statemem.hit_at = GetTime() + math.max((len or 0.25) * ATTACK_HIT_FRAC, 1 / 30)
        inst.sg.statemem.did_hit = false
    end,

    onupdate = function(inst)
        if inst.sg.statemem.did_hit or inst.components.combat == nil then
            return
        end
        if GetTime() < (inst.sg.statemem.hit_at or math.huge) then
            return
        end
        inst.sg.statemem.did_hit = true

        local t = inst.sg.statemem.target
        if t ~= nil and t:IsValid() then
            inst:FacePoint(t:GetPosition())
        end
        inst.components.combat:DoAttack(t)
        inst._last_attack_time = GetTime()
        if GetTime() - (inst._last_atk_log or -10) > 2 then
            inst._last_atk_log = GetTime()
            print("[test] DoAttack target=" .. tostring(t))
        end
    end,

    events =
    {
        EventHandler("animover", function(inst)
            if inst.AnimState:AnimDone() then
                inst.sg:GoToState("idle")
            end
        end),
    },
}

-- 替换 CommonStates 插进 states 数组的那个 attack
for i, s in ipairs(states) do
    if s.name == "attack" then
        states[i] = petcat_attack
    end
end

-- 进食 / 拒绝进食：播完动画回 idle
states["eat"] = State{
    name = "eat",
    tags = { "busy", "eating" },
    onenter = function(inst)
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:Stop()
        end
        inst.AnimState:PlayAnimation("eat")
    end,
    events = {
        EventHandler("animover", function(inst)
            if inst.AnimState:AnimDone() then
                inst.sg:GoToState("idle")
            end
        end),
    },
}

states["refuse"] = State{
    name = "refuse",
    tags = { "busy" },
    onenter = function(inst)
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:Stop()
        end
        inst.AnimState:PlayAnimation("refuse")
    end,
    events = {
        EventHandler("animover", function(inst)
            if inst.AnimState:AnimDone() then
                inst.sg:GoToState("idle")
            end
        end),
    },
}

-- 睡觉：循环播 sleep，靠外部事件唤醒
states["sleep"] = State{
    name = "sleep",
    tags = { "busy", "sleeping" },
    onenter = function(inst)
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:Stop()
        end
        inst.AnimState:PlayAnimation("sleep", true)
    end,
    events = {
        EventHandler("animover", function(inst)
            if inst.AnimState:AnimDone() then
                inst.AnimState:PlayAnimation("sleep", true)
            end
        end),
    },
}

--------------------------------------------------------------------------
-- 撒娇：尾巴卷住主人
--   美术还没做（tailhug_pre / tailhug_loop / tailhug_pst 三条新动画），
--   所以这两个状态暂时不会被触发（prefab 里 TAILHUG_ANIM_READY = false）。
--   设计见 docs/pet-cat-tailhug-plan.md
--------------------------------------------------------------------------
local HUG_EXIT_DIST = 1.2   -- 主人从"抱住的站位"挪开这么远就松开
local HUG_MAX_TIME = 45     -- 单次撒娇最长持续时间

local function HugLeader(inst)
    local follower = inst.components.follower
    return follower ~= nil and follower:GetLeader() or nil
end

local petcat_hug = State{
    name = "hug",
    tags = { "busy", "hugging" },

    onenter = function(inst)
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:Stop()
        end
        local leader = HugLeader(inst)
        if leader ~= nil and leader:IsValid() then
            inst:FacePoint(leader:GetPosition())
            local lx, _, lz = leader.Transform:GetWorldPosition()
            inst.sg.statemem.start_x = lx
            inst.sg.statemem.start_z = lz
        end
        local now = GetTime()
        inst.sg.statemem.phase = "loop"
        inst.sg.statemem.stop_at = now + HUG_MAX_TIME
        inst.sg.statemem.phase = "pre"
        inst.sg.statemem.loop_at = now + 0.35
        inst.sg.statemem.phase = "pre"
        inst.sg.statemem.loop_at = now + 0.35
        inst.AnimState:PlayAnimation("tailhug_pre")
        inst._hugging = true
    end,

    onupdate = function(inst)
        local now = GetTime()
        local sm = inst.sg.statemem
        local leader = HugLeader(inst)
        local stop = (leader == nil or not leader:IsValid())
        if not stop and sm.start_x ~= nil then
            local lx, _, lz = leader.Transform:GetWorldPosition()
            stop = (lx - sm.start_x) ^ 2 + (lz - sm.start_z) ^ 2 > HUG_EXIT_DIST ^ 2
        end
        local combat = inst.components.combat
        if combat ~= nil and combat.target ~= nil then
            stop = true
        end
        if stop or now > (sm.stop_at or math.huge) then
            inst.sg:GoToState("hug_pst")
            return
        end
        if sm.phase == "pre" and now >= (sm.loop_at or 0) then
            sm.phase = "loop"
            inst.AnimState:PlayAnimation("tailhug_loop", true)
        end
    end,

    onexit = function(inst)
        inst._hugging = false
    end,
}

local petcat_hug_pst = State{
    name = "hug_pst",
    tags = { "busy" },
    onenter = function(inst)
        if inst.components.locomotor ~= nil then
            inst.components.locomotor:Stop()
        end
        inst.AnimState:PlayAnimation("tailhug_pst")
    end,
    events = {
        EventHandler("animover", function(inst)
            if inst.AnimState:AnimDone() then
                inst.sg:GoToState("idle")
            end
        end),
    },
}

states["hug"] = petcat_hug
states["hug_pst"] = petcat_hug_pst

CommonStates.AddFrozenStates(states)
CommonStates.AddElectrocuteStates(states)
CommonStates.AddInitState(states, "idle")

return StateGraph("petcat", states, events, "init", actionhandlers)
