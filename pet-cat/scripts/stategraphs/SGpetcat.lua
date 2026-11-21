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
        attacktimeline =
        {
            -- 注意：我们的 atk 动画只有 3 帧（12fps ≈ 0.25s），
            -- 事件必须发生在动画结束之前，否则 DoAttack 永远不会触发（猫"不攻击"的 bug 就来自这里）。
            TimeEvent(0, function(inst)
                inst.SoundEmitter:PlaySound("dontstarve_DLC001/creatures/catcoon/swipe")
            end),
            -- 参考猪人：在动画内固定帧结算伤害（我们的 atk 只有 3 帧，取第 1 帧最稳）
            TimeEvent(1 * FRAMES, function(inst)
                if inst.components ~= nil and inst.components.combat ~= nil then
                    local t = inst.sg ~= nil and inst.sg.statemem ~= nil and inst.sg.statemem.target or nil
                    inst.components.combat:DoAttack(t)
                    inst._last_attack_time = GetTime()
                    if GetTime() - (inst._last_atk_log or -10) > 2 then
                        inst._last_atk_log = GetTime()
                        print("[test] DoAttack target=" .. tostring(t))
                    end   -- 供行为树判断"刚打完，需要等 CD"
                end
            end),

        },
        deathtimeline =
        {
            TimeEvent(1 * FRAMES, function(inst)
                inst.SoundEmitter:PlaySound("dontstarve_DLC001/creatures/catcoon/death")
            end),
        },
    })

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

CommonStates.AddFrozenStates(states)
CommonStates.AddElectrocuteStates(states)
CommonStates.AddInitState(states, "idle")

return StateGraph("petcat", states, events, "init", actionhandlers)
