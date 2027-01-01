#Requires -RunAsAdministrator
<#
.SYNOPSIS
    MDHAPS CMS - Windows Installer
.DESCRIPTION
    Интерактивный установщик MDHAPS CMS для Windows Server (IIS + NSSM).
    Запускать от имени Администратора!

    Без вопросов (автоматизация): задайте переменные окружения и MDHAPS_NONINTERACTIVE=1:
      MDHAPS_INSTALL_DIR, MDHAPS_DOMAIN, MDHAPS_SITE_NAME, MDHAPS_PORT_API, MDHAPS_PORT_ADMIN,
      MDHAPS_PORT_THEME, MDHAPS_THEME (default|studio), MDHAPS_DB (sqlite|postgresql), MDHAPS_DB_HOST, MDHAPS_DB_PORT,
      MDHAPS_DB_NAME, MDHAPS_DB_USER, MDHAPS_DB_PASSWORD, MDHAPS_ADMIN_EMAIL,
      MDHAPS_ADMIN_PASSWORD, MDHAPS_SOURCE_DIR (взять код из папки, а не git),
      MDHAPS_REDIS_URL (готовый Redis), MDHAPS_REDIS (1 — Memurai Developer для теста, 0 — готовый Redis),
      MDHAPS_SEARCH (1|0 — поиск по сайту, Meilisearch), MDHAPS_PORT_SEARCH,
      MDHAPS_HTTPS (1|0 — сертификат Let's Encrypt через win-acme), MDHAPS_LE_EMAIL
.EXAMPLE
    .\install.ps1
#>

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

# ==================== КОНФИГУРАЦИЯ ====================
$GITHUB_REPO = "spbmolot/MDHAPS-CMS"
$GITHUB_BRANCH = "master"
$DEFAULT_INSTALL_DIR = "C:\Sites\mdhaps"
$DEFAULT_PORTS = @{ api = 8020; admin = 3011; theme = 3010; plugins = 8030 }
$NONINTERACTIVE = $env:MDHAPS_NONINTERACTIVE -eq "1"
$Utf8NoBom = New-Object System.Text.UTF8Encoding $false

# ==================== ВЫВОД ====================
function Write-Header([string]$Text) {
    Write-Host ""
    Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
    Write-Host "  $Text" -ForegroundColor White
    Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
    Write-Host ""
}
function Write-Step([string]$Text) { Write-Host "► $Text" -ForegroundColor Yellow }
function Write-Success([string]$Text) { Write-Host "✓ $Text" -ForegroundColor Green }
function Write-Fail([string]$Text) { Write-Host "✗ $Text" -ForegroundColor Red }
function Write-Info([string]$Text) { Write-Host "  $Text" -ForegroundColor Gray }

function Stop-Install([string]$Text, [string]$LogFile) {
    Write-Fail $Text
    if ($LogFile -and (Test-Path $LogFile)) {
        Write-Host "  Последние строки $LogFile :" -ForegroundColor Yellow
        Get-Content $LogFile -Tail 30 | ForEach-Object { Write-Host "    $_" -ForegroundColor Gray }
    }
    exit 1
}

# ==================== ВВОД ====================
function Read-Value([string]$Prompt, [string]$Default = "", [string]$Preset = "") {
    if ($Preset) { return $Preset }
    if ($NONINTERACTIVE) { return $Default }
    $suffix = if ($Default) { " [$Default]" } else { "" }
    $answer = Read-Host "  $Prompt$suffix"
    if ([string]::IsNullOrWhiteSpace($answer)) { return $Default }
    return $answer.Trim()
}

function Read-Secret([string]$Prompt, [string]$Preset = "") {
    if ($Preset) { return $Preset }
    if ($NONINTERACTIVE) { Stop-Install "$Prompt : задайте значение в переменной окружения" }
    $secure = Read-Host "  $Prompt" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

# ==================== УТИЛИТЫ ====================
function Test-Command([string]$Command) {
    return [bool](Get-Command $Command -ErrorAction SilentlyContinue)
}

function Update-PathFromRegistry {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
}

function Test-PortFree([int]$Port) {
    return $null -eq (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Find-FreePort([int]$StartPort) {
    $port = $StartPort
    while (-not (Test-PortFree $port) -and $port -lt 65535) { $port++ }
    return $port
}

# Криптостойкий случайный секрет (hex)
function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($buffer) } finally { $rng.Dispose() }
    return -join ($buffer | ForEach-Object { $_.ToString("x2") })
}

# Файл в UTF-8 без BOM: python-dotenv и JSON-парсеры не ждут BOM
function Write-TextFile([string]$Path, [string]$Content) {
    [IO.File]::WriteAllText($Path, $Content, $Utf8NoBom)
}

# Запуск внешней программы с выводом в лог. В Windows PowerShell 5.1 вывод
# stderr при $ErrorActionPreference = "Stop" считается ошибкой, поэтому на
# время вызова он ослабляется, а успех проверяется по коду возврата.
function Invoke-Logged([string]$Title, [string]$LogFile, [scriptblock]$Command) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $global:LASTEXITCODE = 0
        & $Command *>> $LogFile
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $saved
    }
    if ($code -ne 0) { Stop-Install "$Title завершилось с ошибкой (код $code)" $LogFile }
}

# То же для команд, чей код возврата не важен (nssm stop и т.п.)
function Invoke-Quiet([scriptblock]$Command) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & $Command *> $null } finally { $ErrorActionPreference = $saved }
}

function Read-EnvValue([string]$Path, [string]$Key) {
    if (-not (Test-Path $Path)) { return "" }
    $line = Get-Content $Path | Where-Object { $_ -match "^$Key=" } | Select-Object -First 1
    if ($line) { return $line.Substring($Key.Length + 1) }
    return ""
}

# ==================== ПРОВЕРКА ПРАВ ====================
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Fail "Этот скрипт требует прав Администратора!"
    Write-Host "Запустите PowerShell от имени Администратора и попробуйте снова." -ForegroundColor Yellow
    exit 1
}

Write-Host @"

    ███╗   ███╗██████╗ ██╗  ██╗ █████╗ ██████╗ ███████╗
    ████╗ ████║██╔══██╗██║  ██║██╔══██╗██╔══██╗██╔════╝
    ██╔████╔██║██║  ██║███████║███████║██████╔╝███████╗
    ██║╚██╔╝██║██║  ██║██╔══██║██╔══██║██╔═══╝ ╚════██║
    ██║ ╚═╝ ██║██████╔╝██║  ██║██║  ██║██║     ███████║
    ╚═╝     ╚═╝╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚══════╝

    Windows Server Installer

"@ -ForegroundColor Cyan

# ==================== ШАГ 1: НАСТРОЙКИ ====================
Write-Header "Шаг 1: Настройка установки"

$installDir = Read-Value "Директория установки" $DEFAULT_INSTALL_DIR $env:MDHAPS_INSTALL_DIR
$domain = Read-Value "Домен сайта (например example.com)" "localhost" $env:MDHAPS_DOMAIN

Write-Host ""
Write-Host "Порты (слушают только 127.0.0.1, снаружи доступ через IIS)" -ForegroundColor White
# Переустановка: порты прежние (их сейчас слушают сами сервисы MDHAPS, поэтому они «заняты»)
$oldEnv = Join-Path $installDir "core\api\.env"
function Get-OldServicePort([string]$Name) {
    if (-not (Get-Service -Name $Name -ErrorAction SilentlyContinue)) { return "" }
    $saved = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { $params = (nssm get $Name AppParameters 2>$null) -join " " } finally { $ErrorActionPreference = $saved }
    if ($params -match '-p (\d+)') { return $Matches[1] }
    return ""
}
$oldPorts = @{ api = ""; admin = ""; theme = ""; plugins = "" }
if (Test-Path $oldEnv) {
    $oldPorts.api = Read-EnvValue $oldEnv "API_PORT"
    $oldPorts.admin = Get-OldServicePort "mdhaps-admin"
    $oldPorts.theme = Get-OldServicePort "mdhaps-theme"
    if ((Read-EnvValue $oldEnv "PLUGIN_HOST_URL") -match ':(\d+)$') { $oldPorts.plugins = $Matches[1] }
}
if (Test-Path -LiteralPath $oldEnv) {
    $theme = Read-EnvValue $oldEnv "MDHAPS_THEME"
    if (-not $theme) { $theme = "default" }
    if ($env:MDHAPS_THEME -and $env:MDHAPS_THEME -cne $theme) {
        Stop-Install "Переустановка не поддерживает смену темы."
    }
} else {
    $theme = Read-Value "Тема сайта (default или studio с демоматериалами)" "default" $env:MDHAPS_THEME
}
if ($theme -cnotin @("default", "studio")) { Stop-Install "MDHAPS_THEME — допустимы default и studio" }
$sampleName = if ($theme -eq "studio") { "Форма" } else { "MDHAPS CMS" }
$siteName = Read-Value "Название сайта" $sampleName $env:MDHAPS_SITE_NAME
$takenPorts = @()
function Select-Port([string]$Prompt, [string]$Key, [string]$Preset) {
    $default = $oldPorts[$Key]
    if (-not $default) {
        $default = $DEFAULT_PORTS[$Key]
        while (-not (Test-PortFree $default) -or $takenPorts -contains $default) { $default++ }
    }
    $port = [int](Read-Value $Prompt "$default" $Preset)
    if ($port -lt 1 -or $port -gt 65535) { Stop-Install "$Prompt — нужен порт от 1 до 65535" }
    if ($takenPorts -contains $port) { Stop-Install "${Prompt}: порт $port уже выбран для другого сервиса" }
    $script:takenPorts += $port
    return $port
}
$portApi = Select-Port "API" "api" $env:MDHAPS_PORT_API
$portAdmin = Select-Port "Админка" "admin" $env:MDHAPS_PORT_ADMIN
$portTheme = Select-Port "Сайт (тема)" "theme" $env:MDHAPS_PORT_THEME
$portPlugins = Select-Port "Плагины" "plugins" $env:MDHAPS_PORT_PLUGINS

Write-Host ""
Write-Host "База данных" -ForegroundColor White
Write-Info "1. SQLite (файл, ничего ставить не нужно; подходит для небольших сайтов)"
Write-Info "2. PostgreSQL (сервер должен быть уже установлен, база и пользователь созданы)"
if ($env:MDHAPS_DB -and $env:MDHAPS_DB -notin @("sqlite", "postgresql")) {
    Stop-Install "MDHAPS_DB — допустимы sqlite и postgresql"
}
$dbPreset = switch ($env:MDHAPS_DB) { "sqlite" { "1" } "postgresql" { "2" } default { "" } }
$dbChoice = Read-Value "Выберите" "1" $dbPreset
$dbType = if ($dbChoice -eq "2") { "postgresql" } else { "sqlite" }
if ($dbType -eq "postgresql") {
    $dbHost = Read-Value "Хост" "localhost" $env:MDHAPS_DB_HOST
    $dbPort = Read-Value "Порт" "5432" $env:MDHAPS_DB_PORT
    $dbName = Read-Value "Имя базы" "mdhaps" $env:MDHAPS_DB_NAME
    $dbUser = Read-Value "Пользователь" "mdhaps" $env:MDHAPS_DB_USER
    $dbPass = Read-Secret "Пароль" $env:MDHAPS_DB_PASSWORD
}

Write-Host ""
Write-Host "Администратор CMS" -ForegroundColor White
while ($true) {
    $adminEmail = Read-Value "Email" "" $env:MDHAPS_ADMIN_EMAIL
    if ($adminEmail -match '^[^@\s]+@[^@\s]+\.[^@\s]+$') { break }
    if ($NONINTERACTIVE -or $env:MDHAPS_ADMIN_EMAIL) { Stop-Install "Некорректный email администратора: $adminEmail" }
    Write-Fail "Введите корректный email"
}
while ($true) {
    $adminPass = Read-Secret "Пароль (минимум 8 символов)" $env:MDHAPS_ADMIN_PASSWORD
    if ($adminPass.Length -lt 8) {
        if ($env:MDHAPS_ADMIN_PASSWORD) { Stop-Install "Пароль администратора короче 8 символов" }
        Write-Fail "Слишком короткий пароль"
        continue
    }
    if ($env:MDHAPS_ADMIN_PASSWORD) { break }
    $confirm = Read-Secret "Повторите пароль"
    if ($confirm -eq $adminPass) { break }
    Write-Fail "Пароли не совпадают"
}

Write-Info "Для рабочего сайта подготовьте Redis (по умолчанию 127.0.0.1:6379) или задайте MDHAPS_REDIS_URL."
$redisAnswer = Read-Value "Установить Memurai Developer только для тестового стенда? (y/n)" "n" $(if ($env:MDHAPS_REDIS -eq "0") { "n" } elseif ($env:MDHAPS_REDIS -eq "1") { "y" } else { "" })
$installRedis = $redisAnswer -match '^[yYдД]'

$searchAnswer = Read-Value "Установить поиск по сайту (Meilisearch, ~120 МБ)? (y/n)" "y" $(if ($env:MDHAPS_SEARCH -eq "0") { "n" } elseif ($env:MDHAPS_SEARCH -eq "1") { "y" } else { "" })
$installSearch = $searchAnswer -match '^[yYдД]'

# HTTPS (Let's Encrypt, win-acme): нужен настоящий домен, уже указывающий на сервер
$useHttps = $false
$leEmail = ""
if ($domain -ne "localhost" -and $domain -notmatch '^[\d.]+$' -and $domain -match '\.') {
    Write-Host ""
    Write-Host "HTTPS (Let's Encrypt; DNS домена $domain уже должен указывать на этот сервер, порт 80 открыт)" -ForegroundColor White
    $httpsAnswer = Read-Value "Получить сертификат? (y/n)" "y" $(if ($env:MDHAPS_HTTPS -eq "0") { "n" } elseif ($env:MDHAPS_HTTPS -eq "1") { "y" } else { "" })
    $useHttps = $httpsAnswer -match '^[yYдД]'
    if ($useHttps) { $leEmail = Read-Value "Email для уведомлений Let's Encrypt" $adminEmail $env:MDHAPS_LE_EMAIL }
}

# ==================== ШАГ 2: ЗАВИСИМОСТИ ====================
Write-Header "Шаг 2: Системные зависимости"

New-Item -ItemType Directory -Path $installDir -Force | Out-Null
$logDir = Join-Path $installDir "logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
& icacls $logDir /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE) { Stop-Install "Нет доступа к настройке прав для журналов" }
& icacls $logDir /remove:g "*S-1-5-19" | Out-Null
if ($LASTEXITCODE) { Stop-Install "Проверьте права LocalService на каталог журналов" }
$setupLog = Join-Path $logDir "install.log"

if (-not (Test-Command "choco")) {
    Write-Step "Установка Chocolatey..."
    Set-ExecutionPolicy Bypass -Scope Process -Force
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
    Invoke-Expression ((New-Object Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))
    Update-PathFromRegistry
}

function Install-ChocoPackage([string]$Name, [string]$Package) {
    Write-Step "Установка $Name..."
    Invoke-Logged "Установка $Name" $setupLog { choco install $Package -y --no-progress }
    Update-PathFromRegistry
    Write-Success "$Name установлен"
}

if (-not (Test-Command "git")) { Install-ChocoPackage "Git" "git" }

if (-not (Test-Command "node") -or [version](node -p "process.versions.node") -lt [version]"24.24.0") {
    Invoke-Logged "Node.js 24.24.0" $setupLog { choco upgrade nodejs-lts --version=24.24.0 -y --no-progress }
    Update-PathFromRegistry
}
$nodeVersion = [version](node -p "process.versions.node")
if ($nodeVersion.Major -ne 24 -or $nodeVersion.Minor -lt 24) { Stop-Install "Нужен Node.js 24 LTS начиная с 24.24.0" }

function Test-MdhapsPython([string]$Executable) {
    try {
        $pyVersion = (& $Executable -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null)
        return $pyVersion -and [version]$pyVersion -ge [version]"3.11"
    } catch { return $false }
}
$pythonCommand = "python"
if (-not (Test-MdhapsPython $pythonCommand)) {
    Install-ChocoPackage "Python 3.12" "python312"
    # При наличии старого python в PATH выбираем новый интерпретатор явно.
    if (Test-Command "py") { $pythonCommand = (py -3.12 -c "import sys; print(sys.executable)") }
    if (-not (Test-MdhapsPython $pythonCommand)) {
        Stop-Install "Нужен Python 3.11 или новее (рекомендуется 3.12). Проверьте PATH."
    }
}

if (-not (Test-Command "pnpm") -or (pnpm -v) -ne "8.15.0") {
    Write-Step "Установка pnpm..."
    Invoke-Logged "Установка pnpm" $setupLog { npm install -g pnpm@8.15.0 }
    Update-PathFromRegistry
}
if ((pnpm -v) -ne "8.15.0") { Stop-Install "Нужен pnpm 8.15.0" }
if (-not (Test-Command "nssm")) { Install-ChocoPackage "NSSM" "nssm" }

if ($installRedis -and -not (Get-Service -Name "Memurai" -ErrorAction SilentlyContinue)) {
    # Memurai Developer - совместимый с Redis сервер для Windows (слушает 6379)
    Write-Step "Установка Memurai (Redis для Windows)..."
    $saved = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    choco install memurai-developer -y --no-progress *>> $setupLog
    $ok = $LASTEXITCODE -eq 0
    $ErrorActionPreference = $saved
    if ($ok) { Write-Success "Memurai установлен" }
    else { Stop-Install "Установите Redis и повторите с MDHAPS_REDIS=0 и MDHAPS_REDIS_URL (см. $setupLog)" }
}

# IIS: URL Rewrite + ARR (reverse proxy)
if (-not (Test-Path "$env:windir\system32\inetsrv\appcmd.exe")) {
    Stop-Install "IIS не установлен. Установите роль Web Server (IIS) и запустите установщик снова."
}
if (-not (Test-Path "$env:ProgramFiles\IIS\URL Rewrite Module 2\rewrite.dll")) { Install-ChocoPackage "IIS URL Rewrite" "urlrewrite" }
if (-not (Test-Path "$env:ProgramFiles\IIS\Application Request Routing")) { Install-ChocoPackage "IIS ARR" "iis-arr" }
Import-Module WebAdministration
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'enabled' -Value 'True'
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'preserveHostHeader' -Value 'True'
# Иначе ARR подменяет Location в редиректах приложения
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'reverseRewriteHostInResponseHeaders' -Value 'False'
Write-Success "IIS: URL Rewrite и ARR proxy включены"

# ==================== ШАГ 3: КОД ====================
Write-Header "Шаг 3: Загрузка MDHAPS"

$copier = $null
if ($env:MDHAPS_SOURCE_DIR) {
    $copier = Join-Path $env:MDHAPS_SOURCE_DIR "deploy\installers\local_source.py"
} elseif (-not (Test-Path -LiteralPath (Join-Path $installDir ".git"))) {
    # An extracted release is a valid local source, even without Git metadata.
    $scriptRoot = if ($PSScriptRoot) { (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path }
    if (Test-Path -LiteralPath (Join-Path $installDir "backups\local-release.json")) {
        $copier = Join-Path $installDir "deploy\installers\local_source.py"
    } elseif ($scriptRoot -and (Test-Path -LiteralPath (Join-Path $scriptRoot "package.json")) -and
              (Test-Path -LiteralPath (Join-Path $PSScriptRoot "local_source.py")) -and
              -not (Test-Path -LiteralPath (Join-Path $scriptRoot ".git"))) {
        $env:MDHAPS_SOURCE_DIR = $scriptRoot
        $copier = Join-Path $PSScriptRoot "local_source.py"
    }
}
if ($copier) {
    Write-Step "Копирование локальной версии..."
    Invoke-Logged "Копирование кода" $setupLog {
        & $pythonCommand -I $copier $installDir --initial
    }
} elseif (Test-Path (Join-Path $installDir ".git")) {
    Write-Step "Обновление репозитория..."
    # safe.directory: папка могла быть создана другим администратором
    $safeDir = "safe.directory=" + ($installDir -replace '\\', '/')
    Invoke-Logged "git pull" $setupLog { git -c $safeDir -C $installDir pull --ff-only origin $GITHUB_BRANCH }
} elseif ((Get-ChildItem $installDir -Force | Where-Object { $_.Name -ne "logs" }).Count -eq 0) {
    Write-Step "Клонирование репозитория..."
    # Keep the protected log directory and its ACL, including logs from earlier attempts.
    Invoke-Logged "git init" $setupLog {
        git -C $installDir init --initial-branch $GITHUB_BRANCH
    }
    Invoke-Logged "git remote" $setupLog {
        git -C $installDir remote add origin "https://github.com/$GITHUB_REPO.git"
    }
    Invoke-Logged "git pull" $setupLog {
        git -C $installDir pull --ff-only origin $GITHUB_BRANCH
    }
} else {
    Stop-Install "Директория $installDir не пуста и не является git-репозиторием. Укажите пустую папку."
}
Write-Success "Код загружен в $installDir"

$apiDir = Join-Path $installDir "core\api"
$adminDir = Join-Path $installDir "core\admin"
$themeDir = Join-Path $installDir "themes\$theme"
$dataDir = Join-Path $installDir "data"
$uploadsDir = Join-Path $installDir "content\uploads"
$configDir = Join-Path $installDir "config"
$pluginsDir = Join-Path $installDir "plugins"
foreach ($dir in @($dataDir, $uploadsDir, $configDir, $pluginsDir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
# База — только для API (SYSTEM) и администраторов; плагины (LocalService) её не читают
& icacls $dataDir /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE) { Stop-Install "Не удалось закрыть доступ к защищённым данным" }

# ==================== ШАГ 4: API ====================
Write-Header "Шаг 4: API (Python)"

$pythonExe = Join-Path $apiDir "venv\Scripts\python.exe"
if (-not (Test-MdhapsPython $pythonExe)) {
    Write-Step "Создание venv..."
    Invoke-Logged "python -m venv" $setupLog { & $pythonCommand -m venv (Join-Path $apiDir "venv") }
}
Write-Step "Установка Python-зависимостей..."
Invoke-Logged "pip install" $setupLog {
    & $pythonExe -m pip install --disable-pip-version-check -q -r (Join-Path $apiDir "requirements.txt")
}
Write-Success "Python-зависимости установлены"

if ($dbType -eq "postgresql") {
    $encodedPass = [Uri]::EscapeDataString($dbPass)
    $encodedUser = [Uri]::EscapeDataString($dbUser)
    $databaseUrl = "postgresql+asyncpg://${encodedUser}:${encodedPass}@${dbHost}:${dbPort}/${dbName}"
} else {
    $databaseUrl = "sqlite+aiosqlite:///" + ((Join-Path $dataDir "mdhaps.db") -replace '\\', '/')
}

# Секреты сохраняются при переустановке, иначе все сессии и подписи сбросятся
$envPath = Join-Path $apiDir ".env"
$secretKey = Read-EnvValue $envPath "SECRET_KEY"
$jwtSecret = Read-EnvValue $envPath "JWT_SECRET_KEY"
$revalidateSecret = Read-EnvValue $envPath "REVALIDATE_SECRET"
$pluginHostSecret = Read-EnvValue $envPath "PLUGIN_HOST_SECRET"
# Адрес и ключ поиска пишет setup-search.ps1; при переустановке они сохраняются
$searchUrl = Read-EnvValue $envPath "MEILISEARCH_URL"
$searchKey = Read-EnvValue $envPath "MEILISEARCH_MASTER_KEY"
# Аналитика (внешний ClickHouse) и трассировка OpenTelemetry, заданные вручную, тоже сохраняются
$keptEnv = ""
if (Test-Path $envPath) {
    $keptEnv = (Get-Content $envPath | Where-Object { $_ -match '^(CLICKHOUSE|ANALYTICS|OTEL)_[A-Z_]+=' }) -join "`n"
}
if (-not $keptEnv) {
    $keptEnv = "# Аналитика: ClickHouse на Windows не ставится, укажите внешний (см. core\api\.env.example)`nCLICKHOUSE_HOST="
}
$searchEnabled = if ($installSearch) {
    "true"
} elseif ($searchUrl -and $searchUrl -notlike 'http://127.0.0.1:*') {
    # Пропуск локальной службы не меняет конфигурацию внешнего сервера.
    $previous = Read-EnvValue $envPath "SEARCH_ENABLED"
    if ($previous) { $previous } else { "true" }
} else {
    "false"
}
if (-not $searchUrl) { $searchUrl = "http://127.0.0.1:7700" }
$searchEnv = "# Поиск (deploy\installers\setup-search.ps1)`nSEARCH_ENABLED=$searchEnabled`nMEILISEARCH_URL=$searchUrl`nMEILISEARCH_MASTER_KEY=$searchKey"
if (-not $secretKey) { $secretKey = New-Secret }
if (-not $jwtSecret) { $jwtSecret = New-Secret }
if (-not $revalidateSecret) { $revalidateSecret = New-Secret }
if (-not $pluginHostSecret) { $pluginHostSecret = New-Secret }
if (Test-Path $envPath) { Copy-Item $envPath "$envPath.bak.$(Get-Date -Format 'yyyyMMddHHmmss')" }

$redisUrl = $env:MDHAPS_REDIS_URL
if (-not $redisUrl) { $redisUrl = Read-EnvValue $envPath "REDIS_URL" }
if (-not $redisUrl) { $redisUrl = "redis://127.0.0.1:6379/0" }
$offsite = $env:MDHAPS_OFFSITE_DIR
$keyFile = $env:MDHAPS_BACKUP_KEY_FILE
if (-not $offsite -and -not $keyFile) {
    $offsite = Read-EnvValue $envPath "MDHAPS_OFFSITE_DIR"
    $keyFile = Read-EnvValue $envPath "MDHAPS_BACKUP_KEY_FILE"
}
$themeEndpoint = if ($theme -eq "studio") {
    "THEME_RUNTIME_URL=http://127.0.0.1:$portTheme/api/theme-runtime"
} else {
    "THEME_REVALIDATE_URL=http://127.0.0.1:$portTheme/api/revalidate"
}
$envContent = @"
# Создано установщиком MDHAPS $(Get-Date -Format 'yyyy-MM-dd HH:mm')
ENVIRONMENT=production
API_HOST=127.0.0.1
API_PORT=$portApi
SECRET_KEY=$secretKey
JWT_SECRET_KEY=$jwtSecret
DATABASE_URL=$databaseUrl
REDIS_URL=$redisUrl
MDHAPS_OFFSITE_DIR=$offsite
MDHAPS_BACKUP_KEY_FILE=$keyFile
$searchEnv
$keptEnv
CORS_ORIGINS=https://$domain
ADMIN_ORIGINS=https://$domain
ALLOWED_HOSTS=$domain,localhost,127.0.0.1
UPLOADS_DIR=$uploadsDir
CONFIG_DIR=$configDir
MDHAPS_THEME=$theme
$themeEndpoint
REVALIDATE_SECRET=$revalidateSecret
PLUGIN_HOST_URL=http://127.0.0.1:$portPlugins
PLUGIN_HOST_SECRET=$pluginHostSecret
"@
Write-TextFile $envPath ($envContent -replace "`r`n", "`n")
# .env читают только администраторы и SYSTEM (под ним работают сервисы NSSM)
& icacls $envPath /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" | Out-Null
if ($LASTEXITCODE) { Stop-Install "Не удалось закрыть доступ к защищённым данным" }
Write-Success ".env создан: $envPath"

Write-Step "Создание таблиц и администратора..."
$initLog = Join-Path $logDir "init_db.log"
$env:PYTHONIOENCODING = "utf-8"
$oldSiteName = $env:MDHAPS_SITE_NAME
$oldAdminEmail = $env:MDHAPS_ADMIN_EMAIL
$oldAdminPassword = $env:MDHAPS_ADMIN_PASSWORD
Push-Location $apiDir
try {
    $env:MDHAPS_SITE_NAME = $siteName
    $env:MDHAPS_ADMIN_EMAIL = $adminEmail
    $env:MDHAPS_ADMIN_PASSWORD = $adminPass
    Invoke-Logged "Инициализация базы" $initLog {
        & $pythonExe -I (Join-Path $installDir "deploy\installers\local.py") --initialize-server
    }
} finally {
    $env:MDHAPS_SITE_NAME = $oldSiteName
    $env:MDHAPS_ADMIN_EMAIL = $oldAdminEmail
    $env:MDHAPS_ADMIN_PASSWORD = $oldAdminPassword
    Pop-Location
}
Write-Success "База готова"

# ==================== ШАГ 5: ЗАВИСИМОСТИ NODE.JS ====================
Write-Header "Шаг 5: Зависимости Node.js"

Write-Step "pnpm install..."
$buildLog = Join-Path $logDir "build.log"
Push-Location $installDir
$savedHusky = $env:HUSKY
try {
    $env:HUSKY = "0"
    Invoke-Logged "pnpm install" $buildLog { pnpm install --frozen-lockfile --reporter=silent }
} finally {
    $env:HUSKY = $savedHusky
    Pop-Location
}

# ==================== ШАГ 6: СЕРВИСЫ ====================
Write-Header "Шаг 6: Windows-сервисы (NSSM)"

$nodeExe = (Get-Command node).Source
$nextBin = "node_modules\next\dist\bin\next"

foreach ($svc in @("mdhaps-api", "mdhaps-admin", "mdhaps-theme", "mdhaps-plugins")) {
    if (Get-Service -Name $svc -ErrorAction SilentlyContinue) {
        Write-Info "Удаление старого сервиса $svc..."
        Invoke-Quiet { nssm stop $svc }
        Invoke-Quiet { nssm remove $svc confirm }
    }
}

function New-NssmService([string]$Name, [string]$Display, [string]$Exe, [string]$Arguments, [string]$Dir, [string[]]$Environment, [string]$DependsOn, [string]$Account = "") {
    Write-Step "Создание $Name..."
    Invoke-Logged "nssm install $Name" $setupLog { nssm install $Name $Exe }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppParameters $Arguments }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppDirectory $Dir }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name DisplayName $Display }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name Start SERVICE_AUTO_START }
    $serviceLog = if ($Name -eq "mdhaps-plugins") { $pluginLogDir } else { $logDir }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppStdout (Join-Path $serviceLog "$Name.log") }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppStderr (Join-Path $serviceLog "$Name.log") }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppRotateFiles 1 }
    Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppRotateBytes 10485760 }
    if ($Environment) {
        Invoke-Logged "nssm $Name" $setupLog { nssm set $Name AppEnvironmentExtra @Environment }
    }
    if ($DependsOn) {
        Invoke-Logged "nssm $Name" $setupLog { nssm set $Name DependOnService $DependsOn }
    }
    if ($Account) {
        Invoke-Logged "nssm $Name" $setupLog { nssm set $Name ObjectName $Account }
    }
    Write-Success "$Name создан"
}

$redisService = if (Get-Service -Name "Memurai" -ErrorAction SilentlyContinue) { "Memurai" } else { "" }
# Плагины — под LocalService: без доступа к .env, базе и бэкапам (их ACL — только администраторы и SYSTEM)
$pluginLogDir = Join-Path $logDir "plugins"
New-Item -ItemType Directory -Path $pluginLogDir -Force | Out-Null
& icacls $pluginLogDir /grant:r "*S-1-5-19:(OI)(CI)M" | Out-Null
if ($LASTEXITCODE) { Stop-Install "Ошибка настройки прав для службы плагинов" }
New-NssmService "mdhaps-plugins" "MDHAPS Plugins" $nodeExe "dist\index.js" (Join-Path $installDir "core\plugin-host") `
    @("NODE_ENV=production", "PLUGINS_DIR=$pluginsDir", "PLUGIN_HOST_PORT=$portPlugins",
      "PLUGIN_HOST_SECRET=$pluginHostSecret", "MDHAPS_API_URL=http://127.0.0.1:$portApi/api") "" "NT AUTHORITY\LocalService"
New-NssmService "mdhaps-api" "MDHAPS API" $pythonExe `
    "-m uvicorn app.main:app --host 127.0.0.1 --port $portApi --no-access-log --proxy-headers --forwarded-allow-ips 127.0.0.1" `
    $apiDir @("PYTHONIOENCODING=utf-8") $redisService
New-NssmService "mdhaps-admin" "MDHAPS Admin" $nodeExe "$nextBin start -H 127.0.0.1 -p $portAdmin" `
    $adminDir @("NODE_ENV=production", "ADMIN_BASE_PATH=/admin") ""
New-NssmService "mdhaps-theme" "MDHAPS Site" $nodeExe "$nextBin start -H 127.0.0.1 -p $portTheme" `
    $themeDir @("NODE_ENV=production", "MDHAPS_API_URL=http://127.0.0.1:$portApi/api", "REVALIDATE_SECRET=$revalidateSecret") ""

if ($installSearch) {
    Write-Step "Поиск (Meilisearch)..."
    $searchPort = if ($env:MDHAPS_PORT_SEARCH) { [int]$env:MDHAPS_PORT_SEARCH } else { 0 }
    & (Join-Path $installDir "deploy\installers\setup-search.ps1") -InstallDir $installDir -Port $searchPort
}

# Ежедневный бэкап базы, загрузок и настроек в backups (хранятся 14 последних).
# В бэкапе есть .env с секретами: папка доступна только администраторам и SYSTEM.
$backupsDir = Join-Path $installDir "backups"
New-Item -ItemType Directory -Path $backupsDir -Force | Out-Null
& icacls $backupsDir /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE) { Stop-Install "Не удалось закрыть доступ к защищённым данным" }
$backupAction = New-ScheduledTaskAction -Execute $pythonExe `
    -Argument "scripts\backup.py create --keep 14" -WorkingDirectory $apiDir
$backupTrigger = New-ScheduledTaskTrigger -Daily -At "03:30"
$backupPrincipal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName "MDHAPS backup" -Action $backupAction -Trigger $backupTrigger `
    -Principal $backupPrincipal -Force | Out-Null
Write-Success "Ежедневный бэкап: задача планировщика «MDHAPS backup», папка $backupsDir"
if ($dbType -eq "postgresql" -and -not (Test-Command "pg_dump")) {
    Stop-Install "Для бэкапа PostgreSQL нужен pg_dump в PATH (клиент PostgreSQL той же версии, что сервер)"
}


# ==================== ШАГ 7: IIS ====================
Write-Header "Шаг 7: Настройка IIS"

# Сайт IIS указывает на отдельную пустую папку public: в корне установки лежат
# код, .env и база, и IIS не должен отдавать их как статику.
$publicDir = Join-Path $installDir "public"
New-Item -ItemType Directory -Path $publicDir -Force | Out-Null

# web.config: с сертификатом (привязка https у сайта) http перенаправляется на https.
# Проверочные файлы Let's Encrypt (.well-known/acme-challenge) IIS отдаёт сам, из public.
function Write-WebConfig([bool]$Https) {
    $httpsRules = ""
    $hsts = ""
    if ($Https) {
        $httpsRules = @"
        <rule name="MDHAPS HTTPS" stopProcessing="true">
          <match url="(.*)" />
          <conditions>
            <add input="{HTTPS}" pattern="^OFF$" />
          </conditions>
          <action type="Redirect" url="https://{HTTP_HOST}/{R:1}" redirectType="Permanent" />
        </rule>
"@
        # браузеры полгода открывают сайт только по https
        $hsts = @"
    <httpProtocol>
      <customHeaders>
        <remove name="Strict-Transport-Security" />
        <add name="Strict-Transport-Security" value="max-age=15552000" />
      </customHeaders>
    </httpProtocol>
"@
    }
    $webConfig = @"
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
        <rule name="ACME challenge" stopProcessing="true">
          <match url="^\.well-known/acme-challenge/" />
          <action type="None" />
        </rule>
$httpsRules        <rule name="MDHAPS API" stopProcessing="true">
          <match url="^(api|uploads)/(.*)" />
          <action type="Rewrite" url="http://127.0.0.1:$portApi/{R:1}/{R:2}" />
        </rule>
        <rule name="MDHAPS Admin" stopProcessing="true">
          <match url="^admin(/.*)?$" />
          <action type="Rewrite" url="http://127.0.0.1:$portAdmin/admin{R:1}" />
        </rule>
        <rule name="MDHAPS Site" stopProcessing="true">
          <match url="(.*)" />
          <action type="Rewrite" url="http://127.0.0.1:$portTheme/{R:1}" />
        </rule>
      </rules>
    </rewrite>
$hsts    <security>
      <requestFiltering>
        <!-- как client_max_body_size в nginx: загрузки до 10 МБ -->
        <requestLimits maxAllowedContentLength="12582912" />
      </requestFiltering>
    </security>
  </system.webServer>
</configuration>
"@
    Write-TextFile (Join-Path $publicDir "web.config") $webConfig
}

$siteNameIis = "MDHAPS-$domain"
function Test-HttpsBinding {
    return [bool](Get-WebBinding -Name $siteNameIis -Protocol https -ErrorAction SilentlyContinue)
}

Write-WebConfig (Test-HttpsBinding)
Write-Success "web.config создан: $publicDir"

if (-not (Get-Website -Name $siteNameIis -ErrorAction SilentlyContinue)) {
    $bound = Get-WebBinding -Port 80 -HostHeader $domain -ErrorAction SilentlyContinue
    if ($bound) {
        Write-Info "Привязка http://${domain}:80 уже занята другим сайтом IIS."
        Write-Info "Укажите у него физический путь $publicDir вручную."
    } else {
        New-Website -Name $siteNameIis -PhysicalPath $publicDir -Port 80 -HostHeader $domain | Out-Null
        Write-Success "Сайт IIS $siteNameIis создан (http://$domain)"
    }
} else {
    Set-ItemProperty "IIS:\Sites\$siteNameIis" -Name physicalPath -Value $publicDir
    Write-Success "Сайт IIS $siteNameIis обновлён"
}

if (Get-Website -Name $siteNameIis -ErrorAction SilentlyContinue) {
    Set-ItemProperty "IIS:\Sites\$siteNameIis" -Name logFile.logExtFileFlags -Value "Date,Time,Method,UriStem,HttpStatus,TimeTaken"
}

# HTTPS: сертификат Let's Encrypt через win-acme; он же создаёт задачу продления
if ($useHttps -and -not (Test-HttpsBinding) -and (Get-Website -Name $siteNameIis -ErrorAction SilentlyContinue)) {
    if (-not (Test-Command "wacs")) { Install-ChocoPackage "win-acme" "win-acme" }
    Write-Step "Сертификат Let's Encrypt для $domain..."
    $siteId = (Get-Website -Name $siteNameIis).Id
    $acmeLog = Join-Path $logDir "win-acme.log"
    $saved = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    wacs --source iis --siteid $siteId --host $domain --installation iis `
        --emailaddress $leEmail --accepttos --closeonfinish *>> $acmeLog
    $ErrorActionPreference = $saved
    if (Test-HttpsBinding) {
        Write-WebConfig $true
        Write-Success "HTTPS включён, http перенаправляется на https"
    } else {
        Write-Fail "Сертификат не получен (лог: $acmeLog). Сайт работает по http."
        Write-Info "Когда DNS домена будет указывать на сервер, запустите установщик ещё раз."
    }
}
$scheme = if (Test-HttpsBinding) { "https" } else { "http" }

# NEXT_PUBLIC_* фиксируются при сборке. Если сертификат не выдан, URL останутся на HTTP.
$publicUrl = "${scheme}://$domain"
$siteSettings = Join-Path $configDir "site-settings.json"
$settings = if (Test-Path $siteSettings) {
    Get-Content -Raw -Encoding UTF8 -LiteralPath $siteSettings | ConvertFrom-Json
} else {
    [PSCustomObject]@{ siteName = $siteName; adminEmail = $adminEmail }
}
$settings | Add-Member -NotePropertyName siteUrl -NotePropertyValue $publicUrl -Force
Write-TextFile $siteSettings ($settings | ConvertTo-Json -Depth 100)

Write-Step "Сборка админки и сайта для $publicUrl (несколько минут)..."
$env:ADMIN_BASE_PATH = "/admin"
$env:NEXT_PUBLIC_API_URL = "/"  # тот же домен
$env:NEXT_PUBLIC_SITE_URL = $publicUrl
$env:NEXT_PUBLIC_ADMIN_URL = "$publicUrl/admin"
$env:MDHAPS_API_URL = "http://127.0.0.1:$portApi/api"
$env:NEXT_TELEMETRY_DISABLED = "1"
Push-Location $installDir
try {
    Invoke-Logged "Сборка" $buildLog {
        pnpm turbo run build --filter=@mdhaps/admin "--filter=@mdhaps/theme-$theme" --filter=@mdhaps/plugin-host
    }
} finally { Pop-Location }
Write-Success "Сборка завершена"

Push-Location $apiDir
try {
    Invoke-Logged "Проверка первого бэкапа" $setupLog { & $pythonExe scripts\backup.py create --label installation --keep 2 }
} finally { Pop-Location }

Write-Step "Запуск сервисов..."
foreach ($svc in @("mdhaps-plugins", "mdhaps-api", "mdhaps-admin", "mdhaps-theme")) { Start-Service $svc }
Write-Success "Сервисы запущены"

# ==================== ШАГ 8: ПРОВЕРКА ====================
Write-Header "Шаг 8: Проверка"

function Test-Url([string]$Name, [string]$Url, [int]$Attempts = 30) {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    for ($i = 0; $i -lt $Attempts -and $timer.Elapsed.TotalSeconds -lt 180; $i++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -eq 200) { Write-Success "$Name : $Url"; return $true }
        } catch { }
        if ($i + 1 -lt $Attempts -and $timer.Elapsed.TotalSeconds -lt 180) { Start-Sleep -Seconds 2 }
    }
    Write-Fail "$Name не отвечает: $Url"
    return $false
}

$ok = $true
# First imports can take over a minute on a cold two-core VM. Still require HTTP 200.
$ok = (Test-Url "API" "http://127.0.0.1:$portApi/api/health/ready" 90) -and $ok
$ok = (Test-Url "Контроль сессий" "http://127.0.0.1:$portApi/api/health/editorial") -and $ok
$ok = (Test-Url "Админка" "http://127.0.0.1:$portAdmin/admin/login") -and $ok
$ok = (Test-Url "Сайт" "http://127.0.0.1:$portTheme/") -and $ok
& $pythonExe -I (Join-Path $installDir "deploy\installers\verify_theme.py") $theme $portTheme $portApi
if ($LASTEXITCODE -ne 0) { $ok = $false }
$ok = (Test-Url "Плагины" "http://127.0.0.1:$portPlugins/health") -and $ok
$searchUrl = Read-EnvValue $envPath "MEILISEARCH_URL"
if ($installSearch) { $ok = (Test-Url "Поиск" "$searchUrl/health") -and $ok }
if (-not $ok) {
    Write-Host ""
    Write-Host "  Логи сервисов: $logDir" -ForegroundColor Yellow
    Stop-Install "Установка не прошла проверку готовности"
}

if ($scheme -eq "https") {
    Invoke-Logged "Публичная проверка HTTPS" $setupLog { & $pythonExe "$installDir\deploy\operations\monitor.py" public --url "https://$domain" }
} else { Write-Info "Режим HTTP не допускается к публикации. Для входа требуется HTTPS." }

# ==================== ГОТОВО ====================
Write-Header "Установка завершена"

Write-Host "  Сайт:     ${scheme}://$domain/" -ForegroundColor Cyan
Write-Host "  Админка:  ${scheme}://$domain/admin" -ForegroundColor Cyan
Write-Host "  Вход:     $adminEmail" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Код:      $installDir" -ForegroundColor Gray
Write-Host "  Настройки API: $envPath" -ForegroundColor Gray
Write-Host "  Логи:     $logDir" -ForegroundColor Gray
Write-Host "  Сервисы:  nssm restart mdhaps-api | mdhaps-admin | mdhaps-theme | mdhaps-plugins" -ForegroundColor Gray
Write-Host "  Плагины:  папка и допуск версии в $pluginsDir\approved.json -> nssm restart mdhaps-plugins -> админка, Plugins" -ForegroundColor Gray
if ($installSearch) {
    Write-Host "  Поиск:    ${scheme}://$domain/search (служба mdhaps-search)" -ForegroundColor Gray
} else {
    Write-Host "  Поиск:    выключен; включить: $installDir\deploy\installers\setup-search.ps1" -ForegroundColor Gray
}
Write-Host "  Бэкапы:   $backupsDir (каждую ночь)" -ForegroundColor Gray
Write-Host "  Обновление: $installDir\deploy\installers\update.ps1" -ForegroundColor Gray
Write-Host ""
Write-Host "  Дальше:" -ForegroundColor Yellow
if ($scheme -eq "http") {
    Write-Host "    - HTTPS: запустите установщик ещё раз с MDHAPS_HTTPS=1 (данные и секреты сохранятся)" -ForegroundColor Gray
}

Write-Host ""
