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
            s.KeyChanged+=(o,e)=>{if(e.Pressed && e.Keysym==97)keys++;};
            s.Connected+=(o,e)=>Console.WriteLine("connected");
            s.Closed+=(o,e)=>Console.WriteLine("closed");
            s.Connect(tcp.GetStream(),new VncServerSessionOptions{AuthenticationMethod=AuthenticationMethod.None});
            Thread.Sleep(1000);
            for(int i=0;i<seconds && s.IsConnected;i++)Thread.Sleep(1000);
            Console.WriteLine("done ack={0} errors={1} keys={2} tick={3}",ack,errors,keys,last);
            s.Close();
        }
    }
    public static void Main(string[] a){
        var fixture=new VncFixture();
        if(a.Length==4 && a[0]=="1920"){
            int n=int.Parse(a[2]);
            var random=new Random(int.Parse(a[3]));
            fixture.codes=new int[n+1];
            for(int i=0;i<=n;i++){
                int v;
                do {v=random.Next(10000000,100000000);} while(Array.IndexOf(fixture.codes,v)>=0);
                fixture.codes[i]=v;
            }
        }
        fixture.Run(int.Parse(a[0]),int.Parse(a[1]));
    }
}
