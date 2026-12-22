#Requires -Version 7.4
#Requires -RunAsAdministrator
<#
.SYNOPSIS
Run the compatibility driver through a disposable loopback IIS + ARR site.
.EXAMPLE
& ./tests/compatibility/iis.ps1 -WorkDir $work -Python $python -Script ./tests/compatibility/profile.py -ScriptArgs @($old,$new,(Join-Path $work cert.pem))
.NOTES
Use a fresh certificate and key in WorkDir with IP SAN 127.0.0.1.
The driver owns the three upstream processes. No trust root or server-wide
proxy settings are installed. ValidateOnly checks the template without IIS writes.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkDir,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Script,
    [string[]]$ScriptArgs = @(),
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version Latest
$work = (Get-Item -LiteralPath $WorkDir -ErrorAction Stop).FullName
$pythonExe = (Get-Item -LiteralPath $Python -ErrorAction Stop).FullName
$driver = (Get-Item -LiteralPath $Script -ErrorAction Stop).FullName
$installer = Join-Path $PSScriptRoot '../../deploy/installers/install.ps1'
$portApi, $portAdmin, $portTheme = 63611, 63612, 63613
$ipPort = '127.0.0.1:63610'
$binding = $ipPort + ':'
$id = [Guid]::NewGuid().ToString()
$name = 'MDHAPS-Drill-' + $id
$publicDir = Join-Path $work $name
$configPath = Join-Path $publicDir 'web.config'
$Utf8NoBom = [Text.UTF8Encoding]::new($false)

# Import exactly the two function definitions. Never execute the installer.
$parseErrors = $null
$ast = [Management.Automation.Language.Parser]::ParseInput(
    [IO.File]::ReadAllText($installer), [ref]$null, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'Cannot parse install.ps1' }
foreach ($functionName in 'Write-TextFile', 'Write-WebConfig') {
    $definitions = @($ast.FindAll({
        param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $functionName
    }, $false))
    if ($definitions.Count -ne 1) { throw "Missing or duplicate installer function $functionName" }
    . ([scriptblock]::Create($definitions[0].Extent.Text))
}

function Assert-DrillBindingsFree([Microsoft.Web.Administration.ServerManager]$Manager) {
    $listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    foreach ($listener in $listeners) {
        if ($listener.Port -in (63610..63613)) { throw "Port $($listener.Port) already in use" }
    }
    foreach ($existing in $Manager.Sites) {
        foreach ($item in $existing.Bindings) {
            if ($item.BindingInformation -match ':6361[0-3]:') { throw 'Existing IIS binding in drill range' }
        }
    }
    foreach ($kind in 'sslcert', 'urlacl') {
        $result = & netsh.exe http show $kind
        if ($LASTEXITCODE -ne 0) { throw "Cannot inspect HTTP.sys $kind" }
        if ($result -match ':6361[0-3](?![0-9])') { throw "Existing HTTP.sys $kind in drill range" }
    }
    if ($Manager.Sites[$name] -or $Manager.ApplicationPools[$name]) { throw 'Drill name in use' }
    $config = $Manager.GetApplicationHostConfiguration()
    [void]$config.GetSection('system.webServer/rewrite/rules')
    $proxy = $config.GetSection('system.webServer/proxy')
    if (!$proxy.GetAttributeValue('enabled') -or !$proxy.GetAttributeValue('preserveHostHeader')) {
        throw 'Preconfigured ARR proxy with preserveHostHeader required'
    }
    if ((Get-Service -Name W3SVC).Status -ne 'Running') { throw 'IIS must already be running' }
}

function Remove-DrillSite {
    $cleanupManager = [Microsoft.Web.Administration.ServerManager]::new()
    try {
        $drillSite = $cleanupManager.Sites[$name]
        if ($drillSite) {
            $app = $drillSite.Applications['/']
            if ($app.ApplicationPoolName -ne $name -or $app.VirtualDirectories['/'].PhysicalPath -ne $publicDir) {
                throw 'Drill site ownership changed'
            }
            $cleanupManager.Sites.Remove($drillSite)
        }
        $drillPool = $cleanupManager.ApplicationPools[$name]
        if ($drillPool) {
            foreach ($otherSite in $cleanupManager.Sites) {
                foreach ($app in $otherSite.Applications) {
                    if ($app.ApplicationPoolName -eq $name) { throw 'Drill pool has another user' }
                }
            }
            $cleanupManager.ApplicationPools.Remove($drillPool)
        }
        $cleanupManager.CommitChanges()
    } finally {
        $cleanupManager.Dispose()
    }
}

function Remove-DrillBinding {
    $current = (& netsh.exe http show sslcert "ipport=$ipPort") -join ' '
    if ($LASTEXITCODE -ne 0) {
        $all = & netsh.exe http show sslcert
        if ($LASTEXITCODE -ne 0 -or $all -match [regex]::Escape($ipPort)) {
            throw 'Cannot verify drill binding removal'
        }
        return
    }
    if ($current -notmatch $thumbprint -or $current -notmatch $id) {
        throw 'SSL binding ownership changed, skipping removal'
    }
    & netsh.exe http delete sslcert "ipport=$ipPort" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot remove drill SSL binding' }
}

$committing = $false
$bound = $false
$stored = $false
$directoryCreated = $false
$cleanupErrors = [Collections.Generic.List[string]]::new()
try {
    New-Item -ItemType Directory -Path $publicDir -ErrorAction Stop | Out-Null
    $directoryCreated = $true
    Write-WebConfig $true
    [xml]$xml = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8
    $rules = $xml.configuration.'system.webServer'.rewrite.rules.rule
    foreach ($port in $portApi, $portAdmin, $portTheme) {
        if (-not ($rules.action | Where-Object { $_.GetAttribute('url').StartsWith("http://127.0.0.1:$port/") })) {
            throw "Missing rewrite rule for port $port"
        }
    }
    if ($ValidateOnly) {
        Write-Output 'IIS installer template validated, no site created.'
        return
    }
    Add-Type -Path "$env:windir\System32\inetsrv\Microsoft.Web.Administration.dll"
    $manager = [Microsoft.Web.Administration.ServerManager]::new()
    try {
        Assert-DrillBindingsFree $manager
        # Only the random public directory, never the work tree or private key.
        $acl = Get-Acl -LiteralPath $publicDir
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            [Security.Principal.SecurityIdentifier]::new('S-1-5-32-568'),
            'ReadAndExecute', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))
        Set-Acl -LiteralPath $publicDir -AclObject $acl

        $certificate = [Security.Cryptography.X509Certificates.X509Certificate2]::CreateFromPemFile(
            (Join-Path $work 'cert.pem'), (Join-Path $work 'key.pem'))
        try {
            if (!$certificate.MatchesHostname('127.0.0.1', $false, $false)) { throw 'Certificate requires IP SAN 127.0.0.1' }
            $thumbprint = $certificate.Thumbprint
            $certPath = "Cert:\LocalMachine\My\$thumbprint"
            if (Test-Path -LiteralPath $certPath) { throw 'Use a fresh test certificate' }
            $pfx = $certificate.Export([Security.Cryptography.X509Certificates.X509ContentType]::Pfx)
            $flags = [Security.Cryptography.X509Certificates.X509KeyStorageFlags]'MachineKeySet, PersistKeySet'
            $persisted = [Security.Cryptography.X509Certificates.X509Certificate2]::new($pfx, [string]::Empty, $flags)
            $store = [Security.Cryptography.X509Certificates.X509Store]::new('My', 'LocalMachine')
            try {
                $store.Open('ReadWrite')
                $store.Add($persisted)
                $stored = $true
            } finally {
                $store.Dispose()
                $persisted.Dispose()
                [Array]::Clear($pfx, 0, $pfx.Length)
            }
        } finally {
            $certificate.Dispose()
        }

        & netsh.exe http add sslcert "ipport=$ipPort" "certhash=$thumbprint" "appid={$id}" certstorename=MY | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Cannot add loopback SSL binding' }
        $bound = $true
        $pool = $manager.ApplicationPools.Add($name)
        $pool.ManagedRuntimeVersion = ''
        $site = $manager.Sites.Add($name, 'https', $binding, $publicDir)
        $site.Applications['/'].ApplicationPoolName = $name
        $site.LogFile.Enabled = $false
        $site.ServerAutoStart = $true
        $committing = $true
        $manager.CommitChanges()
    } finally {
        $manager.Dispose()
    }
    Write-Output "Temporary IIS site $name on https://$ipPort"
    & $pythonExe $driver @ScriptArgs
    if ($LASTEXITCODE -ne 0) { throw "Compatibility driver failed with status $LASTEXITCODE" }
} finally {
    if ($committing) {
        try { Remove-DrillSite } catch { $cleanupErrors.Add($_.Exception.Message) }
    }
    if ($bound) {
        try { Remove-DrillBinding } catch { $cleanupErrors.Add($_.Exception.Message) }
    }
    if ($stored) {
        try { Remove-Item -LiteralPath $certPath -DeleteKey -Force } catch { $cleanupErrors.Add($_.Exception.Message) }
    }
    if ($directoryCreated) {
        try {
            [IO.File]::Delete($configPath)
            [IO.Directory]::Delete($publicDir, $false)
        } catch { $cleanupErrors.Add($_.Exception.Message) }
    }
    if ($cleanupErrors.Count) { throw "Cleanup required for $name. $($cleanupErrors -join ' / ')" }
}
