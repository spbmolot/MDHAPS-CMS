#Requires -RunAsAdministrator
<#
.SYNOPSIS
    MDHAPS CMS - обновление установленного сайта (Windows, после install.ps1)
.DESCRIPTION
    1. Проверка исходников, остановка служб, бэкап сайта и локальных плагинов
    2. Новый код: git pull (или -Ref — конкретная версия, например для отката)
    3. Зависимости Python и Node.js
    4. Применяет миграции, собирает админку и сайт, запускает сервисы
    5. Поиск (если установлен): новая версия Meilisearch при необходимости, индекс заново
    6. Проверяет, что всё отвечает

    Переменные: MDHAPS_BRANCH (master), MDHAPS_SOURCE_DIR (взять код из папки, а не из git),
    MDHAPS_SITE_URL (внешний адрес вместо siteUrl из настроек)
.EXAMPLE
    C:\Sites\mdhaps\deploy\installers\update.ps1
    C:\Sites\mdhaps\deploy\installers\update.ps1 -Ref 1a2b3c4 -NoBackup
#>
param(
    [string]$Ref = "",
    [switch]$NoBackup
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$branch = if ($env:MDHAPS_BRANCH) { $env:MDHAPS_BRANCH } else { "master" }
$services = @("mdhaps-api", "mdhaps-admin", "mdhaps-theme")
# Установки до появления плагинов не имеют этой службы: install.ps1 добавит её
if (Get-Service -Name "mdhaps-plugins" -ErrorAction SilentlyContinue) { $services += "mdhaps-plugins" }

function Write-Header([string]$Text) { Write-Host ""; Write-Host "── $Text" -ForegroundColor Cyan }
function Write-Step([string]$Text) { Write-Host "► $Text" -ForegroundColor Yellow }
function Write-Success([string]$Text) { Write-Host "✓ $Text" -ForegroundColor Green }
function Write-Fail([string]$Text) { Write-Host "✗ $Text" -ForegroundColor Red }
function Write-Info([string]$Text) { Write-Host "  $Text" -ForegroundColor Gray }

$installDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$apiDir = Join-Path $installDir "core\api"
$envPath = Join-Path $apiDir ".env"
$pythonExe = Join-Path $apiDir "venv\Scripts\python.exe"
$logDir = Join-Path $installDir "logs"
$log = Join-Path $logDir "update.log"
$safeDir = "safe.directory=" + ($installDir -replace '\\', '/')

# Внешняя программа с выводом в лог (stderr в Windows PowerShell 5.1 иначе считается ошибкой)
function Invoke-Logged([string]$Title, [scriptblock]$Command) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $global:LASTEXITCODE = 0
        & $Command *>> $log
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $saved
    }
    if ($code -ne 0) {
        Get-Content $log -Tail 30 | ForEach-Object { Write-Host "    $_" -ForegroundColor Gray }
        throw "$Title завершилось с ошибкой (код $code), лог: $log"
    }
}

function Read-EnvValue([string]$Key) {
    $line = Get-Content $envPath | Where-Object { $_ -match "^$Key=" } | Select-Object -Last 1
    if ($line) { return $line.Substring($Key.Length + 1) }
    return ""
}

function Get-ServicePort([string]$Name, [int]$Default) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { $params = (nssm get $Name AppParameters 2>$null) -join " " } finally { $ErrorActionPreference = $saved }
    if ($params -match '-p (\d+)') { return [int]$Matches[1] }
    return $Default
}

function Test-Url([string]$Name, [string]$Url, [int]$Attempts = 30) {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    for ($i = 0; $i -lt $Attempts -and $timer.Elapsed.TotalSeconds -lt 180; $i++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -eq 200) { Write-Success "$Name отвечает"; return $true }
        } catch { }
        if ($i + 1 -lt $Attempts -and $timer.Elapsed.TotalSeconds -lt 180) { Start-Sleep -Seconds 2 }
    }
    Write-Fail "$Name не отвечает: $Url"
    return $false
}

if (-not ((Test-Path $envPath) -and (Test-Path $pythonExe))) {
    Write-Fail "В $installDir нет установленного MDHAPS (нет core\api\.env или venv). Сначала install.ps1."
    exit 1
}
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Remove-Item $log -ErrorAction SilentlyContinue

$nodeVersion = [version](node -p "process.versions.node")
if ($nodeVersion.Major -ne 24 -or $nodeVersion.Minor -lt 24 -or (pnpm -v) -ne "8.15.0") {
    throw "До остановки сервисов установите Node.js 24 LTS начиная с 24.24.0 и pnpm 8.15.0"
}
$portApi = Read-EnvValue "API_PORT"
if (-not $portApi) { $portApi = "8020" }
$portAdmin = Get-ServicePort "mdhaps-admin" 3011
$portTheme = Get-ServicePort "mdhaps-theme" 3010
$theme = Read-EnvValue "MDHAPS_THEME"
if (-not $theme) { $theme = "default" }
if ($theme -cnotin @("default", "studio")) { throw "MDHAPS_THEME — допустимы default и studio" }
if ($env:MDHAPS_THEME -and $env:MDHAPS_THEME -cne $theme) {
    throw "Обновление не поддерживает смену темы."
}
Write-Info "В production запускаются только версии плагинов из plugins/approved.json."
$isGit = Test-Path (Join-Path $installDir ".git")
$prevCommit = if ($isGit) { (git -c $safeDir -C $installDir rev-parse HEAD).Trim() } else { "" }
$backupFile = ""
$stopped = $false
$updating = $false
$sourceCopy = ""

Write-Host "MDHAPS: обновление $installDir" -ForegroundColor Cyan
if ($prevCommit) { Write-Info "Текущая версия: $($prevCommit.Substring(0, 12))" }

try {
    & $pythonExe -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    if ($LASTEXITCODE -ne 0) {
        throw "Для обновления нужен Python 3.11 или новее в $apiDir\venv (рекомендуется 3.12)."
    }

    # Проверяем адрес до остановки сервисов. Ранние установщики писали https
    # даже без сертификата, поэтому для их сайтов сверяем схему с привязкой IIS.
    $siteSettings = Join-Path $installDir "config\site-settings.json"
    $url = $env:MDHAPS_SITE_URL
    if (-not $url -and (Test-Path -LiteralPath $siteSettings)) {
        $url = (Get-Content -Raw -Encoding UTF8 -LiteralPath $siteSettings | ConvertFrom-Json).siteUrl
    }
    if (-not $url) { $url = "http://" + (Read-EnvValue "ALLOWED_HOSTS").Split(",")[0] }
    $uri = [uri]$url
    if ($uri.Scheme -notin @("http", "https") -or -not $uri.Host -or $uri.UserInfo) {
        throw "Укажите адрес сайта через MDHAPS_SITE_URL"
    }
    $publicUrl = $uri.GetLeftPart([System.UriPartial]::Authority)
    if (-not $env:MDHAPS_SITE_URL -and $uri.IsDefaultPort -and (Get-Module -ListAvailable WebAdministration)) {
        Import-Module WebAdministration
        $iisName = "MDHAPS-$($uri.Host)"
        if (Get-Website -Name $iisName -ErrorAction SilentlyContinue) {
            $scheme = if (Get-WebBinding -Name $iisName -Protocol https) { "https" } else { "http" }
            $publicUrl = "${scheme}://$($uri.Host)"
        }
    }

    # Check the source before stopping any services.
    $localRelease = $env:MDHAPS_SOURCE_DIR -or -not $isGit
    $copier = Join-Path $installDir "deploy\installers\local_source.py"
    if ($localRelease) {
        if ($Ref) { throw "Для локальной установки задайте MDHAPS_SOURCE_DIR вместо -Ref." }
        Invoke-Logged "Проверка исходников" { & $pythonExe -I $copier $installDir --check }
    } else {
        Invoke-Logged "git fetch" { git -c $safeDir -C $installDir fetch --tags origin }
        $targetRef = if ($Ref) { $Ref } else { "origin/$branch" }
        Invoke-Logged "Проверка версии" { git -c $safeDir -C $installDir rev-parse --verify --end-of-options "$targetRef^{commit}" }
    }

    if ((Get-ScheduledTask -TaskName "MDHAPS backup" -ErrorAction SilentlyContinue).State -eq "Running") {
        throw "Дождитесь окончания ночной копии перед обновлением."
    }

    # Stop writers first, so the backup contains every change up to the outage.
    Write-Step "Остановка сервисов на время резервного копирования и сборки..."
    $stopped = $true
    foreach ($svc in $services) { Stop-Service -Name $svc -ErrorAction Stop }

    # ==================== 1. БЭКАП ====================
    if (-not $NoBackup) {
        Write-Header "Бэкап"
        if ((Read-EnvValue "DATABASE_URL") -like "postgresql*" -and -not (Get-Command pg_dump -ErrorAction SilentlyContinue)) {
            throw "Для бэкапа PostgreSQL нужен pg_dump в PATH (или запустите с -NoBackup)"
        }
        Write-Step "Бэкап базы, загрузок и настроек..."
        Push-Location $apiDir
        try {
            $saved = $ErrorActionPreference; $ErrorActionPreference = "Continue"
            $out = (& $pythonExe "scripts\backup.py" create --label before-update 2>&1) -join "`n"
            $code = $LASTEXITCODE
            $ErrorActionPreference = $saved
        } finally { Pop-Location }
        if ($code -ne 0) {
            Write-Host $out
            throw "Бэкап не удался — обновление остановлено (без бэкапа: -NoBackup)"
        }
        if ($out -match 'Backup created: (.+) \(') { $backupFile = $Matches[1] }
        if (-not $backupFile -or -not (Test-Path -LiteralPath $backupFile -PathType Leaf)) { throw "Архив резервной копии не найден" }
        Write-Success $out
    } else {
        Write-Info "Бэкап пропущен (-NoBackup)"
    }

    $updating = $true
    # ==================== 2. КОД ====================
    Write-Header "Код"
    if ($localRelease) {
        Write-Step "Копирование локальной версии..."
        $copyArgs = @()
        if ($backupFile) {
            $snapshot = [IO.Path]::GetFileName($backupFile) -replace '\.tar\.gz$', ''
            $sourceCopy = Join-Path $installDir "backups\source-$snapshot"
            $copyArgs = @("--checkpoint", $sourceCopy)
        }
        Invoke-Logged "Копирование кода" { & $pythonExe -I $copier $installDir @copyArgs }
    } elseif ($isGit) {
        if ($Ref) {
            Invoke-Logged "git checkout $Ref" { git -c $safeDir -C $installDir checkout --detach $Ref }
        } else {
            # после отката (-Ref) HEAD отсоединён: возвращаемся на ветку
            Invoke-Logged "git checkout $branch" { git -c $safeDir -C $installDir checkout $branch }
            Invoke-Logged "git pull" { git -c $safeDir -C $installDir merge --ff-only "origin/$branch" }
        }
    } else {
        throw "$installDir — не git-репозиторий. Укажите MDHAPS_SOURCE_DIR с новой версией кода."
    }
    $newCommit = if ($isGit) { (git -c $safeDir -C $installDir rev-parse HEAD).Trim() } else { "" }
    if ($newCommit -and $newCommit -eq $prevCommit) {
        Write-Success "Код не изменился, пересобираю на всякий случай"
    } else {
        Write-Success "Код обновлён"
    }

    # ==================== 3. ЗАВИСИМОСТИ ====================
    Write-Header "Зависимости"
    Write-Step "Python..."
    Invoke-Logged "pip install" { & $pythonExe -m pip install --disable-pip-version-check -q -r (Join-Path $apiDir "requirements.txt") }
    Write-Step "Node.js..."
    Push-Location $installDir
    $savedHusky = $env:HUSKY
    try {
        $env:HUSKY = "0"
        Invoke-Logged "pnpm install" { pnpm install --frozen-lockfile --reporter=silent }
    } finally {
        $env:HUSKY = $savedHusky
        Pop-Location
    }
    Write-Success "Зависимости установлены"

    # ==================== 4. МИГРАЦИИ И СБОРКА ====================
    Write-Header "Миграции и сборка"
    Write-Step "Миграции базы..."
    $env:PYTHONIOENCODING = "utf-8"
    Push-Location $apiDir
    try { Invoke-Logged "Миграции" { & $pythonExe "app\db\init_db.py" } } finally { Pop-Location }

    Write-Step "Сборка админки и сайта (несколько минут)..."
    $env:ADMIN_BASE_PATH = "/admin"
    $env:NEXT_PUBLIC_API_URL = "/"  # тот же домен; пустую переменную Windows не хранит
    $env:NEXT_PUBLIC_SITE_URL = $publicUrl
    $env:NEXT_PUBLIC_ADMIN_URL = "$publicUrl/admin"
    $env:MDHAPS_API_URL = "http://127.0.0.1:$portApi/api"
    $env:NEXT_TELEMETRY_DISABLED = "1"
    Push-Location $installDir
    try {
        Invoke-Logged "Сборка" {
            pnpm turbo run build --filter=@mdhaps/admin "--filter=@mdhaps/theme-$theme" --filter=@mdhaps/plugin-host
        }
    } finally { Pop-Location }
    Write-Success "Готово"

    # An old local service can remain installed after an opt-out or move to a remote provider.
    $searchFlag = (Read-EnvValue "SEARCH_ENABLED").Trim().Trim('"').Trim("'")
    $hasSearch = ($searchFlag -notmatch '^(false|f|no|n|off|0)$') -and
        ((Read-EnvValue "MEILISEARCH_URL") -like 'http://127.0.0.1:*') -and
        [bool](Get-Service -Name "mdhaps-search" -ErrorAction SilentlyContinue)
    if ($hasSearch) {
        # индекс заполняется из уже обновлённой базы
        Write-Step "Поиск..."
        & (Join-Path $installDir "deploy\installers\setup-search.ps1") -InstallDir $installDir
    }

    # ==================== 5. ЗАПУСК И ПРОВЕРКА ====================
    Write-Header "Запуск"
    foreach ($svc in $services) { Start-Service $svc }
    $ok = $true
    # First imports can take over a minute on a cold two-core VM. Still require HTTP 200.
    $ok = (Test-Url "API" "http://127.0.0.1:$portApi/api/health/ready" 90) -and $ok
    $ok = (Test-Url "Админка" "http://127.0.0.1:$portAdmin/admin/login") -and $ok
    $ok = (Test-Url "Сайт" "http://127.0.0.1:$portTheme/") -and $ok
    & $pythonExe -I (Join-Path $installDir "deploy\installers\verify_theme.py") $theme $portTheme $portApi
    if ($LASTEXITCODE -ne 0) { $ok = $false }
    $pluginHostUrl = Read-EnvValue "PLUGIN_HOST_URL"
    if ($pluginHostUrl) { $ok = (Test-Url "Плагины" "$pluginHostUrl/health") -and $ok }
    if ($hasSearch) { $ok = (Test-Url "Поиск" "$(Read-EnvValue "MEILISEARCH_URL")/health") -and $ok }
    $monitor = Join-Path $installDir "deploy\operations\monitor.py"
    if (Test-Path -LiteralPath $monitor -PathType Leaf) {
        $ok = (Test-Url "Контроль сессий" "http://127.0.0.1:$portApi/api/health/editorial") -and $ok
        if ($publicUrl -like "https://*") {
            Invoke-Logged "Публичная проверка HTTPS" { & $pythonExe $monitor public --url $publicUrl }
        }
    }
    if (-not $ok) { throw "Сервисы не отвечают, логи: $logDir" }
} catch {
    Write-Fail $_.Exception.Message
    if ($stopped -and -not $updating) {
        foreach ($svc in $services) { Start-Service -Name $svc -ErrorAction Continue }
    } elseif ($stopped) {
        Write-Host "  Сохраните текущее состояние и выполните откат по docs\ru\recovery.md" -ForegroundColor White
        Write-Host "    Stop-Service -Name $($services -join ', ')"
        if ($backupFile) {
            if ((Read-EnvValue "DATABASE_URL") -like "postgresql*") {
                Write-Host "    PostgreSQL: при смене схемы перед restore укажите в core/api/.env DATABASE_URL отдельной пустой БД. Сохраните исходную БД, не запускайте init_db.py до восстановления." -ForegroundColor Yellow
            }
            Write-Host "    Set-Location -LiteralPath '$apiDir'"
            Write-Host "    & '$pythonExe' scripts\backup.py restore '$backupFile' --yes"
        }
        if ($sourceCopy -and (Test-Path -LiteralPath (Join-Path $sourceCopy "package.json"))) {
            Write-Host "    `$env:MDHAPS_SOURCE_DIR = '$sourceCopy'"
            Write-Host "    & '$installDir\deploy\installers\update.ps1' -NoBackup"
        } elseif ($prevCommit -and -not $localRelease) {
            Write-Host "    & '$installDir\deploy\installers\update.ps1' -Ref $prevCommit -NoBackup"
        }
    }
    exit 1
}

Write-Host ""
Write-Success "Обновление завершено"
if ($backupFile) { Write-Info "Бэкап перед обновлением: $backupFile" }
if ($sourceCopy) { Write-Info "Предыдущий код: $sourceCopy" }
if (-not $hasSearch) { Write-Info "Локальный поиск пропущен. Настроить: $installDir\deploy\installers\setup-search.ps1" }
