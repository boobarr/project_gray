param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'board.ps1') -Request $Request

function Show-StepImage($file,$x,$y,$clip=$null) {
    Block $x $y 470 470 '#C8D7CC'
    Place $file $x $y 470 $clip
}
function Draw-BeltPoint($x,$y,$color) {
    $p = [Drawing.Pen]::new((Paint $color),5)
    try {
        $g.DrawEllipse($p, [int]$x-11, [int]$y-11, 22, 22)
        $g.DrawLine($p, [int]$x-19, [int]$y, [int]$x-9, [int]$y)
        $g.DrawLine($p, [int]$x+9, [int]$y, [int]$x+19, [int]$y)
    } finally { $p.Dispose() }
}
function Show-Seam($belt,$x,$y,$fixed,$predicted) {
    $scale = 470.0 / $clip[2]
    foreach ($pt in $belt.points) {
        $px = $x + ($pt[0] - $clip[0] + .5) * $scale
        $py = $y + ($pt[1] - $clip[1] + .5) * $scale
        Block ($px-2) ($py-2) 4 4 '#FCF2CF'
    }
    Draw-BeltPoint ($x + ($fixed[0]-$clip[0]+.5)*$scale) ($y + ($fixed[1]-$clip[1]+.5)*$scale) '#FF9A4C'
    Draw-BeltPoint ($x + ($predicted[0]-$clip[0]+.5)*$scale) ($y + ($predicted[1]-$clip[1]+.5)*$scale) '#58EFE0'
}
Board 1620 (Join-Path $job.folder 'stride.png') {
    $data = $job.report
    $prediction = $job.prediction
    $fixed = Join-Path $job.folder 'fixed/fit.png'
    $fit = Join-Path $job.folder 'predicted/fit.png'
    $clip = @(155,198,144)
    Header '01    /    BELT TRANSFER' '' 'ivo   /   first passing step'
    Caption 'Following the belt through a step' 49 93 49 $ink 'Bold'
    Caption 'One archived walking pose. Same pouch, same camera and scale. Only the attachment point changes between the two fits.' 53 168 23 $sub 'Regular' 'Segoe UI' 1455
    $files = @($job.walking,$fixed,$fit)
    $titles = @('Original artwork','Fixed at standing point','Predicted from the belt')
    $labels = @('Two painted pouches','Fixed','Predicted')
    foreach ($i in 0..2) {
        $x = 55+490*$i
        Caption $titles[$i] ($x-3) 226 27 $ink 'Bold'
        Show-StepImage $files[$i] $x 280
        Show-StepImage $files[$i] $x 764 $clip
        if ($i -eq 0) {
            Show-Seam $prediction.walking $x 764 $prediction.fixed $prediction.predicted
            Caption 'Fixed in orange     Predicted in mint' ($x-3) 1249 21 $ink 'Bold'
            Caption 'Pale dots trace the hem above the belt.' ($x-3) 1288 20 $sub
            Caption 'The two fits use the same clean body.' ($x-3) 1322 20 $sub
        } else {
            $key = $labels[$i].ToLowerInvariant()
            $point = $prediction.$key
            $err = [double]$data.error.$key.error_px
            $errText = $err.ToString('0.#',[Globalization.CultureInfo]::InvariantCulture)
            $contact = $data.fittings.$key.loop_contact
            Caption "($($point[0]), $($point[1]))    /    $errText px from visual mark" ($x-3) 1249 21 $ink 'Bold'
            Caption "$contact of 49 pixels in contact at the loop" ($x-3) 1288 20 $sub
            $buckle = $data.buckle.$key
            Caption "$($buckle.covered) of $($buckle.pixels) buckle pixels covered" ($x-3) 1322 20 $sub
        }
    }
    Rule 1370
    Caption 'Forearm clearance' 52 1390 24 $ink 'Bold'
    Caption "The narrowest gap is $($data.arm.min_gap.clear) pixels. No arm pixels changed." 52 1426 21 $sub
    Caption 'The hand never crosses the pouch in this pose.' 52 1461 21 $sub
    Caption 'What was measured' 797 1390 24 $ink 'Bold'
    Caption 'The prediction was saved before the visual mark.' 797 1426 21 $sub
    Caption 'Removing the painted pouches required separate traces.' 797 1461 21 $sub
    Block 0 1552 1560 68 $ink
    Caption 'SINGLE-FRAME STUDY    /    ART REVIEW REQUIRED' 54 1572 18 $paper 'Bold'
    Caption 'Original cutout and both fits shown at matching scales.' 920 1572 18 $paper
}
