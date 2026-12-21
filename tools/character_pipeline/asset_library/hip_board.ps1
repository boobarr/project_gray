param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'board.ps1') -Request $Request
$mint='#C8D7CC'
$cream='#E9E6DA'
function Write-HipHeading($tag,$title,$line) {
    Header $tag '' 'ivo   /   coin_pouch_001   v1'
    Caption $title 49 93 49 $ink 'Bold'
    Caption $line 53 168 23 $sub 'Regular' 'Segoe UI' 1450
}
function Write-HipFooter($y,$caption){
    Block 0 $y 1560 68 $ink
    Caption 'STANDING STUDY    /    ART REVIEW REQUIRED' 54 ($y+20) 18 $paper 'Bold'
    Caption $caption 823 ($y+20) 18 $paper 'Regular' 'Segoe UI' 685
}
function Show-HipTile($file,$x,$y,$size,$clip,$bg=$mint) {
    Block $x $y $size $size $bg
    Place $file $x $y $size $clip
}
Board 1360 (Join-Path $job.folder 'standing.png') {
    Write-HipHeading '01    /    STANDING VIEWS' 'Ivo and the coin pouch' 'One pouch on his right hip. The belt loop stays attached as the camera changes sides.'
    $keys=@('a_front','a_right','a_back','a_left','iso_front','iso_rear')
    for($i=0;$i -lt $keys.Count;$i++){
        $v=$job.views.($keys[$i])
        $x=55+490*($i%3)
        $y=231+[int][math]::Floor($i/3)*525
        Show-HipTile $v.fit $x $y 470 $null
        Caption $v.label $x ($y+479) 21 $ink 'Bold'
        Caption $v.percent ($x+302) ($y+480) 20 $sub
    }
    Write-HipFooter 1292 'Visibility is measured against the full projected pouch.'
}
Board 2164 (Join-Path $job.folder 'fitting.png') {
    Write-HipHeading '02    /    FITTING' 'From painted accessories to one removable pouch' 'The front angle started with a pouch on each hip. The body layer retains the original belt and buckle.'
    $titles=@('ORIGINAL','BODY LAYER','NEW POUCH','FITTED')
    for($i=0;$i -lt 4;$i++){Label $titles[$i] (317+$i*300) 239}
    $n=0
    foreach($k in @('iso_front','iso_rear','a_front','a_back','a_right','a_left')){
        $v=$job.views.$k
        $y=286+301*$n
        Rule ($y-12)
        Caption $v.label 51 ($y+80) 28 $ink 'Bold'
        Caption $v.percent 53 ($y+132) 22 $sub
        Caption 'RIGHT HIP' 53 ($y+185) 17 $accent 'Bold'
        $files=@($v.original,$v.body,$v.projected,$v.fit)
        for($i=0;$i -lt 4;$i++){
            $bg=if($i -eq 2){$cream}else{$mint}
            Show-HipTile $files[$i] (318+$i*300) $y 274 @(188,201,144) $bg
        }
        $n++
    }
    Write-HipFooter 2096 'All four columns show the same region at the same scale.'
}
Board 1720 (Join-Path $job.folder 'occlusion.png') {
    Write-HipHeading '03    /    OCCLUSION' 'What passes in front of the pouch?' 'The near arm covers part of the leather. On the opposite side, the body hides almost the entire pouch.'
    $legend=@('Visible leather','Behind arm','Behind body')
    $colors=@('#27947C','#E3842D','#3D68A9')
    for($i=0;$i -lt 3;$i++){
        Block (55+$i*260) 227 22 22 $colors[$i]
        Caption $legend[$i] (84+$i*260) 221 21 $ink 'Bold'
    }
    $labels=@('FULL POUCH','COVERAGE','FITTED')
    for($i=0;$i -lt 3;$i++){Label $labels[$i] (450+$i*351) 276}
    $n=0
    foreach($k in @('a_right','iso_rear','a_left')){
        $v=$job.views.$k
        $y=320+$n*327
        Rule ($y-11)
        Caption $v.label 51 ($y+70) 32 $ink 'Bold'
        Caption $v.percent 53 ($y+123) 24 $sub
        $hidden=$v.row.area-$v.row.visible
        Caption "$hidden of $($v.row.area) pixels behind" 53 ($y+169) 19 $sub
        $clip=if($k -eq 'iso_rear'){@(239,237,105)}else{@(200,203,105)}
        Show-HipTile $v.projected 451 $y 302 $clip $cream
        Show-HipTile $v.coverage 802 $y 302 $clip $cream
        Show-HipTile $v.fit 1153 $y 302 $clip
        $n++
    }
    Rule 1292
    $v=$job.views.a_right
    Label 'SEPARATE PALM TEST' 54 1344
    Caption 'The hand was moved for this test.' 53 1391 21 $ink
    Caption "$($v.row.palm_occluded) pouch pixels covered" 53 1432 20 $sub
    Caption "$($v.row.palm_changes) palm pixels changed" 53 1466 20 $sub
    $clip=@(216,213,82)
    Show-HipTile $v.projected 451 1317 302 $clip $cream
    Show-HipTile $v.palm 802 1317 302 $clip $cream
    Show-HipTile $v.palm_check 1153 1317 302 $clip
    Write-HipFooter 1652 'The palm test is excluded from every standing sprite.'
}
