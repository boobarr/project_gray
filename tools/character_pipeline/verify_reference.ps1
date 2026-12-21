# Read-only verification of the archived December character experiments.
$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot 'reference'
$files = @{}
foreach ($file in Get-ChildItem -LiteralPath $root -File -Recurse) {
    $name = $file.FullName.Substring($root.Length + 1).Replace('\', '/')
    if ($name -ne 'SHA256SUMS') { $files[$name] = $file.FullName }
}

$seen = @{}
foreach ($line in Get-Content -LiteralPath (Join-Path $root 'SHA256SUMS') -Encoding UTF8) {
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { throw "Malformed checksum entry $line" }
    $expected, $name = $Matches[1], $Matches[2]
    if ($seen.ContainsKey($name)) { throw "Duplicate checksum for $name" }
    if (!$files.ContainsKey($name)) { throw "Missing reference file $name" }
    if ((Get-FileHash -LiteralPath $files[$name] -Algorithm SHA256).Hash -ne $expected) {
        throw "Reference changed at $name"
    }
    $seen[$name] = $true
}
if ($seen.Count -ne $files.Count) { throw 'Unlisted files in reference directory' }

$renders = @(Import-Csv -LiteralPath (Join-Path $root 'renders.csv') -Encoding UTF8)
$raw = @{}
foreach ($row in $renders) {
    if ($raw.ContainsKey($row.raw)) { throw "Duplicate render $($row.raw)" }
    foreach ($path in @($row.raw, $row.guide)) {
        if (!$seen.ContainsKey($path)) { throw "Missing input $path" }
    }
    if ($row.anchor -and !$raw.ContainsKey($row.anchor)) { throw "Unresolved anchor $($row.anchor)" }
    $raw[$row.raw] = $true
}
foreach ($id in 'heavy_mohawk', 'tall_braids') {
    $bible = Get-Content -LiteralPath $files["bibles/$id/character_bible.json"] -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($view in 'front', 'side', 'back', 'iso35_front', 'iso35_rear') {
        $path = $bible.anchors.$view
        if ($path -ne "bibles/$id/$view.png" -or !$raw.ContainsKey($path)) { throw "Invalid $view for $id" }
    }
    foreach ($direction in 'front', 'rear') {
        foreach ($phase in 'f1_contact_L', 'f2_passing_L', 'f3_contact_R', 'f4_passing_R') {
            $path = "walks/${id}_$direction/raw/$phase.png"
            if (!$raw.ContainsKey($path)) { throw "Missing walk frame $path" }
        }
    }
}
if ($raw.Count -ne 26) { throw 'Expected 10 standing views and 16 walk frames' }
Write-Output "Verified $($seen.Count) archived files, 10 standing views and 16 walk frames."
