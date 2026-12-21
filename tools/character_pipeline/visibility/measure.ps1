param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path (Join-Path $PSScriptRoot 'Measure.cs') -ReferencedAssemblies System.Drawing
$data = Get-Content -Raw -LiteralPath $Request -Encoding UTF8 | ConvertFrom-Json
$result = @{}
foreach ($pose in $data) {
    $result[$pose.key] = [DepthCheck]::Measure($pose.directory, [int[]]$pose.points, [int[]]$pose.colors)
}
ConvertTo-Json -InputObject $result -Depth 6 -Compress
