// Original GDI+ launcher icons. ICO writer adapted from Coda's OpenMKSF launcher.
// Copyright 2026 Andrei Kiralv. See LICENSE, LICENSE-ADDENDUM.md and NOTICE.
#if (!EHRGEIZ && !TERAS) || (EHRGEIZ && TERAS)
#error Define exactly one of EHRGEIZ and TERAS
#endif
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

static class MakeIcon {
    static byte[] Draw(int size) {
        using (var bitmap = new Bitmap(size,size,PixelFormat.Format32bppArgb))
        using (var g = Graphics.FromImage(bitmap))
        using (var stream = new MemoryStream()) {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.ScaleTransform(size/128f,size/128f);
#if EHRGEIZ
            using (var rim = new Pen(Color.FromArgb(255,172,85),size<32 ? 9 : 6))
            using (var bg = new LinearGradientBrush(new Point(64,10),new Point(64,119),
                                  Color.FromArgb(38,17,17),Color.FromArgb(165,45,12)))
            using (var flame = new GraphicsPath())
            using (var gold = new LinearGradientBrush(new Point(64,12),new Point(64,114),
                                  Color.FromArgb(255,128,24),Color.FromArgb(255,245,173))) {
                g.FillEllipse(bg,6,6,116,116);
                g.DrawEllipse(rim,6,6,116,116);
                flame.AddBezier(61,109,17,103,18,67,39,51);
                flame.AddBezier(39,51,35,59,40,66,44,70);
                flame.AddBezier(44,70,36,44,74,38,64,14);
                flame.AddBezier(64,14,95,36,70,58,80,69);
                flame.AddBezier(80,69,85,65,92,58,91,47);
                flame.AddBezier(91,47,114,71,96,105,69,109);
                flame.AddBezier(69,109,82,97,61,85,70,69);
                flame.AddBezier(70,69,56,77,45,96,61,109);
                flame.CloseFigure();
                g.FillPath(gold,flame);
            }
#else
            using (var sphere = new LinearGradientBrush(new Point(37,24),new Point(76,88),
                                  Color.FromArgb(118,217,255),Color.FromArgb(6,27,64)))
            using (var rim = new Pen(Color.FromArgb(119,201,255),size<32 ? 6 : 4))
            using (var orbit = new Pen(Color.FromArgb(255,177,63),size<32 ? 10 : 6)) {
                g.TranslateTransform(64,64);
                g.RotateTransform(-26);
                g.DrawEllipse(orbit,-63,-17,126,35);
                g.TranslateTransform(-64,-64);
                g.FillEllipse(sphere,17,17,94,94);
                g.DrawEllipse(rim,17,17,94,94);
                g.DrawArc(orbit,1,47,126,35,0,180);
                g.ResetTransform();
                g.ScaleTransform(size/128f,size/128f);
                g.FillPolygon(Brushes.White,new Point[]{new Point(39,14),new Point(43,34),new Point(59,38),
                    new Point(43,42),new Point(39,61),new Point(35,42),new Point(19,38),new Point(35,34)});
            }
#endif
            bitmap.Save(stream,ImageFormat.Png);
            return stream.ToArray();
        }
    }

    static int Main(string[] args) {
        if (args.Length != 1) {
            Console.Error.WriteLine("Usage: MakeIcon.exe output.ico");
            return 64;
        }
        int[] sizes = { 16, 20, 24, 32, 40, 48, 64, 128, 256 };
        using (var output = new BinaryWriter(File.Create(args[0]))) {
            output.Write((ushort)0);
            output.Write((ushort)1);
            output.Write((ushort)sizes.Length);
            int offset = 6 + 16 * sizes.Length;
            var images = new byte[sizes.Length][];
            for (int i = 0; i < sizes.Length; ++i) {
                images[i] = Draw(sizes[i]);
                byte dimension = (byte)(sizes[i] == 256 ? 0 : sizes[i]);
                output.Write(dimension);
                output.Write(dimension);
                output.Write((ushort)0);  // no palette, reserved byte
                output.Write((ushort)1);
                output.Write((ushort)32);
                output.Write(images[i].Length);
                output.Write(offset);
                offset += images[i].Length;
            }
            foreach (var image in images) output.Write(image);
        }
        return 0;
    }
}
