# OpenTerasKasi Screenshots

[Windows setup](windows-setup.png) is an offscreen rendering of the WinForms interface. Reproduce it from the Windows release with `OpenTerasKasi.exe --preview windows-setup.png --preview-state setup`. The art is drawn by [the launcher](../../launcher/Launcher.cs) with no game files loaded.

Every gameplay and movie screenshot in this directory was captured directly from our native, device-free `OpenTerasKasi` build running over Andrei's US `SLUS-00562` disc with **all six PlayStation hardware device models switched off (`--disable-device sio0,cdrom,gpu,mdec,spu,dma`)** on `psyq-recomp` (`6e0c9f5`), via `tools/check_runs.py` against [data/runs-us.json](../../data/runs-us.json) and `tools/check_online.py` for the 2-player online Versus match, then scaled to PlayStation 4:3 CRT display aspect (`640×480`, and `640×256` for the letterboxed 24-bit `512×128` FMV).

| Screenshot | Pinned case | Native VRAM | Display | How it was captured |
| --- | --- | --- | --- | --- |
| [fmv-lucasarts.png](fmv-lucasarts.png) | `fmv-220` | 512×128 (24-bit MDEC) | 640×256 | `python -B tools/check_runs.py --case fmv-220` (frame 220, direct `libpress` + `libcd_direct` + XA audio) |
| [title-screen.png](title-screen.png) | `title-550` | 512×240 | 640×480 | `python -B tools/check_runs.py --case title-550` (frame 550, after intro FMVs via `runs/arcade-fight.txt`) |
| [character-select.png](character-select.png) | `charselect-850` | 512×240 | 640×480 | `python -B tools/check_runs.py --case charselect-850` (frame 850, Han Solo portrait, 3D hologram, roster strip, Red Book CD-DA music) |
| [arcade-fight-bespin.png](arcade-fight-bespin.png) | `fight-2200` | 512×240 | 640×480 | `python -B tools/check_runs.py --case fight-2200` (frame 2200, Han Solo vs. Chewbacca on Bespin, fighter overlays + SPU SFX + Red Book CD-DA) |
| [online-versus.png](online-versus.png) | `online` (1780f) | 512×240 | 640×480 | `python -B tools/check_online.py` (frame 1780, 2-process online UDP/Relay Versus: Han Solo P1 vs. Boba Fett P2, 59/59 bit-identical fingerprints, 0 desyncs) |
