param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$job = Get-Content -Raw -LiteralPath $Request -Encoding UTF8 | ConvertFrom-Json
$paper = '#F7F4EC'
$ink = '#203830'
$sub = '#48635B'
$accent = '#994529'
function Paint([string]$hex){ [Drawing.ColorTranslator]::FromHtml($hex) }
function Block($x,$y,$w,$h,$color){
    $brush=[Drawing.SolidBrush]::new((Paint $color))
    try { $g.FillRectangle($brush,[int]$x,[int]$y,[int]$w,[int]$h) } finally { $brush.Dispose() }
}
function Caption($value,$x,$y,$size,$color=$ink,$style='Regular',$family='Segoe UI',$limit=0){
    $brush=[Drawing.SolidBrush]::new((Paint $color))
    $font=[Drawing.Font]::new($family,[single]$size,[Drawing.FontStyle]$style,[Drawing.GraphicsUnit]::Pixel)
    try {
        if ($limit -gt 0 -and $g.MeasureString([string]$value,$font).Width -gt $limit) {
            throw "Text exceeds guide width ($limit) - $value"
        }
        $g.DrawString([string]$value,$font,$brush,[single]$x,[single]$y)
    } finally { $font.Dispose(); $brush.Dispose() }
}
function Place($file,$x,$y,$size,$clip=$null){
    $img=[Drawing.Image]::FromFile($file)
    try {
        $rect=[Drawing.Rectangle]::new($x,$y,$size,$size)
        if($clip){
            $src=[Drawing.Rectangle]::new($clip[0],$clip[1],$clip[2],$clip[2])
            $g.DrawImage($img,$rect,$src,[Drawing.GraphicsUnit]::Pixel)
        } else { $g.DrawImage($img,$rect) }
    } finally { $img.Dispose() }
}
function Rule($y) { Block 54 $y 1452 2 '#B7C3B9' }
function Label($text,$x,$y) { Caption $text $x $y 18 $accent 'Bold' }
function Header($section,$title,$id){
    Caption 'PROJECT GRAY    /    ASSET LIBRARY' 51 30 18 $ink 'Bold'
    Caption $section 647 30 18 $sub 'Bold'
    Caption $id 1160 30 19 $sub 'Regular' 'Consolas' 347
    Rule 75
    Caption $title 48 97 53 $ink 'Bold' 'Georgia'
}
function Board($height, $path, [scriptblock]$content) {
    $canvas=[Drawing.Bitmap]::new(1560,$height)
    $g=[Drawing.Graphics]::FromImage($canvas)
    try {
        $g.Clear((Paint $paper))
        $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        & $content
        $canvas.Save($path,[Drawing.Imaging.ImageFormat]::Png)
    } finally { $g.Dispose(); $canvas.Dispose() }
}
foreach ($entry in $job.assets) {
    $s=$entry.spec
    $f=$entry.files
    $id=$s.id+'    /    v'+$s.revision
    Board 1450 $entry.sheet {
        Header $s.family.ToUpperInvariant() $s.title $id
        Caption $s.material 53 171 24 $sub
        Label '01    /    FORM' 53 246
        Place $f.hero 56 280 510
        Label '02    /    ORTHOGRAPHIC VIEWS' 635 127
        $names=@('front','right','back','left','top','bottom')
        for($i=0;$i -lt $names.Count;$i++){
            $x=636+($i%3)*296
            $y=176+[math]::Floor($i/3)*319
            $key=$names[$i]
            Place $f.$key $x $y 262
            Caption $key.ToUpperInvariant() ($x+83) ($y+266) 17 $sub 'Bold'
        }
        Rule 814
        Label '03    /    MATERIAL & CONSTRUCTION' 53 844
        for($i=0;$i -lt 3;$i++){
            $k=@('base','accent','trim')[$i]
            $color=$s.palette.$k
            $x=55+$i*175
            Block $x 890 158 52 $color
            Caption $color $x 951 19 $sub 'Regular' 'Consolas'
            Caption $s.features[$i] 52 (1010+$i*33) 21 $ink 'Regular' 'Segoe UI' 570
        }
        Caption 'MOUNT' 53 1132 17 $accent 'Bold'
        Caption $entry.attach 53 1160 20 $sub 'Regular' 'Segoe UI' 569
        Label '04    /    EXISTING ART' 635 844
        Caption $entry.fitName 950 844 19 $sub 'Regular' 'Segoe UI' 555
        for($i=0;$i -lt 3;$i++){
            $tile=$entry.crops[$i]
            $x=637+295*$i
            Block $x 890 272 272 '#AABCB1'
            Place $tile.path $x 890 272 $tile.clip
            Caption $tile.label $x 1171 18 $ink 'Bold' 'Segoe UI' 280
        }
        Rule 1223
        Label 'ALLOW' 53 1250
        Label 'FLAG FOR REVIEW' 635 1250
        for($i=0;$i -lt 2;$i++){
            Caption $s.allow[$i] 52 (1284+$i*32) 21 $ink 'Regular' 'Segoe UI' 555
            Caption $s.reject[$i] 634 (1284+$i*32) 21 $ink 'Regular' 'Segoe UI' 870
        }
        Block 0 1384 1560 66 $ink
        Caption 'CANDIDATE    /    ART REVIEW REQUIRED' 54 1404 18 $paper 'Bold'
        Caption $entry.code 1024 1405 18 $paper 'Regular' 'Consolas'
    }
}
if ($job.comparison) {
    Board 2210 $job.comparison {
        Header 'PAIRED RENDER TEST' 'Does the front view help?' '06 pairs    /    12 renders'
        Caption 'Each pair uses the same gray guide, text, seed and sampler. Only the final column receives the front view.' 53 177 23 $sub
        $labels=@('FRONT REFERENCE','NEW ANGLE','TEXT + GUIDE','TEXT + GUIDE + FRONT')
        for($i=0;$i -lt 4;$i++){Label $labels[$i] (320+298*$i) 249}
        $j=0
        foreach($entry in $job.assets){
            foreach ($row in $entry.pairs){
                $y=288+304*$j
                if ($j -gt 0) { Rule ($y-10) }
                Caption $entry.spec.title 50 ($y+79) 27 $ink 'Bold' 'Georgia'
                Caption $row.angle 53 ($y+126) 21 $sub
                Caption $row.change 53 ($y+174) 19 $accent 'Bold' 'Segoe UI' 260
                for($i=0;$i -lt 4;$i++){
                    $x=321+298*$i
                    Place $row.files[$i] $x $y 249
                    Caption $row.labels[$i] $x ($y+256) 18 $ink 'Regular' 'Segoe UI' 291
                }
                $j++
            }
        }
        Rule 2111
        Caption 'Overlap compares the colored silhouette to the target. Hue error measures the distance from the base swatch in degrees.' 53 2147 21 $sub
    }
}
