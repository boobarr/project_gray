# Contact sheets for verified sets and explicitly labeled trial evidence.
param([Parameter(Mandatory=$true)][string]$Spec)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$sheet = Get-Content -LiteralPath $Spec -Raw -Encoding UTF8 | ConvertFrom-Json
$tile = 280
$pitch = $tile + 64
$width = 48 + $tile * $sheet.rows[0].Count
$height = 98 + $pitch * $sheet.rows.Count
$canvas = [Drawing.Bitmap]::new($width, $height)
$g = [Drawing.Graphics]::FromImage($canvas)
$ink = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#233630'))
$muted = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#4A655B'))
$background = if ($sheet.contrast) { '#4B775F' } else { '#DBE6D9' }
$paper = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($background))
$base = [Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#AEC5B5'))
$title = [Drawing.Font]::new('Segoe UI', 21, [Drawing.FontStyle]::Bold)
$section = [Drawing.Font]::new('Segoe UI', 13, [Drawing.FontStyle]::Bold)
$body = [Drawing.Font]::new('Segoe UI', 11)
try {
    $g.Clear([Drawing.ColorTranslator]::FromHtml('#F9F8F2'))
    $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.DrawString($sheet.name, $title, $ink, 24, 18)
    if ($g.MeasureString($sheet.name, $title).Width + 60 -lt ($width - 321)) {
        $g.DrawString('PROJECT GRAY    /    ART REVIEW', $section, $muted, ($width - 321), 27)
    }
    for ($i = 0; $i -lt $sheet.rows.Count; $i++) {
        $y = 106 + $pitch * $i
        $g.DrawString(($sheet.titles[$i] -replace '_',' '), $section, $ink, 24, ($y - 31))
        $g.FillRectangle($paper, 24, $y, ($width - 48), $tile)
        $g.DrawLine($base, 24, ($y + $tile - 15), ($width - 24), ($y + $tile - 15))
        for ($j = 0; $j -lt $sheet.rows[$i].Count; $j++) {
            $cell = $sheet.rows[$i][$j]
            $x = 24 + $tile * $j
            $img = [Drawing.Image]::FromFile($cell.file)
            try {
                if ($cell.crop) {
                    $dst = [Drawing.Rectangle]::new($x, $y, $tile, $tile)
                    $src = [Drawing.Rectangle]::new($cell.crop[0], $cell.crop[1], $cell.crop[2], $cell.crop[2])
                    $g.DrawImage($img, $dst, $src, [Drawing.GraphicsUnit]::Pixel)
                } else {
                    $g.DrawImage($img, $x, $y, $tile, $tile)
                }
            } finally { $img.Dispose() }
            $w = $g.MeasureString($cell.label, $body).Width
            $g.DrawString($cell.label, $body, $muted, ($x + ($tile - $w) / 2), ($y + $tile + 5))
        }
    }
    $canvas.Save([IO.Path]::ChangeExtension($Spec, 'png'), [Drawing.Imaging.ImageFormat]::Png)
} finally {
    foreach ($obj in @($body,$section,$title,$base,$paper,$muted,$ink,$g,$canvas)) { $obj.Dispose() }
}
