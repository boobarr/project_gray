param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path @((Join-Path $PSScriptRoot 'Component.cs'), (Join-Path $PSScriptRoot '../artwork/Art.cs')) -ReferencedAssemblies System.Drawing
$cases = Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
$rows = @{}
foreach ($job in $cases) {
    if ($job.guide) {
        $rows[$job.key] = [Component]::Probe($job.path,$job.guide,$job.color)
    } else {
        $rows[$job.key] = [Component]::Inspect($job.path,$job.color,[int[]]$job.rect,$job.mode)
    }
}
ConvertTo-Json -InputObject $rows -Depth 5 -Compress
