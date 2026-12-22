// Draws launcher/linux/banner.png and icon.png with the Windows launcher's own code, for the Linux launcher.
// Copyright 2026 Andrei Kiralv. See LICENSE, LICENSE-ADDENDUM.md and NOTICE. From this folder, with Mono:
//   mcs -define:TERAS -main:Artwork -r:System.Drawing.dll -r:System.Windows.Forms.dll -out:/tmp/artwork.exe *.cs
//   mono /tmp/artwork.exe linux/banner.png linux/icon.png
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;

static class Artwork {
    static void Main(string[] args) {
        using (var banner=DiscLauncher.Art.Draw(2)) banner.Save(args[0],ImageFormat.Png);
        var draw=typeof(MakeIcon).GetMethod("Draw",BindingFlags.NonPublic | BindingFlags.Static);
        File.WriteAllBytes(args[1],(byte[])draw.Invoke(null,new object[]{256}));
    }
}
