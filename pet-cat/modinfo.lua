-- 猫咪伙伴 / Pet Cat
-- 一只会跟着你、并且帮你打怪的猫。
-- 初版完全复用原版野猫(catcoon)的美术与音效，不需要任何新贴图/动画。
-- 详见 README.md 和 ../docs/pet-cat-plan.md

name = "猫咪伙伴 / Pet Cat"
description =
    "把你家的猫带进饥荒世界。\n\n" ..
    "· 会自动跟在你身边，走远了会追上/传送。\n" ..
    "· 你打谁它打谁；附近有怪物攻击你时也会主动扑上去。\n" ..
    "· 猫被打死会在设定时间后自己回来（可关闭）。\n\n" ..
    "初版复用原版野猫的美术资源，后续可以把贴图换成你自家猫的花色。"
author = "dstmods"
version = "1.1.1"
forumthread = ""

api_version = 10
dst_compatible = true
dont_starve_compatible = false
reign_of_giants_compatible = false
shipwrecked_compatible = false
hamlet_compatible = false

-- 猫是服务器端生成的实体，所有客户端都必须装这个 mod（否则看不到猫）
all_clients_require_mod = true
client_only_mod = false
server_filter_tags = { "pet", "cat", "companion" }

configuration_options =
{
    {
        name = "petcat_health",
        label = "猫咪生命",
        hover = "猫的最大生命值。",
        options =
        {
            { description = "120（脆皮）", data = 120, hover = "比原版小动物还脆" },
            { description = "200（默认）", data = 200, hover = "略高于野猫 150" },
            { description = "350（结实）", data = 350 },
            { description = "600（坦克）", data = 600, hover = "基本不会死" },
        },
        default = 200,
    },
    {
        name = "petcat_armor",
        label = "猫咪护甲",
        hover = "猫受到的伤害减免。50% 相当于自带一件猪皮帽，被普通青蛙围攻也不会秒死。",
        options =
        {
            { description = "0%（没护甲）", data = 0 },
            { description = "25%（轻甲）", data = 25 },
            { description = "50%（默认）", data = 50, hover = "和猪皮帽一个水平" },
            { description = "75%（重甲）", data = 75 },
        },
        default = 50,
    },
    {
        name = "petcat_damage",
        label = "猫咪攻击力",
        hover = "基础攻击力（满饱食度时）。饿了会按饱食度打折：最低 30%。猪人是 33，长矛 34。",
        options =
        {
            { description = "15（很弱）", data = 15 },
            { description = "25（野猫水平）", data = 25 },
            { description = "34（长矛水平）", data = 34 },
            { description = "50（很凶）", data = 50 },
        },
        default = 50,
    },
    {
        name = "petcat_aggro_dist",
        label = "主动攻击范围",
        hover = "你在打的目标一定会被攻击；这个范围决定「你没在打时，附近多远的怪物它也会自己去打」。",
        options =
        {
            { description = "6（只护主）", data = 6 },
            { description = "12（默认）", data = 12 },
            { description = "18（很好战）", data = 18 },
        },
        default = 12,
    },
    {
        name = "petcat_respawn_time",
        label = "死亡后复活",
        hover = "猫被打死之后多久自己回来；选「不复活」就需要重新开局或控制台召唤。",
        options =
        {
            { description = "不复活", data = 0 },
            { description = "30 秒", data = 30 },
            { description = "60 秒（默认）", data = 60 },
            { description = "120 秒", data = 120 },
        },
        default = 60,
    },
}
