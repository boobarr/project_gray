# Review the registered views and compare projected coverage between poses.
param([Parameter(Mandatory=$true)][string]$Spec)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$data = Get-Content -LiteralPath $Spec -Encoding UTF8 -Raw | ConvertFrom-Json
$canvas = [Drawing.Bitmap]::new(1600, 548 + $data.rows.Count * 44)
$g = [Drawing.Graphics]::FromImage($canvas)
$g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$brush = [Drawing.SolidBrush]::new([Drawing.Color]::Black)
$fonts = @{}
function Draw-Label([string]$value,[int]$x,[int]$y,[int]$px,[string]$ink,[bool]$center=$false,[bool]$bold=$false) {
    $k = "$px-$bold"
    if (!$fonts.ContainsKey($k)) {
        $style = if ($bold) {[Drawing.FontStyle]::Bold} else {[Drawing.FontStyle]::Regular}
        $fonts[$k] = [Drawing.Font]::new('Segoe UI',$px,$style,[Drawing.GraphicsUnit]::Pixel)
    }
    $font = $fonts[$k]
    if ($center) { $x -= [Math]::Round($g.MeasureString($value,$font).Width / 2) }
    $brush.Color = [Drawing.ColorTranslator]::FromHtml($ink)
    $g.DrawString($value,$font,$brush,$x,$y)
}
function Fill-Box([int]$x,[int]$y,[int]$w,[int]$h,[string]$ink) {
    $brush.Color = [Drawing.ColorTranslator]::FromHtml($ink)
    $g.FillRectangle($brush,$x,$y,$w,$h)
}
$attrs = [Drawing.Imaging.ImageAttributes]::new()
$attrs.SetColorKey([Drawing.Color]::Black,[Drawing.Color]::Black)
$ink = '#203c3c'
$muted = '#4c6562'
try {
    $g.Clear([Drawing.ColorTranslator]::FromHtml('#f8f8f2'))
    Draw-Label ($data.name + '   /   Wardrobe visibility') 36 19 34 $ink $false $true
    Draw-Label 'PROJECT GRAY     /     ART REVIEW' 1267 32 18 $muted $false $true
    $left = if ($data.has_art) { 'Original sprite' } else { 'Occluded surfaces striped' }
    Draw-Label "$left on the left and the nearest mannequin surface on the right." 38 68 20 $muted
    $views = @('Front','Right','Back','Left')
    for ($j=0;$j -lt 4;$j++) {
        $x = 40 + $j*382
        Fill-Box $x 110 374 221 '#1e303c'
        Draw-Label $views[$j] ($x+187) 117 18 '#f5f6ef' $true $true
        for ($k=0;$k -lt 2;$k++) {
            $img = [Drawing.Image]::FromFile($data.pairs[$j][$k])
            try {
                $dest = [Drawing.Rectangle]::new(($x+187*$k),140,187,187)
                if ($k -eq 1) { $g.DrawImage($img,$dest,0,0,512,512,[Drawing.GraphicsUnit]::Pixel,$attrs) }
                else { $g.DrawImage($img,$dest) }
            } finally { $img.Dispose() }
        }
    }
    Draw-Label 'Visible share of each projected layer' 38 352 25 $ink $false $true
    Draw-Label 'The percentages describe the fitted mannequin. Check the artwork separately.' 39 391 18 $muted
    $groups = @('TURNAROUND','FRONT WALK','REAR WALK')
    $columns = $views + @('1','2','3','4','1','2','3','4')
    $labels = @('Hidden','<10%','10-49%','50-89%','90-100%')
    $tones = @('#ebece8','#ffd4ae','#bfe0db','#5dafa2','#186e66')
    for ($i=0;$i -lt 5;$i++) {
        $x = 1010 + 110*$i
        Fill-Box $x 360 103 30 $tones[$i]
        $fg = if ($i -eq 4) { '#ffffff' } else { $ink }
        Draw-Label $labels[$i] ($x+52) 364 16 $fg $true $true
    }
    for ($group=0;$group -lt 3;$group++) {
        $x = 336 + $group*412
        Fill-Box $x 437 400 3 '#9db4ad'
        Draw-Label $groups[$group] ($x+200) 448 17 $muted $true $true
    }
    for ($i=0;$i -lt 12;$i++) {
        $x = 336 + 100*$i + 12*[Math]::Floor($i/4)
        Draw-Label $columns[$i] ($x+49) 473 17 $ink $true
    }
    Draw-Label 'Surface or item' 40 471 18 $ink $false $true
    for ($r=0;$r -lt $data.rows.Count;$r++) {
        $row = $data.rows[$r]
        $y = 504 + $r*44
        Fill-Box 40 ($y+9) 22 22 $row.color
        Draw-Label $row.label 73 ($y+7) 18 $ink
        for ($i=0;$i -lt 12;$i++) {
            $x = 336 + 100*$i + 12*[Math]::Floor($i/4)
            $v = 100.0*$row.cells[$i].visible / $row.cells[$i].projected
            $n = if ($v -eq 0) {0} elseif ($v -lt 10) {1} elseif ($v -lt 50) {2} elseif ($v -lt 90) {3} else {4}
            $str = if ($v -gt 0 -and $v -lt 1) {'<1%'} elseif ($v -gt 99 -and $v -lt 100) {'>99%'} else {"$([Math]::Round($v))%"}
            foreach ($edge in @(10,50,90)) {
                if ($v -lt $edge -and [Math]::Round($v) -eq $edge) { $str = "<$edge%" }
            }
            $fg = if ($n -eq 4) {'#ffffff'} elseif ($n -eq 0) {'#697977'} else {'#112e30'}
            if ($row.shared) { $str = 'Shared'; $fg = $ink; $n = 1 }
            Fill-Box $x $y 97 40 $tones[$n]
            Draw-Label $str ($x+49) ($y+7) 18 $fg $true ($n -gt 0)
        }
    }
    $canvas.Save($data.output,[Drawing.Imaging.ImageFormat]::Png)
} finally {
    foreach ($font in $fonts.Values) { $font.Dispose() }
    $attrs.Dispose()
    $brush.Dispose()
    $g.Dispose()
    $canvas.Dispose()
}
