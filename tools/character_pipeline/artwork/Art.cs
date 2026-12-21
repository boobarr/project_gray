using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;

// Registered 512px clay cutouts. Coordinates and bounds are in sprite pixels,
// with an exclusive right and bottom. The two images never share a palette.
public class Art {
    const int W = 512;
    readonly int[] sprite, owners;
    readonly Rectangle guide, art;
    readonly double scale;
    int offset;
    public int Height { get { return art.Height; } }
    public int Center { get; private set; }

    static int[] Read(string path, out Rectangle bounds) {
        int[] data = new int[W*W];
        using (var bitmap = new Bitmap(path)) {
            if (bitmap.Width != W || bitmap.Height != W) throw new InvalidDataException("Canvas size");
            var block = bitmap.LockBits(new Rectangle(0,0,W,W), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            try {
                if (block.Stride != 4*W) throw new InvalidDataException("Stride");
                Marshal.Copy(block.Scan0, data, 0, data.Length);
            } finally { bitmap.UnlockBits(block); }
        }
        var box = new Sample();
        for (int p=0; p<data.Length; p++) {
            data[p] = data[p]<0 ? data[p]&0xffffff : -1;
            if (data[p]>0) box.Add(p%W,p/W);
        }
        bounds = box.Bounds();
        if (bounds.Height<200) throw new InvalidDataException("Missing silhouette");
        return data;
    }

    public Art(string path, string mask) {
        sprite = Read(path, out art);
        owners = Read(mask, out guide);
        scale = Height/(double)guide.Height;
        if (scale<.75 || scale>1.25) throw new InvalidDataException("Registration scale");
    }

    int X(int x) { return W/2 + (int)Math.Round((x-W/2)*scale) + offset; }
    int Y(int y) { return art.Y + (int)Math.Round((y-guide.Y)*scale); }

    public void Register(string hair, int head) {
        // Correct lateral sway with the crown, independently of arms and props.
        var crown = new Sample();
        for (int y=art.Y; y<art.Y+Height/6; y++)
            for (int x=Math.Max(0,head-84); x<Math.Min(W,head+84); x++)
                if (Matches(sprite[y*W+x],hair)) crown.Add(x,y);
        Rectangle b = crown.Bounds();
        Center = crown.pixels>=100 ? b.Left+b.Width/2 : X(head);
        offset = Math.Max(-40,Math.Min(40,Center-X(head)));
    }

    // Calibrated families, including shadows. These identify material evidence,
    // not the identity or number of objects that produced the pixels.
    public static bool Matches(int rgb, string material) {
        if (rgb<0) return false;
        int r=rgb>>16, g=(rgb>>8)&255, b=rgb&255;
        int range=Math.Max(Math.Abs(r-g),Math.Max(Math.Abs(g-b),Math.Abs(r-b)));
        switch (material) {
            case "teal": return g>r+24 && b>r+20 && Math.Abs(g-b)<42;
            case "silver": return range<24 && g>67;
            case "pewter": return range<38 && b>78 && g>82;
            case "metal": return range<62 && b>95 && g>105 && r>130;
            case "charcoal": return range<22 && g<121;
            case "pine": return g>r+10 && g>b+10;
            case "rust": return r>g+38 && g>b+14 && b<105;
            case "cobalt": return b>g+25 && g>r+8;
            case "plum": return b>g+16 && r>g+15 && r<b+23;
            case "cream": return r>178 && g>157 && b>135 && r-b<47 && g-b<25;
            case "petals": return r>54 && r>g+27 && b>=g-6 && r>b-15;
            case "scarlet": return r>100 && r>g+65 && b>=g-9;
            case "white": return Math.Min(r,Math.Min(b,g))>159 && range<43;
            case "leather": return r<145 && r>g+9 && r>b+11 && Math.Abs(g-b)<=16;
            case "brass": return r>110 && r>g+26 && g>b+12 && r-b<110;
            default: throw new InvalidDataException("Unknown material " + material);
        }
    }

    public class Sample {
        public int pixels, left=W, top=W, right, bottom;
        public void Add(int x,int y) {
            pixels++;
            left=Math.Min(left,x); right=Math.Max(right,x+1);
            top=Math.Min(top,y); bottom=Math.Max(bottom,y+1);
        }
        public Rectangle Bounds() {
            return pixels==0 ? Rectangle.Empty : Rectangle.FromLTRB(left,top,right,bottom);
        }
    }

    public class Result {
        public Sample projected = new Sample(), found = new Sample();
        public Sample west = new Sample(), east = new Sample();
        public int overlap, openRows;
    }

    // A single connected patch is stronger evidence than scattered edge,
    // skin or strap pixels. Work in a small, bounded window per detail.
    static Sample Largest(bool[] field, int l, int t, int width) {
        var best = new Sample();
        var queue = new int[field.Length];
        int[] delta = {-1,1,-width,width};
        for (int start=0; start<field.Length; start++) {
            if (!field[start]) continue;
            var blob = new Sample();
            int count=1;
            queue[0]=start;
            field[start]=false;
            for (int j=0; j<count; j++) {
                int i=queue[j];
                blob.Add(l+i%width,t+i/width);
                foreach (int d in delta) {
                    int k=i+d;
                    if (k<0 || k>=field.Length || !field[k] || Math.Abs(k%width-i%width)>1) continue;
                    queue[count++]=k;
                    field[k]=false;
                }
            }
            if (blob.pixels>best.pixels) best=blob;
        }
        return best;
    }

    public Result Measure(int color, string material, string region) {
        var result = new Result();
        for (int p=0; p<owners.Length; p++) {
            if (owners[p]!=color) continue;
            int x=X(p%W), y=Y(p/W);
            result.projected.Add(x,y);
            if (x>=0 && x<W && y>=0 && y<W && Matches(sprite[y*W+x],material))
                result.overlap++;
        }
        if (result.projected.pixels==0) return result;
        Rectangle box=result.projected.Bounds();
        int mid=box.Y+box.Height/2;
        // Search around exposed pixels. Allow for the exaggerated proportions
        // in the render. Keep adjacent regions (beard, belt, boots) separate.
        int l=box.Left-20, r=box.Right+20, t=box.Top-16, b=box.Bottom+16;
        switch (region) {
            case "hair": l=Center-90; r=Center+90; t=art.Top; b=box.Bottom+12; break;
            case "temple": l=Center-70; r=Center+70; t=art.Top; b=Math.Min(mid+24,art.Top+73); break;
            case "forehead": l=Center-58; r=Center+58; t=art.Top+12; b=art.Top+77; break;
            case "hips": l=Center-78; r=Center+78; t=mid-4; b=mid+27; break;
            case "buckle": l=Center-41; r=Center+46; t=mid-12; b=mid+36; break;
            case "rearBelt": l=Center-24; r=Center+24; t=mid-14; b=mid+40; break;
            case "belt": l=Center-42; r=Center+42; t=mid-19; b=mid+22; break;
            case "waist": l=Center-90; r=Center+90; t=mid-26; b=mid+48; break;
            case "torso": case "legs": case "neck": break;
            case "patch": l=box.Left-22; r=box.Right+12; t=mid-9; b=mid+42; break;
            case "chest": t=mid-18; b=mid+37; break;
            default: throw new InvalidDataException("Unknown region "+region);
        }
        bool sided=region=="hips" || region=="temple";
        bool detail=region!="hair" && region!="torso" && region!="legs";
        int gap=region=="hips" ? 29 : 9;
        bool[] field=detail ? new bool[(r-l)*(b-t)] : null;
        bool[] east=sided ? new bool[field.Length] : null;
        for (int y=Math.Max(0,t); y<Math.Min(W,b); y++)
            for (int x=Math.Max(0,l); x<Math.Min(W,r); x++) {
                if (!Matches(sprite[y*W+x],material)) continue;
                if (region=="patch" && !(NearPlum(x,y,-1) && NearPlum(x,y,1))) continue;
                result.found.Add(x,y);
                if (!detail) continue;
                int pos=(y-t)*(r-l)+x-l;
                if (!sided || x<Center-gap) field[pos]=true;
                if (sided && x>Center+gap) east[pos]=true;
            }
        if (sided) {
            result.west=Largest(field,l,t,r-l);
            result.east=Largest(east,l,t,r-l);
        } else if (detail) result.found=Largest(field,l,t,r-l);
        if (region=="rearBelt") {
            // A specular highlight on the leather can have the same color
            // and area. Require an open center between two metal edges.
            Sample s=result.found;
            for (int y=s.top; y<s.bottom; y++) {
                int start=-1;
                for (int x=s.left; x<s.right; x++) {
                    if (!Matches(sprite[y*W+x],material)) continue;
                    if (start>=0 && x-start>=6) { result.openRows++; break; }
                    start=x;
                }
            }
        }
        return result;
    }

    bool NearPlum(int x,int y,int step) {
        for (int i=1; i<=23; i++) {
            int xx=x+step*i;
            if (xx<0 || xx>=W) break;
            if (Matches(sprite[y*W+xx],"plum")) return true;
        }
        return false;
    }
}
