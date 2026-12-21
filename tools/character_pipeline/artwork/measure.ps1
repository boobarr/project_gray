param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path (Join-Path $PSScriptRoot 'Art.cs') -ReferencedAssemblies System.Drawing
$data = Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
$rows = @{}
foreach ($job in $data) {
    $art = [Art]::new($job.sprite, $job.owners)
    $art.Register($job.hair, $job.head)
    $samples = @{}
    foreach ($layer in $job.layers) {
        $samples[$layer.name] = $art.Measure($layer.color, $layer.material, $layer.region)
    }
    $rows[$job.key] = @{height=$art.Height; center=$art.Center; samples=$samples}
}
ConvertTo-Json -InputObject $rows -Depth 8 -Compress
