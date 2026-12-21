using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;

// Verify the remotely rendered bytes in a single linear scan. No local
// rasterization. The GPU chooses the winner before quantizing the depth.
public static class DepthCheck {
    const int W = 512;
    static readonly int[] Colors = {0x99acb8, 0xffd678, 0x83d3ff, 0xee7730, 0x17b096};

    static byte[] Pixels(string directory, string name) {
        using (var image = new Bitmap(Path.Combine(directory, name + ".png"))) {
            if (image.Width != W || image.Height != W) throw new InvalidDataException("Canvas size");
            var block = image.LockBits(new Rectangle(0,0,W,W), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            try {
                if (block.Stride != W*4) throw new InvalidDataException("Unexpected stride");
                var result = new byte[W*W*4];
                Marshal.Copy(block.Scan0, result, 0, result.Length);
                return result;
            } finally { image.UnlockBits(block); }
        }
    }

    public static int[][] Measure(string directory, int[] points) {
        var ids = Pixels(directory, "ownership");
        var body = Pixels(directory, "body_depth");
        var props = Pixels(directory, "prop_depth");
        var count = new int[5][];
        for (int i=0; i<5; i++) count[i] = new int[5];
        var depth = new int[5];
        for (int p=0; p<W*W; p++) {
            int i=p*4;
            int rgb = ids[i+2]*65536 + ids[i+1]*256 + ids[i];
            if (rgb==0 && props[i]==0 && props[i+1]==0 && props[i+2]==0 &&
                    body[i]==0 && body[i+1]==0 && body[i+2]==0) continue;
            int owner = Array.IndexOf(Colors, rgb);
            if (owner<0 || p%W<3 || p%W>=W-3 || p/W<3 || p/W>=W-3)
                throw new InvalidDataException("Unexpected label or clipped layer at pixel " + p);
            depth[0]=body[i+2]; depth[1]=body[i+1]; depth[2]=body[i];
            depth[3]=props[i+2]; depth[4]=props[i+1];
            if (depth[owner]==0 || depth[owner]!=props[i])
                throw new InvalidDataException("Ownership and composite depth differ");
            for (int layer=0; layer<5; layer++) {
                if (depth[layer]==0) continue;
                if (depth[layer]>depth[owner] || depth[layer]==1 || depth[layer]==255)
                    throw new InvalidDataException("Invalid or saturated depth");
                count[layer][owner]++;
            }
        }
        // Every primitive group must cover its own projected center when
        // considered alone, even when it is entirely hidden in the composite.
        for (int layer=0; layer<5; layer++) {
            int x=points[layer*2], y=points[layer*2+1];
            int sum=0;
            foreach (int n in count[layer]) sum+=n;
            if (x==-1 && y==-1 && sum==0) continue;
            if (x<0 || x>=W || y<0 || y>=W) throw new InvalidDataException("Unexpected layer");
            int pixel=(y*W+x)*4;
            int sample = layer<3 ? body[pixel+2-layer] : props[pixel+5-layer];
            if (sample==0) throw new InvalidDataException("Missing landmark on layer " + layer);
        }
        return count;
    }
}
