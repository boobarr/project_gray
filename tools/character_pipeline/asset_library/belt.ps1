# Classify a fixed waist search area in the two unmodified 512px cutouts.
param([Parameter(Mandatory=$true)][string]$Standing, [Parameter(Mandatory=$true)][string]$Step)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path (Join-Path $PSScriptRoot '../artwork/Art.cs') -ReferencedAssemblies System.Drawing
foreach ($file in @($Standing, $Step)) {
    $image = [Drawing.Bitmap]::new($file)
    try {
        if ($image.Width -ne 512 -or $image.Height -ne 512) { throw "Unexpected cutout dimensions" }
        foreach ($y in 190..329) {
            $row = [Text.StringBuilder]::new()
            foreach ($x in 160..351) {
                $pixel = $image.GetPixel($x, $y)
                $rgb = $pixel.ToArgb() -band 0xffffff
                $code = '.'
                if ($pixel.A -ge 128) {
                    if ([Art]::Matches($rgb, 'pine')) { $code = 'S' }
                    elseif ([Art]::Matches($rgb, 'leather')) { $code = 'L' }
                    elseif ([Art]::Matches($rgb, 'pewter')) { $code = 'B' }
                }
                [void]$row.Append($code)
            }
            $row.ToString()
        }
    } finally { $image.Dispose() }
}
