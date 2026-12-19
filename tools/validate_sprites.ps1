<#
.SYNOPSIS
Project Gray — Deterministic Zero-Token Sprite-Sheet Matte Extractor & `exit 1` Hygiene Validator.

.DESCRIPTION
Hardening Gear oracle for objective sprite axes only (NEVER aesthetic taste):
  1. Optional `-Matte`: strips seamless light-gray tabletop backdrop + soft floor shadow via
     border-connected flood-fill, strips stray dust islands, applies 1px edge de-fringe,
     and registers every character on an identical foot-baseline canvas.
  2. Strict `exit 1` checks:
     - Valid non-empty alpha coverage (3%..80%)
     - Zero opaque foreground pixels clipped against top/left/right borders
     - Residual backdrop-gray halo bleed below threshold on silhouette perimeter
     - Sequence mode (`-Sequence`): foot-baseline jitter <= MaxFootJitterPx,
       character height drift <= MaxHeightDrift, and consecutive-frame motion delta >= MinMotionDelta.

.EXAMPLE
  .\tools\validate_sprites.ps1 -InputPaths .\frame1.png,.\frame2.png -Matte -OutDir .\matted -Sequence
  .\tools\validate_sprites.ps1 -InputDir .\matted -Sequence
#>
param(
    [string[]]$InputPaths = @(),
    [string]$InputDir = "",
    [switch]$Matte,
    [string]$OutDir = "",
    [switch]$Sequence,
    [int]$CanvasSize = 512,
    [int]$BottomPadPx = 28,
    [int]$MaxFootJitterPx = 2,
    [double]$MaxHeightDrift = 0.22,
    [double]$MinMotionDelta = 0.02,
    [double]$MaxHaloRatio = 0.35,
    [string]$ReportPath = ""
)

$ErrorActionPreference = "Stop"

# Compile tiny in-memory C# helper once per run for fast LockBits RGBA processing (~40ms/frame vs 15s in pure PS loops)
$cs = @"
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

public class SpriteHygiene {
    public class FrameMetrics {
        public string FileName;
        public int Width;
        public int Height;
        public double AlphaCoverage;
        public int MinX;
        public int MaxX;
        public int MinY;
        public int MaxY;
        public int BBoxWidth;
        public int BBoxHeight;
        public int EdgeClipPixels;
        public double HaloRatio;
        public double BgR;
        public double BgG;
        public double BgB;
        public byte[] ForegroundMask;
        public byte[] DownsampledRgb;
    }

    private static void EstimateBackdrop(byte[] bgra, int w, int h, int stride, out double bgR, out double bgG, out double bgB) {
        double sumR = 0, sumG = 0, sumB = 0;
        int cnt = 0;
        int patch = Math.Min(16, Math.Min(w, h) / 4);
        int[,] corners = new int[,] { {0, 0}, {w - patch, 0}, {0, h - patch}, {w - patch, h - patch} };
        for (int c = 0; c < 4; c++) {
            int cx = corners[c, 0], cy = corners[c, 1];
            for (int y = cy; y < cy + patch; y++) {
                int row = y * stride;
                for (int x = cx; x < cx + patch; x++) {
                    int idx = row + x * 4;
                    sumB += bgra[idx];
                    sumG += bgra[idx + 1];
                    sumR += bgra[idx + 2];
                    cnt++;
                }
            }
        }
        bgR = sumR / cnt;
        bgG = sumG / cnt;
        bgB = sumB / cnt;
    }

    public static void MatteAndRegister(string srcPath, string dstPath, int canvasSize, int bottomPad) {
        using (var srcBmp = new Bitmap(srcPath))
        using (var bmp = new Bitmap(srcBmp.Width, srcBmp.Height, PixelFormat.Format32bppArgb)) {
            using (var g = Graphics.FromImage(bmp)) {
                g.DrawImage(srcBmp, 0, 0, srcBmp.Width, srcBmp.Height);
            }
            int w = bmp.Width, h = bmp.Height;
            var rect = new Rectangle(0, 0, w, h);
            var bd = bmp.LockBits(rect, ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
            int stride = bd.Stride;
            byte[] buf = new byte[stride * h];
            Marshal.Copy(bd.Scan0, buf, 0, buf.Length);

            double bgR, bgG, bgB;
            EstimateBackdrop(buf, w, h, stride, out bgR, out bgG, out bgB);
            double bgLum = 0.299 * bgR + 0.587 * bgG + 0.114 * bgB;

            // Border-connected BFS flood-fill removing studio backdrop + neutral floor shadow
            bool[] isBg = new bool[w * h];
            var q = new Queue<int>();
            Action<int, int> trySeed = (x, y) => {
                int pos = y * w + x;
                if (isBg[pos]) return;
                int idx = y * stride + x * 4;
                double b = buf[idx], g = buf[idx + 1], r = buf[idx + 2];
                double dist = Math.Sqrt((r - bgR) * (r - bgR) + (g - bgG) * (g - bgG) + (b - bgB) * (b - bgB));
                if (dist <= 45.0) {
                    isBg[pos] = true;
                    q.Enqueue(pos);
                }
            };
            for (int x = 0; x < w; x++) { trySeed(x, 0); trySeed(x, h - 1); }
            for (int y = 0; y < h; y++) { trySeed(0, y); trySeed(w - 1, y); }

            int[] dx = { -1, 1, 0, 0 };
            int[] dy = { 0, 0, -1, 1 };

            while (q.Count > 0) {
                int cur = q.Dequeue();
                int cx = cur % w, cy = cur / w;
                int cidx = cy * stride + cx * 4;
                double cB = buf[cidx], cG = buf[cidx + 1], cR = buf[cidx + 2];

                for (int d = 0; d < 4; d++) {
                    int nx = cx + dx[d], ny = cy + dy[d];
                    if (nx < 0 || nx >= w || ny < 0 || ny >= h) continue;
                    int npos = ny * w + nx;
                    if (isBg[npos]) continue;

                    int nidx = ny * stride + nx * 4;
                    double b = buf[nidx], g = buf[nidx + 1], r = buf[nidx + 2];
                    double dist = Math.Sqrt((r - bgR) * (r - bgR) + (g - bgG) * (g - bgG) + (b - bgB) * (b - bgB));
                    double step = Math.Sqrt((r - cR) * (r - cR) + (g - cG) * (g - cG) + (b - cB) * (b - cB));
                    double maxC = Math.Max(r, Math.Max(g, b));
                    double minC = Math.Min(r, Math.Min(g, b));
                    double sat = maxC - minC;
                    double lum = 0.299 * r + 0.587 * g + 0.114 * b;
                    double rr = bgR > 1.0 ? r / bgR : 1.0;
                    double gr = bgG > 1.0 ? g / bgG : 1.0;
                    double br = bgB > 1.0 ? b / bgB : 1.0;
                    double ratioSpread = Math.Max(rr, Math.Max(gr, br)) - Math.Min(rr, Math.Min(gr, br));
                    double lumRatio = bgLum > 1.0 ? lum / bgLum : 1.0;

                    // Match warm-gray studio wall OR optical floor cast shadow (backdrop * k with matching chromaticity)
                    bool wallMatch = (dist <= 30.0) || (dist <= 44.0 && step <= 16.0 && ratioSpread <= 0.065 && sat <= 24.0);
                    bool shadowMatch = (ny > h * 0.50 && ratioSpread <= 0.105 && sat <= 28.0 && lumRatio >= 0.38 && lumRatio <= 1.06 && step <= 26.0 && (br - rr) <= 0.025);

                    if (wallMatch || shadowMatch) {
                        isBg[npos] = true;
                        q.Enqueue(npos);
                    }
                }
            }

            // 3-pass optical floor-shadow perimeter peel (cleans jagged dark penumbra speckles right beside boots)
            for (int pass = 0; pass < 3; pass++) {
                var peel = new List<int>();
                for (int y = (int)(h * 0.55); y < h; y++) {
                    int row = y * stride;
                    for (int x = 0; x < w; x++) {
                        int pos = y * w + x;
                        if (isBg[pos]) continue;
                        bool adj = false;
                        for (int d = 0; d < 4; d++) {
                            int nx = x + dx[d], ny = y + dy[d];
                            if (nx >= 0 && nx < w && ny >= 0 && ny < h && isBg[ny * w + nx]) { adj = true; break; }
                        }
                        if (!adj) continue;
                        int idx = row + x * 4;
                        double b = buf[idx], g = buf[idx + 1], r = buf[idx + 2];
                        double sat = Math.Max(r, Math.Max(g, b)) - Math.Min(r, Math.Min(g, b));
                        double lum = 0.299 * r + 0.587 * g + 0.114 * b;
                        double rr = bgR > 1.0 ? r / bgR : 1.0;
                        double gr = bgG > 1.0 ? g / bgG : 1.0;
                        double br = bgB > 1.0 ? b / bgB : 1.0;
                        double ratioSpread = Math.Max(rr, Math.Max(gr, br)) - Math.Min(rr, Math.Min(gr, br));
                        double lumRatio = bgLum > 1.0 ? lum / bgLum : 1.0;
                        if (ratioSpread <= 0.115 && sat <= 28.0 && lumRatio >= 0.36 && lumRatio <= 1.06 && (br - rr) <= 0.025) {
                            peel.Add(pos);
                        }
                    }
                }
                if (peel.Count == 0) break;
                foreach (int p in peel) isBg[p] = true;
            }

            // Keep largest foreground connected component(s) >= 0.2% area (drops stray floor specks)
            int[] comp = new int[w * h];
            var compSizes = new List<int> { 0 };
            int nextComp = 1;
            for (int i = 0; i < w * h; i++) {
                if (isBg[i] || comp[i] != 0) continue;
                int cid = nextComp++;
                int sz = 0;
                var cq = new Queue<int>();
                comp[i] = cid;
                cq.Enqueue(i);
                while (cq.Count > 0) {
                    int p = cq.Dequeue();
                    sz++;
                    int px = p % w, py = p / w;
                    for (int d = 0; d < 4; d++) {
                        int nx = px + dx[d], ny = py + dy[d];
                        if (nx < 0 || nx >= w || ny < 0 || ny >= h) continue;
                        int np = ny * w + nx;
                        if (!isBg[np] && comp[np] == 0) {
                            comp[np] = cid;
                            cq.Enqueue(np);
                        }
                    }
                }
                compSizes.Add(sz);
            }
            int minKeep = Math.Max(64, (w * h) / 500);
            for (int i = 0; i < w * h; i++) {
                if (!isBg[i] && compSizes[comp[i]] < minKeep) isBg[i] = true;
            }

            // Apply alpha + 1px de-fringe feather on neutral-gray perimeter pixels
            int minX = w, maxX = -1, minY = h, maxY = -1;
            for (int y = 0; y < h; y++) {
                int row = y * stride;
                for (int x = 0; x < w; x++) {
                    int pos = y * w + x;
                    int idx = row + x * 4;
                    if (isBg[pos]) {
                        buf[idx + 3] = 0;
                        continue;
                    }
                    bool adjBg = false;
                    for (int d = 0; d < 4; d++) {
                        int nx = x + dx[d], ny = y + dy[d];
                        if (nx >= 0 && nx < w && ny >= 0 && ny < h && isBg[ny * w + nx]) { adjBg = true; break; }
                    }
                    if (adjBg) {
                        double b = buf[idx], g = buf[idx + 1], r = buf[idx + 2];
                        double dist = Math.Sqrt((r - bgR) * (r - bgR) + (g - bgG) * (g - bgG) + (b - bgB) * (b - bgB));
                        if (dist <= 52.0) {
                            buf[idx + 3] = 0;
                            continue;
                        } else if (dist <= 75.0) {
                            buf[idx + 3] = 160;
                        }
                    }
                    if (buf[idx + 3] >= 128) {
                        if (x < minX) minX = x;
                        if (x > maxX) maxX = x;
                        if (y < minY) minY = y;
                        if (y > maxY) maxY = y;
                    }
                }
            }

            Marshal.Copy(buf, 0, bd.Scan0, buf.Length);
            bmp.UnlockBits(bd);

            if (maxX < minX || maxY < minY) {
                throw new Exception("Matting produced empty foreground for " + srcPath);
            }

            // Register character onto clean transparent canvas with deterministic foot-baseline anchor
            int bw = maxX - minX + 1;
            int bh = maxY - minY + 1;
            int sidePad = 24;
            int availW = canvasSize - 2 * sidePad;
            int availH = canvasSize - bottomPad - sidePad;
            double scale = Math.Min(1.0, Math.Min((double)availW / bw, (double)availH / bh));
            int dw = Math.Max(1, (int)Math.Round(bw * scale));
            int dh = Math.Max(1, (int)Math.Round(bh * scale));
            int dstX = (canvasSize - dw) / 2;
            int dstY = (canvasSize - bottomPad) - dh;

            using (var outBmp = new Bitmap(canvasSize, canvasSize, PixelFormat.Format32bppArgb)) {
                using (var og = Graphics.FromImage(outBmp)) {
                    og.Clear(Color.Transparent);
                    og.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
                    og.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.HighQuality;
                    og.DrawImage(bmp, new Rectangle(dstX, dstY, dw, dh), new Rectangle(minX, minY, bw, bh), GraphicsUnit.Pixel);
                }
                outBmp.Save(dstPath, ImageFormat.Png);
            }
        }
    }

    public static FrameMetrics Inspect(string path) {
        using (var srcBmp = new Bitmap(path))
        using (var bmp = new Bitmap(srcBmp.Width, srcBmp.Height, PixelFormat.Format32bppArgb)) {
            using (var g = Graphics.FromImage(bmp)) { g.DrawImage(srcBmp, 0, 0, srcBmp.Width, srcBmp.Height); }
            int w = bmp.Width, h = bmp.Height;
            var bd = bmp.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            int stride = bd.Stride;
            byte[] buf = new byte[stride * h];
            Marshal.Copy(bd.Scan0, buf, 0, buf.Length);
            bmp.UnlockBits(bd);

            var m = new FrameMetrics {
                FileName = System.IO.Path.GetFileName(path),
                Width = w, Height = h,
                MinX = w, MaxX = -1, MinY = h, MaxY = -1,
                ForegroundMask = new byte[w * h]
            };

            int fgCount = 0;
            int edgeClip = 0;
            int perimCount = 0;
            int haloCount = 0;

            for (int y = 0; y < h; y++) {
                int row = y * stride;
                for (int x = 0; x < w; x++) {
                    byte a = buf[row + x * 4 + 3];
                    if (a >= 128) {
                        m.ForegroundMask[y * w + x] = 1;
                        fgCount++;
                        if (x < m.MinX) m.MinX = x;
                        if (x > m.MaxX) m.MaxX = x;
                        if (y < m.MinY) m.MinY = y;
                        if (y > m.MaxY) m.MaxY = y;
                        if (x == 0 || x == w - 1 || y == 0) edgeClip++;
                    }
                }
            }

            // Perimeter halo check (neutral bright studio-gray fringe right at alpha boundary)
            for (int y = 1; y < h - 1; y++) {
                int row = y * stride;
                for (int x = 1; x < w - 1; x++) {
                    if (m.ForegroundMask[y * w + x] == 0) continue;
                    bool border = (m.ForegroundMask[y * w + (x - 1)] == 0 || m.ForegroundMask[y * w + (x + 1)] == 0 ||
                                   m.ForegroundMask[(y - 1) * w + x] == 0 || m.ForegroundMask[(y + 1) * w + x] == 0);
                    if (!border) continue;
                    perimCount++;
                    int idx = row + x * 4;
                    double b = buf[idx], g = buf[idx + 1], r = buf[idx + 2];
                    double distGray = Math.Sqrt((r - 210)*(r - 210) + (g - 208)*(g - 208) + (b - 201)*(b - 201));
                    double sat = Math.Max(r, Math.Max(g, b)) - Math.Min(r, Math.Min(g, b));
                    if (distGray <= 28.0 && sat <= 14.0) haloCount++;
                }
            }

            m.AlphaCoverage = (double)fgCount / (w * h);
            m.BBoxWidth = (m.MaxX >= m.MinX) ? (m.MaxX - m.MinX + 1) : 0;
            m.BBoxHeight = (m.MaxY >= m.MinY) ? (m.MaxY - m.MinY + 1) : 0;
            m.EdgeClipPixels = edgeClip;
            m.HaloRatio = perimCount > 0 ? (double)haloCount / perimCount : 0.0;
            return m;
        }
    }

    public static double MaskMotionDelta(FrameMetrics a, FrameMetrics b) {
        if (a.Width != b.Width || a.Height != b.Height) return 1.0;
        int union = 0, diff = 0;
        int n = a.ForegroundMask.Length;
        for (int i = 0; i < n; i++) {
            byte va = a.ForegroundMask[i], vb = b.ForegroundMask[i];
            if (va != 0 || vb != 0) union++;
            if (va != vb) diff++;
        }
        return union > 0 ? (double)diff / union : 0.0;
    }
}
"@

Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing

# Resolve input files
$files = @()
if ($InputPaths.Count -gt 0) {
    foreach ($raw in $InputPaths) {
        if ((Test-Path $raw) -or ($raw -notlike "*,*")) {
            $files += (Resolve-Path $raw).Path
        } else {
            foreach ($part in ($raw -split ",")) {
                $trimmed = $part.Trim().Trim('"').Trim("'")
                if ($trimmed) { $files += (Resolve-Path $trimmed).Path }
            }
        }
    }
} elseif ($InputDir) {
    $files = Get-ChildItem $InputDir -Filter "*.png" | Sort-Object Name | ForEach-Object { $_.FullName }
} else {
    throw "Provide -InputPaths or -InputDir"
}
if ($files.Count -eq 0) { throw "No PNG files found to validate." }

$evalFiles = @()
if ($Matte) {
    if (-not $OutDir) { $OutDir = Join-Path (Split-Path $files[0] -Parent) "matted" }
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    foreach ($f in $files) {
        $baseName = [System.IO.Path]::GetFileNameWithoutExtension($f)
        $dst = Join-Path $OutDir ($baseName + ".png")
        [SpriteHygiene]::MatteAndRegister($f, $dst, $CanvasSize, $BottomPadPx)
        $evalFiles += $dst
    }
} else {
    $evalFiles = $files
}

$metricsList = @()
$failures = @()

foreach ($ef in $evalFiles) {
    $m = [SpriteHygiene]::Inspect($ef)
    $metricsList += $m

    if ($m.AlphaCoverage -lt 0.03 -or $m.AlphaCoverage -gt 0.80) {
        $failures += "$($m.FileName): alpha coverage $([math]::Round($m.AlphaCoverage*100,2))% outside [3%, 80%]"
    }
    if ($m.EdgeClipPixels -gt 0) {
        $failures += "$($m.FileName): $($m.EdgeClipPixels) opaque pixels clipped at top/left/right frame border"
    }
    if ($m.HaloRatio -gt $MaxHaloRatio) {
        $failures += "$($m.FileName): studio-gray halo bleed $([math]::Round($m.HaloRatio*100,1))% exceeds $([math]::Round($MaxHaloRatio*100,1))%"
    }
}

$seqStats = $null
if ($Sequence -and $metricsList.Count -ge 2) {
    $footYs = $metricsList | ForEach-Object { $_.MaxY }
    $footJitter = (($footYs | Measure-Object -Maximum).Maximum) - (($footYs | Measure-Object -Minimum).Minimum)
    if ($footJitter -gt $MaxFootJitterPx) {
        $failures += "Sequence foot-baseline jitter ${footJitter}px exceeds max ${MaxFootJitterPx}px"
    }

    $heights = $metricsList | ForEach-Object { $_.BBoxHeight }
    $avgH = ($heights | Measure-Object -Average).Average
    $maxH = ($heights | Measure-Object -Maximum).Maximum
    $minH = ($heights | Measure-Object -Minimum).Minimum
    $heightDrift = if ($avgH -gt 0) { ($maxH - $minH) / $avgH } else { 1.0 }
    if ($heightDrift -gt $MaxHeightDrift) {
        $failures += "Sequence silhouette height drift $([math]::Round($heightDrift*100,1))% exceeds max $([math]::Round($MaxHeightDrift*100,1))%"
    }

    $deltas = @()
    for ($i = 0; $i -lt ($metricsList.Count - 1); $i++) {
        $d = [SpriteHygiene]::MaskMotionDelta($metricsList[$i], $metricsList[$i + 1])
        $deltas += [math]::Round($d, 4)
        if ($d -lt $MinMotionDelta) {
            $failures += "Frozen/near-duplicate frames $($metricsList[$i].FileName) -> $($metricsList[$i+1].FileName): motion delta $([math]::Round($d*100,2))% < $([math]::Round($MinMotionDelta*100,2))%"
        }
    }

    $seqStats = [PSCustomObject]@{
        foot_jitter_px = $footJitter
        height_drift   = [math]::Round($heightDrift, 4)
        motion_deltas  = $deltas
    }
}

$frameSummaries = $metricsList | ForEach-Object {
    [PSCustomObject]@{
        file            = $_.FileName
        width           = $_.Width
        height          = $_.Height
        alpha_coverage  = [math]::Round($_.AlphaCoverage, 4)
        bbox            = @($_.MinX, $_.MinY, $_.BBoxWidth, $_.BBoxHeight)
        foot_baseline_y = $_.MaxY
        edge_clip_px    = $_.EdgeClipPixels
        halo_ratio      = [math]::Round($_.HaloRatio, 4)
    }
}

$report = [PSCustomObject]@{
    pass     = ($failures.Count -eq 0)
    frames   = $frameSummaries
    sequence = $seqStats
    failures = $failures
}

if (-not $ReportPath -and $OutDir) { $ReportPath = Join-Path $OutDir "sprite_validation.json" }
if ($ReportPath) {
    $report | ConvertTo-Json -Depth 6 | Set-Content $ReportPath -Encoding UTF8
}

$report | ConvertTo-Json -Depth 6
if ($failures.Count -gt 0) {
    Write-Error ("SPRITE VALIDATION FAILED ({0} error(s)): {1}" -f $failures.Count, ($failures -join "; "))
    exit 1
}
Write-Output ("SPRITE VALIDATION PASS ({0} frame(s))" -f $metricsList.Count)
exit 0
