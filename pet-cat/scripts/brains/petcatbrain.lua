-- 猫咪伙伴：行为树
--
-- 优先级：
--   1. 有战斗目标但还不能出手（CD 中）-> 在目标周围游走（猪人那种"绕圈等 CD"）
--   2. 有战斗目标 -> 追着打
--   3. 主人在附近（<=4 格）-> 站着不动，方便喂食/互动
--   4. 跟主人
--   5. 主人附近自己溜达（半径小、间隔长，避免看起来像在"躲人"）
--
-- 对照源码：brains/catcoonbrain.lua、brains/abigailbrain.lua

require("behaviours/chaseandattack")
require("behaviours/follow")
require("behaviours/wander")
require("behaviours/standstill")

local MIN_FOLLOW_DIST    = 2
local TARGET_FOLLOW_DIST = 3
local MAX_FOLLOW_DIST    = 8 -- 再远 Follow 会催它跑；真正的「瞬移追人」由 follower 组件负责

local MAX_WANDER_DIST = 4
local WANDER_TIMING = { minwaittime = 6, randwaittime = 6 }

local KITE_RADIUS = 4           -- 等 CD 时绕着目标转的半径
local KITE_TIMING = { minwaittime = 0.4, randwaittime = 0.8 }

local STAY_NEAR_LEADER_DIST = 2.5 -- 主人在这个距离内就站住不动

local PetCatBrain = Class(Brain, function(self, inst)
    Brain._ctor(self, inst)
end)

local function GetLeader(inst)
    local follower = inst.components.follower
    return follower ~= nil and follower:GetLeader() or nil
end

local function GetHangoutPos(inst)
    local leader = GetLeader(inst)
    return leader ~= nil and leader:GetPosition() or nil
end

local function GetCombatTarget(inst)
    local combat = inst.components.combat
    local target = combat ~= nil and combat.target or nil
    return target ~= nil and target:IsValid() and target or nil
end

-- Wander 的位置函数必须返回坐标（Vector3），不能返回实体
local function GetCombatTargetPos(inst)
    local target = GetCombatTarget(inst)
    return target ~= nil and target:GetPosition() or nil
end

-- 刚打完、还在冷却，并且离目标不远 -> 绕着走位等 CD
local function OnCooldown(inst)
    local target = GetCombatTarget(inst)
    if target == nil then
        return false
    end
    local combat = inst.components.combat
    local period = combat ~= nil and combat.attackperiod or 2
    local last = inst._last_attack_time or -100
    local cooling = (GetTime() - last) < period * 0.9
    local close = inst:GetDistanceSqToInst(target) < 36
    return cooling and close
end

-- 主人在附近 -> 站住（否则喂食时它会自己走开）
local function LeaderIsClose(inst)
    local leader = GetLeader(inst)
    if leader == nil or not leader:IsValid() then
        return false
    end
    return inst:GetDistanceSqToInst(leader) <= STAY_NEAR_LEADER_DIST * STAY_NEAR_LEADER_DIST
end

function PetCatBrain:OnStart()
    local inst = self.inst

    -- 只保留战斗：追打由 ChaseAndAttack 负责。
    -- 跟随/闲逛由 prefab 里的 _follow_task 统一驱动，
    -- 两套同时控 locomotor 会互相抢目的地 -> 走路抖、闪烁。
    local root = PriorityNode(
    {
        ChaseAndAttack(inst, 10, 25, nil, nil, true),
    }, .1)

    self.bt = BT(inst, root)
end

return PetCatBrain
