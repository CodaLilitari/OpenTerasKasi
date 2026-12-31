# 2-Player Online Multiplayer (`OpenTerasKasi`)

## With the launcher

1. Both players complete [one-time setup](windows-launcher.md#first-run) with their own US discs. Select the same release, **Native C** setting and screen shape on both PCs. Both can choose Native C or both can choose Classic. One can run Windows and the other Linux. Custom rosters are offline only.
2. Choose **Online…**. For a direct match, choose **Direct host** on one PC and **Direct join** on the other. For a relay match, choose **Relay host** and **Relay join** with the same relay address and room code.
3. Choose **Use connection**, then **Play**. Both see the movies at the same time, and either player can skip them with **Start**. Each player uses P1 controls on their own PC. The host chooses **VS MODE** on the main menu.

[![OpenTerasKasi connection options with Relay host selected](screenshots/windows-online.png)](windows-launcher.md#online-play)

The preview shows the connection form. See the [network settings](windows-launcher.md#online-play) for ports and input delay. The separate source GUI adds lobby discovery.

OpenTerasKasi supports deterministic 2-player online Versus over UDP using `psyq-recomp`'s clean-room netplay engine (`psyq-recomp/runtime/net.c`) and the zero-dependency Lobby Directory & NAT-Friendly UDP Relay server (`tools/lobby_server.py`). Both machines run the full device-free recompiled game (`--disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers`), exchange only 6-byte PlayStation controller readings per frame, and verify parity every 30 frames with 64-bit full-machine state fingerprints (`2 MB RAM + CPU registers + COP0 + 1 MB VRAM + GPU state`).

## Lobby browser in the source GUI (`tools/gui.py`)

Open the GUI (`Setup-and-Play.cmd` on Windows, `./setup-and-play.sh` or `python3 -B tools/gui.py` on Linux/macOS) and scroll to **Players, Controls & Online Lobbies**. Each peer uses the [primary keyboard layout or first gamepad](../README.md#keyboard-and-gamepads). The joining player uses Enter or gamepad Start even though the session assigns them to P2. The separate P2 keys only apply when both people play on one machine.

- **Host Online — Direct P2P (UDP Port):** Opens UDP port `7845` (configurable), automatically broadcasts your room on LAN (`UDP 7846`), and announces it to the configured Lobby Server (`UDP 7847`). No port forwarding needed on LAN; forward UDP `7845` on your router for direct internet play.
- **Host Online — NAT-Friendly Relay Lobby:** Connects both players through `tools/lobby_server.py` (default `UDP 7847`) using a shared numeric **Room Code** (e.g. `1999`), requiring **zero router port forwarding** on either side.
- **Refresh Lobbies (LAN + Server):** Discovers open LAN rooms (`UDP 7846`) and remote Lobby Server rooms (`UDP 7847`) filtered to `SLUS-00562`. Click any room to auto-fill Join settings, then click **▶ Launch Game**.
- **Start Local Lobby/Relay Server (UDP 7847):** One-click toggle inside the GUI to run your own zero-dependency Lobby Directory + Relay Server right on your machine.

In-game, Player 1 selects **VS MODE** from the Main Menu — both Port 1 and Port 2 controllers are live on the Character Select hologram table and throughout the fight.

## Running a standalone Lobby & NAT-Friendly Relay Server

```sh
python3 -B tools/lobby_server.py --bind 0.0.0.0 --port 7847
```

Both Lobby Directory (`PXLB`) and NAT-Friendly UDP Relay (`PXRL`/`PXNP`) run on the same UDP port with zero third-party dependencies.

## Command-line usage (Direct P2P and UDP Relay)

The examples below use Classic. For Native C, add `--native` to the player command on **both** computers. This also works with the packaged launchers. The relay only forwards packets.

### Direct P2P (LAN or port-forwarded internet)

Player 1 (Host):

```sh
python3 -B tools/build_play.py \
    --exe ../psx-work/motk/extracted/SLUS_005.62 \
    --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
    --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
    --host 7845 --input-delay 2 --run
```

Player 2 (Guest):

```sh
python3 -B tools/build_play.py \
    --exe ../psx-work/motk/extracted/SLUS_005.62 \
    --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
    --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
    --join HOST_IP:7845 --run
```

### NAT-Friendly UDP Relay (no port forwarding required)

Player 1 (Host, Room `1999`):

```sh
python3 -B tools/build_play.py \
    --exe ../psx-work/motk/extracted/SLUS_005.62 \
    --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
    --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
    --relay SERVER_IP:7847 --room 1999 --relay-host --input-delay 3 --run
```

Player 2 (Guest, Room `1999`):

```sh
python3 -B tools/build_play.py \
    --exe ../psx-work/motk/extracted/SLUS_005.62 \
    --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
    --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
    --relay SERVER_IP:7847 --room 1999 --run
```

- Both players must use the same US `SLUS-00562` disc and build. Use the same toolkit revision on both ends. The [handshake](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/runtime/net.c) checks the entry point, function and overlay layout and widescreen projection. Verify your own disc separately.
- Memory cards (`--card` / `--card2`) are automatically disabled online so both peers start from identical deterministic state.
- Both peers must agree on expanded widescreen projection. If they do not, the guest reads “the host runs a different build, or only one of you plays in widescreen”, and no match begins. F3 is locked online. The rest of [the picture](picture.md), window scale and mute can differ.
- While playing, the window title displays live connection and ping status (`ONLINE P1 18ms`).

## Checking a match

The [standalone player](../src/motk_game.c) sets a distinct simulation ID before connecting. A Native C player and a Classic player cannot start a match together. Build `tools/build_headless.py --native` first and pass `--native` to the [online checker](../tools/check_online.py) with your `--exe` and `--disc` to test Native C. The checker skips only the three inputs used to advance past the opening logos.

[check_online.py](../tools/check_online.py) requires at least 30 frames. Each peer must reach its budget and produce the complete sequence of 30-frame fingerprints. The host must verify every checkpoint. Both final frames must be complete and identical. Relay runs also require forwarded packets and a clean worker shutdown.

## End-to-end verification (29 December 2026)

Two independent `motk-headless` processes over `127.0.0.1` UDP, with `--disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers`, simulated latency (`PSX_NET_LAG=25:5`) and `--input-delay 4`, play 1,780 frames of 2-player Versus, **Han Solo** on port 1 against **Boba Fett** on port 2:

| Metric | Direct P2P UDP | NAT-Friendly UDP Relay (`tools/lobby_server.py`) |
| --- | --- | --- |
| Frames played | 1,780 | 1,780 |
| Round trip measured by host / guest | 77 / 81 ms | 67 / 68 ms |
| Relay packets forwarded | none (direct) | 3,769 |
| 30-frame state fingerprints matched | **59 / 59** | **59 / 59** |
| Desyncs | **0** | **0** |
| Final frame, both peers | `22def29ce96b1c85...` | `22def29ce96b1c85...` |

The same match ended on `fd7f6824c482cb51...` with v0.3.1. At the time of the December 29 check the difference was in the picture, which the software renderer now draws [as a console does](https://github.com/CodaLilitari/psyq-recomp/blob/7039f32ffbae13472a28ac69a4b13139510b07b1/docs/architecture.md#the-picture-measured).

![Han Solo vs. Boba Fett Online Versus](screenshots/online-versus.png)

To repeat it, build the headless target and run:

```sh
python3 -B tools/check_online.py \
    --exe ../psx-work/motk/extracted/SLUS_005.62 \
    --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
```

## Windows against Linux

### Release v0.7.0

The [two packages](handoff.md#release-v070-for-windows-and-linux) played the same recorded match, the Windows one under Wine 9 and the Linux one on Ubuntu 24.04, both on one PC. Each was the host once, directly and through the relay, with `PSX_NET_LAG=25:5` and four frames of input delay. Both players skip the logo and the intro there with **Start**.

| Player on both sides | Direct, each as host | Relay, each as host | Final frame SHA-256 prefix |
| --- | ---: | ---: | --- |
| Native C | 59/59, 59/59 | 59/59, 59/59 | `04cf71991552d210` |
| Classic | 59/59, 59/59 | 59/59, 59/59 | `7abf7cd208bce17a` |

Native C and Classic refuse each other before the match, and so do Native C of v0.7.0 and of v0.6.0, which had no movies. Classic of v0.7.0 and v0.6.0 play together: two Linux players agreed in 59 of 59 checks in all four combinations. None of this crossed the public internet.

### Release v0.6.0

The [Windows and Linux downloads](handoff.md#release-v060-for-windows-and-linux) played the same 1,780-frame Versus recording over a private network on one Windows machine with Ubuntu in WSL2. Linux hosted the direct games. Windows hosted the games through the Linux relay. Both sides used the installed SDL players in software, 4:3, `PSX_NET_LAG=25:5` and four frames of input delay. Native C skips the Start presses for the logos. The state logs and final pictures matched byte for byte within each pair.

| Player on both sides | Direct checks | Relay checks | Final frame SHA-256 prefix |
| --- | ---: | ---: | --- |
| Native C | 59/59 | 59/59 | `bfdca11ff66500d3` |
| Classic | 59/59 | 59/59 | `7abf7cd208bce17a` |

We also tried both mismatches. A Windows Classic client refused a Linux Native C host before the match, and a Windows Native C client refused a Linux Classic host. If the game mentions a different build or widescreen setting, first check the release, **Native C** and screen shape together. This test did not cross the public internet.

### Previous releases

The [two packages of v0.4.0](handoff.md#release-v040-for-windows-and-linux) were set up from the disc, the Windows one under Wine, and played the match above against each other, with the same simulated latency: Windows as host and Linux as host, each direct and through the relay. All four matches agreed in 59 of 59 state fingerprints and ended on the same frame, `22def29ce96b1c85...`. With the [packages of v0.4.1](handoff.md#release-v041-for-windows-and-linux) they ended the same way, and so did all eight between a v0.4.1 and a v0.4.0.

With the [packages of v0.5.0](handoff.md#release-v050-for-windows-and-linux) all four agreed in 59 of 59 as well, and ended on `7abf7cd208bce17a...`. That is another frame, because the toolkit now counts a triangle's texture from [another of its corners](https://github.com/CodaLilitari/psyq-recomp/commit/8e4321e). So v0.5.0 and v0.4.1 refuse each other before the match, whichever of them hosts. The joining player's log says that the host runs a different build.

The [packages of v0.5.1](handoff.md#release-v051-for-windows-and-linux) ended all four the same way as v0.5.0's, and so did all eight between a v0.5.1 and a v0.5.0. v0.5.1 and v0.4.1 refuse each other.
