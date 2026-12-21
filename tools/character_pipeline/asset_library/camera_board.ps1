param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
# Reuse the sheet typography, drawing routines and paper color. The camera
# request has an empty assets list so the original sheets are left alone.
. (Join-Path $PSScriptRoot 'board.ps1') -Request $Request

# The native grid-fitted serif glyphs can vary by a few edge pixels between
# PowerShell processes. Fill the same vector outlines on each replay.
function Draw-CameraTitle([string]$title,[int]$x,[int]$y,[int]$size) {
    $outline=[Drawing.Drawing2D.GraphicsPath]::new()
    $family=[Drawing.FontFamily]::new('Georgia')
    $brush=[Drawing.SolidBrush]::new((Paint $ink))
    $mode=$g.SmoothingMode
    try {
        $outline.AddString($title,$family,[int][Drawing.FontStyle]::Bold,[single]$size,
            [Drawing.PointF]::new($x,$y),[Drawing.StringFormat]::GenericDefault)
        $g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.FillPath($brush,$outline)
    } finally {
        $g.SmoothingMode=$mode
        $brush.Dispose()
        $family.Dispose()
        $outline.Dispose()
    }
}

function Draw-CameraRows($rows,$detail) {
    $heads=@('FRONT VIEW','MATCHED VIEW','USING FRONT','USING MATCH')
    if ($detail) { $heads[0]='POSE GUIDE' }
    for ($i=0;$i -lt 4;$i++) { Label $heads[$i] (326+298*$i) 239 }
    $index=0
    foreach ($pair in $rows) {
        $row=$pair.view
        $y=285+318*$index
        Rule ($y-11)
        $name=$pair.asset.title
        if ($detail) { $name=$row.label }
        Draw-CameraTitle $name 51 ($y+63) 29
        if (!$detail) { Caption $row.label 53 ($y+113) 21 $sub }
        Caption $row.angle 53 ($y+149) 20 $sub
        Caption ('Overlap  '+$row.delta) 53 ($y+201) 20 $accent 'Bold' 'Segoe UI' 268
        for ($i=0;$i -lt 4;$i++) {
            $x=321+298*$i
            $picture=$row.images[$i]
            if ($i -eq 0 -and !$detail) { $picture=$pair.asset.front }
            Place $picture $x $y 258
            if ($i -gt 1) {
                Caption $row.scores[$i-2] $x ($y+264) 18 $ink 'Bold' 'Segoe UI' 290
            }
        }
        $index++
    }
    $bottom=274+318*$index
    Rule $bottom
    Caption 'Overlap measures the silhouette against the gray guide. Degrees below each render show hue error from the base swatch.' 54 ($bottom+22) 20 $sub
    Block 0 ($bottom+76) 1560 66 $ink
    Caption 'STUDIO TRIAL    /    DETACHED ITEMS' 54 ($bottom+95) 18 $paper 'Bold'
    Caption 'Fixed prompt, guide and seed within each pair' 1040 ($bottom+95) 18 $paper
}

$rearRows=@()
foreach ($asset in $job.items) {
    $assetRows=@()
    foreach ($view in $asset.rows) {
        $pair=@{asset=$asset;view=$view}
        $assetRows+=$pair
        if ($view.key -in @('walk_rear','a_back')) { $rearRows+=$pair }
    }
    Board 2006 $asset.path {
        Header 'CAMERA COMPARISON' '' '05 pairs   /   10 renders'
        Draw-CameraTitle $asset.title 48 97 53
        Caption 'Each pose uses the same gray guide. Only the colored reference changes.' 53 177 23 $sub
        Caption 'Front view' 1150 144 20 $sub 'Bold'
        Place $asset.front 1317 84 145
        Draw-CameraRows $assetRows $true
    }
}
Board 1688 $job.rear {
    Header 'CAMERA COMPARISON' '' '04 pairs   /   08 renders'
    Draw-CameraTitle 'What changes from behind?' 48 97 53
    Caption 'Compare the belt loop on the pouch and the center seam and turned hem on the dress.' 53 177 23 $sub
    Draw-CameraRows $rearRows $false
}
