using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;

// Specialized for registered 512px clay sprites. Measure the displayed cutout,
// never the raw backdrop. A coordinate of -1 means no evidence was found.
public class HandEvidence {
    public int x, y, side, height, center, texturedRows, alternateTexture;
    public int basketX=-1, basketY=-1, highX=-1, highY=-1, lowX=-1, lowY=-1;
    public int gripX=-1, gripY=-1, stemRows, bowlTexture;
}

public class HandProps {
    const int W=512;
    readonly Color[] pixels = new Color[W*W];
    readonly bool[] warm = new bool[W*W];
    int top=W, bottom, height, center;

    static bool WoodOrSkin(Color c) {
        return c.A>=128 && c.R>46 && c.R-c.G>13 && c.G-c.B>=5 &&
               (c.R-c.G)*10 > (c.G-c.B)*7;
    }

    public HandProps(string path) {
        using (var image=new Bitmap(path)) {
            if (image.Width!=W || image.Height!=W) throw new ArgumentException("Expected a 512px cutout");
            for (int i=0; i<pixels.Length; i++) {
                var c=image.GetPixel(i%W,i/W);
                pixels[i]=c;
                warm[i]=WoodOrSkin(c);
                if (c.A>=128) { top=Math.Min(top,i/W); bottom=Math.Max(bottom,i/W); }
            }
        }
        height=bottom-top+1;
        if (height<64 || bottom>=W-2 || top<2) throw new ArgumentException("Unregistered sprite");
        // The head's widest uninterrupted rows give a midline independent of
        // long props changing the center of the sprite bounding box.
        var centers=new List<int>();
        for(int y=top+height/9;y<top+height/4;y++) {
            int best=0, mid=0, count=0;
            for(int x=0;x<W;x++) {
                count=Opaque(x,y)?count+1:0;
                if(count>best) {best=count; mid=x-count/2;}
            }
            if(best>=height/10) centers.Add(mid);
        }
        if (centers.Count==0) throw new ArgumentException("No head silhouette");
        centers.Sort();
        center=centers[centers.Count/2];
    }

    bool Opaque(int x,int y) {return x>=0 && x<W && y>=0 && y<W && pixels[y*W+x].A>=128;}
    bool Warm(int x,int y) {return x>=0 && x<W && y>=0 && y<W && warm[y*W+x];}
    bool Rough(int x,int y) {
        int i=y*W+x;
        return Warm(x-2,y) && Warm(x+2,y) &&
            Math.Abs(pixels[i-2].G+pixels[i+2].G-2*pixels[i].G)>36;
    }

    // Look for a warm convex tip against transparency, then a wider bowl.
    // Reject the face, the outer edge of a sleeve and the flat rim of a basket.
    Point Tip(int lo,int hi,int y0,int y1,int step) {
        for(int y=y0; step*(y1-y)>0; y+=step) {
            for(int x=lo;x<=hi;x++) {
                if(!Warm(x,y) || Math.Abs(x-center)<height*.13) continue;
                int width=0;
                for(int dx=-7;dx<=7;dx++)
                    if(!Opaque(x+dx,y-step*3) && !Opaque(x+dx,y-step*9) && Warm(x+dx,y+step*5)) width++;
                if(width<13) continue;
                int row=y+step*18;
                if(!Warm(x,row)) continue;
                int left=x, right=x;
                while(Warm(left-1,row)) left--;
                while(Warm(right+1,row)) right++;
                if(right-left<height*.05 || right-left>height*.15) continue;
                if(Opaque(left-3,row) || Opaque(right+3,row)) continue;
                return new Point((left+right)/2,y);
            }
        }
        return new Point(-1,-1);
    }

    // Trace the lower tip toward the wrist. A fist can look like a spoon
    // bowl but lacks the neck of a handle. Measure texture on the bowl
    // itself so freckles and a second object behind the arm do not count.
    void TraceLowerTip(HandEvidence info) {
        int x=info.lowX, run=0;
        if(x<0) return;
        for(int d=8;d<height*.20;d++) {
            int y=info.lowY-d;
            if(!Warm(x,y)) break;
            int left=x,right=x,rough=0;
            while(Warm(left-1,y)) left--;
            while(Warm(right+1,y)) right++;
            int width=right-left+1;
            if(width>height*.16) break;
            if(d<height*.11) {
                for(int i=left;i<=right;i++) if(Rough(i,y)) rough++;
                if(rough>=4) info.bowlTexture++;
            }
            run=width>=height*.014 && width<=height*.05 ? run+1 : 0;
            info.stemRows=Math.Max(info.stemRows,run);
            x=(left+right)/2;
        }
    }

    // Locate an open grip by looking for the notch between two fingers.
    // Both sides must join the same hand above a pocket of clear pixels.
    Point Grip(int lo,int hi,int px,int py) {
        int best=Int32.MaxValue;
        Point result=new Point(-1,-1);
        for(int y=Math.Max(top+height*43/100,py-height/7); y<Math.Min(bottom-12,py+height/7); y++) {
            for(int x=lo+3;x<=hi-6;x++) {
                if(!Warm(x-1,y) || Opaque(x,y) || !Warm(x,y-2)) continue;
                int end=x;
                while(end<=hi && !Opaque(end,y)) end++;
                if(end-x>12 || !Warm(end,y)) continue;
                int mid=(x+end-1)/2;
                if(!Warm(mid-4,y-5) || !Warm(mid+4,y-5) || !Warm(mid,y-8)) continue;
                if(Opaque(mid,y+5) || Opaque(mid,y+10)) continue;
                int score=Math.Abs(px-mid)+Math.Abs(py-y);
                if(score<best) {best=score; result=new Point(mid,y);}
            }
        }
        return result;
    }

    public HandEvidence Measure(int sign,int handX,int handY,int headX,int footY,int guideHeight) {
        if(guideHeight<=0 || Math.Abs(sign)!=1) throw new ArgumentException("Invalid projection");
        double scale=(double)height/guideHeight;
        int px=center+(int)Math.Round((handX-headX)*scale);
        int py=bottom-(int)Math.Round((footY-handY)*scale);
        int lo=sign<0?3:center+height/20, hi=sign<0?center-height/20:W-4;
        var info=new HandEvidence{x=px,y=py,side=sign,height=height,center=center};
        var grip=Grip(lo,hi,px,py);
        info.gripX=grip.X; info.gripY=grip.Y;
        var up=Tip(lo,hi,top+height/10,top+height*38/100,1);
        info.highX=up.X; info.highY=up.Y;
        var down=Tip(lo,hi,bottom,top+height*62/100,-1);
        info.lowX=down.X; info.lowY=down.Y;
        TraceLowerTip(info);

        // A woven basket has many adjacent rows of high-frequency horizontal
        // detail. A smooth skin-colored forearm alone is insufficient.
        var xs=new List<int>();
        var ys=new List<int>();
        for(int y=top+height*47/100;y<=bottom;y++) {
            int width=0,rough=0,sum=0;
            for(int x=lo;x<=hi;x++) {
                if(!Warm(x,y)) continue;
                width++; sum+=x;
                if(Rough(x,y)) rough++;
            }
            if(rough>=5 && width>=height*.08) info.alternateTexture++;
            if(rough>=6 && width>=height*.115 && rough*10>=width) {
                xs.Add(sum/width); ys.Add(y);
            }
        }
        info.texturedRows=xs.Count;
        if(xs.Count>0) {
            xs.Sort();
            info.basketX=xs[xs.Count/2]; info.basketY=ys[ys.Count/2];
        }
        return info;
    }

    // Only fill clear pixels. The existing fingers stay in front of the
    // handle. The stencil is an authored polygon on a hash-pinned donor.
    public void Hang(string donor, int[] polygon, int ox, int oy, int gx, int gy,
                     string result, string mask) {
        var source=new HandProps(donor);
        var change=new Dictionary<int,Color>();
        if (polygon.Length<6 || polygon.Length%2!=0) throw new ArgumentException("Invalid stencil");
        var outline=new Point[polygon.Length/2];
        for(int i=0;i<outline.Length;i++) outline[i]=new Point(polygon[2*i],polygon[2*i+1]);
        using(var region=new System.Drawing.Drawing2D.GraphicsPath()) {
            region.AddPolygon(outline);
            for(int y=0;y<W;y++) for(int x=0;x<W;x++) {
                Color c=source.pixels[y*W+x];
                if(c.A==0 || !region.IsVisible(x,y)) continue;
                int tx=x-ox+gx, ty=y-oy+gy;
                if(tx<4 || ty<4 || tx>=W-4 || ty>=bottom || Math.Abs(tx-gx)>height*.16 ||
                   ty<gy-height*.05 || ty>gy+height*.25) throw new ArgumentException("Unsafe basket extent");
                int p=ty*W+tx;
                if(pixels[p].A==0) change[p]=c;
                else if(ty>gy+height*.06 || Math.Abs(tx-gx)>height*.075)
                    throw new ArgumentException("Basket would cover the body");
            }
        }
        Write(change,result,mask);
    }

    // Follow the isolated bowl down its stem. Stop at the occluding sleeve
    // and forearm. Only an exposed, dark duplicate can use this operation.
    public void Trim(int tipX,int tipY,int sign,string result,string mask) {
        var change=new Dictionary<int,Color>();
        int x=tipX, width=0, last=tipY, end=0;
        bool joined=false;
        for(int y=tipY-3;y<tipY+height/4;y++) {
            int seed=-1;
            for(int d=0;d<=height/25 && seed<0;d++) {
                if(Warm(x+sign*d,y)) seed=x+sign*d;
                else if(Warm(x-sign*d,y)) seed=x-sign*d;
            }
            if(seed<0) {
                if(y<tipY) continue;
                break;
            }
            int outer=seed;
            while(Opaque(outer+sign,y)) outer+=sign;
            int inner=outer;
            while(Opaque(inner-sign,y)) inner-=sign;
            if(y-tipY>height*.08 && Math.Abs(inner-outer)>width+4) joined=true;
            if(joined) {
                // At the seam keep the brighter skin and the yellow sleeve.
                inner=outer;
                bool dark=false;
                for(int j=0;j<=width;j++) {
                    int col=outer-sign*j;
                    Color c=pixels[y*W+col];
                    if(c.R<120 && c.A>=128) dark=true;
                    if(dark && c.R>148) break;
                    if(j>Math.Abs(end-outer)+2) break;
                    inner=col;
                }
                if(!dark && Math.Abs(end-outer)<8) break;
            }
            if(Math.Abs(inner-outer)>height*.15 || Math.Abs(outer-tipX)>height*.09 ||
               Math.Abs(inner-tipX)>height*.09 || Math.Abs(inner-center)<height*.12)
                throw new ArgumentException("Duplicate intersects protected silhouette");
            width=Math.Max(width,Math.Abs(inner-outer));
            for(int col=outer;col!=inner-sign;col-=sign) {
                int i=y*W+col;
                if(pixels[i].A>0) change[i]=Color.FromArgb(0,0,0,0);
            }
            end=inner;
            x=(inner+outer)/2;
            last=y;
        }
        if(!joined || last-tipY<height*.12 || last-tipY>height*.23 || Math.Abs(x-end)>5)
            throw new ArgumentException("No isolated spoon seam");
        // Continue the disappearing stem edge into the silhouette, never
        // more than a few pixels. Do not cut into the lit face of the arm.
        for(int offset=1;offset<=6;offset++) {
            int y=last+offset;
            int at=end+sign*(offset*2/3);
            if(!Opaque(at,y)) break;
            while(Opaque(at+sign,y)) at+=sign;
            if(Math.Abs(at-end)>6) break;
            while((at-end)*sign>=offset*2/3 && pixels[y*W+at].R<151) {
                change[y*W+at]=Color.FromArgb(0,0,0,0);
                at-=sign;
            }
        }
        Write(change,result,mask);
    }

    void Write(Dictionary<int,Color> change,string result,string mask) {
        if(change.Count<100 || change.Count>height*height*.04)
            throw new ArgumentException("Repair exceeds local mask budget");
        using(var target=new Bitmap(W,W,PixelFormat.Format32bppArgb))
        using(var stencil=new Bitmap(W,W,PixelFormat.Format32bppArgb)) {
            for(int i=0;i<pixels.Length;i++) {
                Color c;
                if(change.TryGetValue(i,out c)) stencil.SetPixel(i%W,i/W,Color.White);
                else c=pixels[i];
                target.SetPixel(i%W,i/W,c);
            }
            using(var stream=File.Open(result,FileMode.CreateNew)) target.Save(stream,ImageFormat.Png);
            using(var stream=File.Open(mask,FileMode.CreateNew)) stencil.Save(stream,ImageFormat.Png);
        }
    }

    // Reopen both PNGs. A mask is valid only when it matches the exact
    // decoded RGBA difference, including the hidden channels of clear pixels.
    public int CheckMask(string result,string mask,bool addition) {
        int changed=0;
        using(var target=new Bitmap(result))
        using(var stencil=new Bitmap(mask)) {
            if(target.Width!=W || target.Height!=W || stencil.Width!=W || stencil.Height!=W)
                throw new ArgumentException("Changed canvas");
            for(int i=0;i<pixels.Length;i++) {
                Color a=pixels[i], b=target.GetPixel(i%W,i/W);
                bool diff=a.ToArgb()!=b.ToArgb();
                int mark=stencil.GetPixel(i%W,i/W).A;
                if(mark!=(diff?255:0)) throw new ArgumentException("Pixel outside mask or inflated mask");
                if(!diff) continue;
                if((addition && a.A!=0) || (!addition && b.A!=0))
                    throw new ArgumentException("Unexpected pixel replacement");
                changed++;
            }
        }
        if(changed<100 || changed>height*height*.04)
            throw new ArgumentException("Invalid repair mask size");
        return changed;
    }
}
