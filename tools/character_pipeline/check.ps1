# Verify the archive and authoring pipeline before publishing any JSON.
param([switch]$Write)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'verify_reference.ps1')
& python -B (Join-Path $PSScriptRoot 'test_pipeline.py')
if ($LASTEXITCODE -ne 0) { throw 'Character pipeline tests failed' }
& python -B (Join-Path $PSScriptRoot 'test_bake.py')
if ($LASTEXITCODE -ne 0) { throw 'Sprite bake tests failed' }
& python -B (Join-Path $PSScriptRoot 'test_quality.py')
if ($LASTEXITCODE -ne 0) { throw 'Character quality checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_bible.py')
if ($LASTEXITCODE -ne 0) { throw 'Turnaround and attachment checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_hand_props.py')
if ($LASTEXITCODE -ne 0) { throw 'Held object regression checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_visibility.py')
if ($LASTEXITCODE -ne 0) { throw 'Visibility regression checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_wardrobe.py')
if ($LASTEXITCODE -ne 0) { throw 'Wardrobe regression checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_artwork.py')
if ($LASTEXITCODE -ne 0) { throw 'Artwork comparison checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_reference_review.py')
if ($LASTEXITCODE -ne 0) { throw 'Reference approval checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_assets.py')
if ($LASTEXITCODE -ne 0) { throw 'Accessory and clothing checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_camera.py')
if ($LASTEXITCODE -ne 0) { throw 'Camera reference checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_pouch.py')
if ($LASTEXITCODE -ne 0) { throw 'Standing pouch fitting checks failed' }
& python -B (Join-Path $PSScriptRoot 'test_stride.py')
if ($LASTEXITCODE -ne 0) { throw 'Passing-step belt transfer checks failed' }

$build = Join-Path $PSScriptRoot 'build.py'
if ($Write) {
    & python -B $build --write
} else {
    & python -B $build
}
if ($LASTEXITCODE -ne 0) { throw 'Character compilation failed' }
