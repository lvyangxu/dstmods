--
-- 猫项圈（petcat_token）：召唤 / 解散猫咪的道具
--
-- 设计参考原版「眼骨 chester_eyebone」：
--   * 物品在谁背包里，谁就是猫的主人
--   * 丢地上 -> 猫自己离开（跑到视野外）
--   * 捡起来 -> 猫从视野外跑向主人
--
-- 美术：自家「猫项圈」——images/inventoryimages/petcat_token.*（64x64 图标）
--       + anim/petcat_token.zip（地面小模型，单帧）

local assets =
{
    Asset("ANIM", "anim/petcat_token.zip"),
    Asset("INV_IMAGE", "petcat_token"),
}

local SPAWN_DIST = 6    -- 就近出现（长距离跑动不可靠，容易丢/瞬移）          -- 从多远的地方跑过来
local BANISH_DIST = 40         -- 丢地上后跑到多远

-- 在 (x,z) 周围 ring 半径处找一块真正的陆地（不能是海/虚空/不可通行）
local function FindLandNear(x, z, ring)
    local map = TheWorld ~= nil and TheWorld.Map or nil
    if map == nil then
        return nil
    end
    for _ = 1, 24 do
        local ang = math.random() * 2 * math.pi
        local d = ring * (0.55 + math.random() * 0.45)
        local px, pz = x + math.cos(ang) * d, z + math.sin(ang) * d
        if map:IsPassableAtPoint(px, 0, pz)
            and not map:IsOceanAtPoint(px, 0, pz)
            and not map:IsImpassableTileAtPoint(px, 0, pz) then
            return px, pz
        end
    end
    return nil
end

local function GetCatOf(owner)
    if owner == nil or not owner:IsValid() then
        return nil
    end
    local cats = {}
    local x, y, z = owner.Transform:GetWorldPosition()
    for _, v in ipairs(TheSim:FindEntities(x, y, z, 60, { "petcat" })) do
        if v.components.follower ~= nil and v.components.follower:GetLeader() == owner then
            table.insert(cats, v)
        end
    end
    return cats[1]
end

local function GetAnyCat(x, z, radius)
    local px, pz, r = x or 0, z or 0, radius or 400
    for _, v in ipairs(TheSim:FindEntities(px, 0, pz, r, { "petcat" })) do
        return v
    end
    return nil
end

-- 找到项圈绑定的猫（读档后 _owner 会丢，用背包持有者兜底）
local function GetBoundCat(inst)
    local owner = inst._owner
    if owner == nil or not owner:IsValid() then
        local item = inst.components.inventoryitem
        owner = item ~= nil and item.owner or nil
    end
    if owner == nil or not owner:IsValid() then
        return nil
    end
    return GetCatOf(owner) or GetAnyCat()
end

local function StatusText(inst)
    local cat = GetCatOf(inst._owner) or GetAnyCat()
    if cat == nil then
        return "猫不在附近"
    end
    local hp = cat.components.health ~= nil and math.floor(cat.components.health:GetPercent() * 100) or 0
    local hunger = cat.components.hunger ~= nil and math.floor(cat.components.hunger:GetPercent() * 100) or 0
    return string.format("生命 %d%% ／ 饱食 %d%%", hp, hunger)
end

--------------------------------------------------------------------------
-- 捡起：认主 + 从视野外跑过来
--------------------------------------------------------------------------

-- 让猫"走"到目标点：用 locomotor 真正走路（有走路动画、速度受控）
--   ⚠ 不要用 Transform:SetPosition 逐帧插值 —— 那会和 locomotor 打架，
--     表现为"过快 + 闪烁"（两个位置源每帧互相抢）。
local function WalkTo(cat, tx, tz, ondone, timeout, speed_mult)
    if cat == nil or not cat:IsValid() then
        return
    end
    local loco = cat.components.locomotor
    if loco == nil then
        cat.Transform:SetPosition(tx, 0, tz)
        if ondone ~= nil then ondone(cat) end
        return
    end

    local done = false
    local task
    local waited = 0
    local interval = 0.2
    local limit = timeout or 8.0

    cat._fleeing = true
    if speed_mult ~= nil then
        pcall(function() loco:SetExternalSpeedMultiplier(cat, "petcat_flee", speed_mult) end)
    end
    loco:GoToPoint(Vector3(tx, 0, tz))

    task = cat:DoPeriodicTask(interval, function(inst)
        if done or inst == nil or not inst:IsValid() then
            if task ~= nil then task:Cancel() end
            return
        end
        waited = waited + interval
        local x, y, z = inst.Transform:GetWorldPosition()
        local d2 = (x - tx) ^ 2 + (z - tz) ^ 2

        if d2 <= 4 or waited >= limit then
            done = true
            inst._fleeing = false
            pcall(function() loco:Stop() end)
            if speed_mult ~= nil then
                pcall(function() loco:RemoveExternalSpeedMultiplier(inst, "petcat_flee") end)
            end
            if task ~= nil then task:Cancel() end
            if ondone ~= nil then ondone(inst) end
            return
        end
        -- 路被挡掉/走完但没到：重新下令（大地图寻路会自己绕）
        if not loco:HasDestination() then
            loco:GoToPoint(Vector3(tx, 0, tz))
        end
    end)
end

local function Summon(inst, owner)
    if owner == nil or not owner:IsValid() or TheWorld == nil or not TheWorld.ismastersim then
        return
    end
    inst._owner = owner

    local cat = GetCatOf(owner)

    -- 优先复用"被遣散"的那只猫（丢到地上时它只是 _banished，并没有消失）
    if cat == nil then
        local ox, oy, oz = owner.Transform:GetWorldPosition()
        local stray = GetAnyCat(ox, oz, 60) or GetAnyCat(ox, oz, 400)
        if stray ~= nil then
            cat = stray
            cat._banished = false
            cat:Show()
            cat._leaving = false
            if cat.components.follower ~= nil then
                cat.components.follower:SetLeader(owner)
            end
            if owner.components.petleash ~= nil and cat.components.follower ~= nil
                and cat.components.follower:GetLeader() ~= owner then
                owner.components.petleash:SetMaxPetsForPrefab("petcat", 1)
                owner.components.petleash:AttachPet(cat)
            end
            print("[pet-cat] 召回被遣散的猫")
        end
    end

    -- 实在没有才生成新的
    if cat == nil then
        cat = SpawnPrefab("petcat")
        if cat ~= nil and owner.components.petleash ~= nil then
            owner.components.petleash:SetMaxPetsForPrefab("petcat", 1)
            if not owner.components.petleash:AttachPet(cat) then
                -- 宠物位被占：直接设主人也能工作
                if cat.components.follower ~= nil then
                    cat.components.follower:SetLeader(owner)
                end
            end
        end
        if cat ~= nil then
            print("[pet-cat] 生成新的猫")
        end
    end
    if cat == nil then
        return
    end

    cat._banished = false
    cat:Show()
    -- 跑动期间先不设主人：否则 follower/petleash 会把它直接吸到主人身边（看起来就是瞬移）
    if cat.components.follower ~= nil then
        cat.components.follower:SetLeader(nil)
    end

    -- 从视野外的随机方向冲过来（必须是陆地，否则会掉到海里原地踏步）
    local x, y, z = owner.Transform:GetWorldPosition()
    local sx, sz = FindLandNear(x, z, SPAWN_DIST)
    if sx == nil then
        sx, sz = FindLandNear(x, z, 6)
    end
    if sx == nil then
        sx, sz = x, z      -- 实在找不到就贴着主人出现
    end
    cat:Show()

    local function finish_summon(c)
        if c == nil or not c:IsValid() then
            return
        end
        c._summoning = false
        if c.components.follower ~= nil then
            c.components.follower:SetLeader(owner)
        end
    end

    -- 已经很近就不用"从屏幕外跑进来"，直接认主
    if cat:GetDistanceSqToInst(owner) <= 400 then
        finish_summon(cat)
    else
        cat._summoning = true
        cat.Transform:SetPosition(sx, 0, sz)
        WalkTo(cat, x + 2.5, z + 2.5, finish_summon, 6.0)
        -- 兜底：万一周期任务被打断，也不至于永远没主人
        cat:DoTaskInTime(8.0, finish_summon)
    end
    if cat.components.talker ~= nil then
        cat.components.talker:Say("喵！主人！")
    end

    -- 项圈留在背包里；丢到地上才会让猫离开
end

--------------------------------------------------------------------------
-- 丢弃：猫跑出视野
--------------------------------------------------------------------------
local function BanishNow(inst)
    if inst._consumed then
        return
    end
    local cat = GetCatOf(inst._owner) or GetAnyCat()
    inst._owner = nil
    if cat == nil then
        return
    end
    cat._banished = true
    cat._sleeping = false
    if cat.components.combat ~= nil then
        cat.components.combat:SetTarget(nil)
    end
    if cat.components.follower ~= nil then
        cat.components.follower:SetLeader(nil)
    end
    local x, y, z = cat.Transform:GetWorldPosition()
    local bx, bz = FindLandNear(x, z, BANISH_DIST)
    if bx ~= nil then
        -- 跑到远处：临时加速 2.5 倍（看起来是跑开），到点再隐藏
        WalkTo(cat, bx, bz, function(c)
            c:Hide()
        end, 5.0, 2.5)
    else
        cat:Hide()
    end
    if cat.components.talker ~= nil then
        cat.components.talker:Say("喵……那我先走了。")
    end
end

-- 拖到别的格子/容器、或举在半空中，都会触发 ondropped；
-- 所以延迟 1.2 秒确认：期间若又回到背包（owner 有值）就取消。
local function Banish(inst)
    inst._drop_gen = (inst._drop_gen or 0) + 1
    local gen = inst._drop_gen
    inst:DoTaskInTime(1.2, function(inst)
        if inst == nil or not inst:IsValid() then
            return
        end
        if gen ~= inst._drop_gen then
            return          -- 期间被重新拿起过
        end
        local item = inst.components ~= nil and inst.components.inventoryitem or nil
        if item ~= nil and item.owner ~= nil then
            return          -- 还在背包/容器里
        end
        BanishNow(inst)
    end)
end


local function fn()
    local inst = CreateEntity()

    inst:AddTag("petcat_token")

    inst.entity:AddTransform()
    inst.entity:AddAnimState()
    inst.entity:AddNetwork()

    MakeInventoryPhysics(inst)

    inst.AnimState:SetBank("petcat_token")
    inst.AnimState:SetBuild("petcat_token")
    inst.AnimState:PlayAnimation("idle_loop", true)

    -- 背包里显示猫的状态：名字上带数值（net 变量同步到客户端）
    --   血量：这里直接显示；饱食度：物品槽右下角的百分比（finiteuses）也在显示，
    --   但那个数字太小、有时会被物品图标压住，所以名字里再写一遍，保证一定看得见。
    inst._hp_pct = net_byte(inst.GUID, "petcat_token.hp", "petcatpctdirty")
    inst._hunger_pct = net_byte(inst.GUID, "petcat_token.hunger", "petcatpctdirty")
    inst.displaynamefn = function(inst)
        return string.format("猫项圈（生命%d%% ／ 饱食%d%%）",
            inst._hp_pct:value(), inst._hunger_pct:value())
    end

    inst.entity:SetPristine()

    if not TheWorld.ismastersim then
        return inst
    end

    inst:AddComponent("inspectable")
    inst:AddComponent("inventoryitem")
    -- 自定义图集：必须同时指定 atlasname + imagename，
    -- 只调 ChangeImageName 会继续去原版 inventoryimages 里找（找不到 → 图标空白）
    -- 用原版的 finiteuses 让物品槽显示一个百分比（我们把它当作"猫的饱食度"）
    inst:AddComponent("finiteuses")
    inst.components.finiteuses:SetMaxUses(100)
    inst.components.finiteuses:SetPercent(1)

    inst.components.inventoryitem.atlasname = "images/inventoryimages/petcat_token.xml"
    inst.components.inventoryitem.imagename = "petcat_token"

    -- 每秒把猫的数值同步到项圈上
    inst._sync_task = inst:DoPeriodicTask(1.0, function(inst)
        local cat = GetBoundCat(inst)
        if cat == nil then
            return
        end
        if cat.components.health ~= nil then
            inst._hp_pct:set(math.floor(cat.components.health:GetPercent() * 100))
        end
        if cat.components.hunger ~= nil then
            local hunger_pct = math.floor(cat.components.hunger:GetPercent() * 100)
            inst._hunger_pct:set(hunger_pct)
            -- 物品槽里的百分比显示饱食度
            if inst.components.finiteuses ~= nil then
                inst.components.finiteuses:SetPercent(hunger_pct / 100)
            end
        end
    end)

    inst:ListenForEvent("onputininventory", function(inst, owner)
        inst._drop_gen = (inst._drop_gen or 0) + 1   -- 取消待执行的遣散
        Summon(inst, owner)
    end)
    inst:ListenForEvent("ondropped", function(inst)
        Banish(inst)
    end)

    return inst
end

return Prefab("petcat_token", fn, assets)
