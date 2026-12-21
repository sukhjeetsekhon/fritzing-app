<#
.SYNOPSIS
  Zero-dependency Windows installer for Fritzing (downloads pre-built binary,
  extracts to %LOCALAPPDATA%\Fritzing, creates Desktop & Start Menu shortcuts,
  and launches Fritzing).

.EXAMPLE
  irm https://raw.githubusercontent.com/sukhjeetsekhon/fritzing-app/develop/install_fritzing.ps1 | iex
#>
param(
    [string]$Version = "",
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"

$Repo = "sukhjeetsekhon/fritzing-app"
$AssetName = "Fritzing-windows-x64.zip"
$InstallDir = Join-Path $env:LOCALAPPDATA "Fritzing"

if (-not [Environment]::Is64BitOperatingSystem) {
    throw "64-bit Windows is required to run the pre-built Fritzing package."
}

Write-Host "[Fritzing Installer] Detecting latest release for Windows (x64)..." -ForegroundColor Cyan

$Headers = @{ "User-Agent" = "fritzing-installer/1.0" }
$DownloadUrl = $null
$ReleaseTag = $Version

try {
    if ($Version) {
        $Rel = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/releases/tags/$Version" -Headers $Headers
    } else {
        $Releases = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/releases?per_page=10" -Headers $Headers
        $Rel = $Releases | Where-Object {
            ($_.assets | Where-Object { $_.name -eq $AssetName }).Count -gt 0
        } | Select-Object -First 1
    }
    if ($Rel) {
        $ReleaseTag = $Rel.tag_name
        $Asset = $Rel.assets | Where-Object { $_.name -eq $AssetName } | Select-Object -First 1
        if ($Asset) {
            $DownloadUrl = $Asset.browser_download_url
        }
    }
} catch {
    Write-Warning "GitHub API lookup failed ($($_.Exception.Message)); falling back to 'latest' tag."
}

if (-not $DownloadUrl) {
    $Tag = if ($Version) { $Version } else { "latest" }
    $ReleaseTag = $Tag
    $DownloadUrl = "https://github.com/$Repo/releases/download/$Tag/$AssetName"
}

$TempZip = Join-Path $env:TEMP $AssetName
Write-Host "[Fritzing Installer] Downloading $ReleaseTag ($AssetName)..." -ForegroundColor Cyan
try {
    Invoke-WebRequest -Uri $DownloadUrl -OutFile $TempZip -UseBasicParsing
} catch {
    throw "Failed to download $DownloadUrl ($($_.Exception.Message)). If this is a newly pushed repo, check that the GitHub Actions build has finished and published a release at https://github.com/$Repo/releases"
}

if (Test-Path $InstallDir) {
    Write-Host "[Fritzing Installer] Removing previous installation at $InstallDir..." -ForegroundColor Cyan
    Remove-Item -Path $InstallDir -Recurse -Force
}
New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null

Write-Host "[Fritzing Installer] Extracting to $InstallDir..." -ForegroundColor Cyan
Expand-Archive -Path $TempZip -DestinationPath $InstallDir -Force
Remove-Item -Path $TempZip -Force -ErrorAction SilentlyContinue

$ExePath = Join-Path $InstallDir "Fritzing.exe"
if (-not (Test-Path $ExePath)) {
    throw "Fritzing.exe was not found in $InstallDir after extraction."
}

function New-FritzingShortcut {
    param([string]$ShortcutPath, [string]$TargetPath, [string]$WorkingDir)
    $WshShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $TargetPath
    $Shortcut.WorkingDirectory = $WorkingDir
    $Shortcut.IconLocation = "$TargetPath,0"
    $Shortcut.Description = "Fritzing Electronic Design Automation"
    $Shortcut.Save()
}

$DesktopDir = [Environment]::GetFolderPath("Desktop")
$DesktopLnk = Join-Path $DesktopDir "Fritzing.lnk"
New-FritzingShortcut -ShortcutPath $DesktopLnk -TargetPath $ExePath -WorkingDir $InstallDir

$StartMenuDir = Join-Path ([Environment]::GetFolderPath("Programs")) ""
$StartMenuLnk = Join-Path $StartMenuDir "Fritzing.lnk"
New-FritzingShortcut -ShortcutPath $StartMenuLnk -TargetPath $ExePath -WorkingDir $InstallDir

Write-Host "[Fritzing Installer] Installed to $InstallDir" -ForegroundColor Green
Write-Host "[Fritzing Installer] Created shortcuts: $DesktopLnk and $StartMenuLnk" -ForegroundColor Green

if (-not $NoLaunch) {
    Write-Host "[Fritzing Installer] Launching Fritzing..." -ForegroundColor Cyan
    Start-Process -FilePath $ExePath -WorkingDirectory $InstallDir
}
