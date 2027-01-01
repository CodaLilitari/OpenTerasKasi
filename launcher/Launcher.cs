// Windows x64, .NET Framework 4.8. Build with /define:EHRGEIZ or /define:TERAS.
// Copyright 2026 Andrei Kiralv. Coda (Codex, OpenAI) adapted the process and log
// handling from the OpenMKSF launcher by Coda. See LICENSE, LICENSE-ADDENDUM.md and NOTICE.
// All illustrations are original, drawn in code without disc data.
#if (!EHRGEIZ && !TERAS) || (EHRGEIZ && TERAS)
#error Define exactly one of EHRGEIZ and TERAS
#endif
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyCopyright("Copyright 2026 Andrei Kiralv")]
#if EHRGEIZ
[assembly: AssemblyProduct("OpenEhrgeiz")]
[assembly: AssemblyTitle("OpenEhrgeiz - US retail")]
#else
[assembly: AssemblyProduct("OpenTerasKasi")]
[assembly: AssemblyTitle("OpenTerasKasi - US retail")]
#endif

namespace DiscLauncher {
    static class Game {
#if EHRGEIZ
        public const string Name = "OpenEhrgeiz", Serial = "SLUS-00809", Subtitle = "GOD BLESS THE RING";
        public const string Need = "Drop your original US BIN or CUE below, or browse for it. Setup copies and builds the game once.";
        public const string Drop = "Drop your BIN or CUE here, or paste its path";
        public const string Filter = "US raw image (*.bin, *.cue, *.iso)|*.bin;*.cue;*.iso";
        public const string Join = "P2 presses Start at Character Select to join the fight.";
        public const string Look = "Steady 3D keeps fighters from trembling. Widescreen shows more of the ring.";
        public static readonly string[] Displays = {}, DisplayNames = {};
        public static readonly string[] Sources = {}, SourceNames = {}, SourceExamples = {};
        public const string Addon = "", AddonFile = "", AddonButton = "", AddonTitle = "", AddonText = "", AddonUse = "";
        public const string AddonNote = "", AddonUsed = "", AddonOffline = "", AddonReady = "", AddonHelp = "";
        public static readonly bool Fire = true, Movies = false;
#else
        public const string Name = "OpenTerasKasi", Serial = "SLUS-00562", Subtitle = "MASTERS OF TERÄS KÄSI";
        public const string Need = "Choose the US CUE with all 17 tracks. Setup checks and copies them once.";
        public const string Drop = "Drop your CUE sheet here, or paste its path";
        public const string Filter = "US disc CUE sheet (*.cue)|*.cue";
        public const string Join = "P1 chooses VS MODE on the main menu for two players.";
        public const string Look = "Steady 3D keeps fighters from trembling and floor lines straight. Widescreen shows more of the arena.";
        // Life bars, names and lettering. The game's own come last.
        public static readonly string[] Displays = { "new", "aurebesh", "basic", "original" };
        public static readonly string[] DisplayNames = { "Aurebesh + readable", "Aurebesh", "Readable", "Original" };
        // A page for the fighters that setup_game.py makes from the player's own PC games: --roster plays with
        // them, --build-roster makes them, --roster-state says where the games are. The files are in roster beside the game.
        public static readonly string[] Sources = { "jkdf2", "mots", "sote" };
        public static readonly string[] SourceNames = { "JEDI KNIGHT: DARK FORCES II", "MYSTERIES OF THE SITH", "SHADOWS OF THE EMPIRE" };
        public static readonly string[] SourceExamples = { @"D:\Games\Jedi Knight",
            @"D:\Games\Mysteries of the Sith", @"D:\Discs\Shadows of the Empire.iso" };
        public const string Addon = "roster", AddonFile = @"roster\roster.tsv", AddonButton = "&Fighters";
        public const string AddonTitle = "Extra fighters and arenas", AddonUse = "Play with them";
        public const string AddonText = "Choose any of your PC games. Build up to 49 fighters and six arenas on this computer.";
        public const string AddonNote = "Up and Down change pages at fighter select. Offline play only.";
        public const string AddonUsed = "Extra fighters enabled. Press Up and Down at fighter select to change pages.";
        public const string AddonOffline = "Online matches use the original roster.";
        public const string AddonReady = "49 fighters and 6 arenas are ready.";
        public const string AddonHelp = "Build fighters from your PC games. Shadows accepts a folder or CD image.";
        public static readonly bool Fire = false, Movies = true;      // the picture page can leave the movies out
#endif
        public const string Home = Name + @"\us";
        public static readonly string[] Modes = { "solo", "two", "mixed" };
        public static readonly string[] Scales = { "1", "2", "4", "8" };
        public static Color Hex(int rgb) { return Color.FromArgb(255,(rgb>>16)&255,(rgb>>8)&255,rgb&255); }
        public static readonly Color Body = Hex(Fire ? 0x181315 : 0x0b1725);
        public static readonly Color Field = Hex(Fire ? 0x100d0e : 0x06101c);
        public static readonly Color Edge = Hex(Fire ? 0x4f3833 : 0x2a425c);
        public static readonly Color Surface = Hex(Fire ? 0x241c1c : 0x102338);
        public static readonly Color Text = Hex(Fire ? 0xfff5e9 : 0xeff7ff);
        public static readonly Color Soft = Hex(Fire ? 0xc7b7af : 0xadc1d8);
        public static readonly Color Accent = Hex(Fire ? 0xffac65 : 0x80d6ff);
        public static readonly Color Gold = Hex(Fire ? 0xffac5a : 0xffc567);
        public static string DataFolder() {
            string root = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            if (String.IsNullOrWhiteSpace(root)) throw new IOException("Windows local app data folder unavailable.");
            return Path.Combine(root,Home);
        }
    }

    sealed class Options {
        public bool Check, Smoke, Verify, Prepare, Setup, Play, RelayHost, Help;
        public bool Widescreen, Plain3d, SmoothTextures, Fullscreen, SkipMovies, Addon, BuildAddon, Port;
        public string[] Sources = new string[Game.Sources.Length];      // the folders of other games
        public string Disc, Mode, Layout, Host, Join, Relay, Room, Delay, ResScale, Display, Preview, State = "setup";
        public float Scale = 1;
        public bool Quiet { get { return Check || Smoke || Verify || Prepare || BuildAddon || Play || Help; } }
        public static Options Parse(string[] args) {
            var o = new Options();
            for (int i=0; i<args.Length; i++) {
                string flag = args[i];
                if (Game.Sources.Length>0 && flag=="--"+Game.Addon) { o.Addon = true; continue; }
                if (Game.Sources.Length>0 && flag=="--build-"+Game.Addon) { o.BuildAddon = true; continue; }
                switch (flag) {
                    case "--setup": o.Setup = true; continue;
                    case "--setup-only": o.Prepare = true; continue;
                    case "--check-updates": o.Check = true; continue;
                    case "--verify-reference": o.Verify = true; continue;
                    case "--smoke-test": o.Smoke = true; continue;
#if TERAS
                    case "--native": case "--port": o.Port = true; continue;
#endif
                    case "--play": o.Play = true; continue;
                    case "--help": o.Help = true; continue;
                    case "--relay-host": o.RelayHost = true; continue;
                    case "--widescreen": o.Widescreen = true; continue;
                    case "--plain-3d": o.Plain3d = true; continue;
                    case "--smooth-textures": o.SmoothTextures = true; continue;
                    case "--fullscreen": o.Fullscreen = true; continue;
                    case "--skip-movies": o.SkipMovies = true; continue;
                }
                if (++i >= args.Length || args[i].StartsWith("--") || String.IsNullOrWhiteSpace(args[i]))
                    throw new ArgumentException("Invalid option or missing value for " + flag);
                string v = args[i];
                int source = flag.StartsWith("--") ? Array.IndexOf(Game.Sources,flag.Substring(2)) : -1;
                if (source>=0) { o.Sources[source] = Path.GetFullPath(v); continue; }
                switch (flag) {
                    case "--disc": o.Disc = Path.GetFullPath(v); break;
                    case "--mode": o.Mode = v; break;
                    case "--kb-layout": o.Layout = v; break;
                    case "--host": o.Host = v; break;
                    case "--join": o.Join = v; break;
                    case "--relay": o.Relay = v; break;
                    case "--room": o.Room = v; break;
                    case "--input-delay": o.Delay = v; break;
                    case "--res-scale": o.ResScale = v; break;
                    case "--display": o.Display = v; break;
                    case "--preview": o.Preview = v; break;
                    case "--preview-state": o.State = v; break;
                    case "--preview-scale":
                        if (!Single.TryParse(v,NumberStyles.AllowDecimalPoint,CultureInfo.InvariantCulture,out o.Scale)
                                || o.Scale < 0.75f || o.Scale > 3) throw new ArgumentException("Invalid preview scale.");
                        break;
                    default: throw new ArgumentException("Unknown launcher option " + flag);
                }
            }
            if (o.Check && args.Length!=1) throw new ArgumentException("Run --check-updates by itself.");
            if (o.Mode != null && Array.IndexOf(Game.Modes,o.Mode) < 0)
                throw new ArgumentException("Choose --mode solo, two or mixed.");
            if (o.Layout != null && o.Layout != "classic" && o.Layout != "wasd")
                throw new ArgumentException("Choose --kb-layout classic or wasd.");
            if (o.ResScale != null && Array.IndexOf(Game.Scales,o.ResScale) < 0)
                throw new ArgumentException("Choose --res-scale 1, 2, 4 or 8.");
            if (o.Display != null && Array.IndexOf(Game.Displays,o.Display) < 0)
                throw new ArgumentException("Choose --display " + String.Join(", ",Game.Displays) + ".");
            bool checks = o.Prepare || o.Smoke || o.Verify || o.BuildAddon;
            if (!o.BuildAddon && Array.Exists(o.Sources,delegate(string s) { return s!=null; }))
                throw new ArgumentException("PC game paths go with --build-" + Game.Addon + ".");
            if (o.Play && checks) throw new ArgumentException("Choose play or setup checks.");
            if (o.Host != null || o.Join != null || o.Relay != null) {
                if (checks) throw new ArgumentException("Setup checks cannot start an online match.");
                o.Play = true;
            }
            o.Validate();
            return o;
        }
        static int Number(string s, string title, int max) {
            int value;
            if (!Int32.TryParse(s, NumberStyles.None, CultureInfo.InvariantCulture, out value) || value < 1 || value > max)
                throw new ArgumentException(title + " must be between 1 and " + max + ".");
            return value;
        }
        public void Validate() {
            if ((Host != null ? 1 : 0) + (Join != null ? 1 : 0) + (Relay != null ? 1 : 0) > 1)
                throw new ArgumentException("Choose a single host, guest or relay connection.");
            if (Relay == null && (RelayHost || Room != null)) throw new ArgumentException("Room settings require a relay.");
            string address = Host ?? Join ?? Relay;
            if (address != null) {
                if (Addon) throw new ArgumentException(Game.AddonOffline);
                if (Mode != null && Mode != "solo") throw new ArgumentException("Use one local player for online play.");
                if (!Regex.IsMatch(address,@"\A[a-zA-Z0-9][a-zA-Z0-9._-]*(?::[0-9]+)?\z"))
                    throw new ArgumentException("Enter a host name or IPv4 address and an optional port.");
                int colon = address.IndexOf(':');
                if (Host != null) Number(address,"Port",65535);
                else if (colon >= 0) Number(address.Substring(colon+1),"Port",65535);
            }
            if (Room != null) Number(Room,"Room code",999999);
            if (Delay != null && Host == null && !RelayHost) throw new ArgumentException("Only hosts set input delay.");
            if (Delay != null) Number(Delay,"Input delay",30);
        }
    }

    static class Launcher {
        static string Quoted(string path) {
            path = Path.GetFullPath(path.Trim().Trim('"'));
            return "\"" + path + (path.EndsWith("\\") ? "\\" : "") + "\"";
        }
        static ProcessStartInfo Python(string fileName,string args) {
            string app = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"app");
            string python = Path.Combine(app,"python","python.exe");
            string script = Path.Combine(app,fileName);
            string marker = Path.Combine(app,"edition.txt");
            if (!File.Exists(python) || !File.Exists(script) || !File.Exists(marker))
                throw new IOException("Extract the complete ZIP. Keep the app folder next to " + Game.Name + ".exe.");
            if (File.ReadAllText(marker).Trim() != Game.Name)
                throw new IOException("This app folder belongs to another game. Extract each ZIP into its own folder.");
            args = "-I -B -X utf8 -u " + Quoted(script) + " " + args;
            return new ProcessStartInfo(python,args) {
                WorkingDirectory = app, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8
            };
        }
        public static string PlayerArgs(Options o) {
            o.Validate();
            string args = "";
            if (o.Mode != null) args += " --mode " + o.Mode;
            if (o.Layout != null) args += " --kb-layout " + o.Layout;
            if (o.Port) args += " --native";
            if (o.Widescreen) args += " --widescreen";
            if (o.ResScale != null) args += " --res-scale " + o.ResScale;
            if (o.Display != null) args += " --display " + o.Display;
            if (o.Plain3d) args += " --plain-3d";
            if (o.SmoothTextures) args += " --smooth-textures";
            if (o.Fullscreen) args += " --fullscreen";
            if (o.SkipMovies) args += " --skip-movies";
            if (o.Addon) args += " --" + Game.Addon;
            if (o.Host != null) args += " --host " + o.Host;
            if (o.Join != null) args += " --join " + o.Join;
            if (o.Relay != null) args += " --relay " + o.Relay;
            if (o.RelayHost) args += " --relay-host";
            if (o.Room != null) args += " --room " + o.Room;
            if (o.Delay != null) args += " --input-delay " + o.Delay;
            return args.Trim();
        }
        public static string Update(string args) { return Ask("psxupdate.py",args,"The release server is unavailable."); }
        public static string Ask(string script,string args,string failure) {
            using (var child = Process.Start(Python(script,args))) {
                var stdout = child.StandardOutput.ReadToEndAsync();
                var stderr = child.StandardError.ReadToEndAsync();
                child.WaitForExit();
                if (child.ExitCode != 0) {
                    string message=stderr.Result.Trim();
                    throw new IOException(message=="" ? failure : message);
                }
                return stdout.Result.Trim();
            }
        }

        public static int Run(Options o, Action<string,bool> log) {
            o.Validate();
            string home = Directory.CreateDirectory(Game.DataFolder()).FullName;
            using (var file = new StreamWriter(Path.Combine(home,"setup.log"),false,new UTF8Encoding(false))) {
                file.AutoFlush = true;
                Action<string,bool> report = delegate(string line,bool error) {
                    lock (file) {
                        try { file.WriteLine(line); } catch (IOException) { }
                    }
                    log(line,error);
                };
                try {
                    string args = PlayerArgs(o);
                    if (!String.IsNullOrWhiteSpace(o.Disc)) args += " --disc " + Quoted(o.Disc);
                    if (o.BuildAddon) args += " --build-" + Game.Addon;
                    for (int i=0; i<o.Sources.Length; i++)
                        if (!String.IsNullOrWhiteSpace(o.Sources[i])) args += " --" + Game.Sources[i] + " " + Quoted(o.Sources[i]);
                    if (o.Prepare) args += " --setup-only";
                    if (o.Verify) args += " --verify-reference";
                    if (o.Smoke) args += " --smoke-test";
                    var start = Python("setup_game.py",args);
                    using (var child = new Process { StartInfo = start }) {
                        child.OutputDataReceived += delegate(object s,DataReceivedEventArgs e) {
                            if (!String.IsNullOrEmpty(e.Data)) report(e.Data,false);
                        };
                        child.ErrorDataReceived += delegate(object s,DataReceivedEventArgs e) {
                            if (!String.IsNullOrEmpty(e.Data)) report(e.Data,true);
                        };
                        child.Start();
                        child.BeginOutputReadLine();
                        child.BeginErrorReadLine();
                        child.WaitForExit();
                        return child.ExitCode;
                    }
                } catch (Exception e) { report(e.Message,true); return 70; }
            }
        }

        [STAThread]
        public static int Main(string[] args) {
            bool quiet = args.Length > 0 && Array.IndexOf(args,"--setup") < 0;
            try {
                if (quiet) {
                    var utf8 = new UTF8Encoding(false);
                    Console.SetOut(new StreamWriter(Console.OpenStandardOutput(),utf8) {AutoFlush=true});
                    Console.SetError(new StreamWriter(Console.OpenStandardError(),utf8) {AutoFlush=true});
                }
                var o = Options.Parse(args);
                if (o.Help) {
                    Console.WriteLine(Game.Name + " [--setup] [--disc PATH] [--mode solo|two|mixed] [--kb-layout classic|wasd]");
                    Console.WriteLine("  --setup-only --disc PATH     Prepare without playing");
                    Console.WriteLine("  --check-updates              Check for a release without installing");
                    Console.WriteLine("  --verify-reference           Check against the reference movie");
                    Console.WriteLine("  --smoke-test                 Verify the local player");
#if TERAS
                    Console.WriteLine("  --native                     Use Native C instead of Classic");
#endif
                    Console.WriteLine("  --play                       Start directly using the selected options");
                    Console.WriteLine("  --input-delay FRAMES         Set host delay from 1 to 30 frames");
                    Console.WriteLine("  --host PORT | --join HOST[:PORT] | --relay HOST[:PORT] --room CODE [--relay-host]");
                    Console.WriteLine("  [--widescreen] [--res-scale 1|2|4|8] [--plain-3d] [--smooth-textures] [--fullscreen]");
                    if (Game.Displays.Length > 0) Console.WriteLine("  [--display " + String.Join("|",Game.Displays) + "]");
                    if (Game.Movies) Console.WriteLine("  --skip-movies                Start at the title and leave out the endings, except online");
                    if (Game.Sources.Length > 0) {
                        Console.WriteLine("  --build-" + Game.Addon + " [--" + String.Join(" PATH] [--",Game.Sources) + " PATH]");
                        Console.WriteLine("                               " + Game.AddonHelp);
                        Console.WriteLine(("  --" + Game.Addon).PadRight(31) + Game.AddonUse);
                    }
                    return 0;
                }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                if (o.Preview != null) {
                    using (var preview = new Window(o)) preview.SavePreview(o.Preview);
                    return 0;
                }
                bool created;
                ProcessStartInfo next;
                using (var mutex = new Mutex(true,@"Local\" + Game.Name + "-us",out created)) {
                    if (!created) throw new IOException(Game.Name + " is already running.");
                    try {
                        if (o.Check) {
                            Console.WriteLine(Update("--check-now"));
                            return 0;
                        }
                        if (o.Quiet) return Run(o,delegate(string text,bool error) {
                            (error ? Console.Error : Console.Out).WriteLine(text);
                        });
                        using (var window = new Window(o)) {
                            if (o.Disc != null) window.Shown += delegate { window.BeginPlay(); };
                            Application.Run(window);
                            next=window.Next;
                            if (next==null) return window.Result;
                        }
                    } finally { mutex.ReleaseMutex(); }
                }
                // The next edition uses the same per-game lock and local installation.
                using (Process.Start(next)) { }
                return 0;
            } catch (Exception ex) {
                if (quiet) Console.Error.WriteLine(ex.Message);
                else MessageBox.Show(ex.Message,Game.Name,MessageBoxButtons.OK,MessageBoxIcon.Warning);
                return ex is ArgumentException ? 64 : 70;
            }
        }
    }

    // Paint a warm arena or a cold lunar horizon. Texture is sampled once per window.
    static class Art {
        public const int W = 848, H = 594, Banner = 216;
        static double Rand(int x,int y) {
            unchecked {
                uint h = (uint)(x * 932459 + y * 639517);
                h ^= h >> 16; h *= 0x7feb352d; h ^= h >> 15; h *= 0x846ca68b; h ^= h >> 16;
                return (h & 65535) / 65535.0;
            }
        }
        static double Noise(double x,double y) {
            int u=(int)Math.Floor(x), v=(int)Math.Floor(y);
            double s=x-u,t=y-v;
            s=s*s*(3-2*s); t=t*t*(3-2*t);
            return (1-t)*((1-s)*Rand(u,v)+s*Rand(u+1,v)) + t*((1-s)*Rand(u,v+1)+s*Rand(u+1,v+1));
        }
        static double Mist(double x,double y) {
            return .52*Noise(x,y)+.26*Noise(x*2.1,y*2.1)+.14*Noise(x*4.3,y*4.3)+.08*Noise(x*9,y*9);
        }
        static int Clamp(double x) { return x<0 ? 0 : x>=255 ? 255 : (int)x; }
        static double Sq(double a) { return a*a; }
        static void Sky(Bitmap bmp) {
            int w=bmp.Width,h=bmp.Height;
            int[] pixels = new int[w*h];
            for (int j=0; j<h; ++j) {
                double y=j*(double)Banner/h;
                for (int i=0; i<w; ++i) {
                    double x=i*(double)W/w;
                    double grain=Rand(i,j)*8-4, r,g,b;
                    double mix=Math.Min(1,Math.Max(0,(x-165)/375));
                    double mist=Mist(.013*x,.017*y);
                    if (Game.Fire) {
                        double f = (0.28+mist)*Math.Exp(-Sq((x-640)/238)-Sq((y-137)/122));
                        double heat = Math.Exp(-Sq((x-640)/162)-Sq((y-143)/44));
                        double plume=Noise(.015*x+.7*mist,.007*y);
                        f*=0.8+1.2*plume;
                        r=25+153*f+105*heat; g=16+45*f+64*heat; b=19+14*f+10*heat;
                        double range1=173-46*Noise(.015*x,32)-16*Noise(x*.05,9)-5*Noise(x*.2,2);
                        double range2=211-48*Noise(.011*x,3)-25*Noise(x*.039,6)-9*Noise(x*.15,7);
                        if (y>range1) { r=r*.53+3;g=g*.45+6;b=b*.58+4; }
                        if (y>range2) { r=r*.26+13;g=g*.26+7;b=b*.38+9; }
                        double fade=1-.65*mix;
                        r=r*(1-fade*.5)+8; g=g*(1-fade*.5)+6; b=b*(1-fade*.5)+6;
                    } else {
                        double d=Math.Sqrt(Sq(x-645)+Sq(y-117));
                        double band= Math.Exp(-Sq((y+.32*x-285+55*(mist-.5))/47))*mist*mist;
                        double gas= (0.22+mist)*Math.Exp(-Sq((x-617)/226)-Sq((y-119)/140));
                        double glow=Math.Exp(-Math.Abs(d-81)/19);
                        r=6+49*band+9*gas+9*glow; g=13+92*band+46*gas+66*glow; b=28+128*band+94*gas+130*glow;
                        if (d<=81) {
                            double nx=(x-645)/81, ny=(y-117)/81, nz=Math.Sqrt(Math.Max(0,1-nx*nx-ny*ny));
                            double lit=Math.Max(0,-.84*nx-.48*ny-.33*nz);
                            double edge=Math.Exp((d-81)/4);
                            double land=Mist(nx*6+2*nz,ny*11+nx*3+nz*7);
                            double cloud=Mist(nx*14+land,ny*34+nx*5+land*nz*3);
                            double light=lit*(.4+land*.85)+.45*edge;
                            r=8+32*light+75*lit*cloud+100*edge*lit;
                            g=18+110*light+82*lit*cloud+110*edge*lit;
                            b=33+180*light+95*lit*cloud+120*edge*lit;
                        }
                        double flare=Math.Exp(-Sq((x-570)/50)-Sq((y-85)/21));
                        r+=135*flare;g+=72*flare;b+=30*flare;
                    }
                    double dark=.48+.52*mix;
                    pixels[j*w+i]=unchecked((int)0xff000000) | (Clamp(r*dark+grain)<<16) |
                                      (Clamp(g*dark+grain)<<8) | Clamp(b*dark+grain);
                }
            }
            var data=bmp.LockBits(new Rectangle(0,0,w,h),ImageLockMode.WriteOnly,PixelFormat.Format32bppArgb);
            try { Marshal.Copy(pixels,0,data.Scan0,pixels.Length); } finally { bmp.UnlockBits(data); }
        }

        static void Shine(Graphics g,float cx,float cy,float w,float h,Color color) {
            using(var path = new GraphicsPath()) {
                path.AddEllipse(cx-w,cy-h,2*w,2*h);
                using(var shine = new PathGradientBrush(path)) {
                    shine.CenterColor=color;
                    shine.SurroundColors = new Color[]{Color.FromArgb(0,color)};
                    g.FillPath(shine,path);
                }
            }
        }
        static void Spark(Graphics g,int x,int y,float w) {
            Shine(g,x,y,w*2,w*2,Color.FromArgb(125,255,224,167));
            using(var pen=new Pen(Color.FromArgb(215,255,245,216),.7f)) {
                g.DrawLine(pen,x-w,y,x+w,y);
                g.DrawLine(pen,x,y-w*1.6f,x,y+w*1.6f);
            }
        }
        static void Space(Graphics g) {
            var rng=new Random(271);
            using (var dot=new SolidBrush(Color.White)) {
                for(int i=0;i<890;i++) {
                    int x=rng.Next(W),y=rng.Next(Banner);
                    if (Sq(x-645)+Sq(y-117)<82*82) continue;
                    float size=i%13==0 ? 1.8f : .8f;
                    dot.Color=Color.FromArgb(rng.Next(38,x>410?223:91),183,221,255);
                    g.FillEllipse(dot,x,y,size,size);
                }
            }
            Spark(g,435,61,4); Spark(g,765,133,4); Spark(g,415,194,3); Spark(g,529,24,3);
            using(var rim=new Pen(Color.FromArgb(176,180,231,255),1.2f))
            using(var moon=new LinearGradientBrush(new Point(746,57),new Point(768,73),Game.Hex(0xa1c5dc),Game.Hex(0x0a1627))) {
                g.DrawArc(rim,564,36,162,162,157,138);
                g.FillEllipse(moon,744,52,23,23);
                var save=g.Save();
                g.TranslateTransform(645,117); g.RotateTransform(-21);
                for (int i=0;i<6;i++) {
                    float w=163+9*i,h=22+2*i;
                    rim.Color=Color.FromArgb(i==1?230:65,255,188,95);
                    rim.Width=i==1?2f:1f;
                    float cutoff=(float)(Math.Acos(Math.Sqrt((Sq(81)-Sq(h))/(Sq(w)-Sq(h))))*180/Math.PI);
                    g.DrawArc(rim,-w,-h,w*2,h*2,-cutoff,180+cutoff*2);
                }
                rim.Color=Color.FromArgb(84,127,205,255);
                g.DrawArc(rim,-193,-54,386,111,22,113);
                g.DrawArc(rim,-180,-53,360,106,217,15);
                g.Restore(save);
            }
            Shine(g,570,85,61,2,Color.FromArgb(240,255,205,133));
            Shine(g,570,85,14,14,Color.FromArgb(244,255,224,151));
            Spark(g,570,85,7);
            Spark(g,765,94,5);
        }
        static void Arena(Graphics g) {
            using (var pen=new Pen(Color.White)) {
                for(int k=0;k<2;k++) {
                    for(int i=0;i<15;i++) {
                        float x=k==0 ? 420+i*9 : 854-i*9;
                        int y=(int)(114+Math.Sin(i*.64)*6-25*Noise(i,10));
                        pen.Color=Game.Hex(0x4a201c); pen.Width=6;
                        g.DrawLine(pen,x,y,x,196);
                        pen.Color=Game.Hex(0xb74e23);pen.Width=1;
                        g.DrawLine(pen,x+2,y,x+2,196);
                        g.DrawLine(pen,x-4,y,x+4,y);
                    }
                }
                for(int depth=4;depth>=0;--depth) {
                    int w=146+depth*20,h=17+depth*4,y=172+depth*8;
                    using(var stone=new LinearGradientBrush(new Point(0,y-h),new Point(0,y+h),Game.Hex(0xab4726),Game.Hex(0x2b1918)))
                        g.FillEllipse(stone,641-w,y-h,w*2,h*2);
                    pen.Color=Game.Hex(0xf28749);pen.Width=1;
                    g.DrawEllipse(pen,641-w,y-h,w*2,h*2);
                }
                for(int i=0;i<4;i++) {
                    int w=64+i*18,h=7+i*2;
                    pen.Color=Color.FromArgb(i%2==0?190:110,255,183,101);
                    g.DrawEllipse(pen,641-w,172-h,w*2,h*2);
                }
                for(int i=0;i<24;i++) {
                    double ang=i*Math.PI/12;
                    pen.Color=Color.FromArgb(125,45,20,17);
                    g.DrawLine(pen,641+(float)Math.Cos(ang)*68,172+(float)Math.Sin(ang)*8,
                                   641+(float)Math.Cos(ang)*143,172+(float)Math.Sin(ang)*17);
                }
            }
            Shine(g,641,172,86,11,Color.FromArgb(226,255,131,44));
            Shine(g,641,99,88,91,Color.FromArgb(243,255,118,30));
            var rng=new Random(184);
            using (var ember=new Pen(Color.White,1)) {
                for(int i=0;i<415;i++) {
                    int x=rng.Next(338,842),y=rng.Next(6,209);
                    ember.Color=Color.FromArgb(rng.Next(39,245),255,rng.Next(90,194),68);
                    g.DrawLine(ember,x,y,x+rng.Next(1,4),y-rng.Next(1,6));
                }
                for(int i=0;i<45;i++) {
                    int d=rng.Next(-10,10);
                    ember.Width=rng.Next(1,5);
                    ember.Color=Color.FromArgb(rng.Next(23,97),255,95,27);
                    g.DrawArc(ember,576-d,29-d,130+2*d,130+2*d,rng.Next(360),rng.Next(45,210));
                }
                ember.Width=3;
                ember.Color=Game.Hex(0xffca74);
                g.DrawArc(ember,576,29,130,130,-168,280);
                ember.Width=1;
                g.DrawArc(ember,571,24,140,140,117,225);
                ember.Color=Game.Hex(0xfff9bf);
                g.DrawArc(ember,578,31,126,126,39,188);
            }
            using(var fire=new GraphicsPath())
            using(var gold=new LinearGradientBrush(new Point(620,43),new Point(630,146),Game.Hex(0xff782e),Game.Hex(0xffe2a0))) {
                fire.AddBezier(635,145,581,139,590,96,612,81);
                fire.AddBezier(612,81,608,93,612,101,618,105);
                fire.AddBezier(618,105,607,75,652,65,642,38);
                fire.AddBezier(642,38,681,67,645,93,657,104);
                fire.AddBezier(657,104,665,99,675,89,671,75);
                fire.AddBezier(671,75,697,102,677,142,647,145);
                fire.AddBezier(647,145,665,133,637,117,647,99);
                fire.AddBezier(647,99,636,106,616,128,635,145);
                fire.CloseFigure();
                g.FillPath(gold,fire);
                using(var pen=new Pen(Color.FromArgb(225,255,233,174),1.6f)) g.DrawPath(pen,fire);
            }
            Spark(g,581,116,5); Spark(g,695,58,5);
        }

        static void Tracked(Graphics g,string text,int x,int y,int space,int size,Color color) {
            using(var face=new Font("Segoe UI",size,FontStyle.Bold,GraphicsUnit.Pixel))
            using(var ink=new SolidBrush(color))
            using(var fmt=StringFormat.GenericTypographic) {
                float start=x;
                foreach (char c in text) {
                    g.DrawString(c.ToString(),face,ink,start,y,fmt);
                    start+=c==' ' ? space*2 : g.MeasureString(c.ToString(),face,100,fmt).Width+space;
                }
            }
        }
        public static Bitmap Draw(float scale) {
            var bmp=new Bitmap((int)Math.Round(W*scale),(int)Math.Round(Banner*scale));
            Sky(bmp);
            using(var g=Graphics.FromImage(bmp)) {
                g.ScaleTransform(scale,scale);
                g.SmoothingMode=SmoothingMode.AntiAlias;
                g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
                if (Game.Fire) Arena(g); else Space(g);
                using (var shade=new LinearGradientBrush(new Point(0,169),new Point(0,217),
                                  Color.FromArgb(0,Game.Body),Game.Body))
                    g.FillRectangle(shade,0,169,W,47);
                using(var p=new Pen(Game.Accent,1.5f)) {
                    g.DrawPolygon(p,new Point[]{new Point(47,31),new Point(54,38),new Point(47,45),new Point(40,38)});
                    g.DrawLine(p,47,28,47,48);
                    g.DrawLine(p,37,38,57,38);
                }
                Tracked(g,"US EDITION    /    " + Game.Serial,69,29,2,13,Game.Accent);
                using (var word=new GraphicsPath())
                using (var family=new FontFamily(Game.Fire?"Georgia":"Segoe UI"))
                using (var face=new LinearGradientBrush(new Point(0,72),new Point(0,136),Color.White,
                                                        Game.Hex(Game.Fire?0xffbd80:0xafdbff))) {
                    face.WrapMode=WrapMode.TileFlipXY;  // letters may reach above the gradient
                    word.AddString(Game.Name,family,(int)FontStyle.Bold,Game.Fire?62:58,new Point(33,55),StringFormat.GenericTypographic);
                    g.FillPath(face,word);
                }
                Tracked(g,Game.Subtitle,42,142,4,14,Game.Text);
                using(var p=new Pen(Color.FromArgb(110,Game.Accent),1)) {
                    g.DrawLine(p,40,185,265,185);
                    g.DrawLine(p,40,184,89,184);
                }
            }
            return bmp;
        }
    }

    // Windows Forms forgets a click when another window comes on top between press and release, such as the overlay
    // of a program that controls the screen. The two controls below take it.
    sealed class MenuButton : Button {
        bool hot, down, selected, clicked;
        public bool Primary;
        public bool Selected {
            set { selected=value; Invalidate(); }
        }
        public MenuButton() {
            FlatStyle=FlatStyle.Flat;
            UseVisualStyleBackColor=false;
            Cursor=Cursors.Hand;
            DoubleBuffered=true;
            MouseEnter += delegate { hot=true; Invalidate(); };
            MouseLeave += delegate { hot=down=false; Invalidate(); };
            MouseDown += delegate { down=true; Invalidate(); };
            MouseUp += delegate { down=false; Invalidate(); };
        }
        protected override void OnClick(EventArgs e) {
            clicked=true;
            base.OnClick(e);
        }
        protected override void OnMouseUp(MouseEventArgs e) {
            bool pressed=down;
            clicked=false;
            base.OnMouseUp(e);
            if (pressed && !clicked && e.Button==MouseButtons.Left && ClientRectangle.Contains(e.Location)) OnClick(e);
        }
        protected override void OnPaint(PaintEventArgs e) {
            bool active=Enabled && (selected || hot || down);
            Color c=active ? Game.Accent : Game.Edge;
            Color fill=Enabled && Primary ? Game.Gold : selected ? ControlPaint.Light(Game.Surface,.12f) : Game.Surface;
            if (down) fill=ControlPaint.Dark(fill,.1f);
            else if (hot && Enabled) fill=ControlPaint.Light(fill,.12f);
            var g=e.Graphics;
            g.Clear(fill);
            using (var line=new Pen(Primary && Enabled ? Game.Gold : c)) {
                g.DrawRectangle(line,0,0,Width-1,Height-1);
                if (selected && Enabled) {
                    line.Width=Math.Max(3,Height/13f);
                    g.DrawLine(line,0,Height-2,Width-1,Height-2);
                }
                if (Focused && ShowFocusCues) {
                    line.Color=Primary ? Game.Field : Game.Text;
                    line.DashStyle=DashStyle.Dot; line.Width=1;
                    g.DrawRectangle(line,4,4,Width-9,Height-9);
                }
            }
            var flags=TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine;
            if (!ShowKeyboardCues) flags |= TextFormatFlags.HidePrefix;
            Color text=!Enabled ? Game.Soft : Primary ? Game.Field : active ? Game.Accent : Game.Text;
            TextRenderer.DrawText(g,Text,Font,ClientRectangle,text,flags);
        }
    }

    sealed class UpdateCheckBox : CheckBox {
        bool pressed, clicked;
        protected override void OnClick(EventArgs e) {
            clicked=true;
            base.OnClick(e);
        }
        protected override void OnMouseDown(MouseEventArgs e) {
            pressed=e.Button==MouseButtons.Left;
            clicked=false;
            base.OnMouseDown(e);
        }
        protected override void OnMouseUp(MouseEventArgs e) {
            base.OnMouseUp(e);
            if (pressed && !clicked && e.Button==MouseButtons.Left && ClientRectangle.Contains(e.Location)) OnClick(e);
            pressed=false;
        }
        // Use the same DPI scale as the other controls, including off-screen renders.
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;
            int d=Height/2, y=(Height-d)/2;
            g.Clear(BackColor);
            using (var pen=new Pen(Checked ? Game.Accent : Game.Soft,Math.Max(1,d/12f))) {
                g.DrawRectangle(pen,1,y,d,d);
                if (Checked) {
                    g.SmoothingMode=SmoothingMode.AntiAlias;
                    pen.Width=Math.Max(1,d/7f);
                    g.DrawLines(pen,new[]{new Point(d/5,y+d/2),new Point(d*2/5,y+d*3/4),new Point(d*5/6,y+d/4)});
                }
            }
            var box=new Rectangle(Height*3/4,0,Width-Height*3/4,Height);
            TextRenderer.DrawText(g,Text,Font,box,Enabled ? ForeColor : Game.Soft,
                                  TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine);
            if (Focused && ShowFocusCues) ControlPaint.DrawFocusRectangle(g,box,ForeColor,BackColor);
        }
    }

    sealed class Window : Form {
        readonly Panel updates=new Panel();
        readonly UpdateCheckBox automatic=new UpdateCheckBox();
        bool checking, installing;
        string offer;
        Label updateTitle, updateText, checkStatus;
        MenuButton check, install, stay, later;
        public ProcessStartInfo Next { get; private set; }
        readonly Panel main=new Panel(), help=new Panel(), network=new Panel(), history=new Panel(), look=new Panel(), addon=new Panel();
        readonly TextBox[] folders=new TextBox[Game.Sources.Length];
        readonly MenuButton[] finders=new MenuButton[Game.Sources.Length];
        MenuButton sourceImage;
        const int SourceTop=70, SourcePitch=54;
#if TERAS
        readonly UpdateCheckBox usePort=new UpdateCheckBox();
        bool withPort;
#endif
        readonly UpdateCheckBox useAddon=new UpdateCheckBox();
        readonly ProgressBar addonProgress=new ProgressBar();
        Label addonText;
        MenuButton build, leave;
        bool withAddon=true, built, building, asked;     // withAddon is what the player wants, once there is one
        readonly MenuButton[] shapes=new MenuButton[2], sharpness=new MenuButton[4], displays=new MenuButton[Game.Displays.Length];
        readonly UpdateCheckBox steady=new UpdateCheckBox(), smooth=new UpdateCheckBox(), full=new UpdateCheckBox(), skip=new UpdateCheckBox();
        bool wide;
        int detail=2, display;
        readonly MenuButton[] modes=new MenuButton[4], roles=new MenuButton[4], layouts=new MenuButton[2];
        readonly float scale;
        readonly Bitmap banner;
        bool installed; readonly bool preview;
        readonly string settings;
        readonly string[] destinations={"7845","","",""};
        readonly ProgressBar progress=new ProgressBar();
        readonly ToolTip tips=new ToolTip();
        bool choosing, busy, wasd;
        int mode, role;
        Options online;
        Label heading, intro, hint, status, addressLabel, netHint, netError, keyMap;
        TextBox disc, address, delay, room, details;
        MenuButton browse, start, close, controls, picture, extra, apply;
        Panel pathField;
        string lastError;
        public int Result { get; private set; }

        int S(int n) { return (int)Math.Round(n*scale); }
        Font FontAt(int px,bool bold) {
            return new Font("Segoe UI",px*scale,bold ? FontStyle.Bold : FontStyle.Regular,GraphicsUnit.Pixel);
        }
        void Place(Control parent,Control child,int x,int y,int w,int h) {
            child.SetBounds(S(x),S(y),S(w),S(h));
            parent.Controls.Add(child);
        }
        Label Caption(Control p,string text,int x,int y,int w,int h,int size,Color color,bool bold=false) {
            var c=new Label {Text=text,Font=FontAt(size,bold),ForeColor=color,UseMnemonic=false,AutoEllipsis=true};
            Place(p,c,x,y,w,h);
            return c;
        }
        MenuButton ButtonAt(Control p,string text,int x,int y,int w,int h,EventHandler click,bool primary=false) {
            var button=new MenuButton { Text=text,Font=FontAt(primary?19:15,true),Primary=primary };
            Place(p,button,x,y,w,h);
            button.Click+=click;
            return button;
        }
        TextBox Field(Control p,string name,int x,int y,int w) {
            var border=new Panel { BackColor=Game.Edge };
            Place(p,border,x,y,w,46);
            var padding=new Panel {BackColor=Game.Field};
            Place(border,padding,1,1,w-2,44);
            var field=new TextBox { AccessibleName=name, BorderStyle=BorderStyle.None, BackColor=Game.Field,
                ForeColor=Game.Text, Font=FontAt(16,false) };
            Place(padding,field,12,10,w-26,27);
            field.Enter+=delegate { border.BackColor=Game.Accent; };
            field.Leave+=delegate { border.BackColor=Game.Edge; };
            return field;
        }
        void Row(MenuButton[] row,Panel parent,int y,string[] titles,Action<int> select,int x=40,int width=776) {
            int cell=width/row.Length;
            for(int i=0;i<row.Length;i++) {
                int n=i;
                row[i]=ButtonAt(parent,titles[i],x+i*cell,y,cell-8,44,delegate { select(n); });
            }
        }
        void Mark(MenuButton[] row,int active) {
            for (int i=0;i<row.Length;i++) {
                row[i].Selected=i==active;
                row[i].AccessibleDescription=i==active ? "Selected" : null;
            }
        }
        void ShowPage(Panel page) {
            foreach (Panel p in new[]{main,network,history,help,updates,look,addon}) p.Visible=p==page;
            page.BringToFront();
            AcceptButton=page==main ? start : page==network ? apply : page==addon ? build : null;
            AutoScrollPosition=Point.Empty;
        }

        public Window(Options o) {
            Text=Game.Name;
            Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            MaximizeBox=false;
            AutoScaleMode=AutoScaleMode.None;
            FormBorderStyle=FormBorderStyle.None;
            StartPosition=FormStartPosition.CenterScreen;
            AutoScroll=DoubleBuffered=true;
            BackColor=Game.Body;
            ForeColor=Game.Text;
            preview=o.Preview!=null;
            using (var g=CreateGraphics()) scale=preview ? o.Scale : g.DpiX/96f;
            banner=Art.Draw(scale);
            SuspendLayout();
            int width=S(Art.W),height=S(Art.H);
            if (!preview) {
                var area=Screen.FromControl(this).WorkingArea;
                height=Math.Min(height,area.Height-S(10));
                if (height<S(Art.H)) width+=SystemInformation.VerticalScrollBarWidth;
                width=Math.Min(width,area.Width-S(10));
            }
            ClientSize=new Size(width,height);
            CenterToScreen();                      // the calls above have already placed the window, in its first size
            AutoScrollMinSize=new Size(S(Art.W),S(Art.H));
            Point grab=Point.Empty;
            MouseDown+=delegate(object sender,MouseEventArgs e) {
                if (e.Button==MouseButtons.Left && e.Y<S(Art.Banner)) { grab=e.Location; Capture=true; }
            };
            MouseMove+=delegate(object sender,MouseEventArgs e) {
                if (Capture && grab!=Point.Empty && e.Button==MouseButtons.Left)
                    Location=new Point(Left+e.X-grab.X,Top+e.Y-grab.Y);
            };
            MouseUp+=delegate { grab=Point.Empty; Capture=false; };
            var min=ButtonAt(this,"−",760,14,32,29,delegate { WindowState=FormWindowState.Minimized; });
            close=ButtonAt(this,"×",798,14,32,29,delegate { Close(); });
            min.AccessibleName="Minimize"; close.AccessibleName="Close";
            min.TabStop=close.TabStop=false;
            foreach (var panel in new[]{main,network,history,help,updates,look,addon}) {
                panel.Visible=false;
                Place(this,panel,0,Art.Banner,Art.W,Art.H-Art.Banner);
            }
            if (preview) {
                installed=o.State!="setup" && o.State!="working";
#if TERAS
                o.Port=true;                                    // as a new installation shows it
#endif
            } else {
                string home=Game.DataFolder();
                installed=File.Exists(Path.Combine(home,"game","ready.json"));
                built=Game.Sources.Length>0 && File.Exists(Path.Combine(home,Game.AddonFile));
                settings=Path.Combine(home,"launcher.ini");
#if TERAS
                bool chosen=o.Port;
#endif
                try {
                    string[] saved=File.ReadAllLines(settings);
                    if (saved.Length>=2) {
                        automatic.Checked=saved.Length>=3 && saved[2]=="check-updates";
                        if (o.Mode==null && Array.IndexOf(Game.Modes,saved[0])>=0) o.Mode=saved[0];
                        if (o.Layout==null && saved[1]=="wasd") o.Layout="wasd";
                        foreach (string line in saved) {
                            if (line.StartsWith("picture=")) LoadPicture(line.Substring(8).Split(' '),o);
                            if (line.StartsWith("display=") && o.Display==null && Array.IndexOf(Game.Displays,line.Substring(8))>=0)
                                o.Display=line.Substring(8);
#if TERAS
                            if (line=="c-port=on") o.Port=true;
                            if (line.StartsWith("c-port=")) chosen=true;
#endif
                            if (Game.Movies && line=="movies=off") o.SkipMovies=true;
                            if (Game.Sources.Length>0 && line==Game.Addon+"=off") withAddon=false;
                        }
                    }
                } catch (IOException) {} catch (UnauthorizedAccessException) {}
#if TERAS
                if (!chosen && !installed) o.Port=true;     // a new installation begins with Native C
#endif
            }
            mode=Math.Max(0,Array.IndexOf(Game.Modes,o.Mode));
            wasd=o.Layout=="wasd";
#if TERAS
            withPort=o.Port;
#endif
            wide=o.Widescreen;
            if (o.ResScale!=null) detail=Array.IndexOf(Game.Scales,o.ResScale);
            // Who plays at the console's sharpness and has not chosen yet keeps the console's display.
            display=o.Display!=null ? Array.IndexOf(Game.Displays,o.Display) : detail==0 ? Math.Max(0,Game.Displays.Length-1) : 0;
            MainPage();
            PicturePage(o);
            if (Game.Sources.Length>0) AddonPage();
            UpdatePage();
            NetworkPage();
            HelpPage();
            LogPage();
            ShowPage(main);
            DiscMode(o.Setup || !installed || o.Disc!=null);
            if (o.Disc!=null) disc.Text=o.Disc;
            SetMode(mode);
            if (preview) {
                if (o.State=="online") { SetRole(2); address.Text="relay.example:7847"; ShowPage(network); }
                else if (o.State=="controls") ShowPage(help);
                else if (o.State=="picture") ShowPage(look);
                else if (o.State==Game.Addon && Game.Sources.Length>0) {
                    for (int i=0;i<folders.Length;i++) SetFolder(i,Game.SourceExamples[i]);
                    built=true;
                    SetBuilding(false);
                    addonText.Text=Game.AddonReady;
                    ShowPage(addon);
                }
                else if (o.State=="update") Offer("v0.8.0");
                else if (o.State=="working") { SetBusy(true); Report("Compiling player (42 of 75)...",false); }
                else if (o.State!="setup" && o.State!="ready") throw new ArgumentException("Invalid preview state.");
            }
            ResumeLayout(true);
            if (!preview) Shown+=delegate {
                if (choosing) disc.Focus(); else start.Focus();
                if (automatic.Checked && o.Disc==null && !o.Setup) Check(false);
            };
        }

        protected override void OnPaintBackground(PaintEventArgs e) {
            base.OnPaintBackground(e);
            if (banner!=null) e.Graphics.DrawImageUnscaled(banner,AutoScrollPosition);
        }
        protected override void Dispose(bool disposing) {
            if (disposing) {
                if (banner!=null) banner.Dispose();
                tips.Dispose();
            }
            base.Dispose(disposing);
        }
        static void PreparePreview(Control parent) {
            foreach (Control child in parent.Controls) {
                var handle=child.Handle;
                PreparePreview(child);
            }
        }
        public void SavePreview(string path) {
            PreparePreview(this);
            using (var bmp=new Bitmap(Width,Height)) {
                DrawToBitmap(bmp,ClientRectangle);
                bmp.Save(path,ImageFormat.Png);
            }
        }
        protected override bool ProcessCmdKey(ref Message m,Keys key) {
            if (key==Keys.Escape && !main.Visible && !installing && !building) {
                if (network.Visible && online!=null) RestoreRole();
                ShowPage(main);
                return true;
            }
            return base.ProcessCmdKey(ref m,key);
        }
        protected override void OnFormClosing(FormClosingEventArgs e) {
            if (installing && e.CloseReason==CloseReason.UserClosing) {
                e.Cancel=true;
                updateText.Text="Wait for installation to finish before closing.";
            } else if (building && e.CloseReason==CloseReason.UserClosing) {
                e.Cancel=true;
                addonText.Text="Wait until everything is built before closing.";
            } else if (busy && e.CloseReason==CloseReason.UserClosing) {
                e.Cancel=true;
                ShowPage(main);
                status.Text="Wait for setup to finish before closing.";
            }
            base.OnFormClosing(e);
        }



        Options SelectedOptions() {
            var o=online ?? new Options();
            o.Mode=online==null ? Game.Modes[mode] : "solo";
            o.Layout=wasd ? "wasd" : "classic";
            o.Widescreen=wide; o.ResScale=Game.Scales[detail];
            o.Plain3d=!steady.Checked; o.SmoothTextures=smooth.Checked; o.Fullscreen=full.Checked; o.SkipMovies=skip.Checked;
            if (Game.Displays.Length>0) o.Display=Game.Displays[display];
#if TERAS
            o.Port=withPort;
#endif
            o.Addon=withAddon && built && online==null;
            return o;
        }
        bool SaveSettings() {
            if (preview) return true;
            try {
                Directory.CreateDirectory(Game.DataFolder());
                File.WriteAllLines(settings,new[]{Game.Modes[mode],wasd ? "wasd" : "classic",
                                                   automatic.Checked ? "check-updates" : "offline",
                                                   "picture="+(wide ? "wide " : "tv ")+Game.Scales[detail]+
                                                   (steady.Checked ? " steady" : " plain")+(smooth.Checked ? " linear" : " nearest")+
                                                   (full.Checked ? " full" : " window"),
                                                   Game.Displays.Length>0 ? "display="+Game.Displays[display] : "",
                                                   Game.Movies ? skip.Checked ? "movies=off" : "movies=on" : "",
#if TERAS
                                                   withPort ? "c-port=on" : "c-port=off",
#endif
                                                   Game.Sources.Length>0 ? Game.Addon+(withAddon ? "=on" : "=off") : ""});
                return true;
            } catch (IOException) {} catch (UnauthorizedAccessException) {}
            return false;
        }
        // The line of the picture page. Options on the command line come before all of it.
        static void LoadPicture(string[] saved,Options o) {
            if (saved.Length!=5 || Array.IndexOf(Game.Scales,saved[1])<0) return;
            if (o.Widescreen || o.Plain3d || o.SmoothTextures || o.Fullscreen || o.ResScale!=null) return;
            o.Widescreen=saved[0]=="wide"; o.ResScale=saved[1];
            o.Plain3d=saved[2]=="plain"; o.SmoothTextures=saved[3]=="linear"; o.Fullscreen=saved[4]=="full";
        }
        void PicturePage(Options o) {
            Caption(look,"Picture",38,0,400,36,25,Game.Text,true);
            Caption(look,"All of this only changes what you see. The game, its timing and your saves stay the same.",39,42,772,30,15,Game.Soft);
            bool both=Game.Displays.Length>0;        // screen and sharpness share a row, to make room for the display
            Caption(look,"SCREEN",40,79,220,22,13,Game.Accent,true);
            Row(shapes,look,103,new[]{"Original 4:3","Widescreen 16:9"},delegate(int i) { wide=i==1; Mark(shapes,i); SaveSettings(); },
                40,both ? 392 : 776);
            Caption(look,"SHARPNESS",both ? 432 : 40,both ? 79 : 158,220,22,13,Game.Accent,true);
            Row(sharpness,look,both ? 103 : 182,new[]{"Console","2×","4×","8×"},delegate(int i) { detail=i; Mark(sharpness,i); SaveSettings(); },
                both ? 432 : 40,both ? 384 : 776);
            Mark(shapes,wide ? 1 : 0);
            Mark(sharpness,detail);
            if (both) {
                Caption(look,"LIFE BARS AND NAMES",40,158,400,22,13,Game.Accent,true);
                Row(displays,look,182,Game.DisplayNames,delegate(int i) { display=i; Mark(displays,i); SaveSettings(); });
                Mark(displays,display);
            }
            var boxes=new[]{steady,smooth,full,skip};
            var names=new[]{"Steady 3D","Smooth textures","Full screen","Skip movies"};
            var notes=new[]{"Models and floors go exactly where the game puts them, instead of to the nearest whole pixel.",
                            "Blend the pixels of textures instead of showing them as squares.","Start in full screen. F11 switches during play.",
                            "Start at the title and leave out the endings. Without this, Start skips a movie. Online matches keep them."};
            var chosen=new[]{!o.Plain3d,o.SmoothTextures,o.Fullscreen,o.SkipMovies};
            int count=Game.Movies ? 4 : 3, column=776/count;
            for (int i=0;i<count;i++) {
                boxes[i].Text=names[i]; boxes[i].Checked=chosen[i];
                boxes[i].Font=FontAt(15,false); boxes[i].ForeColor=Game.Text; boxes[i].Cursor=Cursors.Hand;
                boxes[i].AccessibleDescription=notes[i];
                tips.SetToolTip(boxes[i],notes[i]);
                Place(look,boxes[i],40+i*column,234,column-18,34);
                boxes[i].Click+=delegate { SaveSettings(); };
            }
            Caption(look,Game.Look,39,272,772,26,15,Game.Soft);
            ButtonAt(look,"&Back",40,306,127,47,delegate { ShowPage(main); });
            Caption(look,"During play: F1 sharpness, F2 textures, F3 screen, F11 full screen.",189,319,620,26,15,Game.Soft);
        }
        // What setup makes for this game from the player's own copies of others.
        void AddonPage() {
            Caption(addon,Game.AddonTitle,38,0,772,36,25,Game.Text,true);
            Caption(addon,Game.AddonText,39,34,772,28,15,Game.Soft);
            for (int i=0;i<folders.Length;i++) {
                int n=i, y=SourceTop+SourcePitch*i;
                bool image=Game.Sources[i]=="sote";
                Caption(addon,Game.SourceNames[i],40,y+13,211,23,13,Game.Accent,true);
                folders[i]=Field(addon,Game.SourceNames[i],254,y,image ? 336 : 449);
                Cue(folders[i],image ? "PC folder or CD image" : "Game folder");
                finders[i]=ButtonAt(addon,"Folder…",image ? 600 : 713,y,95,46,delegate {
                    using (var picker=new FolderBrowserDialog { Description="Where is it installed?  "+Game.SourceNames[n],
                            ShowNewFolderButton=false, SelectedPath=Directory.Exists(folders[n].Text) ? folders[n].Text : "" })
                        if (picker.ShowDialog(this)==DialogResult.OK) SetFolder(n,picker.SelectedPath);
                });
                finders[i].AccessibleName="Browse folder: "+Game.SourceNames[i];
                if (image) {
                    sourceImage=ButtonAt(addon,"Image…",705,y,103,46,delegate {
                        using (var picker=new OpenFileDialog { Title=Game.SourceNames[n]+" (PC)",
                                Filter="CD images (*.cue, *.iso, *.bin, *.img)|*.cue;*.iso;*.bin;*.img", RestoreDirectory=true })
                            if (picker.ShowDialog(this)==DialogResult.OK) SetFolder(n,picker.FileName);
                    });
                    sourceImage.AccessibleName="Browse CD image: "+Game.SourceNames[i];
                }
            }
            useAddon.Text=Game.AddonUse; useAddon.Font=FontAt(15,false); useAddon.ForeColor=Game.Text; useAddon.Cursor=Cursors.Hand;
            Place(addon,useAddon,40,231,170,30);
            useAddon.Click+=delegate { withAddon=useAddon.Checked; SaveSettings(); Info(); };
            Caption(addon,Game.AddonNote,220,236,592,24,14,Game.Soft);
            addonText=Caption(addon,"",40,262,771,25,15,Game.Text);
            Place(addon,addonProgress,40,287,768,7);
            leave=ButtonAt(addon,"B&ack",40,306,127,47,delegate { ShowPage(main); });
            build=ButtonAt(addon,"",510,302,298,54,delegate { BeginBuild(); },true);
            SetBuilding(false);
        }
        void SetFolder(int i,string path) {
            folders[i].Text=path;
            folders[i].Select(path.Length,0);        // a long path shows its end
            folders[i].ScrollToCaret();
        }
        void SetBuilding(bool active) {
            busy=building=active;
            addonProgress.Visible=active;
            addonProgress.Style=ProgressBarStyle.Marquee;
            foreach (var field in folders) field.ReadOnly=active;
            foreach (var button in finders) button.Enabled=!active;
            if (sourceImage!=null) sourceImage.Enabled=!active;
            leave.Enabled=build.Enabled=close.Enabled=!active;
            useAddon.Enabled=built && !active;
            useAddon.Checked=built && withAddon;
            build.Text=active ? "Building…" : built ? "&Build again" : "&Build";
        }
        void SayAddon(string text,Color color) {
            addonText.ForeColor=color;
            addonText.Text=text;
            tips.SetToolTip(addonText,text);
        }
        // Setup knows where games are usually installed, and what it has built.
        void OpenAddon() {
            ShowPage(addon);
            if (asked || preview) return;
            asked=true;
            SayAddon("Looking for your games…",Game.Text);
            var worker=new BackgroundWorker();
            worker.DoWork+=delegate(object sender,DoWorkEventArgs e) {
                e.Result=Launcher.Ask("setup_game.py","--"+Game.Addon+"-state","Choose the folders of your games.");
            };
            worker.RunWorkerCompleted+=delegate(object sender,RunWorkerCompletedEventArgs e) {
                worker.Dispose();
                if (IsDisposed || Disposing || building) return;
                if (e.Error!=null) { SayAddon(e.Error.Message,Game.Gold); return; }
                foreach (string line in ((string)e.Result).Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries)) {
                    int equals=line.IndexOf('='), i=equals<0 ? -1 : Array.IndexOf(Game.Sources,line.Substring(0,equals));
                    if (i>=0 && folders[i].Text=="") SetFolder(i,line.Substring(equals+1));
                    if (line.StartsWith(Game.Addon+"=")) SayAddon(line.Substring(equals+1),Game.Text);
                }
            };
            worker.RunWorkerAsync();
        }
        void BeginBuild() {
            if (busy || preview || installing) return;
            if (!installed) { SayAddon("Set the game up with your disc first.",Game.Gold); return; }
            var o=new Options { BuildAddon=true };
            for (int i=0;i<folders.Length;i++) o.Sources[i]=folders[i].Text.Trim().Trim('"');
            if (Array.TrueForAll(o.Sources,delegate(string s) { return s==""; })) {
                SayAddon("Choose at least one game folder or CD image.",Game.Gold);
                return;
            }
            SetBuilding(true);
            SayAddon("Reading your games…",Game.Accent);
            lastError=null;
            details.Clear();
            var worker=new BackgroundWorker();
            worker.DoWork+=delegate(object sender,DoWorkEventArgs e) {
                e.Result=Launcher.Run(o,delegate(string line,bool error) {
                    Invoke(new Action<string,bool>(Report),line,error);
                });
            };
            worker.RunWorkerCompleted+=delegate(object sender,RunWorkerCompletedEventArgs e) {
                worker.Dispose();
                int code=e.Error!=null ? 70 : (int)e.Result;
                if (code==0) built=withAddon=true;
                SetBuilding(false);
                if (code==0) {                     // setup's last line says what there is now
                    SayAddon(addonText.Text,Game.Text);
                    SaveSettings();
                    Info();
                } else SayAddon(e.Error!=null ? e.Error.Message : lastError ?? (code==10 ? "Set the game up with your disc first." :
                                "This did not work. See the log for details."),Game.Gold);
            };
            worker.RunWorkerAsync();
        }
        void UpdatePage() {
            automatic.Text="Auto update checks";
            automatic.ForeColor=Game.Soft;
            automatic.Font=FontAt(14,false);
            automatic.Cursor=Cursors.Hand;
            Place(main,automatic,500,2,179,32);
            tips.SetToolTip(automatic,"Check for a release at startup, at most once a day. Downloads require approval.");
            automatic.Click+=delegate {
                if (!SaveSettings()) {
                    automatic.Checked=!automatic.Checked;
                    checkStatus.Text="Could not save preferences. Check folder permissions.";
                } else checkStatus.Text=automatic.Checked ? "Daily checks enabled at startup." : "Automatic checks off.";
            };
            check=ButtonAt(main,"Check now",684,0,124,36,delegate {
                if (offer==null) Check(true); else Offer(offer);
            });
            checkStatus=Caption(main,"",262,146,546,25,14,Game.Soft);
            checkStatus.TextAlign=ContentAlignment.TopRight;
            updateTitle=Caption(updates,"",38,0,760,43,25,Game.Text,true);
            updateText=Caption(updates,"",40,60,768,205,17,Game.Soft);
            later=ButtonAt(updates,"&Back",40,306,117,47,delegate { ShowPage(main); });
            stay=ButtonAt(updates,"Play current",288,306,190,47,delegate {
                ShowPage(main);
                BeginPlay();
            });
            install=ButtonAt(updates,"Install and play",492,302,316,54,delegate { Install(); },true);
        }
        void Offer(string tag) {
            offer=tag;
            check.Text="Review";
            checkStatus.Text=tag+" available";
            updateTitle.Text=Game.Name+" "+tag+" is available";
            updateText.Text="Install the new release in a separate folder next to this one?"+
                "\n\nThis downloads the Windows package and checks it before opening the new launcher. "+
                "Your current version stays in its folder. Both versions use the same local game files and saves."+
                (choosing ? "\n\nSelect your disc in the new launcher to finish setup." : "");
            stay.Text=choosing ? "Use current" : "Play current";
            install.Text=choosing ? "Install and open" : "Install and play";
            ShowPage(updates);
            later.Focus();
        }
        void Check(bool manual) {
            if (preview || checking || busy || installing || (!manual && !automatic.Checked)) return;
            checking=true;
            check.Enabled=false;
            if (manual) checkStatus.Text="Checking for updates…";
            var worker=new BackgroundWorker();
            worker.DoWork+=delegate(object sender,DoWorkEventArgs e) {
                e.Result=Launcher.Update(manual ? "--check-now" : "--check");
            };
            worker.RunWorkerCompleted+=delegate(object sender,RunWorkerCompletedEventArgs e) {
                worker.Dispose();
                if (IsDisposed || Disposing) return;
                checking=false;
                check.Enabled=!busy;
                if (!manual && !automatic.Checked) return;
                var response=e.Error==null ? (string)e.Result : "";
                if (response=="CURRENT" || response=="SKIP") {
                    if (manual) checkStatus.Text="You have the current release.";
                    return;
                }
                if (!Regex.IsMatch(response,@"\AUPDATE v[0-9]+\.[0-9]+\.[0-9]+\z")) {
                    if (manual) {
                        checkStatus.Text="Update check failed. You can still play.";
                        tips.SetToolTip(checkStatus,e.Error!=null ? e.Error.Message : "Unexpected updater response");
                    }
                    return;
                }
                offer=response.Substring(7);
                if (main.Visible && !busy) Offer(offer);
                else {
                    check.Text="Review";
                    checkStatus.Text=offer+" available";
                }
            };
            worker.RunWorkerAsync();
        }
        void Install() {
            if (preview || offer==null || installing || busy) return;
            installing=true;
            later.Enabled=stay.Enabled=install.Enabled=close.Enabled=false;
            updateText.Text="Downloading and checking "+offer+"…\n\nThis may take a few minutes.";
            install.Text="Installing…";
            var worker=new BackgroundWorker();
            worker.DoWork+=delegate(object sender,DoWorkEventArgs e) {
                string destination=Launcher.Update("--install "+offer);
                var root=Directory.GetParent(Application.StartupPath);
                if (root==null || !String.Equals(destination,
                        Path.Combine(root.FullName,Game.Name+"-"+offer,Game.Name+".exe"),
                        StringComparison.OrdinalIgnoreCase) || !File.Exists(destination))
                    throw new IOException("The updater did not return the expected launcher.");
                e.Result=destination;
            };
            worker.RunWorkerCompleted+=delegate(object sender,RunWorkerCompletedEventArgs e) {
                worker.Dispose();
                installing=false;
                if (e.Error!=null) {
                    updateText.Text="Could not install this update. You can keep using your current version.\n\n"+e.Error.Message;
                    install.Text="Retry installation";
                    later.Enabled=stay.Enabled=install.Enabled=close.Enabled=true;
                    return;
                }
                SaveSettings();
                var exe=(string)e.Result;
                Next=new ProcessStartInfo(exe,choosing ? "--setup" : "--play "+Launcher.PlayerArgs(SelectedOptions())) {
                    WorkingDirectory=Path.GetDirectoryName(exe), UseShellExecute=false
                };
                Close();
            };
            worker.RunWorkerAsync();
        }


        void MainPage() {
            heading=Caption(main,"",38,0,366,38,25,Game.Text,true);
            intro=Caption(main,"",39,41,772,28,15,Game.Soft);
            disc=Field(main,"Disc image",40,78,601);
            pathField=(Panel)disc.Parent.Parent;
            browse=ButtonAt(main,"",653,78,155,46,delegate {
                if (installed) DiscMode(!choosing);
                else Choose();
            });
            var select=ButtonAt(main,"&Browse…",500,78,141,46,delegate { Choose(); });
            select.Name="find";
            select.BringToFront();
#if TERAS
            var badge=Caption(main,"●    Installed   /   " + Game.Serial + "   /   US",42,90,305,30,16,Game.Accent,true);
            heading.Width=S(232);
            usePort.Text="Native C"; usePort.Font=FontAt(15,false);
            usePort.ForeColor=Game.Text; usePort.Cursor=Cursors.Hand;
            Place(main,usePort,278,2,110,32);
            usePort.BringToFront();
            tips.SetToolTip(usePort,"The whole game, rewritten in C. Turn this off for Classic, which is translated from your disc. Both share your local saves.");
            usePort.Click+=delegate { withPort=usePort.Checked; SaveSettings(); Info(); };
#else
            var badge=Caption(main,"●    Local installation     /     " + Game.Serial + "     /     US retail",42,90,590,30,16,Game.Accent,true);
#endif
            badge.Name="local";
            Caption(main,"PLAYERS",40,147,220,22,13,Game.Accent,true);
            Row(modes,main,176,new[]{"Solo","Two players","Keyboard + pad","Online…"},delegate(int index) {
                if (index==3) { netError.Text=""; ShowPage(network); address.Focus(); }
                else SetMode(index);
            });
            hint=Caption(main,"",40,232,771,30,15,Game.Soft);
            status=Caption(main,"",40,260,771,29,15,Game.Text);
            Place(main,progress,40,287,768,7);
            progress.Visible=false;
            bool four=Game.Sources.Length>0;       // in the room of three
            controls=ButtonAt(main,"&Controls",40,306,four ? 109 : 129,47,delegate { ShowPage(help); });
            ButtonAt(main,"View &log",four ? 157 : 178,306,four ? 109 : 123,47,delegate { ShowPage(history); });
            picture=ButtonAt(main,"Pic&ture",four ? 274 : 310,306,four ? 109 : 123,47,delegate { ShowPage(look); });
            if (four) extra=ButtonAt(main,Game.AddonButton,391,306,109,47,delegate { OpenAddon(); });
            start=ButtonAt(main,"",510,302,298,54,delegate { BeginPlay(); },true);

            AllowDrop=true;
            DragEnter+=delegate(object sender,DragEventArgs e) {
                if (!busy && (main.Visible || addon.Visible) && e.Data.GetDataPresent(DataFormats.FileDrop)) e.Effect=DragDropEffects.Copy;
            };
            DragDrop+=delegate(object sender,DragEventArgs e) {
                var files=e.Data.GetData(DataFormats.FileDrop) as string[];
                if (!busy && main.Visible && files!=null && files.Length==1) {
                    DiscMode(true);
                    disc.Text=files[0];
                } else if (!busy && addon.Visible && files!=null && files.Length==1) {      // into the field that is nearer
                    int y=addon.PointToClient(new Point(e.X,e.Y)).Y, row=0;
                    while (row+1<folders.Length && y>=S(SourceTop+(row+1)*SourcePitch-4)) row++;
                    SetFolder(row,files[0]);
                }
            };
        }

        [DllImport("user32.dll",CharSet=CharSet.Unicode)]
        static extern IntPtr SendMessage(IntPtr handle,int msg,IntPtr showWhileFocused,string text);
        void Cue(TextBox field,string text) {
            if (preview) return;                     // a field that has one is drawn empty, whatever is in it
            SendMessage(field.Handle,0x1501,new IntPtr(1),text); // EM_SETCUEBANNER
        }
        void DiscMode(bool setup) {
            choosing=setup;
            heading.Text=setup ? installed ? "Change your disc" : "One-time setup" : "Ready to play";
            intro.Text=setup ? Game.Need : "Your disc is installed on this PC. Choose your players, then press Play.";
            start.Text=setup ? "Set up and &play" : "&Play";
            browse.Text=installed ? setup ? "Use installed" : "Change disc" : "&Browse…";
            pathField.Visible=setup;
            main.Controls["find"].Visible=setup && installed;
            main.Controls["local"].Visible=!setup;
            if (setup) {
                int w=installed ? 450 : 601;
                pathField.Width=S(w); disc.Parent.Width=S(w-2); disc.Width=S(w-26);
                if (preview) {
                    disc.Text=Game.Drop;
                    disc.ForeColor=Game.Soft;
                } else Cue(disc,Game.Drop);
                disc.Focus();
            }
            Info();
        }
        void Choose() {
            using (var picker=new OpenFileDialog { Title="Select your " + Game.Name + " disc", Filter=Game.Filter,
                    RestoreDirectory=true,CheckFileExists=true }) {
                if (picker.ShowDialog(this)==DialogResult.OK) disc.Text=picker.FileName;
            }
        }
        void SetMode(int index) {
            if (index<3) { mode=index; online=null; }
            Mark(modes,index);
            hint.Text=online!=null ? roles[role].Text + "   /   " + (online.Host!=null ? "Port " + online.Host :
                online.Join ?? online.Relay + "   /   Room " + online.Room) + "   /   One local player" :
                mode==0 ? "Use the keyboard or a gamepad. Move with the D-pad or left stick." :
                mode==1 ? "Share one keyboard or connect two gamepads. The first gamepad controls P1." :
                "P1 uses the keyboard. The first connected gamepad controls P2.";
            Info();
        }
        void Info() {
#if TERAS
            usePort.Enabled=!busy;
            usePort.Checked=withPort;
            if (!choosing) intro.Text=usePort.Checked
                ? "Native C is the whole game, rewritten in C. For online matches, both players must choose it."
                : "Classic is translated from your disc. For online matches, both players must choose it.";
#endif
            status.ForeColor=Game.Text;
            tips.SetToolTip(status,"");
            if (built && withAddon && !choosing && (online!=null || mode==0)) {
                status.Text=online!=null ? "Use matching builds. "+Game.AddonOffline : Game.AddonUsed;
                return;
            }
            status.Text=online!=null ? "Use matching builds. Network play is experimental." :
                        mode!=0 ? Game.Join :
#if TERAS
                        choosing && withPort ? "Setup copies your tracks once. You can add Classic later without the disc." :
#endif
                        choosing ? "The first build may take a few minutes." :
                        (wasd ? "WASD" : "Arrow keys") + " for movement. Press Enter or Start to begin.";
        }

        void NetworkPage() {
            Caption(network,"Online play",38,0,768,36,25,Game.Text,true);
            Caption(network,"Match versions, Native C setting and screen ratio. Use a network or relay you trust.",39,42,772,30,15,Game.Soft);
            Row(roles,network,79,new[]{"Direct host","Direct join","Relay host","Relay join"},SetRole);
            addressLabel=Caption(network,"",40,151,405,23,14,Game.Accent,true);
            Caption(network,"ROOM CODE",487,151,132,23,14,Game.Accent,true);
            Caption(network,"DELAY  /  FRAMES",634,151,180,23,14,Game.Accent,true);
            address=Field(network,"Port or address",40,180,430);
            room=Field(network,"Room code",487,180,131); room.Text="1999";
            delay=Field(network,"Input delay",634,180,174); delay.Text="2";
            netHint=Caption(network,"",40,239,768,25,15,Game.Soft);
            netError=Caption(network,"",40,265,768,28,15,Game.Gold);
            ButtonAt(network,"&Back",40,306,127,47,delegate {
                if (online!=null) RestoreRole();
                ShowPage(main);
            });
            apply=ButtonAt(network,"Use &connection",510,302,298,54,delegate {
                try {
                    var o=new Options();
                    string target=address.Text.Trim();
                    if (role==0) o.Host=target;
                    else if (role==1) o.Join=target;
                    else { o.Relay=target; o.Room=room.Text.Trim(); o.RelayHost=role==2; }
                    if (role%2==0) o.Delay=delay.Text.Trim();
                    o.Validate();
                    online=o;
                    SetMode(3);
                    ShowPage(main);
                    start.Focus();
                } catch (ArgumentException e) { netError.Text=e.Message; }
            },true);
            address.Text=destinations[0];
            SetRole(0);
        }
        void RestoreRole() {
            SetRole(online.Host!=null ? 0 : online.Join!=null ? 1 : online.RelayHost ? 2 : 3);
            address.Text=online.Host ?? online.Join ?? online.Relay;
            if (online.Room!=null) room.Text=online.Room;
            if (online.Delay!=null) delay.Text=online.Delay;
        }
        void SetRole(int index) {
            destinations[role]=address.Text;
            role=index;
            Mark(roles,index);
            address.Text=destinations[index];
            addressLabel.Text=index==0 ? "LISTEN PORT" : index==1 ? "HOST ADDRESS" : "RELAY ADDRESS";
            Cue(address,index==0 ? "7845" : index==1 ? "Host or IPv4, e.g. 192.168.1.8:7845" : "Relay host and port, e.g. relay.example:7847");
            room.Enabled=index>=2;
            delay.Enabled=index%2==0;
            netHint.Text=index==0 ? "The guest connects to your IP and port. Use 1 to 30 frames of input delay." :
                         index==1 ? "Enter the host’s address and port. The host sets the input delay." :
                         "Both players use the same relay and a room code from 1 to 999999. The host sets the delay.";
            netError.Text="";
        }


        void HelpPage() {
            Caption(help,"Controls",38,0,350,42,25,Game.Text,true);
            Caption(help,"Both online players use the P1 layout.",40,42,412,32,15,Game.Soft);
            layouts[0]=ButtonAt(help,"Classic",478,11,160,43,delegate { SetKeys(false); });
            layouts[1]=ButtonAt(help,"WASD",646,11,162,43,delegate { SetKeys(true); });
            Caption(help,"BUTTONS",40,88,310,26,14,Game.Accent,true);
            Caption(help,"P1",361,88,200,26,14,Game.Accent,true);
            Caption(help,"LOCAL P2",609,88,190,26,14,Game.Accent,true);
            Caption(help,"Move\nStart  /  Select\nCross  /  Circle  /  Square  /  Triangle\nL1  /  R1     ·     L2  /  R2     ·     L3  /  R3",40,117,315,115,16,Game.Soft);
            keyMap=Caption(help,"",361,117,242,115,16,Game.Text);
            Caption(help,"I J K L\nRight Ctrl  /  Backspace\nN  /  M  /  U  /  O\nY P    ·    7 9    ·    B H",609,117,200,115,16,Game.Text);
            Caption(help,"GAMEPADS",40,229,185,23,14,Game.Accent,true);
            Caption(help,"Move with the D-pad or left stick. Press Start or Menu to begin"+(Game.Movies ? " or to skip a movie" : "")+".\nThe bottom, right, left and top buttons correspond to Cross, Circle, Square and Triangle.",
                    40,255,772,51,15,Game.Soft);
            ButtonAt(help,"&Back",40,312,127,44,delegate { ShowPage(main); });
            SetKeys(wasd);
        }
        void SetKeys(bool alternate) {
            wasd=alternate;
            Mark(layouts,wasd?1:0);
            keyMap.Text=wasd ? "W A S D or arrows\nEnter  /  Tab\nE or Space  /  F  /  V  /  C\nL Ctrl R   ·   Q L Shift   ·   Z X" :
                               "Arrow keys\nEnter  /  Right Shift\nZ  /  X  /  A  /  S\nQ E    ·    1 3    ·    C V";
            Info();
        }
        void LogPage() {
            Caption(history,"Session log",38,0,300,42,25,Game.Text,true);
            Caption(history,@"%LOCALAPPDATA%\" + Game.Home + @"\setup.log",40,42,772,30,15,Game.Soft);
            details=new TextBox { ReadOnly=true, Multiline=true,ScrollBars=ScrollBars.Vertical,
                Font=FontAt(14,false),AccessibleName="Session log",BorderStyle=BorderStyle.None,
                BackColor=Game.Field,ForeColor=Game.Text, Text="No activity yet." };
            Place(history,details,40,79,768,210);
            ButtonAt(history,"&Back",40,306,127,47,delegate { ShowPage(main); });
        }
        void SetBusy(bool active) {
            busy=active;
            progress.Visible=active;
            progress.Style=ProgressBarStyle.Marquee;
            foreach (var button in modes) button.Enabled=!busy;
            close.Enabled=start.Enabled=controls.Enabled=picture.Enabled=browse.Enabled=main.Controls["find"].Enabled=!busy;
            if (extra!=null) extra.Enabled=!busy;
            disc.ReadOnly=busy;
            check.Enabled=!busy && !checking;
            automatic.Enabled=!busy;
#if TERAS
            usePort.Enabled=!busy;
#endif
            if (busy) {
                status.ForeColor=Game.Accent;
                status.Text="Checking local files…";
                start.Text=choosing ? "Setting up…" : "Starting…";
                lastError=null;
                details.Clear();
            }
        }
        void Report(string line,bool error) {
            if (!error && line=="PLAYING") { Hide(); return; }
            if (error) lastError=line;
            var place=building ? addonText : status;
            var bar=building ? addonProgress : progress;
            place.Text=line;
            tips.SetToolTip(place,line);
            var match=Regex.Match(line,@"\((\d+) of (\d+)\)");
            int n,total;
            if (match.Success && Int32.TryParse(match.Groups[1].Value,out n) &&
                Int32.TryParse(match.Groups[2].Value,out total) && total>0 && n<=total) {
                bar.Style=ProgressBarStyle.Continuous;
                bar.Maximum=total;
                bar.Value=n;
            } else bar.Style=ProgressBarStyle.Marquee;
            if (details.TextLength>64000) details.Clear();
            details.AppendText(line+Environment.NewLine);
        }
        public void BeginPlay() {
            if (busy || preview || installing) return;
            if (choosing && String.IsNullOrWhiteSpace(disc.Text)) {
                Choose();
                if (String.IsNullOrWhiteSpace(disc.Text)) return;
            }
            var o=SelectedOptions();
            o.Disc=choosing ? disc.Text.Trim().Trim('"') : null;
            SaveSettings();
            SetBusy(true);
            var worker=new BackgroundWorker();
            worker.DoWork+=delegate(object sender,DoWorkEventArgs e) {
                e.Result=Launcher.Run(o,delegate(string line,bool error) {
                    Invoke(new Action<string,bool>(Report),line,error);
                });
            };
            worker.RunWorkerCompleted+=delegate(object sender,RunWorkerCompletedEventArgs e) {
                SetBusy(false);
                worker.Dispose();
                Result=e.Error!=null ? 70 : (int)e.Result;
                if (Result==0) { Close(); return; }
                if (!Visible) Show();
                ShowPage(main);
                if (e.Error!=null) Report(e.Error.Message,true);
                if (Result==10 && !choosing) { installed=false; DiscMode(true); }
                start.Text=choosing ? "Set up and &play" : "Try &again";
                status.ForeColor=Game.Gold;
                status.Text=lastError ?? (Result==10 ? "Choose your disc again to restore the local installation." :
                                                       "Could not start the game. See the log for details.");
                tips.SetToolTip(status,status.Text);
            };
            worker.RunWorkerAsync();
        }
    }
}
