using System;
using System.IO;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Web.Script.Serialization;

// All coordinates below use the 512 px standing cutout, with exclusive right
// bounds. Row spans are traced once on the pinned source, never on the result.
public class Hip {
    const int W=512, N=W*W;
    public class Patch { public string side; public double[][] rows; }
    public class View {
        public string source, part, folder;
        public double[][] arm, body;
        public int[] socket, window, shift;
        public int wrist;
        public double[] center;
        public double size;
        public bool far;
        public Patch[] restore;
    }
    public class Stats {
        public int clean_pixels, changed, outside, protected_changes, belt, loop_contact;
        public int area, visible, behind_body, behind_arm, behind_hand;
        public int palm_occluded, palm_changes, reassembly_errors;
        public int x0=W, x1, y0=W, y1;
    }
    static int[] Read(string file) {
        int[] pixels=new int[N];
        using(var b=new Bitmap(file)){
            if(b.Width!=W || b.Height!=W) throw new InvalidDataException("Canvas size");
            var block=b.LockBits(new Rectangle(0,0,W,W),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
            if(block.Stride!=W*4) throw new InvalidDataException("Stride");
            Marshal.Copy(block.Scan0,pixels,0,N);
            b.UnlockBits(block);
        }
        return pixels;
    }
    static void Save(View view,string name,int[] pixels) {
        string dest=Path.Combine(view.folder,name+".png");
        using(var b=new Bitmap(W,W,PixelFormat.Format32bppArgb)){
            var block=b.LockBits(new Rectangle(0,0,W,W),ImageLockMode.WriteOnly,PixelFormat.Format32bppArgb);
            Marshal.Copy(pixels,0,block.Scan0,N);
            b.UnlockBits(block);
            b.Save(dest,ImageFormat.Png);
        }
    }
    static int Clamp(double value) {return Math.Max(0,Math.Min(255,(int)Math.Round(value)));}
    static int Alpha(int c){return (int)((uint)c>>24);}
    static int RGB(int a,int r,int g,int b){return (a<<24)|(r<<16)|(g<<8)|b;}
    static int Over(int bottom, int top) {
        int a=Alpha(top);
        if(a==0) return bottom;
        if(a==255 || Alpha(bottom)==0) return top;
        double b=Alpha(bottom)*(1-a/255.0), total=a+b;
        int result=Clamp(total)<<24;
        for(int shift=0;shift<=16;shift+=8)
            result|=Clamp((a*((top>>shift)&255)+b*((bottom>>shift)&255))/total)<<shift;
        return result;
    }
    static double At(double[][] rows,int y,int col) {
        for(int k=1;k<rows.Length;k++){
            double[] a=rows[k-1],b=rows[k];
            if(y<=b[0]) return a[col]+(y-a[0])*(b[col]-a[col])/(b[0]-a[0]);
        }
        throw new InvalidDataException("Outside traced interval");
    }
    static bool Inside(double[][] rows,int x,int y){
        return rows!=null && y>=rows[0][0] && y<=rows[rows.Length-1][0] &&
               x>=At(rows,y,1) && x<At(rows,y,2);
    }
    // Extend neighboring trouser or belt material up to the traced body
    // edge. Discard old pouch pixels beyond it. Never borrow from a repair.
    static int[] Plate(View v,int[] original) {
        int[] dst=(int[])original.Clone();
        if(v.restore==null)return dst;
        foreach(Patch patch in v.restore){
            double[][] rows=patch.rows;
            int step=patch.side=="west"?1:-1;
            for(int y=(int)rows[0][0];y<=rows[rows.Length-1][0];y++){
                int lo=(int)Math.Round(At(rows,y,1)),hi=(int)Math.Round(At(rows,y,2));
                double edge=At(rows,y,3);
                int donor=step>0?hi:lo-1;
                for(int x=lo;x<hi;x++){
                    if(Inside(v.arm,x,y))continue;
                    int i=y*W+x;
                    double d=step*(x+.5-edge);
                    if(d<=-.5){dst[i]=0;continue;}
                    int sample=original[y*W+donor];
                    int inner=original[y*W+donor+step*Math.Min(6,Math.Abs(x-donor))];
                    if(Alpha(inner)<180) inner=sample;
                    double weight=Math.Min(.65,.09*Math.Abs(x-donor));
                    double shade=1-.23*Math.Exp(-Math.Max(0,d)/3.5);
                    int nextLine=(int)rows[rows.Length-1][0]+1;
                    int below=original[nextLine*W+x];
                    double blend=Alpha(below)>200 ? Math.Max(0,1-(nextLine-y)/13.0) : 0;
                    blend=blend*blend*(3-2*blend);
                    int c=Clamp(Math.Min(1,d+.5)*Alpha(sample))<<24;
                    for(int ch=0;ch<=16;ch+=8){
                        double baseColor=(1-weight)*((sample>>ch)&255)+weight*((inner>>ch)&255);
                        c|=Clamp(baseColor*shade*(1-blend)+((below>>ch)&255)*blend)<<ch;
                    }
                    dst[i]=c;
                }
            }
        }
        return dst;
    }
    // Integrate the actual colored surface over each destination pixel.
    // Paper never contributes RGB to the semi-transparent edge.
    static int[] Project(View v) {
        int[] src=Read(v.part), dst=new int[N];
        double scale=W/v.size;
        for(int y=(int)(v.center[1]-v.size/2)-1;y<v.center[1]+v.size/2+1;y++)
        for(int x=(int)(v.center[0]-v.size/2)-1;x<v.center[0]+v.size/2+1;x++){
            double x0=(x-v.center[0])*scale+256,y0=(y-v.center[1])*scale+256;
            double sum=0,r=0,g=0,b=0;
            for(int j=Math.Max(0,(int)y0);j<Math.Min(W,y0+scale);j++)
            for(int k=Math.Max(0,(int)x0);k<Math.Min(W,x0+scale);k++){
                int p=src[j*W+k];
                if(p==src[0])continue;
                double area=(Math.Min(k+1,x0+scale)-Math.Max(k,x0))*
                            (Math.Min(j+1,y0+scale)-Math.Max(j,y0));
                sum+=area; r+=area*((p>>16)&255);g+=area*((p>>8)&255);b+=area*(p&255);
            }
            int alpha=Clamp(sum*255/(scale*scale));
            if(alpha>0) dst[y*W+x]=RGB(alpha,Clamp(r/sum),Clamp(g/sum),Clamp(b/sum));
        }
        return dst;
    }
    static int Shadow(int[] layer,int x,int y,int plate) {
        if(Alpha(plate)<200)return 0;
        double opacity=0;
        for(int j=-3;j<=3;j++)for(int i=-3;i<=3;i++)
            opacity+=Alpha(layer[(y+j-2)*W+x+i-1])*(4-Math.Abs(i))*(4-Math.Abs(j));
        int alpha=Clamp(opacity*.32/256);
        return alpha==0?0:RGB(alpha,41,16,11);
    }
    // A diagnostic only. Move the registered palm over the loose pouch
    // and mask the underlying accessory. No standing frame uses this test.
    static void Palm(View v,int[] src,int[] part,Stats stats){
        int[] palm=new int[N], under=(int[])part.Clone(), proof=new int[N];
        for(int y=v.wrist;y<=v.arm[v.arm.Length-1][0];y++)
        for(int x=0;x<W;x++){
            if(!Inside(v.arm,x,y))continue;
            int i=(y+v.shift[1])*W+x+v.shift[0];
            palm[i]=src[y*W+x];
            if(Alpha(palm[i])>=128){
                if(Alpha(part[i])>=128)stats.palm_occluded++;
                under[i]=0;
            }
        }
        for(int i=0;i<N;i++){
            proof[i]=Over(under[i],palm[i]);
            if(Alpha(palm[i])>=128 && proof[i]!=palm[i])stats.palm_changes++;
        }
        Save(v,"palm",palm);Save(v,"palm_check",proof);
    }
    static Stats Fit(View v){
        Directory.CreateDirectory(v.folder);
        int[] src=Read(v.source), plate=Plate(v,src), raw=Project(v);
        int[] visible=new int[N], depth=new int[N], shade=new int[N], result=new int[N], diff=new int[N];
        var stats=new Stats();
        for(int i=0;i<N;i++){
            int y=i/W,x=i%W;
            bool arm=Inside(v.arm,x,y);
            bool body=(v.far || Inside(v.body,x,y)) && Alpha(plate[i])>=128;
            bool inBounds=x>=v.window[0] && y>=v.window[1] && x<v.window[2] && y<v.window[3];
            bool hit=Alpha(raw[i])>=128;
            if(hit){
                stats.area++;
                stats.x0=Math.Min(stats.x0,x); stats.y0=Math.Min(stats.y0,y);
                stats.x1=Math.Max(stats.x1,x+1);stats.y1=Math.Max(stats.y1,y+1);
                if(arm && y>=v.wrist)stats.behind_hand++;
                else if(arm)stats.behind_arm++;
                else if(body)stats.behind_body++;
                else stats.visible++;
            }
            if(Math.Abs(x-v.socket[0])<=3 && Math.Abs(y-v.socket[1])<=3 &&
               Alpha(plate[i])>=128 && Art.Matches(plate[i]&0xffffff,"leather")){
                stats.belt++;
                if(hit)stats.loop_contact++;
            }
            if(v.far && Alpha(plate[i])<255){
                visible[i]=raw[i];
            } else if(!arm && !body){
                visible[i]=raw[i];
                if(inBounds && !v.far)shade[i]=Shadow(raw,x,y,plate[i]);
            }
            if(hit)depth[i]=arm?RGB(255,227,132,45):body?RGB(255,61,104,169):RGB(255,39,148,124);
            // The cutout has a few baked-in light paper pixels. Only at
            // the far side's new contact edge, borrow the adjacent cloth
            // value as a removable shadow. Keep the base plate intact.
            if(v.far && hit && Alpha(plate[i])>0 && Alpha(plate[i-1])<128 &&
               Alpha(plate[i+1])==255 && ((plate[i]>>8)&255)>((plate[i+1]>>8)&255)+22)
                shade[i]=(plate[i+1]&0xffffff)|(201<<24);
            result[i]=v.far ? Over(Over(visible[i],plate[i]),shade[i]) : Over(Over(plate[i],shade[i]),visible[i]);
            if(plate[i]!=src[i])stats.clean_pixels++;
            if(result[i]!=src[i]){
                stats.changed++;
                diff[i]=RGB(255,255,245,210);
            }
            if((result[i]!=src[i] || plate[i]!=src[i]) && !inBounds)stats.outside++;
            if(arm && (result[i]!=src[i] || plate[i]!=src[i]))stats.protected_changes++;
        }
        Save(v,"body",plate);Save(v,"projected",raw);Save(v,"pouch",visible);Save(v,"coverage",depth);
        Save(v,"shadow",shade);Save(v,"fit",result);Save(v,"changes",diff);
        // Prove the exported layers reconstruct the sprite, including
        // partially transparent pixels along the far hip.
        plate=Read(Path.Combine(v.folder,"body.png"));
        shade=Read(Path.Combine(v.folder,"shadow.png"));
        visible=Read(Path.Combine(v.folder,"pouch.png"));
        result=Read(Path.Combine(v.folder,"fit.png"));
        for(int i=0;i<N;i++){
            int assembled=v.far ? Over(Over(visible[i],plate[i]),shade[i]) : Over(Over(plate[i],shade[i]),visible[i]);
            if(assembled!=result[i])stats.reassembly_errors++;
        }
        if(v.shift!=null)Palm(v,src,raw,stats);
        return stats;
    }
    public static string Run(string path){
        var json=new JavaScriptSerializer();
        var tasks=json.Deserialize<System.Collections.Generic.Dictionary<string,View>>(File.ReadAllText(path));
        var rows=new System.Collections.Generic.Dictionary<string,Stats>();
        foreach(var kv in tasks)rows.Add(kv.Key,Fit(kv.Value));
        return json.Serialize(rows);
    }
}
