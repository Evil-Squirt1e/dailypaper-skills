[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$VaultPath,

    [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex')
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $VaultPath -PathType Container)) {
    throw "Vault path does not exist or is not a directory: $VaultPath"
}

$vaultFullPath = (Get-Item -LiteralPath $VaultPath).FullName
$codexHomeFullPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath(
    $CodexHome
)
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$sourceSkills = Join-Path $repositoryRoot 'skills'

if (-not (Test-Path -LiteralPath $sourceSkills -PathType Container)) {
    throw "Repository skills directory does not exist: $sourceSkills"
}

$managedTargets = @(
    '_shared',
    'daily-papers',
    'daily-papers-fetch',
    'daily-papers-review',
    'daily-papers-notes',
    'paper-reader',
    'generate-mocs'
)

$skillsDestination = Join-Path $codexHomeFullPath 'skills'
$existingTargets = @(
    $managedTargets | Where-Object {
        Test-Path -LiteralPath (Join-Path $skillsDestination $_)
    }
)
$backupPath = $null

if ($existingTargets.Count -gt 0) {
    $backupRoot = Join-Path $codexHomeFullPath 'skill-backups'
    $timestamp = Get-Date -Format 'yyyyMMdd-HHmmssfff'
    $backupPath = Join-Path $backupRoot "dailypaper-skills-$timestamp"
    New-Item -ItemType Directory -Path $backupPath -Force | Out-Null

    foreach ($targetName in $existingTargets) {
        $targetPath = Join-Path $skillsDestination $targetName
        Copy-Item -LiteralPath $targetPath -Destination $backupPath -Recurse -Force
        Remove-Item -LiteralPath $targetPath -Recurse -Force
    }
}

New-Item -ItemType Directory -Path $skillsDestination -Force | Out-Null
foreach ($sourceItem in Get-ChildItem -LiteralPath $sourceSkills -Force) {
    Copy-Item -LiteralPath $sourceItem.FullName `
        -Destination $skillsDestination `
        -Recurse `
        -Force
}

$configPath = Join-Path $skillsDestination '_shared\user-config.local.json'
$config = [ordered]@{
    paths = [ordered]@{
        obsidian_vault = $vaultFullPath
    }
}
$configJson = ($config | ConvertTo-Json -Depth 3) + [Environment]::NewLine
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($configPath, $configJson, $utf8NoBom)

foreach ($sourceItem in Get-ChildItem -LiteralPath $sourceSkills -Force) {
    Write-Output "Installed: $(Join-Path $skillsDestination $sourceItem.Name)"
}
Write-Output "Configuration: $configPath"
if ($null -ne $backupPath) {
    Write-Output "Backup: $backupPath"
}
