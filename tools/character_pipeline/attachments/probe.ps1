param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -Path (Join-Path $PSScriptRoot 'HandProps.cs') -ReferencedAssemblies System.Drawing,System.Core
$jobs = Get-Content -LiteralPath $Request -Encoding UTF8 -Raw | ConvertFrom-Json
$results = foreach ($job in $jobs) {
    $img = [HandProps]::new($job.path)
    $changed = 0
    if ($job.action) {
        $p = $job.action
        if (!$job.verify) {
            if ($p.kind -eq 'hang') {
                $img.Hang($p.donor, $p.polygon, $p.ox, $p.oy, $p.x, $p.y, $job.result, $job.mask)
            } elseif ($p.kind -eq 'trim') {
                $img.Trim($p.x, $p.y, $p.side, $job.result, $job.mask)
            } else { throw 'Unknown operation' }
        }
        $changed = $img.CheckMask($job.result, $job.mask, ($p.kind -eq 'hang'))
        $img = [HandProps]::new($job.result)
    }
    $hands = @{}
    foreach ($h in $job.hands) {
        $hands[$h.slot] = $img.Measure($h.sign, $h.x, $h.y, $job.head, $job.floor, $job.height)
    }
    [PSCustomObject]@{id=$job.id; hands=$hands; changed=$changed}
}
ConvertTo-Json -Depth 8 -InputObject @($results) -Compress
