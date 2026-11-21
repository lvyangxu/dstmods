<#
.SYNOPSIS
    把仓库里的 mod 同步到游戏 mods 目录（开发期用，替代目录联接）。

.DESCRIPTION
    仓库 = 唯一源码，游戏 mods 目录 = 临时测试副本。
    改完代码跑一次这个脚本，再进游戏。

    会自动跳过「联接/符号链接」：如果游戏目录里那份是 junction（指向仓库），
    复制会写回仓库本身，所以脚本会提示你先删掉链接。

.PARAMETER Mod
    只同步某一个 mod（仓库里的子目录名），例如 pumpkin-lantern。

.PARAMETER All
    同步仓库里所有带 modinfo.lua 的子目录。

.PARAMETER GameMods
    游戏 mods 目录，默认是常见的 Steam 路径。

.EXAMPLE
    .\sync-mods.ps1 pumpkin-lantern

.EXAMPLE
    .\sync-mods.ps1 -All
#>
param(
    [Parameter(Mandatory = $false, Position = 0)]
    [string]$Mod,

    [switch]$All,

    [string]$GameMods = "E:\SteamLibrary\steamapps\common\Don't Starve Together\mods"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (-not (Test-Path (Join-Path $RepoRoot "pumpkin-lantern"))) {
    # 脚本放在固定位置时的兜底：以自身所在仓库根为准
    $RepoRoot = Split-Path -Parent $PSScriptRoot
}

if (-not (Test-Path $GameMods)) {
    throw "找不到游戏 mods 目录: $GameMods（用 -GameMods 指定）"
}

function Test-IsLink([string]$path) {
    $item = Get-Item $path -Force -ErrorAction SilentlyContinue
    return ($null -ne $item -and $null -ne $item.LinkType)
}

# 收集要同步的 mod
$targets = @()
if ($All) {
    $targets = Get-ChildItem $RepoRoot -Directory |
        Where-Object { Test-Path (Join-Path $_.FullName "modinfo.lua") } |
        Select-Object -ExpandProperty Name
} elseif ($Mod) {
    $targets = @($Mod)
} else {
    Write-Host "用法: .\sync-mods.ps1 <mod目录名>   或   .\sync-mods.ps1 -All" -ForegroundColor Yellow
    Get-ChildItem $RepoRoot -Directory |
        Where-Object { Test-Path (Join-Path $_.FullName "modinfo.lua") } |
        ForEach-Object { Write-Host ("  可用: " + $_.Name) }
    exit 1
}

$failed = 0
foreach ($name in $targets) {
    $src = Join-Path $RepoRoot $name
    $dst = Join-Path $GameMods $name

    if (-not (Test-Path (Join-Path $src "modinfo.lua"))) {
        Write-Host "[跳过] $name：仓库里没有 modinfo.lua" -ForegroundColor Yellow
        $failed++
        continue
    }

    if (Test-IsLink $dst) {
        Write-Host "[跳过] $name：游戏目录里那份是联接，先删掉它再同步：" -ForegroundColor Yellow
        Write-Host "       Remove-Item `"$dst`"    # 注意不要加 -Recurse" -ForegroundColor Yellow
        $failed++
        continue
    }

    # robocopy 退出码 0-7 都算成功，>=8 才是失败
    $null = robocopy $src $dst /MIR /XD ".git" /NFL /NDL /NJH /NJS /R:1 /W:1
    $code = $LASTEXITCODE
    if ($code -ge 8) {
        Write-Host "[失败] $name（robocopy 退出码 $code）" -ForegroundColor Red
        $failed++
    } else {
        $count = (Get-ChildItem $dst -Recurse -File).Count
        Write-Host ("[同步] {0} -> {1}（{2} 个文件）" -f $name, $dst, $count) -ForegroundColor Green
    }
}

if ($failed -gt 0) {
    Write-Host "`n有 $failed 个 mod 没能同步。" -ForegroundColor Yellow
    exit 1
}

Write-Host "`n完成。进游戏前请确认游戏没开（避免文件被占用）。" -ForegroundColor Cyan
