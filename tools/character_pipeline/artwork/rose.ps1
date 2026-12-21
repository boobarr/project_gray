param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path @((Join-Path $PSScriptRoot 'Art.cs'), (Join-Path $PSScriptRoot 'Rose.cs')) -ReferencedAssemblies System.Drawing
$data = Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
$rows = @{}
foreach ($job in $data) {
    $rows[$job.key] = [Rose]::Propose($job.sprite, $job.donor, $job.x, $job.y, $job.result, $job.mask)
}
ConvertTo-Json -InputObject $rows -Depth 3 -Compress
