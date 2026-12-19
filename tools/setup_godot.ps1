# Installs this project's own copy of Godot into tools/godot, separate from
# any other Godot install on the machine.
#
# - Version is pinned in tools/GODOT_VERSION (official release, standard build, not .NET).
# - The download is verified against the official SHA512 checksums.
# - A _sc_ file is placed next to the editor to turn on self-contained mode,
#   so editor settings and caches stay in tools/godot/editor_data instead of
#   the shared %APPDATA%\Godot folder used by other projects.

$ErrorActionPreference = 'Stop'
$version = (Get-Content (Join-Path $PSScriptRoot 'GODOT_VERSION') -Raw).Trim()
$dir = Join-Path $PSScriptRoot 'godot'
$zipName = "Godot_v$version`_win64.exe.zip"
$base = "https://github.com/godotengine/godot/releases/download/$version"

if (Test-Path (Join-Path $dir "Godot_v$version`_win64.exe")) {
    Write-Host "Godot $version is already installed in $dir"
    exit 0
}

New-Item -ItemType Directory -Force $dir | Out-Null
$zip = Join-Path $dir $zipName
$sums = Join-Path $dir 'SHA512-SUMS.txt'
Invoke-WebRequest "$base/$zipName" -OutFile $zip
Invoke-WebRequest "$base/SHA512-SUMS.txt" -OutFile $sums

$expected = ((Select-String -Path $sums -Pattern ([regex]::Escape($zipName))).Line -split '\s+')[0]
$actual = (Get-FileHash $zip -Algorithm SHA512).Hash.ToLower()
if ($expected -ne $actual) { throw "Checksum mismatch for $zipName" }

Expand-Archive $zip -DestinationPath $dir -Force
Remove-Item $zip, $sums
New-Item -ItemType File -Force (Join-Path $dir '_sc_') | Out-Null
Write-Host "Installed Godot $version (self-contained) in $dir"
