<#
.SYNOPSIS
Project Gray — Local Beast (RTX 5080 / ComfyUI) FLUX.2-klein-4B + pgray_clay LoRA Bench & Contact Sheet CLI.

.EXAMPLE
  .\tools\beast_bench.ps1 -Mode golden
  .\tools\beast_bench.ps1 -Mode sheet3 -Prompt "pgray_clay, elevated 35-degree isometric view, front-three-quarter facing, a stout sailor with a yellow raincoat, isolated on a seamless plain light gray background"
  .\tools\beast_bench.ps1 -Mode single -Prompt "..." -RefImage .\hero.png -OutPath .\punch.png
#>
param(
    [ValidateSet("golden", "sheet3", "single")]
    [string]$Mode = "golden",
    [string]$BeastUrl = $(if ($env:PGRAY_BEAST_URL) { $env:PGRAY_BEAST_URL } else { "http://192.168.88.4:8188" }),
    [string]$PromptsFile = "$PSScriptRoot\golden_prompts.json",
    [string]$OutDir = "",
    [string]$OutPath = "",
    [string]$Prompt = "",
    [string]$RefImage = "",
    [string]$RefImage2 = "",
    [string]$LoraName = "pgray_c3b_flux2_klein_4b_v1_s1750.safetensors",
    [double]$LoraStrength = 1.0,
    [int]$Width = 512,
    [int]$Height = 512,
    [int]$Steps = 4,
    [double]$Cfg = 1.0,
    [long]$Seed = 42,
    [string]$UnetName = "flux-2-klein-4b.safetensors",
    [string]$ClipName = "qwen_3_4b.safetensors",
    [string]$VaeName = "flux2-vae.safetensors",
    [double]$MaxAvgSeconds = 6.0
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

function Invoke-ComfyGet {
    param([string]$Uri, [int]$TimeoutSec = 20, [int]$Retries = 3)
    for ($attempt = 1; $attempt -le $Retries; $attempt++) {
        try {
            return Invoke-RestMethod -Uri $Uri -TimeoutSec $TimeoutSec
        } catch {
            if ($attempt -eq $Retries) { throw }
            Start-Sleep -Milliseconds (500 * $attempt)
        }
    }
}

function Upload-ComfyImage {
    param([string]$FilePath)
    if (-not (Test-Path $FilePath)) { throw "Reference image not found: $FilePath" }
    $abs = (Resolve-Path $FilePath).Path
    $resp = & curl.exe -sS -f -X POST -F "image=@$abs" -F "overwrite=true" "$BeastUrl/upload/image"
    $parsed = ($resp -join "`n") | ConvertFrom-Json
    if (-not $parsed.name) { throw "ComfyUI upload failed for $abs : $resp" }
    return $parsed.name
}

function Build-Flux2KleinGraph {
    param(
        [string]$PromptText,
        [int]$W,
        [int]$H,
        [long]$SeedVal,
        [string]$Prefix,
        [string]$UploadedRef1 = "",
        [string]$UploadedRef2 = ""
    )

    $graph = [ordered]@{
        "1"  = @{ class_type = "UNETLoader"; inputs = @{ unet_name = $UnetName; weight_dtype = "default" } }
        "2"  = @{ class_type = "LoraLoaderModelOnly"; inputs = @{ model = @("1", 0); lora_name = $LoraName; strength_model = $LoraStrength } }
        "3"  = @{ class_type = "CLIPLoader"; inputs = @{ clip_name = $ClipName; type = "flux2" } }
        "4"  = @{ class_type = "VAELoader"; inputs = @{ vae_name = $VaeName } }
        "5"  = @{ class_type = "CLIPTextEncode"; inputs = @{ text = $PromptText; clip = @("3", 0) } }
        "6"  = @{ class_type = "ConditioningZeroOut"; inputs = @{ conditioning = @("5", 0) } }
        "7"  = @{ class_type = "EmptyFlux2LatentImage"; inputs = @{ width = $W; height = $H; batch_size = 1 } }
        "8"  = @{ class_type = "Flux2Scheduler"; inputs = @{ steps = $Steps; width = $W; height = $H } }
        "9"  = @{ class_type = "KSamplerSelect"; inputs = @{ sampler_name = "euler" } }
        "10" = @{ class_type = "RandomNoise"; inputs = @{ noise_seed = $SeedVal } }
    }

    $posNode = "5"
    $negNode = "6"

    if ($UploadedRef1) {
        $graph["20"] = @{ class_type = "LoadImage"; inputs = @{ image = $UploadedRef1 } }
        $graph["21"] = @{ class_type = "VAEEncode"; inputs = @{ pixels = @("20", 0); vae = @("4", 0) } }
        $graph["22"] = @{ class_type = "ReferenceLatent"; inputs = @{ conditioning = @($posNode, 0); latent = @("21", 0) } }
        $graph["23"] = @{ class_type = "ReferenceLatent"; inputs = @{ conditioning = @($negNode, 0); latent = @("21", 0) } }
        $posNode = "22"
        $negNode = "23"
    }

    if ($UploadedRef2) {
        $graph["30"] = @{ class_type = "LoadImage"; inputs = @{ image = $UploadedRef2 } }
        $graph["31"] = @{ class_type = "VAEEncode"; inputs = @{ pixels = @("30", 0); vae = @("4", 0) } }
        $graph["32"] = @{ class_type = "ReferenceLatent"; inputs = @{ conditioning = @($posNode, 0); latent = @("31", 0) } }
        $graph["33"] = @{ class_type = "ReferenceLatent"; inputs = @{ conditioning = @($negNode, 0); latent = @("31", 0) } }
        $posNode = "32"
        $negNode = "33"
    }

    $graph["11"] = @{ class_type = "CFGGuider"; inputs = @{ model = @("2", 0); positive = @($posNode, 0); negative = @($negNode, 0); cfg = $Cfg } }
    $graph["12"] = @{ class_type = "SamplerCustomAdvanced"; inputs = @{ noise = @("10", 0); guider = @("11", 0); sampler = @("9", 0); sigmas = @("8", 0); latent_image = @("7", 0) } }
    $graph["13"] = @{ class_type = "VAEDecode"; inputs = @{ samples = @("12", 0); vae = @("4", 0) } }
    $graph["14"] = @{ class_type = "SaveImage"; inputs = @{ images = @("13", 0); filename_prefix = $Prefix } }

    return $graph
}

function Invoke-BeastRender {
    param(
        [string]$PromptText,
        [int]$W,
        [int]$H,
        [long]$SeedVal,
        [string]$DestPng,
        [string]$Prefix = "pgray_bench",
        [string]$Ref1Path = "",
        [string]$Ref2Path = ""
    )

    $up1 = if ($Ref1Path) { Upload-ComfyImage -FilePath $Ref1Path } else { "" }
    $up2 = if ($Ref2Path) { Upload-ComfyImage -FilePath $Ref2Path } else { "" }

    $graph = Build-Flux2KleinGraph -PromptText $PromptText -W $W -H $H -SeedVal $SeedVal -Prefix $Prefix -UploadedRef1 $up1 -UploadedRef2 $up2
    $payload = @{ prompt = $graph; client_id = "pgray-kiln-cli" } | ConvertTo-Json -Depth 12

    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $queued = Invoke-RestMethod -Method Post -Uri "$BeastUrl/prompt" -ContentType "application/json" -Body $payload -TimeoutSec 30
    $promptId = $queued.prompt_id
    if (-not $promptId) { throw "ComfyUI did not return prompt_id: $($queued | ConvertTo-Json -Compress)" }

    $deadline = (Get-Date).AddMinutes(4)
    $entry = $null
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 400
        $hist = Invoke-ComfyGet -Uri "$BeastUrl/history/$promptId" -TimeoutSec 20 -Retries 3
        if ($hist.PSObject.Properties.Name -contains $promptId) {
            $entry = $hist.$promptId
            if ($entry.status.status_str -eq "error") {
                throw "ComfyUI execution error on $promptId : $($entry.status | ConvertTo-Json -Depth 6 -Compress)"
            }
            if ($entry.outputs -and $entry.outputs."14" -and $entry.outputs."14".images.Count -gt 0) {
                break
            }
        }
    }
    $sw.Stop()
    if (-not $entry) { throw "Timed out waiting for ComfyUI prompt $promptId" }

    $imgMeta = $entry.outputs."14".images[0]
    $qFile = [System.Uri]::EscapeDataString($imgMeta.filename)
    $qSub  = [System.Uri]::EscapeDataString($imgMeta.subfolder)
    $qType = [System.Uri]::EscapeDataString($imgMeta.type)
    $viewUrl = "$BeastUrl/view?filename=$qFile&subfolder=$qSub&type=$qType"

    $destDir = Split-Path $DestPng -Parent
    if ($destDir) { New-Item -ItemType Directory -Force -Path $destDir | Out-Null }
    Invoke-WebRequest -Uri $viewUrl -OutFile $DestPng

    return [PSCustomObject]@{
        prompt_id = $promptId
        file      = $DestPng
        width     = $W
        height    = $H
        seed      = $SeedVal
        seconds   = [math]::Round($sw.Elapsed.TotalSeconds, 3)
    }
}

function Build-ContactSheet {
    param(
        [array]$Tiles, # array of @{ path; label }
        [string]$SheetPath,
        [int]$Cols = 4,
        [int]$TileW = 420,
        [int]$TileH = 420
    )
    $pad = 16
    $labelH = 34
    $rows = [math]::Ceiling($Tiles.Count / [double]$Cols)
    $cw = $Cols * ($TileW + $pad) + $pad
    $ch = $rows * ($TileH + $labelH + $pad) + $pad

    $bmp = New-Object System.Drawing.Bitmap($cw, $ch, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.Clear([System.Drawing.Color]::FromArgb(255, 24, 24, 28))

    $font = New-Object System.Drawing.Font("Segoe UI", 11, [System.Drawing.FontStyle]::Bold)
    $textBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 238, 238, 242))
    $bgBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 36, 36, 42))

    for ($i = 0; $i -lt $Tiles.Count; $i++) {
        $col = $i % $Cols
        $row = [math]::Floor($i / $Cols)
        $x = $pad + $col * ($TileW + $pad)
        $y = $pad + $row * ($TileH + $labelH + $pad)

        $g.FillRectangle($bgBrush, $x, $y, $TileW, $TileH + $labelH)
        $src = [System.Drawing.Image]::FromFile($Tiles[$i].path)
        try {
            $scale = [math]::Min($TileW / [double]$src.Width, $TileH / [double]$src.Height)
            $dw = [int][math]::Round($src.Width * $scale)
            $dh = [int][math]::Round($src.Height * $scale)
            $dx = $x + [int](($TileW - $dw) / 2)
            $dy = $y + [int](($TileH - $dh) / 2)
            $g.DrawImage($src, $dx, $dy, $dw, $dh)
        } finally {
            $src.Dispose()
        }
        $g.DrawString($Tiles[$i].label, $font, $textBrush, [float]($x + 8), [float]($y + $TileH + 7))
    }

    $bmp.Save($SheetPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $font.Dispose(); $textBrush.Dispose(); $bgBrush.Dispose(); $g.Dispose(); $bmp.Dispose()
}

# Verify Beast reachability upfront
try {
    $stats = Invoke-ComfyGet -Uri "$BeastUrl/system_stats" -TimeoutSec 15 -Retries 3
    Write-Output ("Beast OK: {0} | ComfyUI {1}" -f $stats.devices[0].name, $stats.system.comfyui_version)
} catch {
    Write-Error "Cannot reach ComfyUI on The Beast at $BeastUrl : $_"
    exit 1
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
if (-not $OutDir) {
    $OutDir = Join-Path (Split-Path $PSScriptRoot -Parent) "tools\out\${Mode}_$stamp"
}

if ($Mode -eq "single") {
    if (-not $Prompt) { throw "-Prompt is required in single mode" }
    $dest = if ($OutPath) { $OutPath } else { Join-Path $OutDir "single_s$Seed.png" }
    $res = Invoke-BeastRender -PromptText $Prompt -W $Width -H $Height -SeedVal $Seed -DestPng $dest -Ref1Path $RefImage -Ref2Path $RefImage2
    Write-Output ("DONE: {0} ({1}s)" -f $res.file, $res.seconds)
    exit 0
}

if ($Mode -eq "sheet3") {
    if (-not $Prompt) { throw "-Prompt is required in sheet3 mode" }
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $seeds = @($Seed, ($Seed + 101), ($Seed + 202))
    $tiles = @()
    $records = @()
    for ($i = 0; $i -lt $seeds.Count; $i++) {
        $sd = $seeds[$i]
        $dest = Join-Path $OutDir ("var{0}_s{1}.png" -f ($i + 1), $sd)
        $res = Invoke-BeastRender -PromptText $Prompt -W $Width -H $Height -SeedVal $sd -DestPng $dest -Prefix "pgray_sheet3" -Ref1Path $RefImage -Ref2Path $RefImage2
        $records += $res
        $tiles += @{ path = $dest; label = ("Variant {0} | seed={1} | {2}s" -f ($i + 1), $sd, $res.seconds) }
        Write-Output ("  [Variant {0}/3] seed={1} -> {2}s" -f ($i + 1), $sd, $res.seconds)
    }
    $sheet = Join-Path $OutDir "contact_sheet_3up.png"
    Build-ContactSheet -Tiles $tiles -SheetPath $sheet -Cols 3 -TileW 512 -TileH 512
    $records | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $OutDir "sheet3_report.json") -Encoding UTF8
    Write-Output "CONTACT SHEET: $sheet"
    exit 0
}

# Mode: golden
$spec = Get-Content $PromptsFile -Raw -Encoding UTF8 | ConvertFrom-Json
if ($spec.defaults.unet)  { $UnetName = $spec.defaults.unet }
if ($spec.defaults.clip)  { $ClipName = $spec.defaults.clip }
if ($spec.defaults.vae)   { $VaeName  = $spec.defaults.vae }
if (-not $PSBoundParameters.ContainsKey("LoraName") -and $spec.defaults.lora) { $LoraName = $spec.defaults.lora }
if (-not $PSBoundParameters.ContainsKey("LoraStrength")) { $LoraStrength = [double]$spec.defaults.lora_strength }
$Steps = [int]$spec.defaults.steps
$Cfg   = [double]$spec.defaults.cfg

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$pathsById = @{}
$records = @()
$tiles = @()

foreach ($c in $spec.cases) {
    $dest = Join-Path $OutDir ("$($c.id).png")
    $ref1 = ""
    if ($c.kind -eq "i2i") {
        $ref1 = $pathsById[$c.ref_case]
        if (-not $ref1) { throw "Missing ref_case '$($c.ref_case)' for $($c.id)" }
    }
    $res = Invoke-BeastRender -PromptText $c.prompt -W ([int]$c.width) -H ([int]$c.height) -SeedVal ([long]$c.seed) -DestPng $dest -Prefix ("pgray_" + $c.id) -Ref1Path $ref1
    $pathsById[$c.id] = $dest
    $rec = [PSCustomObject]@{
        id      = $c.id
        kind    = $c.kind
        label   = $c.label
        width   = $c.width
        height  = $c.height
        seed    = $c.seed
        seconds = $res.seconds
        file    = $dest
    }
    $records += $rec
    $tiles += @{ path = $dest; label = ("{0} ({1}s)" -f $c.label, $res.seconds) }
    Write-Output ("[{0}] {1}x{2} ({3}) -> {4}s" -f $c.id, $c.width, $c.height, $c.kind, $res.seconds)
}

$sheet = Join-Path $OutDir "golden_contact_sheet.png"
Build-ContactSheet -Tiles $tiles -SheetPath $sheet -Cols 4 -TileW 420 -TileH 420

# Warm average skips case[0] (which includes one-time ComfyUI model load/swap)
$warm = if ($records.Count -gt 1) { $records[1..($records.Count - 1)] } else { $records }
$warmAvg = [math]::Round((($warm | Measure-Object -Property seconds -Average).Average), 3)

$report = [PSCustomObject]@{
    timestamp_utc  = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    beast_url      = $BeastUrl
    gpu            = $stats.devices[0].name
    unet           = $UnetName
    lora           = $LoraName
    lora_strength  = $LoraStrength
    steps          = $Steps
    warm_avg_sec   = $warmAvg
    max_avg_budget = $MaxAvgSeconds
    latency_pass   = ($warmAvg -le $MaxAvgSeconds)
    contact_sheet  = $sheet
    cases          = $records
}
$reportPath = Join-Path $OutDir "bench_report.json"
$report | ConvertTo-Json -Depth 6 | Set-Content $reportPath -Encoding UTF8

Write-Output ("=== GOLDEN BENCH COMPLETE: warm_avg={0}s (budget <= {1}s) | sheet={2} ===" -f $warmAvg, $MaxAvgSeconds, $sheet)
if (-not $report.latency_pass) {
    Write-Error "FAIL: warm_avg_sec ($warmAvg s) exceeded budget ($MaxAvgSeconds s)"
    exit 1
}
exit 0
