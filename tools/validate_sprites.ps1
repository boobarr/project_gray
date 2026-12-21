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
    [switch]$Loop,
    [switch]$Biped,
    [switch]$HeldProps,
    [ValidateSet('Rear','Side','Contact','Passing','ProfileLeft','ProfileRight')][string]$PoseCheck,
    [string]$PoseAnchor,
    [string]$PriorPhases,
    [int]$CanvasSize = 512,
    [int]$BottomPadPx = 28,
    [int]$MaxFootJitterPx = 2,
    [double]$MaxHeightDrift = 0.22,
    [double]$MinMotionDelta = 0.02,
    [double]$MaxHaloRatio = 0.35,
    [int]$GuideHeight = 0,
    [double]$MaxGuideDrift = 0.10,
    [string]$Bible = "",
    [double]$MaxBibleHeightDrift = 0.14,
    [double]$MaxPaletteDistance = 0.35,
    [string]$ReportPath = ""
)

$ErrorActionPreference = "Stop"
if ($Loop -and -not $Sequence) { throw "-Loop requires -Sequence" }
if ([bool]$PoseCheck -ne [bool]$PoseAnchor) { throw 'Supply both -PoseCheck and -PoseAnchor' }
if ($PriorPhases -and $PoseCheck -notin 'Contact','Passing') { throw 'Prior phases require a walk comparison' }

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
        public byte[] Pixels;
        public int PropRows;
        public int ExtraRows;
        public int DetachedAreas;
        public double HeadDelta = -1, WaistDelta = -1, AnchorDelta = -1;
        public double MirrorAdvantage;
        public List<double> PriorDeltas = new List<double>();
        public double[] PaletteHist64;
        public string[] DominantSwatches;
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
                    // Silver hair, painted masks and the wall can have equal luminance.
                    // Preserve edges where the red/blue balance diverges from the wall.
                    double tint = Math.Abs((r - b) - (bgR - bgB));
                    bool wallMatch = tint <= 6.5 && step <= 16.0 &&
                        (dist <= 30.0 || (dist <= 44.0 && ratioSpread <= 0.065 && sat <= 24.0));
                    // Clay casts a warm penumbra. Follow only smooth, border-connected
                    // changes so a similar color on the other side of a boot edge survives.
                    bool shadowMatch = (ny > h * 0.52 && ratioSpread <= 0.155 && sat <= 34.0 && lumRatio >= 0.46 && lumRatio <= 1.06 && step <= 18.0 && (br - rr) <= 0.015);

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
                        if (ratioSpread <= 0.095 && sat <= 26.0 && lumRatio >= 0.48 && lumRatio <= 1.06 && (br - rr) <= 0.005) {
                            peel.Add(pos);
                        }
                    }
                }
                if (peel.Count == 0) break;
                foreach (int p in peel) isBg[p] = true;
            }

            // Interior enclosed studio-backdrop hole punch (removes trapped gray gaps between arms/torso or legs)
            int[] holeVis = new int[w * h];
            int maxHoleArea = (w * h) / 25; // <= 4% of image area
            for (int y = 2; y < h - 2; y++) {
                int row = y * stride;
                for (int x = 2; x < w - 2; x++) {
                    int pos = y * w + x;
                    if (isBg[pos] || holeVis[pos] != 0) continue;
                    int idx = row + x * 4;
                    double b = buf[idx], g = buf[idx + 1], r = buf[idx + 2];
                    double dist = Math.Sqrt((r - bgR) * (r - bgR) + (g - bgG) * (g - bgG) + (b - bgB) * (b - bgB));
                    double sat = Math.Max(r, Math.Max(g, b)) - Math.Min(r, Math.Min(g, b));
                    double lum = 0.299 * r + 0.587 * g + 0.114 * b;
                    double rr = bgR > 1.0 ? r / bgR : 1.0;
                    double gr = bgG > 1.0 ? g / bgG : 1.0;
                    double br = bgB > 1.0 ? b / bgB : 1.0;
                    double ratioSpread = Math.Max(rr, Math.Max(gr, br)) - Math.Min(rr, Math.Min(gr, br));
                    double lumRatio = bgLum > 1.0 ? lum / bgLum : 1.0;
                    // The alpha boundary can enclose a small patch of shadow between
                    // a held item and a boot. Require the studio tint even in shadow.
                    bool floor = y > h * 0.65 && lumRatio >= 0.66 && lumRatio <= 1.06 && sat <= 24;
                    if (Math.Abs((r-b)-(bgR-bgB)) <= 5.0 &&
                        (floor || (dist <= 24.0 && sat <= 16.0 && ratioSpread <= 0.055))) {
                        var hList = new List<int>();
                        var hq = new Queue<int>();
                        holeVis[pos] = 1;
                        hq.Enqueue(pos);
                        while (hq.Count > 0) {
                            int cur = hq.Dequeue();
                            hList.Add(cur);
                            int cx = cur % w, cy = cur / w;
                            for (int d = 0; d < 4; d++) {
                                int nx = cx + dx[d], ny = cy + dy[d];
                                if (nx < 0 || nx >= w || ny < 0 || ny >= h) continue;
                                int np = ny * w + nx;
                                if (isBg[np] || holeVis[np] != 0) continue;
                                int ni = ny * stride + nx * 4;
                                double nb = buf[ni], ng = buf[ni + 1], nr = buf[ni + 2];
                                double nd = Math.Sqrt((nr - bgR) * (nr - bgR) + (ng - bgG) * (ng - bgG) + (nb - bgB) * (nb - bgB));
                                double nsat = Math.Max(nr, Math.Max(ng, nb)) - Math.Min(nr, Math.Min(ng, nb));
                                double nlum = 0.299 * nr + 0.587 * ng + 0.114 * nb;
                                double nrr = bgR > 1.0 ? nr / bgR : 1.0;
                                double ngr = bgG > 1.0 ? ng / bgG : 1.0;
                                double nbr = bgB > 1.0 ? nb / bgB : 1.0;
                                double nsp = Math.Max(nrr, Math.Max(ngr, nbr)) - Math.Min(nrr, Math.Min(ngr, nbr));
                                double nlr = bgLum > 1.0 ? nlum / bgLum : 1.0;
                                bool floorNeighbor = ny > h * 0.65 && nlr >= 0.64 && nlr <= 1.06 && nsat <= 26;
                                if (Math.Abs((nr-nb)-(bgR-bgB)) <= 6.5 &&
                                    (floorNeighbor || (nd <= 30.0 && nsat <= 18.0 && nsp <= 0.065))) {
                                    holeVis[np] = 1;
                                    hq.Enqueue(np);
                                }
                            }
                        }
                        if (hList.Count >= 14 && hList.Count <= maxHoleArea) {
                            foreach (int hp in hList) isBg[hp] = true;
                        }
                    }
                }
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
                }
            }

            // A pale one-pixel fringe sometimes survives behind the first row of
            // antialiasing. Use a snapshot so removal cannot spread into the clay.
            for (int p = 0; p < isBg.Length; p++) isBg[p] = buf[(p / w)*stride + (p % w)*4 + 3] == 0;
            for (int y = 0; y < h; y++) {
                for (int x = 0; x < w; x++) {
                    int pos = y*w + x, idx = y*stride + x*4;
                    if (isBg[pos]) continue;
                    if ((x > 0 && isBg[pos-1]) || (x+1 < w && isBg[pos+1]) ||
                        (y > 0 && isBg[pos-w]) || (y+1 < h && isBg[pos+w])) {
                        double b = buf[idx], g = buf[idx+1], r = buf[idx+2];
                        double dist2 = (r-bgR)*(r-bgR) + (g-bgG)*(g-bgG) + (b-bgB)*(b-bgB);
                        if (dist2 <= 32*32 && Math.Max(r,Math.Max(g,b)) - Math.Min(r,Math.Min(g,b)) <= 16)
                            buf[idx+3] = 0;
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

            // Padding a truncated source would conceal a clipped limb or an incomplete head.
            if (minX == 0 || minY == 0 || maxX == w - 1 || maxY == h - 1)
                throw new Exception("Source silhouette touches the frame edge: " + srcPath);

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
                ForegroundMask = new byte[w * h], Pixels = buf,
                PaletteHist64 = new double[64]
            };

            int fgCount = 0;
            int edgeClip = 0;
            int perimCount = 0;
            int haloCount = 0;
            double[] binSumR = new double[64];
            double[] binSumG = new double[64];
            double[] binSumB = new double[64];
            int[] binCnt = new int[64];

            for (int y = 0; y < h; y++) {
                int row = y * stride;
                for (int x = 0; x < w; x++) {
                    int idx = row + x * 4;
                    byte a = buf[idx + 3];
                    if (a >= 128) {
                        m.ForegroundMask[y * w + x] = 1;
                        fgCount++;
                        byte b = buf[idx], g = buf[idx + 1], r = buf[idx + 2];
                        int bi = ((r >> 6) << 4) | ((g >> 6) << 2) | (b >> 6);
                        binCnt[bi]++;
                        binSumR[bi] += r; binSumG[bi] += g; binSumB[bi] += b;
                        if (x < m.MinX) m.MinX = x;
                        if (x > m.MaxX) m.MaxX = x;
                        if (y < m.MinY) m.MinY = y;
                        if (y > m.MaxY) m.MaxY = y;
                        if (x == 0 || x == w - 1 || y == 0) edgeClip++;
                    }
                }
            }
            if (fgCount > 0) {
                for (int i = 0; i < 64; i++) m.PaletteHist64[i] = (double)binCnt[i] / fgCount;
            }
            // Top 5 distinct dominant foreground clay swatches
            var binOrder = new List<int>();
            for (int i = 0; i < 64; i++) if (binCnt[i] > 0) binOrder.Add(i);
            binOrder.Sort((a, b) => binCnt[b].CompareTo(binCnt[a]));
            var swatches = new List<string>();
            var swRgb = new List<int[]>();
            foreach (int bi in binOrder) {
                int mr = (int)Math.Round(binSumR[bi] / binCnt[bi]);
                int mg = (int)Math.Round(binSumG[bi] / binCnt[bi]);
                int mb = (int)Math.Round(binSumB[bi] / binCnt[bi]);
                bool tooClose = false;
                foreach (var ex in swRgb) {
                    if (Math.Abs(ex[0] - mr) + Math.Abs(ex[1] - mg) + Math.Abs(ex[2] - mb) < 42) { tooClose = true; break; }
                }
                if (!tooClose) {
                    swRgb.Add(new int[] { mr, mg, mb });
                    swatches.Add(string.Format("#{0:X2}{1:X2}{2:X2}", mr, mg, mb));
                    if (swatches.Count >= 5) break;
                }
            }
            m.DominantSwatches = swatches.ToArray();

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
        if (a.Width != b.Width || a.Height != b.Height) throw new Exception("Sequence canvas sizes differ");
        int union = 0, diff = 0;
        int n = a.ForegroundMask.Length;
        for (int i = 0; i < n; i++) {
            byte va = a.ForegroundMask[i], vb = b.ForegroundMask[i];
            if (va != 0 || vb != 0) union++;
            if (va != vb) diff++;
        }
        return union > 0 ? (double)diff / union : 0.0;
    }

    // Connected components after registration. A dropped basket can be a valid
    // object but cannot be attached to a single character animation this way.
    public static int DetachedCount(FrameMetrics m) {
        byte[] mask = (byte[])m.ForegroundMask.Clone();
        int areas = 0;
        var q = new Queue<int>();
        for (int p=0; p<mask.Length; p++) {
            if (mask[p] == 0) continue;
            mask[p]=0;
            q.Enqueue(p);
            int size=0;
            while (q.Count > 0) {
                int i=q.Dequeue(), x=i%m.Width, y=i/m.Width;
                ++size;
                for (int r=Math.Max(0,y-1); r<=Math.Min(m.Height-1,y+1); r++)
                    for (int c=Math.Max(0,x-1); c<=Math.Min(m.Width-1,x+1); c++) {
                        int n=r*m.Width+c;
                        if (mask[n]==0) continue;
                        mask[n]=0;
                        q.Enqueue(n);
                    }
            }
            if (size>=Math.Max(64,mask.Length/500)) ++areas;
        }
        return Math.Max(0,areas-1);
    }

    // Compare relative bands to avoid penalizing natural limb and prop motion.
    // The upper band includes the face and neckline. The center band checks
    // costume continuity at the waist. Each histogram has unit mass.
    public static double[] Region(FrameMetrics m, bool head) {
        int start = m.MinY + (int)((head ? 0 : 0.49)*m.BBoxHeight);
        int stop = m.MinY + (int)((head ? 0.30 : 0.65)*m.BBoxHeight);
        int bits = head ? 3 : 2;
        double[] bins = new double[1 << (bits*3)];
        int n=0;
        for (int y=start; y<stop; y++) {
            for (int x=m.MinX; x<=m.MaxX; x++) {
                if (!head && Math.Abs(x-m.Width/2) > m.BBoxWidth*0.225) continue;
                int p=y*m.Width+x;
                if (m.ForegroundMask[p]==0) continue;
                int i=p*4, shift=8-bits;
                int bin=((m.Pixels[i+2]>>shift)<<(bits*2)) |
                    ((m.Pixels[i+1]>>shift)<<bits) | (m.Pixels[i]>>shift);
                bins[bin]++;
                n++;
            }
        }
        if (n>0) for (int i=0; i<bins.Length; i++) bins[i]/=n;
        return bins;
    }

    // Compare color differences instead of brightness: the studio light stays
    // on the same side even when the villager turns around. Sample inside each
    // row's head extent so a shifted body or changing stride does not move it.
    private static int[] HeadSamples(FrameMetrics m) {
        int[] samples = new int[24*32*3];
        for (int row=0; row<24; ++row) {
            int y=m.MinY + m.BBoxHeight*(row+2)/100;
            int l=m.MinX, r=m.MaxX;
            while (l<=r && m.ForegroundMask[y*m.Width+l]==0) ++l;
            while (r>=l && m.ForegroundMask[y*m.Width+r]==0) --r;
            if (l>r) continue;
            for (int s=0; s<32; ++s) {
                int x=l+(int)Math.Round((r-l)*(s+0.5)/32);
                int i=4*(y*m.Width+x), j=3*(row*32+s);
                int red=m.Pixels[i+2], green=m.Pixels[i+1], blue=m.Pixels[i];
                samples[j]=red-blue;
                samples[j+1]=green-blue;
                samples[j+2]=red-green;
            }
        }
        return samples;
    }

    public static bool LooksMirrored(FrameMetrics m, FrameMetrics anchor) {
        int[] a=HeadSamples(m), b=HeadSamples(anchor);
        double normal=0, flipped=0;
        for (int row=0; row<24; ++row) {
            for (int s=0; s<32; ++s) {
                for (int c=0; c<3; ++c) {
                    int p=3*(row*32+s)+c, q=3*(row*32+31-s)+c;
                    normal+=Math.Abs(a[p]-b[p]);
                    flipped+=Math.Abs(a[p]-b[q]);
                }
            }
        }
        m.MirrorAdvantage=(normal-flipped)/a.Length;
        return m.MirrorAdvantage > 2 && flipped < normal*0.90;
    }

    // In a strict side elevation the boots should substantially overlap.
    public static int BootSpan(FrameMetrics m) {
        int left=m.Width, right=-1;
        for (int y=m.MaxY-m.BBoxHeight*8/100; y<=m.MaxY; y++)
            for (int x=m.MinX; x<=m.MaxX; x++)
                if (m.ForegroundMask[y*m.Width+x]!=0) {
                    left=Math.Min(left,x);
                    right=Math.Max(right,x);
                }
        return Math.Max(0,right-left+1);
    }

    // A sustained third opaque span at ankle level is suspicious on a walking
    // biped. Ignore thin edge noise and gaps smaller than a few pixels.
    // A silhouette alone cannot distinguish a spoon from a boot. Only allow
    // this exception for declared hand props, outside the torso, with color
    // evidence distinct from the footwear. A raised matching boot still counts.
    public static int ExtraFootRows(FrameMetrics m, bool heldProps) {
        double center = 0, shoeRG = 0, shoeBG = 0;
        int torso = 0, shoes = 0, h = m.BBoxHeight;
        if (heldProps) {
            for (int y = m.MinY + h/3; y < m.MinY + h/2; ++y)
                for (int x = m.MinX; x <= m.MaxX; ++x)
                    if (m.ForegroundMask[y*m.Width+x] != 0) { center += x; ++torso; }
            center /= Math.Max(1, torso);
            for (int y = m.MaxY - h/18; y <= m.MaxY; ++y)
                for (int x = m.MinX; x <= m.MaxX; ++x) {
                    int pos = y*m.Width + x;
                    if (m.ForegroundMask[pos] == 0 || Math.Abs(x-center) > h*0.2) continue;
                    shoeRG += m.Pixels[pos*4+2] - m.Pixels[pos*4+1];
                    shoeBG += m.Pixels[pos*4] - m.Pixels[pos*4+1];
                    ++shoes;
                }
            shoeRG /= Math.Max(1, shoes);
            shoeBG /= Math.Max(1, shoes);
        }
        int minWidth = Math.Max(4, m.BBoxHeight / 45);
        int rowRun = 0, longest = 0;
        for (int y = m.MaxY - m.BBoxHeight / 5; y <= m.MaxY; ++y) {
            int count = 0, width = 0, gap = 0, props = 0;
            double rg = 0, bg = 0, sumX = 0;
            for (int x = m.MinX; x <= m.MaxX + 3; ++x) {
                if (x <= m.MaxX && m.ForegroundMask[y * m.Width + x] != 0) {
                    int i = (y * m.Width + x)*4;
                    rg += m.Pixels[i+2]-m.Pixels[i+1];
                    bg += m.Pixels[i]-m.Pixels[i+1];
                    sumX += x;
                    ++width;
                    gap = 0;
                } else if (++gap >= 3) {
                    if (width >= minWidth) {
                        double dr = rg/width - shoeRG, db = bg/width - shoeBG;
                        if (heldProps && torso > 0 && shoes >= minWidth * minWidth &&
                            Math.Abs(sumX/width-center) > h*0.16 && dr*dr+db*db > 34*34) ++props;
                        else ++count;
                    }
                    width = 0;
                    rg = bg = sumX = 0;
                }
            }
            if (count+props > 2 && count <= 2) ++m.PropRows;
            rowRun = count > 2 ? rowRun + 1 : 0;
            longest = Math.Max(longest, rowRun);
        }
        return longest;
    }

    public static double PaletteL1Distance(double[] h1, double[] h2) {
        if (h1 == null || h2 == null || h1.Length != h2.Length) throw new Exception("Invalid palette histogram");
        double sum = 0.0;
        for (int i = 0; i < h1.Length; i++) sum += Math.Abs(h1[i] - h2[i]);
        return 0.5 * sum;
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
    $files = @(Get-ChildItem $InputDir -Filter "*.png" | Sort-Object Name | ForEach-Object { $_.FullName })
} else {
    throw "Provide -InputPaths or -InputDir"
}
if ($files.Count -eq 0) { throw "No PNG files found to validate." }
if ($Sequence -and $files.Count -lt 2) { throw "A sequence requires at least two frames." }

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

$bibleObj = $null
$bibleCanonH = 0.0
$bibleHist = $null
if ($Bible) {
    $bibleObj = Get-Content (Resolve-Path $Bible).Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($bibleObj.pixel_ground_truth -and $bibleObj.pixel_ground_truth.canonical_bbox_height_px) {
        $bibleCanonH = [double]$bibleObj.pixel_ground_truth.canonical_bbox_height_px
    }
    if ($bibleObj.palette -and $bibleObj.palette.histogram_64) {
        $bibleHist = [double[]]($bibleObj.palette.histogram_64 | ForEach-Object { [double]$_ })
    }
    if ($bibleCanonH -le 0 -or $bibleHist.Count -ne 64) { throw "Invalid character reference height or palette" }
}

$metricsList = @()
$failures = @()
$biblePerFrame = @()
$anchor = if ($PoseAnchor) { [SpriteHygiene]::Inspect((Resolve-Path -LiteralPath $PoseAnchor).Path) }
$prior = @()
if ($PriorPhases) {
    foreach ($path in ($PriorPhases -split ',')) {
        $prior += [SpriteHygiene]::Inspect((Resolve-Path -LiteralPath $path).Path)
    }
}

foreach ($ef in $evalFiles) {
    $m = [SpriteHygiene]::Inspect($ef)
    $metricsList += $m
    if ($Biped -and $m.BBoxHeight -gt 0) {
        $m.DetachedAreas = [SpriteHygiene]::DetachedCount($m)
        if ($m.DetachedAreas -gt 0) { $failures += "$($m.FileName): detached foreground object" }
        $extra = [SpriteHygiene]::ExtraFootRows($m, $HeldProps.IsPresent)
        $m.ExtraRows = $extra
        if ($extra -ge [math]::Max(5, [int]($m.BBoxHeight / 40))) {
            $failures += "$($m.FileName): possible third foot across $extra rows"
        }
    }
    if ($anchor) {
        $m.HeadDelta = [SpriteHygiene]::PaletteL1Distance([SpriteHygiene]::Region($m,$true), [SpriteHygiene]::Region($anchor,$true))
        $m.WaistDelta = [SpriteHygiene]::PaletteL1Distance([SpriteHygiene]::Region($m,$false), [SpriteHygiene]::Region($anchor,$false))
        $m.AnchorDelta = [SpriteHygiene]::MaskMotionDelta($m, $anchor)
        if ($PoseCheck -eq 'Rear') {
            if ($m.HeadDelta -lt 0.25) { $failures += "$($m.FileName): rear view too similar to front at head and neckline" }
        } elseif ($PoseCheck -in 'ProfileLeft','ProfileRight') {
            [void][SpriteHygiene]::LooksMirrored($m, $anchor)
            $sign = if ($PoseCheck -eq 'ProfileLeft') { 1 } else { -1 }
            if ($sign * $m.MirrorAdvantage -le 0) {
                $failures += "$($m.FileName): profile facing ambiguous or reversed"
            }
            if ($m.WaistDelta -gt 0.60) {
                $failures += "$($m.FileName): profile costume differs from anchor at waist"
            }
        } elseif ([SpriteHygiene]::LooksMirrored($m, $anchor)) {
            $failures += "$($m.FileName): head matches mirrored anchor more closely"
        }
        if ($PoseCheck -in 'Contact','Passing') {
            if ($m.HeadDelta -gt 0.32) { $failures += "$($m.FileName): walk head or facing differs from anchor" }
            if ($m.WaistDelta -gt 0.60) { $failures += "$($m.FileName): walk costume differs from anchor at waist" }
            if ($PoseCheck -eq 'Contact' -and $m.AnchorDelta -lt $MinMotionDelta) {
                $failures += "$($m.FileName): contact pose too similar to standing anchor"
            }
            foreach ($previous in $prior) {
                $delta = [SpriteHygiene]::MaskMotionDelta($previous, $m)
                $m.PriorDeltas.Add([math]::Round($delta,4))
                if ($delta -lt $MinMotionDelta) { $failures += "$($m.FileName): near-duplicate of walk phase $($m.PriorDeltas.Count)" }
            }
        }
    }
    if ($GuideHeight -gt 0 -and [math]::Abs($m.BBoxHeight - $GuideHeight) / $GuideHeight -gt $MaxGuideDrift) {
        $failures += "$($m.FileName): silhouette height $($m.BBoxHeight)px outside tolerance of ${GuideHeight}px pose guide"
    }

    if ($m.AlphaCoverage -lt 0.03 -or $m.AlphaCoverage -gt 0.80) {
        $failures += "$($m.FileName): alpha coverage $([math]::Round($m.AlphaCoverage*100,2))% outside [3%, 80%]"
    }
    if ($m.EdgeClipPixels -gt 0) {
        $failures += "$($m.FileName): $($m.EdgeClipPixels) opaque pixels clipped at top/left/right frame border"
    }
    if ($m.HaloRatio -gt $MaxHaloRatio) {
        $failures += "$($m.FileName): studio-gray halo bleed $([math]::Round($m.HaloRatio*100,1))% exceeds $([math]::Round($MaxHaloRatio*100,1))%"
    }
    $bhDrift = $null
    $palDist = $null
    if ($bibleCanonH -gt 0.0) {
        $bhDrift = [math]::Abs($m.BBoxHeight - $bibleCanonH) / $bibleCanonH
        if ($bhDrift -gt $MaxBibleHeightDrift) {
            $failures += "$($m.FileName): height $($m.BBoxHeight)px drifted $([math]::Round($bhDrift*100,1))% from Bible canonical $([math]::Round($bibleCanonH,0))px (max $([math]::Round($MaxBibleHeightDrift*100,1))%)"
        }
    }
    if ($bibleHist) {
        $palDist = [SpriteHygiene]::PaletteL1Distance($m.PaletteHist64, $bibleHist)
        if ($palDist -gt $MaxPaletteDistance) {
            $failures += "$($m.FileName): palette drift $([math]::Round($palDist*100,1))% exceeds Bible max $([math]::Round($MaxPaletteDistance*100,1))%"
        }
    }
    $biblePerFrame += [PSCustomObject]@{ height_drift = $bhDrift; palette_dist = $palDist }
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
    $pairCount = if ($Loop) { $metricsList.Count } else { $metricsList.Count - 1 }
    for ($i = 0; $i -lt $pairCount; $i++) {
        $nextIndex = ($i + 1) % $metricsList.Count
        $d = [SpriteHygiene]::MaskMotionDelta($metricsList[$i], $metricsList[$nextIndex])
        $deltas += [math]::Round($d, 4)
        if ($d -lt $MinMotionDelta) {
            $failures += "Frozen/near-duplicate frames $($metricsList[$i].FileName) -> $($metricsList[$nextIndex].FileName): motion delta $([math]::Round($d*100,2))% < $([math]::Round($MinMotionDelta*100,2))%"
        }
    }

    $opposite = @()
    if ($Loop -and $metricsList.Count -eq 4) {
        for ($i = 0; $i -lt 2; $i++) {
            $d = [SpriteHygiene]::MaskMotionDelta($metricsList[$i], $metricsList[$i+2])
            $opposite += [math]::Round($d, 4)
            if ($d -lt $MinMotionDelta) {
                $failures += "Near-duplicate opposite walk phases $($i+1) and $($i+3)"
            }
        }
    }
    $seqStats = [PSCustomObject]@{
        foot_jitter_px = $footJitter
        height_drift   = [math]::Round($heightDrift, 4)
        motion_deltas  = $deltas
        opposite_deltas = $opposite
    }
}

$frameSummaries = for ($fi = 0; $fi -lt $metricsList.Count; $fi++) {
    $m = $metricsList[$fi]
    $bf = $biblePerFrame[$fi]
    [PSCustomObject]@{
        file               = $m.FileName
        width              = $m.Width
        height             = $m.Height
        alpha_coverage     = [math]::Round($m.AlphaCoverage, 4)
        bbox               = @($m.MinX, $m.MinY, $m.BBoxWidth, $m.BBoxHeight)
        foot_baseline_y    = $m.MaxY
        boot_span_px       = [SpriteHygiene]::BootSpan($m)
        edge_clip_px       = $m.EdgeClipPixels
        halo_ratio         = [math]::Round($m.HaloRatio, 4)
        extra_foot_rows    = $m.ExtraRows
        held_prop_rows     = $m.PropRows
        detached_areas     = $m.DetachedAreas
        pose_check         = $PoseCheck
        mirror_advantage   = if ($PoseCheck -and $PoseCheck -ne 'Rear') { [math]::Round($m.MirrorAdvantage,4) } else { $null }
        head_delta         = if ($m.HeadDelta -ge 0) { [math]::Round($m.HeadDelta,4) } else { $null }
        waist_delta        = if ($m.WaistDelta -ge 0) { [math]::Round($m.WaistDelta,4) } else { $null }
        anchor_delta       = if ($m.AnchorDelta -ge 0) { [math]::Round($m.AnchorDelta,4) } else { $null }
        prior_deltas       = @($m.PriorDeltas)
        dominant_swatches  = $m.DominantSwatches
        palette_hist_64    = @($m.PaletteHist64 | ForEach-Object { [math]::Round($_, 5) })
        bible_height_drift = if ($null -ne $bf.height_drift) { [math]::Round($bf.height_drift, 4) } else { $null }
        bible_palette_dist = if ($null -ne $bf.palette_dist) { [math]::Round($bf.palette_dist, 4) } else { $null }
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
