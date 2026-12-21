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

    static int Sample(byte[][] depths, int i, int index) {
        return depths[index/3][i+2-index%3];
    }

    public static int[][] Measure(string directory, int[] points, int[] palette) {
        var ids = Pixels(directory, "ownership");
        bool wardrobe = palette!=null && palette.Length>0;
        if (!wardrobe) palette = Colors;
        int size = palette.Length;
        var depths = new byte[size/3 + 1][];
        for (int i=0; i<depths.Length; i++)
            depths[i] = Pixels(directory, wardrobe ? "depth_"+i : (i==0 ? "body_depth" : "prop_depth"));
        var count = new int[size][];
        for (int i=0; i<size; i++) count[i] = new int[size];
        for (int p=0; p<W*W; p++) {
            int i=p*4;
            int rgb = ids[i+2]*65536 + ids[i+1]*256 + ids[i];
            if (rgb==0) {
                foreach (var plane in depths)
                    if ((plane[i]|plane[i+1]|plane[i+2])!=0)
                        throw new InvalidDataException("Depth outside ownership map");
                continue;
            }
            int owner = Array.IndexOf(palette, rgb);
            if (owner<0 || p%W<3 || p%W>=W-3 || p/W<3 || p/W>=W-3)
                throw new InvalidDataException("Unexpected label or clipped layer at pixel " + p);
            int front = Sample(depths, i, size);
            if (front==0 || Sample(depths, i, owner)!=front)
                throw new InvalidDataException("Ownership and composite depth differ");
            for (int layer=0; layer<size; layer++) {
                int value = Sample(depths, i, layer);
                if (value==0) continue;
                if (value>front || value==1 || value==255)
                    throw new InvalidDataException("Invalid or saturated depth");
                count[layer][owner]++;
            }
            for (int j=size+1; j<depths.Length*3; j++)
                if (Sample(depths, i, j)!=0) throw new InvalidDataException("Unexpected channel");
        }
        // Check the center of every part against its isolated depth channel.
        for (int j=0; j<points.Length; j+=3) {
            int layer=points[j], x=points[j+1], y=points[j+2];
            int sum=0;
            foreach (int n in count[layer]) sum+=n;
            if (x==-1 && y==-1 && sum==0 && !wardrobe) continue;
            if (x<0 || x>=W || y<0 || y>=W) throw new InvalidDataException("Unexpected layer");
            if (Sample(depths,(y*W+x)*4,layer)==0)
                throw new InvalidDataException("Missing landmark on layer " + layer);
        }
        return count;
    }
}
