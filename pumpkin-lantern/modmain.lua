-- 当南瓜灯预制体被创建时执行
AddPrefabPostInit("pumpkin_lantern", function(inst)
    if not inst or not inst:IsValid() then
        print("[无敌南瓜灯] 错误: inst 无效")
        return
    end
    
    print("[无敌南瓜灯] 模组初始化开始 - GUID:", inst.GUID)
    
    -- 只在服务器端执行
    if GLOBAL.TheWorld and not GLOBAL.TheWorld.ismastersim then
        print("[无敌南瓜灯] 跳过: 非主机端")
        return
    end
    
    print("[无敌南瓜灯] 主机端确认，继续初始化")
    
    -- 【关键修复】保存原始的 OnDropped 和 OnPutInInventory 函数引用
    local original_ondropped = nil
    local original_onputininventory = nil
    
    if inst.components.inventoryitem then
        original_ondropped = inst.components.inventoryitem.ondroppedfn
        original_onputininventory = inst.components.inventoryitem.onputininventoryfn
        print("[无敌南瓜灯] 已保存原始回调函数")
    else
        print("[无敌南瓜灯] 警告: inventoryitem 组件不存在")
    end
    
    -- 停止腐烂，实现永久耐久
    if inst.components.perishable then
        print("[无敌南瓜灯] perishable 组件存在，停止腐烂")
        inst.components.perishable:StopPerishing()
        
        -- 重写onperish回调，防止因腐烂而死亡
        inst.components.perishable:SetOnPerishFn(function(inst)
            print("[无敌南瓜灯] onperish 被触发，阻止死亡")
            -- 不执行任何操作，防止死亡
            if inst and inst.components and inst.components.perishable then
                inst.components.perishable.percent = 1
            end
        end)
        
        -- 确保始终保持100%新鲜度
        inst.components.perishable.percent = 1
        print("[无敌南瓜灯] 新鲜度设置为 100%")
        
        -- 【关键修复】重写 OnDropped 和 OnPutInInventory 函数，防止再次启动腐烂并保持灯光正常
        if inst.components.inventoryitem then
            -- 重写放下时的行为
            inst.components.inventoryitem:SetOnDroppedFn(function(inst)
                print("[无敌南瓜灯] OnDropped 被调用 - 时间:", GLOBAL.TheWorld.state.time)
                
                -- 保持停止腐烂状态（覆盖原始的 StartPerishing）
                if inst and inst.components and inst.components.perishable then
                    inst.components.perishable:StopPerishing()
                    inst.components.perishable.percent = 1
                    print("[无敌南瓜灯] 已阻止腐烂启动")
                end
                
                -- 【关键修复】直接强制开启灯光
                if inst.Light then
                    print("[无敌南瓜灯] Light 实体存在")
                    print("[无敌南瓜灯] 当前是否为白天:", GLOBAL.TheWorld.state.isday)
                    
                    if not GLOBAL.TheWorld.state.isday then
                        print("[无敌南瓜灯] 黄昏/夜晚，开启灯光")
                        inst.Light:Enable(true)
                        inst.Light:SetIntensity(0.8)
                        inst.Light:SetRadius(1.5)
                        inst.Light:SetFalloff(0.5)
                        inst.Light:SetColour(200/255, 100/255, 170/255)
                        print("[无敌南瓜灯] 灯光参数设置完成 - 强度:0.8, 半径:1.5")
                        
                        -- 播放夜晚动画
                        if inst.AnimState then
                            print("[无敌南瓜灯] 检查当前动画状态")
                            if not inst.AnimState:IsCurrentAnimation("idle_night_loop") then
                                inst.AnimState:PlayAnimation("idle_night_loop", true)
                                print("[无敌南瓜灯] 切换到夜晚发光动画")
                            else
                                print("[无敌南瓜灯] 已经是夜晚发光动画，无需切换")
                            end
                        end
                    else
                        print("[无敌南瓜灯] 白天，不开启灯光")
                    end
                else
                    print("[无敌南瓜灯] 错误: Light 实体不存在！")
                end
            end)
            
            -- 重写放入背包时的行为
            inst.components.inventoryitem:SetOnPutInInventoryFn(function(inst)
                print("[无敌南瓜灯] OnPutInInventory 被调用")
                
                -- 保持停止腐烂状态（覆盖原始的 StopPerishing）
                if inst and inst.components and inst.components.perishable then
                    inst.components.perishable:StopPerishing()
                    inst.components.perishable.percent = 1
                    print("[无敌南瓜灯] 已保持停止腐烂状态")
                end
                
                -- 调用原始的 OnPutInInventory 函数（会关闭灯光）
                if original_onputininventory then
                    print("[无敌南瓜灯] 调用原始 OnPutInInventory（关闭灯光）")
                    original_onputininventory(inst)
                else
                    print("[无敌南瓜灯] 警告: 原始 OnPutInInventory 不存在")
                end
            end)
        end
    end

    -- 处理health组件，防止被攻击破坏
    if inst.components.health then
        print("[无敌南瓜灯] health 组件存在，设置无敌")
        -- 设置无敌状态
        inst.components.health:SetInvincible(true)
        -- 确保生命值满格（使用SetPercent而不是FullHealth）
        inst.components.health:SetPercent(1)
        -- 禁止被谋杀
        inst.components.health.canmurder = false
        print("[无敌南瓜灯] 无敌状态设置完成")
    else
        print("[无敌南瓜灯] 警告: health 组件不存在")
    end

    -- 禁用combat组件，使其不能被攻击
    if inst.components.combat then
        print("[无敌南瓜灯] combat 组件存在，移除组件")
        -- 完全移除 combat 组件，而不是只移除标签
        inst:RemoveComponent("combat")
        print("[无敌南瓜灯] 已移除 combat 组件")
    else
        print("[无敌南瓜灯] 警告: combat 组件不存在")
    end

    -- 添加标签防止被攻击或交互
    inst:AddTag("playerprotection")
    inst:AddTag("notarget")
    inst:AddTag("INDESTRUCTIBLE")
    print("[无敌南瓜灯] 已添加保护标签: playerprotection, notarget, INDESTRUCTIBLE")
    
    -- 禁用可燃性，防止被火烧毁
    if inst.components.burnable then
        print("[无敌南瓜灯] burnable 组件存在，设为不可燃")
        inst.components.burnable:MakeNonBurnable()
    else
        print("[无敌南瓜灯] 警告: burnable 组件不存在")
    end
    
    -- 防止被锤子等工具拆除
    if inst.components.workable then
        print("[无敌南瓜灯] workable 组件存在，禁用")
        inst.components.workable.enabled = false
    else
        print("[无敌南瓜灯] 警告: workable 组件不存在")
    end
    
    print("[无敌南瓜灯] ========== 模组初始化完成 ==========\n")
end)