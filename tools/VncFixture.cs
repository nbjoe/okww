// RFB test endpoint. No host desktop, clipboard or OS input APIs.
using System;
using System.Net;
using System.Net.Sockets;
using System.Diagnostics;
using System.Threading;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using RemoteViewing.Vnc;
using RemoteViewing.Vnc.Server;

class VncFixture : IVncFramebufferSource {
    VncFramebuffer frame;
    int w,h,ack,errors,mask,keys;
    Stopwatch timer=Stopwatch.StartNew();
    int last=-1;
    int[] codes;
    string keyboard;
    int step;
    bool mixed,drop,keyFirst;
    volatile bool cut;
    int heldKey;
    void Mixed(int value,int x,int y){
        lock(frame.SyncRoot){
            if(cut)return;
            if(ack!=painted || ack>=codes.Length-1){errors++;return;}
            int digit=codes[ack]%10, key=48+digit, target=480+960*(digit%2);
            int expected=new[]{key,1,-1,-key}[step];
            if(keyboard=="focus" && step==2)keyFirst=value==-key;
            if(keyboard=="focus" && keyFirst && step>=2)expected=step==2?-key:-1;
            if(value!=expected || (Math.Abs(value)==1 && (x!=target || y!=810))){
                Console.WriteLine("unexpected {0} {1} {2} {3} {4}",ack,step,value==-key||Math.Abs(value)==1?value:0,x,y);
                errors++;return;
            }
            Console.WriteLine("mixed {0} {1} {2} {3} {4} {5}",ack,step,value,x,y,timer.ElapsedMilliseconds);
            if(step==0){heldKey=key;keys++;}
            if(value==-key)heldKey=0;
            if(step==1 && drop && ack==3)cut=true;
            if(++step==4){heldKey=0;step=0;ack++;}
        }
    }
    // Signed X11 keysyms, positive for press and negative for release.
    static readonly int[][] patterns={
        new[]{97,-97},new[]{32,-32},new[]{65293,-65293},new[]{65361,-65361},
        new[]{65363,-65363},new[]{98,-98},new[]{99,-99,99,-99,99,-99},
        new[]{100,102,-102,-100},new[]{65505,103,-103,-65505},new[]{55,-55}
    };
    void ReceiveKey(int sym,bool down){
        lock(frame.SyncRoot){
            if(ack>=codes.Length-1 || ack!=painted){errors++;return;}
            int digit=codes[ack]%10;
            int[] sequence=keyboard=="digits"?new[]{48+digit,-48-digit}:patterns[digit];
            int value=down?sym:-sym;
            if(value!=sequence[step]){
                errors++;
                int diagnostic=(sym>=0xff00 && sym<=0xffff || sym==71)?value:0;
                Console.WriteLine("mismatch {0} {1} expected={2} special={3}",ack,step,sequence[step],diagnostic);
                return;
            }
            Console.WriteLine("key {0} {1} {2} {3}",ack,step,value,timer.ElapsedMilliseconds);
            if(down)keys++;
            if(++step==sequence.Length){step=0;ack++;}
        }
    }
    int painted=-1;
    void PaintCode(int[] pixels){
        using(var bmp=new Bitmap(640,160,PixelFormat.Format32bppRgb))
        using(var g=Graphics.FromImage(bmp))
        using(var font=new Font("Arial",82,GraphicsUnit.Pixel))
        using(var fmt=new StringFormat()){
            g.Clear(Color.White);
            fmt.Alignment=fmt.LineAlignment=StringAlignment.Center;
            g.DrawString(codes[ack].ToString(),font,Brushes.Black,new RectangleF(0,0,640,160),fmt);
            var bits=bmp.LockBits(new Rectangle(0,0,640,160),ImageLockMode.ReadOnly,PixelFormat.Format32bppRgb);
            for(int y=0;y<160;y++)Marshal.Copy(IntPtr.Add(bits.Scan0,y*bits.Stride),pixels,(300+y)*w+640,640);
            bmp.UnlockBits(bits);
            for(int j=0;j<16;j++)for(int y=0;y<24;y++)for(int x=0;x<30;x++)
                pixels[(464+y)*w+640+j*40+x]=(((ack>>j)&1)^(y/12))!=0?0xffffff:0;
            painted=ack;
            Console.WriteLine("code {0} {1}",ack,codes[ack]);
        }
    }
    public VncFramebuffer Capture(){
        lock(frame.SyncRoot){
            int n=(int)(timer.ElapsedMilliseconds*60/1000);
            if(last==n)return frame;
            last=n;
            int[] pixels=frame.GetPixels();
            if(codes!=null && painted!=ack)PaintCode(pixels);
            for(int j=0;j<32;j++){
                int c=(((j<16?n:ack)>>(j%16))&1)!=0 ? 0xffffff:0;
                for(int y=32;y<96;y++)
                    for(int x=32+j*32;x<60+j*32;x++)pixels[y*w+x]=c;
            }
            for(int y=120;y<160;y++)
                for(int x=0;x<w;x++)pixels[y*w+x]=((x+n*7)%w<100)?0x00ffff:0x152437;
            return frame;
        }
    }
    public void Run(int width,int seconds){
        w=width;h=w*9/16;
        frame=new VncFramebuffer("OKWW-RFB-LAB",w,h);
        int[] buf=frame.GetPixels();
        for(int i=0;i<buf.Length;i++)buf[i]=i/w<h/2?0x152437:(i%w<w/2?0x2464bd:0x12ad65);
        var listener=new TcpListener(IPAddress.Loopback,25939);
        listener.Start(1);
        Console.WriteLine("ready "+w);
        while(!listener.Pending() && timer.ElapsedMilliseconds<45000)Thread.Sleep(20);
        if(!listener.Pending())return;
        using(var tcp=listener.AcceptTcpClient()){
            listener.Stop();tcp.NoDelay=true;
            var s=new VncServerSession();
            s.SetFramebufferSource(this);s.MaxUpdateRate=60;
            s.PointerChanged+=(o,e)=>{
                if(mixed){
                    if(e.PressedButtons!=mask){
                        mask=e.PressedButtons;
                        if(mask==0 || mask==1)Mixed(mask==1?1:-1,e.X,e.Y);
                        else errors++;
                    }
                    return;
                }
                if(keyboard!=null){if(e.PressedButtons!=0)errors++;return;}
                if(codes!=null && (mask&1)==0 && (e.PressedButtons&1)!=0)
                    Console.WriteLine("down {0} {1} {2}",ack,e.X,e.Y);
                if((mask&1)!=0 && (e.PressedButtons&1)==0){
                    lock(frame.SyncRoot){
                    int parity=(codes==null?ack:codes[ack])%2;
                    if((codes==null || (painted==ack && ack+1<codes.Length)) && Math.Abs(e.Y-h*3/4)<8 && Math.Abs(e.X-w*(1+2*parity)/4)<8)ack++;
                    else errors++;
                    Console.WriteLine("click {0} {1} {2} {3}",ack,errors,e.X,e.Y);
                    }
                }
                mask=e.PressedButtons;
            };
            s.KeyChanged+=(o,e)=>{
                if(mixed){Mixed(e.Pressed?e.Keysym:-e.Keysym,0,0);return;}
                if(keyboard!=null)ReceiveKey(e.Keysym,e.Pressed);
                else if(e.Pressed && e.Keysym==97)keys++;
            };
            s.Connected+=(o,e)=>Console.WriteLine("connected");
            s.Closed+=(o,e)=>Console.WriteLine("closed");
            s.Connect(tcp.GetStream(),new VncServerSessionOptions{AuthenticationMethod=AuthenticationMethod.None});
            Thread.Sleep(1000);
            for(int i=0;i<seconds*20 && s.IsConnected && !cut;i++)Thread.Sleep(50);
            if(cut){
                Console.WriteLine("cut {0} {1} {2}",ack,heldKey,mask);
                tcp.Client.Shutdown(SocketShutdown.Both);
            }
            if(mixed)lock(frame.SyncRoot){
                Console.WriteLine("endstate {0} {1} {2}",step,heldKey,mask);
                step=heldKey=mask=0;
                Console.WriteLine("reset {0} {1} {2}",step,heldKey,mask);
            }
            Console.WriteLine("done ack={0} errors={1} keys={2} tick={3}",ack,errors,keys,last);
            s.Close();
        }
    }
    public static void Main(string[] a){
        var fixture=new VncFixture();
        if((a.Length==4 || a.Length==5) && a[0]=="1920"){
            if(a.Length==5)fixture.keyboard=a[4];
            fixture.drop=fixture.keyboard=="drop";
            fixture.mixed=fixture.drop || fixture.keyboard=="mixed" || fixture.keyboard=="soak" || fixture.keyboard=="fault" || fixture.keyboard=="focus";
            int n=int.Parse(a[2]);
            var random=new Random(int.Parse(a[3]));
            fixture.codes=new int[n+1];
            for(int i=0;i<=n;i++){
                int v;
                do {
                    v=random.Next(10000000,100000000);
                    if(fixture.keyboard=="matrix")v=v/10*10+i%10;
                } while(Array.IndexOf(fixture.codes,v)>=0);
                fixture.codes[i]=v;
            }
        }
        fixture.Run(int.Parse(a[0]),int.Parse(a[1]));
    }
}
