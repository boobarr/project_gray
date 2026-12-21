# Sample known foreground and background patches in the registered 512px cutouts.
param([Parameter(Mandatory=$true)][string]$Folder)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$points = @(
    @('ivo_iso_front_2', 272, 80),
    @('ivo_iso_rear', 275, 80),
    @('ivo_side', 261, 61),
    @('ivo_back', 259, 78),
    @('ivo_walk_front_f1_contact_L', 264, 98),
    @('ivo_walk_front_f2_passing_L', 253, 78),
    @('ivo_walk_front_f3_contact_R', 266, 74),
    @('ivo_walk_front_f4_passing_R', 257, 79),
    @('ivo_walk_rear_f3_contact_R', 253, 83),
    @('nell_iso_front_4', 266, 172)
)
foreach ($point in $points) {
    $image = [Drawing.Bitmap]::FromFile((Join-Path $Folder ($point[0] + '.png')))
    try {
        $opaque = 0
        foreach ($x in -1..1) {
            foreach ($y in -1..1) {
                if ($image.GetPixel(($point[1]+$x),($point[2]+$y)).A -ge 128) { $opaque++ }
            }
        }
        Write-Output "$($point[0]) $opaque"
        if ($point[0] -eq 'nell_iso_front_4') {
            $clear = 0
            foreach ($x in 207..211) {
                foreach ($y in 417..426) {
                    if ($image.GetPixel($x,$y).A -lt 128) { $clear++ }
                }
            }
            Write-Output "shadow_gap $clear"
        }
    } finally { $image.Dispose() }
}
