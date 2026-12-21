using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;

// The neutral pose guide and the full-color studio use the same flat paper.
// Evaluation of a generated image does not assume it kept that exact paper.
public class Component {
    const int W = 512;
    static int[] Read(string path) {
        int[] pixels = new int[W*W];
        using (var bmp=new Bitmap(path)) {
            if (bmp.Width!=W || bmp.Height!=W) throw new InvalidDataException("Size");
            var data=bmp.LockBits(new Rectangle(0,0,W,W),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
            try {
                if(data.Stride!=4*W) throw new InvalidDataException("Stride");
                Marshal.Copy(data.Scan0,pixels,0,pixels.Length);
            } finally { bmp.UnlockBits(data); }
        }
        return pixels;
    }
    public int target,paint,intersection,stature;
    public int left=W,top=W,right,bottom;
    public double hue_error=180;
    public string median_rgb;
    readonly int[] hue=new int[181], r=new int[256],g=new int[256],b=new int[256];

    void Add(int i, Color c, float reference) {
        int x=i%W, y=i/W;
        paint++;
        left=Math.Min(left,x); right=Math.Max(right,x+1);
        top=Math.Min(top,y); bottom=Math.Max(bottom,y+1);
        int difference=(int)Math.Round(Math.Abs(c.GetHue()-reference));
        hue[Math.Min(difference,360-difference)]++;
        r[c.R]++;g[c.G]++;b[c.B]++;
    }
    int Middle(int[] histogram) {
        int count=0;
        for(int i=0;i<histogram.Length;i++) {
            count+=histogram[i];
            if(count*2>=paint) return i;
        }
        throw new InvalidDataException("Bad histogram");
    }
    Component Finish() {
        if(paint>0) {
            hue_error=Middle(hue);
            median_rgb=String.Format("#{0:X2}{1:X2}{2:X2}",Middle(r),Middle(g),Middle(b));
        }
        return this;
    }
    static int Chroma(Color c) {
        return Math.Max(c.R,Math.Max(c.G,c.B))-Math.Min(c.R,Math.Min(c.G,c.B));
    }
    public static Component Probe(string file, string guide, int color) {
        var pixels=Read(file);
        var original=Read(guide);
        float h=Color.FromArgb(color).GetHue();
        var sample=new Component();
        for(int i=0;i<pixels.Length;i++) {
            bool hit=original[i]!=original[0];
            if(hit) sample.target++;
            Color c=Color.FromArgb(pixels[i]);
            if (c.A<128 || Chroma(c)<24) continue;
            sample.Add(i,c,h);
            if(hit) sample.intersection++;
        }
        return sample.Finish();
    }
    public static Component Inspect(string file,int color,int[] rect,string mode) {
        var pixels=Read(file);
        var sample=new Component();
        float h=Color.FromArgb(color).GetHue();
        int first=Array.FindIndex(pixels,c=>c<0),last=Array.FindLastIndex(pixels,c=>c<0);
        if (first>=0) sample.stature=last/W-first/W+1;
        for(int y=rect[1];y<rect[3];y++)
            for(int x=rect[0];x<rect[2];x++) {
                int i=y*W+x;
                Color c=Color.FromArgb(pixels[i]);
                if (c.A<128) continue;
                if (mode=="studio") {
                    if (pixels[i]==pixels[0]) continue;
                } else if (!Art.Matches(pixels[i]&0xffffff,mode)) continue;
                sample.Add(i,c,h);
            }
        return sample.Finish();
    }
}
