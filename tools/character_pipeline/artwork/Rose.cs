using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;

// Hand-traced rows from the hash-locked front view. The stencil excludes the
// cream mask, forehead, background fringe and teal hair. No scaling/resampling.
public static class Rose {
    const int X=233, Y=131;
    static readonly int[] Start={-3,-4,-5,-6,-7,-8,-8,-8,-9,-10,-10,-10,-10,-10,-10,-10,-10,-9,-4};
    static readonly int[] End  ={ 5, 6, 6, 7, 7, 8, 8, 9, 9,  9,  9,  8,  8,  8,  7,  7,  6, 4, 1};

    static bool Hair(Color pixel) {
        return pixel.A>=128 && Art.Matches(pixel.ToArgb()&0xffffff,"teal");
    }

    static bool Allowed(Bitmap source, int x, int y) {
        Color p=source.GetPixel(x,y);
        if (p.A<128 || Hair(p)) return true;
        // The matte has a one-pixel pale green rim. Only include fringe
        // sandwiched between the original hair and transparent background.
        if (p.G<p.R || p.G<p.B || p.G-p.B>28) return false;
        bool hair=false, clear=false;
        for (int i=x-1; i<=x+1; i++)
            for (int j=y-1; j<=y+1; j++) {
                Color n=source.GetPixel(i,j);
                clear |= n.A<128;
                hair |= Hair(n);
            }
        return clear && hair;
    }

    public static int Propose(string source, string donor, int x, int y, string output, string mask) {
        if (x<11 || x>=502 || y<10 || y>=502) throw new InvalidDataException("Outside canvas");
        int changed=0, attached=0;
        using (var original=new Bitmap(source))
        using (var image=new Bitmap(source))
        using (var rose=new Bitmap(donor))
        using (var diff=new Bitmap(512,512,PixelFormat.Format32bppArgb)) {
            for (int row=0; row<Start.Length; row++) {
                int dy=row-9, last=-100;
                for (int dx=Start[row]; dx<=End[row]; dx++) {
                    Color dst=image.GetPixel(x+dx,y+dy);
                    Color src=rose.GetPixel(X+dx,Y+dy);
                    if (!Allowed(original,x+dx,y+dy) || src.A<128) continue;
                    if (last!=-100 && dx!=last+1) return 0;
                    last=dx;
                    if (Hair(dst)) attached++;
                    image.SetPixel(x+dx,y+dy,src);
                    diff.SetPixel(x+dx,y+dy,Color.White);
                    changed++;
                }
            }
            // Abstain if the target floats outside the head or another
            // surface would cut into too much of the flower.
            if (attached<100 || changed<245 || changed>330) return 0;
            image.Save(output,ImageFormat.Png);
            diff.Save(mask,ImageFormat.Png);
        }
        // Reopen and verify every decoded RGBA value, including transparency.
        using (var before=new Bitmap(source))
        using (var after=new Bitmap(output))
        using (var rose=new Bitmap(donor))
        using (var diff=new Bitmap(mask)) {
            int count=0;
            for (int j=0;j<512;j++)
                for (int i=0;i<512;i++) {
                    Color a=before.GetPixel(i,j), b=after.GetPixel(i,j);
                    bool edit=a.ToArgb()!=b.ToArgb();
                    if (diff.GetPixel(i,j).ToArgb()!=(edit ? -1 : 0))
                        throw new InvalidDataException("Incorrect pixel mask");
                    if (!edit) continue;
                    int row=j-y+9;
                    if (row<0 || row>=Start.Length || i-x<Start[row] || i-x>End[row] || !Allowed(before,i,j)
                            || b.ToArgb()!=rose.GetPixel(X+i-x,Y+j-y).ToArgb())
                        throw new InvalidDataException("Outside registered rose");
                    count++;
                }
            if (count!=changed) throw new InvalidDataException("Changed count");
        }
        return changed;
    }
}
