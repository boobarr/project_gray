param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference = 'Stop'
Add-Type -Path @((Join-Path $PSScriptRoot 'Hip.cs'), (Join-Path $PSScriptRoot '../artwork/Art.cs')) -ReferencedAssemblies System.Drawing,System.Web.Extensions
[Hip]::Run($Request)
