[CmdletBinding()]
param(
    [string]$EngineRoot,
    [string]$WorkRoot = $env:TEMP,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$pluginRoot = $PSScriptRoot
$projectRoot = Split-Path -Parent (Split-Path -Parent $pluginRoot)
$project = Get-Content (Join-Path $projectRoot 'LiuShiJI.uproject') -Raw | ConvertFrom-Json
$association = $project.EngineAssociation

if (-not $EngineRoot) {
    $registration = Get-ItemProperty "HKLM:\SOFTWARE\EpicGames\Unreal Engine\$association" -ErrorAction SilentlyContinue
    $EngineRoot = $registration.InstalledDirectory

    if (-not $EngineRoot) {
        $launcherFile = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
        if (Test-Path -LiteralPath $launcherFile) {
            $installations = (Get-Content -LiteralPath $launcherFile -Raw | ConvertFrom-Json).InstallationList
            $installation = $installations | Where-Object { $_.AppName -eq "UE_$association" } | Select-Object -First 1
            $EngineRoot = $installation.InstallLocation
        }
    }
}

if (-not $EngineRoot) {
    throw 'Unreal Engine installation not found. Pass -EngineRoot with your local UE installation directory.'
}

$uat = Join-Path $EngineRoot 'Engine\Build\BatchFiles\RunUAT.bat'
$engineModules = Join-Path $EngineRoot 'Engine\Binaries\Win64\UnrealEditor.modules'
if (-not (Test-Path -LiteralPath $uat) -or -not (Test-Path -LiteralPath $engineModules)) {
    throw "Invalid Windows editor installation: $EngineRoot"
}

$engineBuildId = (Get-Content -LiteralPath $engineModules -Raw | ConvertFrom-Json).BuildId
$binaryDir = Join-Path $pluginRoot 'Binaries\Win64'
$manifest = Join-Path $binaryDir 'UnrealEditor.modules'
$dllName = 'UnrealEditor-LiuShiJILiquid.dll'

if (-not $Force -and (Test-Path -LiteralPath $manifest) -and (Test-Path -LiteralPath (Join-Path $binaryDir $dllName))) {
    $moduleInfo = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
    if ($moduleInfo.BuildId -eq $engineBuildId -and $moduleInfo.Modules.LiuShiJILiquid -eq $dllName) {
        Write-Host "Liquid plugin already matches editor BuildId $engineBuildId."
        return
    }
}

if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) {
    throw 'Close Unreal Editor before rebuilding the plugin.'
}

$workDirectory = Join-Path $WorkRoot ('LiuShiJILiquid-' + [guid]::NewGuid().ToString('N'))
$sourceDirectory = Join-Path $workDirectory 'SourcePlugin'
$packageDirectory = Join-Path $workDirectory 'Package'
New-Item -ItemType Directory -Path $sourceDirectory -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $pluginRoot 'Source') -Destination $sourceDirectory -Recurse
$descriptor = 'LiuShiJILiquid.uplugin'
Copy-Item -LiteralPath (Join-Path $pluginRoot $descriptor) -Destination $sourceDirectory

# Staging avoids compiler problems when the project path contains non-ASCII characters.
& $uat BuildPlugin "-Plugin=$(Join-Path $sourceDirectory $descriptor)" "-Package=$packageDirectory" -Rocket -NoTargetPlatforms -NoP4
if ($LASTEXITCODE -ne 0) {
    throw "Plugin build failed. See build output and $workDirectory."
}

$packageBin = Join-Path $packageDirectory 'Binaries\Win64'
$newManifest = Join-Path $packageBin 'UnrealEditor.modules'
$moduleInfo = Get-Content -LiteralPath $newManifest -Raw | ConvertFrom-Json
if ($moduleInfo.BuildId -ne $engineBuildId -or $moduleInfo.Modules.LiuShiJILiquid -ne $dllName -or -not (Test-Path -LiteralPath (Join-Path $packageBin $dllName))) {
    throw 'Compiled module does not match the selected editor build.'
}

New-Item -ItemType Directory -Path $binaryDir -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $packageBin $dllName), $newManifest -Destination $binaryDir -Force
Write-Host "Liquid plugin built for editor BuildId $engineBuildId."
Write-Host "Build workspace: $workDirectory"
