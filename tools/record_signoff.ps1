<#
.SYNOPSIS
Project Gray — Anti-Loophole "As Brent Sees It" Full-Game Playable Sign-Off Recorder & Verifier.

.DESCRIPTION
Hard Gate S1: Prevents isolated-scene / disabled-subsystem loopholes ("the Sable loophole").
  - ALWAYS boots the real production `application/run/main_scene` parsed directly from `project.godot`
    (no test-scene override flag exists).
  - Drives gameplay strictly via pure Godot InputEvents (`scripts/signoff_driver.gd`) with real GPU rendering
    (`--write-movie recording.ogv --fixed-fps 30`), never headless and never disabling NPCs, AI, UI, or lighting.
  - Enforces deterministic `exit 1` checks: zero Godot errors, exact main_scene match, expected live visible nodes,
    non-blank viewport, real pixel motion across the clip, and hash-locked source provenance (`source_sha256`).
  - Stores permanent local sign-off bundles under `tools/signoffs/<YYYYMMDD_HHMMSS>_<slug>/`
    (`recording.ogv`, optional `recording.mp4` if ffmpeg is present, `filmstrip.png`, `frames/`,
     `telemetry.json`, `console.log`, `manifest.json`, `SIGNOFF.md`).
  - `-VerifySignoff <dir>` exits 1 if ANY game file changed after recording OR if `SIGNOFF.md` has not been
    genuinely reviewed & signed off with timestamped video observations.

.EXAMPLE
  .\tools\record_signoff.ps1 -Slug "island_smoke" -Playbook .\tools\playbooks\smoke_island.json
  .\tools\record_signoff.ps1 -VerifySignoff .\tools\signoffs\20261219_131500_island_smoke
#>
param(
    [string]$Slug = "full_game",
    [string]$Playbook = "",
    [int]$DurationSec = 0,
    [int]$Fps = 0,
    [string[]]$ExpectedNodes = @(),
    [switch]$AllowStatic,
    [string]$VerifySignoff = "",
    [string]$RepoRoot = ""
)

$ErrorActionPreference = "Stop"
if (-not $RepoRoot) { $RepoRoot = Split-Path $PSScriptRoot -Parent }
$RepoRoot = (Resolve-Path $RepoRoot).Path
$ProjectGodot = Join-Path $RepoRoot "project.godot"
$GodotExe = Join-Path $RepoRoot "tools\godot\Godot_v4.8-stable_win64_console.exe"
$DriverPath = Join-Path $RepoRoot "scripts\signoff_driver.gd"
$SignoffsRoot = Join-Path $RepoRoot "tools\signoffs"

function Get-SourceFingerprint {
    param([string]$Root)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $candidates = @()
        $pg = Join-Path $Root "project.godot"
        if (Test-Path $pg) { $candidates += Get-Item $pg }
        foreach ($sub in @("scenes", "scripts", "assets", "shaders", "resources")) {
            $dir = Join-Path $Root $sub
            if (Test-Path $dir) {
                $candidates += Get-ChildItem $dir -Recurse -File | Where-Object {
                    $_.Extension -notin @(".import", ".uid", ".tmp")
                }
            }
        }
        $sorted = $candidates | Sort-Object { $_.FullName.Substring($Root.Length).Replace("\", "/").ToLowerInvariant() }
        $ms = New-Object System.IO.MemoryStream
        $enc = [System.Text.Encoding]::UTF8
        foreach ($f in $sorted) {
            $rel = $f.FullName.Substring($Root.Length).TrimStart("\").Replace("\", "/")
            $hdr = $enc.GetBytes("FILE:$rel`n")
            $ms.Write($hdr, 0, $hdr.Length)
            $bytes = [System.IO.File]::ReadAllBytes($f.FullName)
            $ms.Write($bytes, 0, $bytes.Length)
            $nl = $enc.GetBytes("`n")
            $ms.Write($nl, 0, $nl.Length)
        }
        $hashBytes = $sha.ComputeHash($ms.ToArray())
        $ms.Dispose()
        return ([System.BitConverter]::ToString($hashBytes).Replace("-", "").ToLowerInvariant())
    } finally {
        $sha.Dispose()
    }
}

function Get-MainSceneFromProject {
    param([string]$ProjFile)
    if (-not (Test-Path $ProjFile)) { throw "project.godot not found at $ProjFile" }
    $txt = Get-Content $ProjFile -Raw -Encoding UTF8
    if ($txt -match 'run/main_scene\s*=\s*"([^"]+)"') {
        return $Matches[1]
    }
    throw "Could not parse run/main_scene from $ProjFile"
}

function Test-AntiLoopholeHygiene {
    param([string]$Root, [string]$DriverFile)
    $violations = @()
    if (-not (Test-Path $DriverFile)) {
        $violations += "Missing scripts/signoff_driver.gd"
        return $violations
    }
    $drv = Get-Content $DriverFile -Raw -Encoding UTF8
    # SignoffDriver must stay strictly input-only + read-only telemetry
    if ($drv -match '\.\s*visible\s*=') { $violations += "signoff_driver.gd mutates node visibility (.visible =)" }
    if ($drv -match '\.\s*queue_free\s*\(') { $violations += "signoff_driver.gd frees external nodes (.queue_free())" }
    if ($drv -match 'set_process\s*\(\s*false\s*\)') { $violations += "signoff_driver.gd disables processing" }
    if ($drv -match 'set_physics_process\s*\(\s*false\s*\)') { $violations += "signoff_driver.gd disables physics" }

    # Check git diff for obvious bypass markers in game files
    $diffText = (& git -C $Root diff -- scripts/ scenes/ project.godot 2>$null) -join "`n"
    if ($diffText -match '\+.*(DEBUG_DISABLE|SKIP_NPC|DISABLE_NPC|DISABLE_AI|DISABLE_HUD|SIGNOFF_BYPASS)') {
        $violations += "Suspicious bypass marker found in git diff across game files"
    }
    return $violations
}

# ==============================================================================
# MODE 2: VERIFY AN EXISTING LOCAL SIGN-OFF BUNDLE (anti-stale + anti-rubberstamp)
# ==============================================================================
if ($VerifySignoff) {
    $dir = (Resolve-Path $VerifySignoff).Path
    $failures = @()
    foreach ($req in @("manifest.json", "filmstrip.png", "telemetry.json", "console.log", "SIGNOFF.md")) {
        if (-not (Test-Path (Join-Path $dir $req))) { $failures += "Missing required sign-off artifact: $req" }
    }
    if (-not ((Test-Path (Join-Path $dir "recording.mp4")) -or (Test-Path (Join-Path $dir "recording.ogv")))) {
        $failures += "Missing required recorded video (recording.mp4 or recording.ogv)"
    }
    if ($failures.Count -gt 0) {
        Write-Error ("SIGNOFF VERIFY FAILED: " + ($failures -join "; "))
        exit 1
    }

    $manifest = Get-Content (Join-Path $dir "manifest.json") -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not $manifest.gate_pass) {
        $failures += "manifest.json gate_pass is false (underlying recording failed automated checks)"
    }

    $curFp = Get-SourceFingerprint -Root $RepoRoot
    if ($curFp -ne $manifest.source_sha256) {
        $failures += "STALE RECORDING: game source fingerprint changed since recording (recorded=$($manifest.source_sha256.Substring(0,12)) vs current=$($curFp.Substring(0,12))). Re-record full game!"
    }

    $hygiene = Test-AntiLoopholeHygiene -Root $RepoRoot -DriverFile $DriverPath
    foreach ($v in $hygiene) { $failures += $v }

    $sigText = Get-Content (Join-Path $dir "SIGNOFF.md") -Raw -Encoding UTF8
    if ($sigText -notmatch '(?m)^Status:\s*SIGNED_OFF\s*$') {
        $failures += "SIGNOFF.md is not marked 'Status: SIGNED_OFF' (still pending review or rejected)"
    }
    $tsMatches = [regex]::Matches($sigText, '\b\d{2}:\d{2}\b')
    if ($tsMatches.Count -lt 2) {
        $failures += "SIGNOFF.md must contain at least 2 timestamped video observations (e.g. 00:00, 00:03) proving the recording was watched"
    }
    if ($sigText -match '(?m)^- \[ \] ') {
        $failures += "SIGNOFF.md still has unchecked '- [ ]' Full-Assembly Audit items"
    }

    $out = [PSCustomObject]@{
        verify_pass   = ($failures.Count -eq 0)
        signoff_dir   = $dir
        source_sha256 = $curFp
        recorded_at   = $manifest.timestamp_utc
        failures      = $failures
    }
    $out | ConvertTo-Json -Depth 4
    if ($failures.Count -gt 0) {
        Write-Error ("SIGNOFF VERIFY FAILED ({0} error(s)): {1}" -f $failures.Count, ($failures -join "; "))
        exit 1
    }
    Write-Output "SIGNOFF VERIFY PASS: Fresh, clean, hash-locked, and watched ($dir)"
    exit 0
}

# ==============================================================================
# MODE 1: RECORD REAL FULL-GAME PLAYABLE RUN + AUTOMATED HARDENING GATES
# ==============================================================================
if (-not (Test-Path $GodotExe)) { throw "Godot console binary not found at $GodotExe" }
$mainScene = Get-MainSceneFromProject -ProjFile $ProjectGodot

$preflightViolations = Test-AntiLoopholeHygiene -Root $RepoRoot -DriverFile $DriverPath
if ($preflightViolations.Count -gt 0) {
    Write-Error ("ANTI-LOOPHOLE PREFLIGHT FAILED: " + ($preflightViolations -join "; "))
    exit 1
}

# Load playbook (optional; defaults to 6s @ 30fps live world soak if omitted)
$pb = $null
if ($Playbook) {
    $pbPath = (Resolve-Path $Playbook).Path
    $pb = Get-Content $pbPath -Raw -Encoding UTF8 | ConvertFrom-Json
}
if ($DurationSec -le 0) { $DurationSec = if ($pb -and $pb.duration_sec) { [int]$pb.duration_sec } else { 6 } }
if ($Fps -le 0)         { $Fps         = if ($pb -and $pb.fps)          { [int]$pb.fps }          else { 30 } }
$autoSnaps = if ($pb -and $pb.auto_snapshots) { [int]$pb.auto_snapshots } else { 6 }

# Merge expected nodes (handling PowerShell -File comma-joined string edge case)
$expNodes = @()
if ($ExpectedNodes.Count -gt 0) {
    foreach ($raw in $ExpectedNodes) {
        foreach ($part in ($raw -split ",")) {
            $t = $part.Trim()
            if ($t) { $expNodes += $t }
        }
    }
} elseif ($pb -and $pb.expected_nodes) {
    foreach ($n in $pb.expected_nodes) { $expNodes += [string]$n }
}

$safeSlug = ($Slug -replace '[^a-zA-Z0-9_-]', '_').Trim('_')
if (-not $safeSlug) { $safeSlug = "full_game" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runDir = Join-Path $SignoffsRoot "${stamp}_${safeSlug}"
$framesDir = Join-Path $runDir "frames"
$tempAppData = Join-Path $runDir "_appdata"
New-Item -ItemType Directory -Force -Path $framesDir | Out-Null
New-Item -ItemType Directory -Force -Path $tempAppData | Out-Null

$videoOgv = Join-Path $runDir "recording.ogv"
$videoMp4 = Join-Path $runDir "recording.mp4"
$telemetryPath = Join-Path $runDir "telemetry.json"
$consolePath = Join-Path $runDir "console.log"
$driverCfgPath = Join-Path $runDir "_driver_config.json"

$targetFrames = $DurationSec * $Fps
$driverCfg = [PSCustomObject]@{
    frames_dir     = $framesDir
    telemetry_path = $telemetryPath
    target_frames  = $targetFrames
    fps            = $Fps
    auto_snapshots = $autoSnaps
    actions        = if ($pb -and $pb.actions) { $pb.actions } else { @() }
}
$driverCfg | ConvertTo-Json -Depth 10 | Set-Content $driverCfgPath -Encoding UTF8

# Capture exact git & source fingerprint BEFORE running
$gitSha = (& git -C $RepoRoot rev-parse --short HEAD 2>$null)
$dirtyFiles = @(& git -C $RepoRoot status --porcelain 2>$null | Where-Object { $_ -and ($_ -notmatch 'tools/signoffs/|tools/out/') })
$sourceSha = Get-SourceFingerprint -Root $RepoRoot

Write-Output ("=== RECORDING FULL GAME: {0} ({1}s @ {2}fps = {3} frames) ===" -f $mainScene, $DurationSec, $Fps, $targetFrames)
$prevAppData = $env:APPDATA
$prevCfg = $env:PGRAY_SIGNOFF_CONFIG
$godotExit = -1
$sw = [System.Diagnostics.Stopwatch]::StartNew()
try {
    $env:APPDATA = $tempAppData
    $env:PGRAY_SIGNOFF_CONFIG = $driverCfgPath
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $rawLog = & $GodotExe --path $RepoRoot --write-movie $videoOgv --fixed-fps $Fps --quit-after $targetFrames 2>&1
    $godotExit = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    ($rawLog | ForEach-Object { $_.ToString() }) | Set-Content $consolePath -Encoding UTF8
} finally {
    $sw.Stop()
    $env:APPDATA = $prevAppData
    $env:PGRAY_SIGNOFF_CONFIG = $prevCfg
    if (Test-Path $tempAppData) { Remove-Item -Recurse -Force $tempAppData -ErrorAction SilentlyContinue }
    if (Test-Path $driverCfgPath) { Remove-Item -Force $driverCfgPath -ErrorAction SilentlyContinue }
}

# Transcode to universally playable H.264 MP4 (frequent keyframes -g 15 for clean seeking/review); keep .ogv only as fallback
$mp4Generated = $false
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
if ($ff -and (Test-Path $videoOgv)) {
    & $ff.Source -y -loglevel error -i $videoOgv -c:v libx264 -g 15 -pix_fmt yuv420p -crf 20 -movflags +faststart -c:a aac $videoMp4
    if ($LASTEXITCODE -eq 0 -and (Test-Path $videoMp4) -and ((Get-Item $videoMp4).Length -ge 15000)) {
        $mp4Generated = $true
        Remove-Item -Force $videoOgv -ErrorAction SilentlyContinue
    }
}

# Compile tiny C# LockBits frame analyzer + contact filmstrip builder
$cs = @"
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

public class SignoffVision {
    public class FrameStat {
        public string FileName;
        public int Width;
        public int Height;
        public double StdDevLum;
        public byte[] SmallRgb; // 160x90 downsample for fast motion delta
    }

    public static FrameStat AnalyzeFrame(string path) {
        using (var src = new Bitmap(path))
        using (var small = new Bitmap(160, 90, PixelFormat.Format24bppRgb)) {
            using (var g = Graphics.FromImage(small)) {
                g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.Bilinear;
                g.DrawImage(src, 0, 0, 160, 90);
            }
            var bd = small.LockBits(new Rectangle(0, 0, 160, 90), ImageLockMode.ReadOnly, PixelFormat.Format24bppRgb);
            byte[] buf = new byte[bd.Stride * 90];
            Marshal.Copy(bd.Scan0, buf, 0, buf.Length);
            small.UnlockBits(bd);

            int n = 160 * 90;
            byte[] rgb = new byte[n * 3];
            double sum = 0, sum2 = 0;
            int k = 0;
            for (int y = 0; y < 90; y++) {
                int row = y * bd.Stride;
                for (int x = 0; x < 160; x++) {
                    byte b = buf[row + x * 3];
                    byte g2 = buf[row + x * 3 + 1];
                    byte r = buf[row + x * 3 + 2];
                    rgb[k++] = r; rgb[k++] = g2; rgb[k++] = b;
                    double lum = 0.299 * r + 0.587 * g2 + 0.114 * b;
                    sum += lum; sum2 += lum * lum;
                }
            }
            double mean = sum / n;
            double varLum = Math.Max(0.0, (sum2 / n) - mean * mean);
            return new FrameStat {
                FileName = System.IO.Path.GetFileName(path),
                Width = src.Width,
                Height = src.Height,
                StdDevLum = Math.Sqrt(varLum),
                SmallRgb = rgb
            };
        }
    }

    public static double DiffRatio(FrameStat a, FrameStat b) {
        int n = a.SmallRgb.Length / 3;
        int changed = 0;
        for (int i = 0; i < n; i++) {
            int idx = i * 3;
            int dr = Math.Abs(a.SmallRgb[idx] - b.SmallRgb[idx]);
            int dg = Math.Abs(a.SmallRgb[idx + 1] - b.SmallRgb[idx + 1]);
            int db = Math.Abs(a.SmallRgb[idx + 2] - b.SmallRgb[idx + 2]);
            if (dr + dg + db > 24) changed++;
        }
        return (double)changed / n;
    }

    public static void BuildFilmstrip(string[] paths, string[] labels, string outPath, int cols, int tileW, int tileH) {
        int pad = 14, labelH = 30;
        int rows = (int)Math.Ceiling(paths.Length / (double)cols);
        int cw = cols * (tileW + pad) + pad;
        int ch = rows * (tileH + labelH + pad) + pad;
        using (var bmp = new Bitmap(cw, ch, PixelFormat.Format32bppArgb))
        using (var g = Graphics.FromImage(bmp))
        using (var font = new Font("Segoe UI", 10, FontStyle.Bold))
        using (var textBrush = new SolidBrush(Color.FromArgb(255, 240, 240, 244)))
        using (var tileBg = new SolidBrush(Color.FromArgb(255, 34, 34, 40))) {
            g.Clear(Color.FromArgb(255, 20, 20, 24));
            g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
            g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.HighQuality;
            for (int i = 0; i < paths.Length; i++) {
                int c = i % cols;
                int r = i / cols;
                int x = pad + c * (tileW + pad);
                int y = pad + r * (tileH + labelH + pad);
                g.FillRectangle(tileBg, x, y, tileW, tileH + labelH);
                using (var img = Image.FromFile(paths[i])) {
                    g.DrawImage(img, x, y, tileW, tileH);
                }
                g.DrawString(labels[i], font, textBrush, x + 6, y + tileH + 6);
            }
            bmp.Save(outPath, ImageFormat.Png);
        }
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing

# Evaluate hard objective gates
$failures = @()
if ($godotExit -ne 0) { $failures += "Godot exited with non-zero code $godotExit" }

$consoleLines = @(Get-Content $consolePath -Encoding UTF8)
$errorLines = @($consoleLines | Where-Object {
    $_ -match '(^|\s)(ERROR:|SCRIPT ERROR:|Parse Error|Invalid call|Null instance|Assertion failed|USER ERROR:)'
})
if ($errorLines.Count -gt 0) {
    $failures += ("Godot console emitted {0} error line(s): {1}" -f $errorLines.Count, ($errorLines[0..([math]::Min(2, $errorLines.Count - 1))] -join " | "))
}

$primaryVideo = if ($mp4Generated) { $videoMp4 } else { $videoOgv }
if (-not (Test-Path $primaryVideo)) {
    $failures += "Missing recorded video $primaryVideo"
} else {
    $vidSize = (Get-Item $primaryVideo).Length
    if ($vidSize -lt 15000) { $failures += "Recorded video suspiciously small ($vidSize bytes)" }
}

$telemetry = $null
if (-not (Test-Path $telemetryPath)) {
    $failures += "Missing telemetry.json (SignoffDriver autoload may not be active in project.godot)"
} else {
    $telemetry = Get-Content $telemetryPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $loadedScene = $telemetry.startup_audit.main_scene_file
    if ($loadedScene -ne $mainScene) {
        $failures += "Loaded scene '$loadedScene' does not match project.godot run/main_scene '$mainScene'"
    }
    if ($telemetry.startup_audit.counts.total -lt 2) {
        $failures += "Suspiciously empty scene tree ($($telemetry.startup_audit.counts.total) nodes)"
    }
    foreach ($reqNode in $expNodes) {
        $hit = $telemetry.startup_audit.root_children | Where-Object { $_.name -eq $reqNode } | Select-Object -First 1
        if (-not $hit) {
            $failures += "Expected core node '$reqNode' missing from main_scene startup tree"
        } elseif (-not $hit.visible) {
            $failures += "Expected core node '$reqNode' was hidden (visible=false) during sign-off run"
        }
    }
}

$frameFiles = @(Get-ChildItem $framesDir -Filter "*.png" | Sort-Object Name)
$frameStats = @()
$maxMotion = 0.0
$minStdDev = 999.0
$filmstripPath = Join-Path $runDir "filmstrip.png"

if ($frameFiles.Count -lt 2) {
    $failures += "Too few captured verification keyframes ($($frameFiles.Count) < 2)"
} else {
    foreach ($ffItem in $frameFiles) {
        $st = [SignoffVision]::AnalyzeFrame($ffItem.FullName)
        $frameStats += $st
        if ($st.StdDevLum -lt $minStdDev) { $minStdDev = $st.StdDevLum }
    }
    if ($minStdDev -lt 3.0) {
        $failures += ("Blank or solid-color frame detected (min luminance stddev={0:N2} < 3.0)" -f $minStdDev)
    }
    for ($i = 0; $i -lt $frameStats.Count; $i++) {
        for ($j = $i + 1; $j -lt $frameStats.Count; $j++) {
            $d = [SignoffVision]::DiffRatio($frameStats[$i], $frameStats[$j])
            if ($d -gt $maxMotion) { $maxMotion = $d }
        }
    }
    if (-not $AllowStatic -and $maxMotion -lt 0.002) {
        $failures += ("Frozen viewport detected across entire recording (max pixel diff={0:P3} < 0.2%)" -f $maxMotion)
    }

    # Build crisp labeled contact filmstrip PNG
    $snapByFile = @{}
    if ($telemetry -and $telemetry.snapshots) {
        foreach ($s in $telemetry.snapshots) { $snapByFile[$s.file] = $s }
    }
    $pathsArr = @()
    $labelsArr = @()
    foreach ($ffItem in $frameFiles) {
        $pathsArr += $ffItem.FullName
        $meta = $snapByFile[$ffItem.Name]
        if ($meta) {
            $camStr = if ($meta.camera -and $meta.camera.zoom_x) { ("cam=({0},{1}) z={2}" -f $meta.camera.x, $meta.camera.y, $meta.camera.zoom_x) } else { "" }
            $labelsArr += ("#{0} t={1}s [{2}] {3}" -f $meta.index, $meta.t_sec, $meta.tag, $camStr).Trim()
        } else {
            $labelsArr += $ffItem.Name
        }
    }
    $cols = if ($pathsArr.Count -le 4) { 2 } else { 3 }
    [SignoffVision]::BuildFilmstrip([string[]]$pathsArr, [string[]]$labelsArr, $filmstripPath, $cols, 480, 270)
}

$gatePass = ($failures.Count -eq 0)
$manifest = [PSCustomObject]@{
    timestamp_utc     = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    slug              = $safeSlug
    main_scene        = $mainScene
    playbook          = if ($Playbook) { (Resolve-Path $Playbook).Path } else { "(idle world soak)" }
    git_sha           = $gitSha
    dirty_files       = $dirtyFiles
    source_sha256     = $sourceSha
    duration_sec      = $DurationSec
    fps               = $Fps
    target_frames     = $targetFrames
    record_wall_sec   = [math]::Round($sw.Elapsed.TotalSeconds, 2)
    godot_exit        = $godotExit
    console_errors    = $errorLines.Count
    video_path        = $primaryVideo
    video_mp4         = if ($mp4Generated) { $videoMp4 } else { "" }
    video_ogv         = if (Test-Path $videoOgv) { $videoOgv } else { "" }
    video_bytes       = if (Test-Path $primaryVideo) { (Get-Item $primaryVideo).Length } else { 0 }
    filmstrip         = if (Test-Path $filmstripPath) { $filmstripPath } else { "" }
    keyframes_count   = $frameFiles.Count
    min_frame_stddev  = [math]::Round($minStdDev, 2)
    max_motion_delta  = [math]::Round($maxMotion, 4)
    inputs_dispatched = if ($telemetry) { $telemetry.input_events_dispatched } else { 0 }
    gate_pass         = $gatePass
    failures          = $failures
}
$manifestPath = Join-Path $runDir "manifest.json"
$manifest | ConvertTo-Json -Depth 6 | Set-Content $manifestPath -Encoding UTF8

# Write PENDING_REVIEW Sign-Off Ledger template (never auto-signed!)
$vidRaw = if ($mp4Generated) { $videoMp4 } else { $videoOgv }
$videoLinkPath = $vidRaw.Replace("\", "/")
$filmLinkPath = $filmstripPath.Replace("\", "/")
$sigMd = @"
# Full-Game Playable Sign-Off Ledger — $safeSlug

Status: PENDING_REVIEW

## Provenance
- **Recorded (UTC):** $($manifest.timestamp_utc)
- **Main Scene:** ``$mainScene`` (unmodified production entry)
- **Git SHA:** ``$gitSha`` | **Source Fingerprint:** ``$sourceSha``
- **Duration / FPS:** ${DurationSec}s @ ${Fps} FPS ($($manifest.inputs_dispatched) live InputEvents dispatched)
- **Automated Gate:** $(if ($gatePass) { "PASS" } else { "FAIL" }) (errors=$($errorLines.Count), max_motion=$([math]::Round($maxMotion*100,2))%, keyframes=$($frameFiles.Count))
- **Recording:** [$(Split-Path $videoLinkPath -Leaf)](file:///$videoLinkPath)
- **High-Res Contact Filmstrip:** [filmstrip.png](file:///$filmLinkPath)

## Timestamped Video Watch Log (REQUIRED before marking SIGNED_OFF)
- ``00:00`` — (fill after watching recording via read_file)
- ``00:03`` — (fill after watching recording via read_file)

## 6-Axis Full-Assembly Visual Audit (Zero Isolated-Test Loopholes)
- [ ] **Composition & Y/Z-Sorting:** No sprite clipping, floating feet, or incorrect overlap against terrain/props/other NPCs.
- [ ] **Motion & Stop-Motion Feel:** Smooth movement/camera response, no foot sliding, no frozen frames or harsh pose pops.
- [ ] **Matte & Context Contrast:** Clean alpha edges against live terrain/water/lighting (zero gray halo bleed).
- [ ] **UI / HUD / Camera / Input:** Live inputs respond accurately; UI/camera framing clean and unclipped.
- [ ] **Living World Completeness:** All expected systems/NPCs/HUD active and visible (zero disabled subsystems).
- [ ] **Clean Runtime Console:** Zero Godot errors, warnings, or script exceptions in ``console.log``.

## Issues Found & Fixes Applied
- (List every issue caught while watching, or write "None — clean on first full-game capture.")
"@
$sigPath = Join-Path $runDir "SIGNOFF.md"
$sigMd | Set-Content $sigPath -Encoding UTF8

$manifest | ConvertTo-Json -Depth 6
if (-not $gatePass) {
    Write-Error ("FULL-GAME RECORDING GATE FAILED ({0} error(s)): {1}" -f $failures.Count, ($failures -join "; "))
    exit 1
}
Write-Output ("FULL-GAME RECORDING CAPTURED (PENDING VISUAL REVIEW): $runDir")
exit 0
