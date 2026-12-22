#Requires -RunAsAdministrator
<#
.SYNOPSIS
    MDHAPS CMS - поиск (Meilisearch) для установки на Windows
.DESCRIPTION
    Ставит Meilisearch (служба mdhaps-search, только 127.0.0.1), прописывает адрес и ключ
    в core\api\.env и заполняет индекс из базы. Повторный запуск безопасен.
    Вызывается из install.ps1 и update.ps1; на установке без поиска его можно запустить
    отдельно, чтобы поиск включить.

    Индекс поиска строится из базы, поэтому в бэкапы он не входит: при смене версии
    Meilisearch старые данные удаляются и индекс заполняется заново.
.EXAMPLE
    C:\Sites\mdhaps\deploy\installers\setup-search.ps1
#>
param(
    [string]$InstallDir = "",
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$MEILISEARCH_VERSION = "1.13.3"  # совместима с Python-клиентом из core\api\requirements.txt
$SERVICE = "mdhaps-search"
$Utf8NoBom = New-Object System.Text.UTF8Encoding $false

function Write-Step([string]$Text) { Write-Host "► $Text" -ForegroundColor Yellow }
function Write-Success([string]$Text) { Write-Host "✓ $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "  $Text" -ForegroundColor Gray }

# Внешняя программа; stderr в Windows PowerShell 5.1 иначе считается ошибкой
function Invoke-Native([scriptblock]$Command) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $global:LASTEXITCODE = 0
        $out = (& $Command 2>&1) -join "`n"
        return @{ Code = $LASTEXITCODE; Output = $out }
    } finally { $ErrorActionPreference = $saved }
}

if (-not $InstallDir) { $InstallDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$apiDir = Join-Path $InstallDir "core\api"
$envPath = Join-Path $apiDir ".env"
$pythonExe = Join-Path $apiDir "venv\Scripts\python.exe"
$logDir = Join-Path $InstallDir "logs"
$searchDir = Join-Path $InstallDir "search"
$dataDir = Join-Path $searchDir "data"
$exe = Join-Path $searchDir "meilisearch.exe"
if (-not ((Test-Path $envPath) -and (Test-Path $pythonExe))) {
    throw "В $InstallDir нет установленного MDHAPS (нет core\api\.env или venv)"
}
New-Item -ItemType Directory -Path $logDir, $searchDir -Force | Out-Null

function Read-EnvValue([string]$Key) {
    $line = Get-Content $envPath | Where-Object { $_ -match "^$Key=" } | Select-Object -Last 1
    if ($line) { return $line.Substring($Key.Length + 1) }
    return ""
}

$existing = Get-Service -Name $SERVICE -ErrorAction SilentlyContinue
# Порт: из прежней установки, иначе параметр или 7700
if (-not $Port -and $existing) {
    $params = (Invoke-Native { nssm get $SERVICE AppParameters }).Output
    if ($params -match '--http-addr 127\.0\.0\.1:(\d+)') { $Port = [int]$Matches[1] }
}
if (-not $Port) { $Port = 7700 }

# ---------- Программа ----------
$installed = ""
if (Test-Path $exe) { $installed = ((Invoke-Native { & $exe --version }).Output -split ' ')[-1].Trim() }
if ($installed -ne $MEILISEARCH_VERSION) {
    Write-Step "Загрузка Meilisearch $MEILISEARCH_VERSION..."
    $tmp = "$exe.download"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
    Invoke-WebRequest -UseBasicParsing -OutFile $tmp `
        -Uri "https://github.com/meilisearch/meilisearch/releases/download/v$MEILISEARCH_VERSION/meilisearch-windows-amd64.exe"
    if ((Invoke-Native { & $tmp --version }).Code -ne 0) {
        Remove-Item $tmp -Force
        throw "Скачанный Meilisearch не запускается"
    }
    if ($existing) { Invoke-Native { nssm stop $SERVICE } | Out-Null }
    Move-Item $tmp $exe -Force
    # База другой версии Meilisearch не откроется; индекс будет заполнен заново ниже
    if ($installed -and (Test-Path $dataDir)) {
        Write-Info "Версия изменилась ($installed -> $MEILISEARCH_VERSION): индекс будет построен заново"
        Remove-Item $dataDir -Recurse -Force
    }
}
Write-Success "Meilisearch $MEILISEARCH_VERSION"

# ---------- Ключ и адрес в .env ----------
$masterKey = Read-EnvValue "MEILISEARCH_MASTER_KEY"
if (-not $masterKey) {
    $buffer = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($buffer) } finally { $rng.Dispose() }
    $masterKey = -join ($buffer | ForEach-Object { $_.ToString("x2") })
}
$searchUrl = "http://127.0.0.1:$Port"
$envChanged = ((Read-EnvValue "SEARCH_ENABLED") -ne "true") -or ((Read-EnvValue "MEILISEARCH_URL") -ne $searchUrl) -or ((Read-EnvValue "MEILISEARCH_MASTER_KEY") -ne $masterKey)
if ($envChanged) {
    # прежние строки поиска (и комментарий к ним) заменяются новыми
    $lines = @(Get-Content $envPath | Where-Object { $_ -notmatch '^(SEARCH_ENABLED|MEILISEARCH_URL|MEILISEARCH_MASTER_KEY)=' -and $_ -notmatch '^# Поиск' })
    $lines += "# Поиск: служба mdhaps-search (deploy\installers\setup-search.ps1)"
    $lines += "SEARCH_ENABLED=true"
    $lines += "MEILISEARCH_URL=$searchUrl"
    $lines += "MEILISEARCH_MASTER_KEY=$masterKey"
    # тот же файл: права доступа к нему сохраняются
    [IO.File]::WriteAllText($envPath, (($lines -join "`n") + "`n"), $Utf8NoBom)
}

# ---------- Служба ----------
if ($existing) {
    Invoke-Native { nssm stop $SERVICE } | Out-Null
    Invoke-Native { nssm remove $SERVICE confirm } | Out-Null
}
Write-Step "Служба $SERVICE..."
$log = Join-Path $logDir "$SERVICE.log"
$arguments = "--env production --http-addr 127.0.0.1:$Port --db-path `"$dataDir\data.ms`" " +
    "--dump-dir `"$dataDir\dumps`" --snapshot-dir `"$dataDir\snapshots`" --no-analytics"
foreach ($step in @(
    { nssm install $SERVICE $exe },
    { nssm set $SERVICE AppParameters $arguments },
    { nssm set $SERVICE AppDirectory $searchDir },
    { nssm set $SERVICE DisplayName "MDHAPS Search" },
    { nssm set $SERVICE Start SERVICE_AUTO_START },
    { nssm set $SERVICE AppEnvironmentExtra "MEILI_MASTER_KEY=$masterKey" },
    { nssm set $SERVICE AppStdout $log },
    { nssm set $SERVICE AppStderr $log },
    { nssm set $SERVICE AppRotateFiles 1 },
    { nssm set $SERVICE AppRotateBytes 10485760 }
)) {
    $result = Invoke-Native $step
    if ($result.Code -ne 0) { throw "nssm: $($result.Output)" }
}
# Своя виртуальная учётная запись: в индексе есть и черновики, а плагины (LocalService)
# не должны их читать. Старые NSSM её не умеют — тогда LocalService.
$account = "NT SERVICE\$SERVICE"
if ((Invoke-Native { nssm set $SERVICE ObjectName $account }).Code -ne 0) {
    $account = "NT AUTHORITY\LocalService"
    Write-Info "NSSM не поддерживает виртуальные учётные записи: служба работает под LocalService"
    Invoke-Native { nssm set $SERVICE ObjectName $account } | Out-Null
}
New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
Invoke-Native { icacls $dataDir /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "${account}:(OI)(CI)M" } | Out-Null
Invoke-Native { icacls $logDir /grant "${account}:(OI)(CI)M" } | Out-Null
Start-Service $SERVICE

$healthy = $false
for ($i = 0; $i -lt 30 -and -not $healthy; $i++) {
    try { $healthy = (Invoke-WebRequest -Uri "$searchUrl/health" -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200 }
    catch { Start-Sleep -Seconds 1 }
}
if (-not $healthy) { throw "Meilisearch не запустился, лог: $log" }
Write-Success "Служба ${SERVICE}: $searchUrl"

# ---------- Индекс ----------
Write-Step "Заполнение индекса из базы..."
$env:PYTHONIOENCODING = "utf-8"
Push-Location $apiDir
try { $result = Invoke-Native { & $pythonExe "scripts\reindex_search.py" } } finally { Pop-Location }
if ($result.Code -ne 0) { Write-Host $result.Output; throw "Не удалось заполнить индекс" }
$indexed = ($result.Output -split "`n" | Where-Object { $_ -match '^Indexed' } | Select-Object -Last 1)
Write-Success $(if ($indexed) { $indexed } else { "Индекс заполнен" })

# работающий API прочитал .env при запуске: без перезапуска он не узнает ключ
$api = Get-Service -Name "mdhaps-api" -ErrorAction SilentlyContinue
if ($envChanged -and $api -and $api.Status -eq "Running") { Restart-Service "mdhaps-api" }
