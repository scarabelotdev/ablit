<#
.SYNOPSIS
    One-command Windows installer for ablit.
    Installs Python dependencies, registers the global `ablit` command in PATH,
    and configures your OpenAI-compatible provider & API key (stored locally in .env).
#>
param(
    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "      ablit — Windows Installer         " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check Python
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $pyCmd) {
    Write-Host "[ERROR] Python 3 was not found in PATH." -ForegroundColor Red
    Write-Host "Install Python 3.10+ from https://www.python.org/downloads/" -ForegroundColor Yellow
    Write-Host "or run:  winget install Python.Python.3.12" -ForegroundColor Yellow
    Write-Host "Then reopen your terminal and run .\install.ps1 again." -ForegroundColor Yellow
    exit 1
}

$pyExe = $pyCmd.Source
$pyVer = & $pyExe --version 2>&1
Write-Host "[1/4] Python found: $pyVer ($pyExe)" -ForegroundColor Green

# 2. Install dependencies
Write-Host "[2/4] Installing Python dependencies..." -ForegroundColor Cyan
& $pyExe -m pip install --quiet -r (Join-Path $RepoDir "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Failed to install dependencies via pip." -ForegroundColor Red
    exit 1
}
Write-Host "      Dependencies installed." -ForegroundColor Green

# 3. Create global ablit.cmd shim in %USERPROFILE%\.local\bin and ensure it is in PATH
$BinDir = Join-Path $env:USERPROFILE ".local\bin"
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

$ChatScript = Join-Path $RepoDir "chat.py"
$CmdPath = Join-Path $BinDir "ablit.cmd"
$CmdBody = "@echo off`r`npython `"$ChatScript`" %*`r`n"
Set-Content -Path $CmdPath -Value $CmdBody -Encoding ASCII

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not $UserPath) { $UserPath = "" }
$PathParts = $UserPath -split ";" | Where-Object { $_ -and $_.Trim() -ne "" }
$AlreadyInPath = $PathParts | Where-Object { $_.TrimEnd("\") -ieq $BinDir.TrimEnd("\") }

if (-not $AlreadyInPath) {
    $NewUserPath = if ($UserPath.Trim()) { "$UserPath;$BinDir" } else { $BinDir }
    [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")
    Write-Host "[3/4] Global 'ablit' command created and added to User PATH ($BinDir)." -ForegroundColor Green
} else {
    Write-Host "[3/4] Global 'ablit' command updated at $CmdPath (already in PATH)." -ForegroundColor Green
}

# Add to current session PATH as well
if (($env:Path -split ";") -notcontains $BinDir) {
    $env:Path = "$BinDir;$env:Path"
}

# 4. Configure .env (never overwrite an existing .env)
$EnvPath = Join-Path $RepoDir ".env"
if (Test-Path $EnvPath) {
    Write-Host "[4/4] .env already exists — keeping your current configuration." -ForegroundColor Green
} elseif ($NonInteractive) {
    Write-Host "[4/4] Non-interactive mode: configure .env later or run 'ablit' for guided setup." -ForegroundColor Yellow
} else {
    Write-Host "[4/4] Provider & API Key Setup" -ForegroundColor Cyan
    Write-Host "      1. OpenAI         (https://api.openai.com/v1)" -ForegroundColor DarkGray
    Write-Host "      2. OpenRouter     (https://openrouter.ai/api/v1)" -ForegroundColor DarkGray
    Write-Host "      3. Ollama         (http://localhost:11434/v1 — local, no key needed)" -ForegroundColor DarkGray
    Write-Host "      4. LM Studio      (http://localhost:1234/v1 — local, no key needed)" -ForegroundColor DarkGray
    Write-Host "      5. Abliteration   (https://api.abliteration.ai/v1)" -ForegroundColor DarkGray
    Write-Host "      Press Enter to skip and configure on first run." -ForegroundColor DarkGray
    $choice = (Read-Host "      Choose provider [1-5]").Trim()

    $presets = @{
        "1" = @{ id = "openai";       url = "https://api.openai.com/v1";       model = "gpt-4o-mini";                   needsKey = $true }
        "2" = @{ id = "openrouter";   url = "https://openrouter.ai/api/v1";    model = "anthropic/claude-sonnet-4";     needsKey = $true }
        "3" = @{ id = "ollama";       url = "http://localhost:11434/v1";       model = "llama3.1";                      needsKey = $false }
        "4" = @{ id = "lmstudio";     url = "http://localhost:1234/v1";        model = "local-model";                   needsKey = $false }
        "5" = @{ id = "abliteration"; url = "https://api.abliteration.ai/v1";  model = "abliterated-model-large-flash"; needsKey = $true }
    }

    if ($presets.ContainsKey($choice)) {
        $p = $presets[$choice]
        $keyVal = ""
        if ($p.needsKey) {
            $keyVal = (Read-Host "      Paste your API key (or press Enter to add later)").Trim()
        }
        $lines = @(
            "ABLIT_PROVIDER=$($p.id)"
            "ABLIT_BASE_URL=$($p.url)"
            "ABLIT_MODEL=$($p.model)"
            "ABLIT_EFFORT=off"
        )
        if ($keyVal -ne "") {
            $lines = @("OPENAI_API_KEY=$keyVal") + $lines
        }
        Set-Content -Path $EnvPath -Value (($lines -join "`r`n") + "`r`n") -Encoding UTF8
        Write-Host "      Saved configuration to .env (ignored by Git)." -ForegroundColor Green
    } else {
        Write-Host "      Skipped! Run 'ablit' and the first-run wizard will guide you." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Done! Open a new Windows Terminal tab and run:" -ForegroundColor Green
Write-Host ""
Write-Host "    ablit" -ForegroundColor White
Write-Host ""
Write-Host "Tip: inside ablit, type /guide to see all tools and commands." -ForegroundColor DarkGray
Write-Host ""
