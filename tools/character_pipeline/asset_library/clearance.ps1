# Measure the gap in the finished cutout independently of the belt detector.
# This passing pose has a detached arm silhouette to screen left at the waist.
param([Parameter(Mandatory=$true)][string]$Folder, [Parameter(Mandatory=$true)][string]$Source,
      [int]$Left, [int]$Top, [int]$Right, [int]$Bottom)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path (Join-Path $PSScriptRoot '../artwork/Art.cs') -ReferencedAssemblies System.Drawing
$original = [Drawing.Bitmap]::new($Source)
$fit = [Drawing.Bitmap]::new((Join-Path $Folder 'fit.png'))
$pouch = [Drawing.Bitmap]::new((Join-Path $Folder 'projected.png'))
try {
    $rows = @()
    $changes = 0
    foreach ($y in 230..329) {
        $edge = 0
        $start = 0
        $first = 0
        $gap = 0
        $endOfArm = $false
        $endOfGap = $false
        foreach ($x in 100..255) {
            if ($pouch.GetPixel($x, $y).A -ge 128) { $first = $x; break }
            $pixel = $original.GetPixel($x, $y)
            if ($start -and $pixel.A -lt 128) { $endOfArm = $true }
            if (-not $endOfArm -and $pixel.A -ge 128) {
                if ($start -eq 0) { $start = $x }
                $edge = $x
                if ($pixel.ToArgb() -ne $fit.GetPixel($x, $y).ToArgb()) { $changes++ }
            }
            if ($endOfArm -and -not $endOfGap) {
                if ($fit.GetPixel($x, $y).A -lt 128) { $gap++ } else { $endOfGap = $true }
            }
        }
        if ($first -eq 0) { continue }
        if ($start -le 100 -or $edge - $start -lt 7 -or $edge - $start -gt 42) {
            throw "Unresolved arm on row $y"
        }
        $rows += @{ y=$y; arm=$edge; pouch=$first; clear=$gap }
    }
    # Use the archived pewter region in the original image for both fits.
    $buckle = @{}
    foreach ($key in @('fixed','predicted')) {
        $dir = Join-Path (Split-Path -Parent $Folder) $key
        $layer = [Drawing.Bitmap]::new((Join-Path $dir 'projected.png'))
        $result = [Drawing.Bitmap]::new((Join-Path $dir 'fit.png'))
        try {
            $sample = @{pixels=0; covered=0; changed=0}
            for ($y=$Top; $y -lt $Bottom; $y++) {
                for ($x=$Left; $x -lt $Right; $x++) {
                    $c = $original.GetPixel($x,$y).ToArgb()
                    if (-not [Art]::Matches(($c -band 0xffffff), 'pewter')) { continue }
                    $sample.pixels++
                    if ($layer.GetPixel($x,$y).A -ge 128) { $sample.covered++ }
                    if ($result.GetPixel($x,$y).ToArgb() -ne $c) { $sample.changed++ }
                }
            }
            $buckle[$key] = $sample
        } finally { $layer.Dispose(); $result.Dispose() }
    }
    ConvertTo-Json -Compress -Depth 4 -InputObject @{rows=$rows; changes=$changes; buckle=$buckle}
} finally {
    $original.Dispose()
    $fit.Dispose()
    $pouch.Dispose()
}
