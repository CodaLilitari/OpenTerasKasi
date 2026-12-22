"""Offline staging for the US Masters of Teräs Käsi disc (SLUS-00562).

Inspired by OpenMKSF's launcher/disc_setup.py (Copyright 2026 Andrei Kiralv,
Coda contribution, Apache-2.0 + attribution addendum). Standard library and the toolkit's psxhost.py only.

Accept a BINARY CUE with contiguous raw data and audio tracks in one or more
BINs. The project's audio hashes cover INDEX 01 payloads, not INDEX 00 gaps.
Keep the latter verbatim. Represent an explicit virtual PREGAP with silence so
the staged CUE works with runtime/cdrom.c, which understands stored gaps only.
Reject missing tracks, POSTGAP, extra indices and compressed or converted audio.
"""
from __future__ import annotations

import hashlib
import re
import tempfile
from pathlib import Path, PureWindowsPath

from psxhost import existing

SECTOR = 2352
BOOT = "SLUS_005.62"


def _bin(sheet: Path, name: str) -> Path:
    relative = PureWindowsPath(name)
    if relative.anchor or ".." in relative.parts or ":" in name or "\0" in name:
        raise ValueError("Each FILE must name a relative BIN within the CUE folder.")
    path = existing(sheet.parent.joinpath(*relative.parts)).resolve()
    if not path.is_relative_to(sheet.parent) or path.suffix.lower() != ".bin":
        raise ValueError("Each FILE must name a relative BIN within the CUE folder.")
    if not path.is_file():
        raise ValueError(f"Missing disc file {path.name}. Keep the CUE and all its BINs together.")
    return path


def _sectors(msf: str) -> int:
    minute, second, frame = map(int, msf.split(":"))
    if second >= 60 or frame >= 75:
        raise ValueError(f"Invalid CUE time {msf}.")
    return (minute * 60 + second) * 75 + frame


def _msf(sectors: int) -> str:
    second, frame = divmod(sectors, 75)
    minute, second = divmod(second, 60)
    return f"{minute:02d}:{second:02d}:{frame:02d}"


def _parse(sheet: Path) -> list[dict]:
    if sheet.suffix.lower() != ".cue" or not sheet.is_file():
        raise ValueError("Select the full US Teräs Käsi CUE with all 17 tracks, including the soundtrack.")
    with sheet.open("rb") as src:
        data = src.read(65537)
    if len(data) > 65536:
        raise ValueError("The CUE exceeds 64 KiB. Select the original disc CUE.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")

    files = set()
    path = None
    current = None
    tracks = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or re.match(r"(REM|CATALOG|TITLE|PERFORMER|SONGWRITER|FLAGS|ISRC)\b", line, re.I):
            continue
        file = re.fullmatch(r'FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY', line, re.I)
        track = re.fullmatch(r"TRACK\s+(\d{1,2})\s+(MODE2/2352|AUDIO)", line, re.I)
        index = re.fullmatch(r"(PREGAP|INDEX\s+0?[01])\s+(\d{1,3}:\d\d:\d\d)", line, re.I)
        if file:
            if path and current is None:
                raise ValueError(f"CUE line {lineno} follows a FILE without a track.")
            path = _bin(sheet, file[1] or file[2])
            if path in files:
                raise ValueError(f"CUE line {lineno} repeats a FILE. List its tracks under one FILE.")
            files.add(path)
            current = None
        elif track and path:
            num = len(tracks) + 1
            if num > 17 or int(track[1]) != num or track[2].upper() != ("MODE2/2352" if num == 1 else "AUDIO"):
                raise ValueError("Expected Track 01 MODE2/2352 followed by Tracks 02–17 AUDIO in order.")
            current = {"path": path}
            tracks.append(current)
        elif index and current is not None:
            key = "gap" if index[1].upper() == "PREGAP" else "start" if index[1][-1] == "1" else "zero"
            if "start" in current or (key != "start" and len(current) != 1):
                raise ValueError(f"Conflicting or out-of-order indices at CUE line {lineno}.")
            current[key] = _sectors(index[2])
        else:
            raise ValueError(f"Unsupported CUE line {lineno}. Use raw BINARY tracks with INDEX 00/01.")
    if len(tracks) != 17 or current is None or any("start" not in item for item in tracks):
        raise ValueError("Expected the full 17-track CUE with an INDEX 01 for every track.")
    return tracks


def _layout(sheet: Path, manifest: dict, say) -> list[dict]:
    tracks = _parse(sheet)
    # Each verified payload begins at INDEX 01 and ends at the next stored
    # INDEX 00 (or INDEX 01 without a gap), or exactly at the file's end.
    audio = manifest["audio"]
    if [item["track"] for item in audio] != list(range(2, 18)):
        raise ValueError("The installer needs checksums for Tracks 02–17.")
    entries = [manifest["image"], *audio]
    payload = sum(item["sectors"] for item in entries)
    total = manifest["volume"]["blocks"]
    used = payload
    cursor = 0
    for i, (track, entry) in enumerate(zip(tracks, entries), 1):
        start = track["start"]
        stored = start - cursor
        gap = track.get("gap", stored)
        if (stored < 0 or track.get("zero", cursor) != cursor or ("gap" in track and stored)
                or (i == 1 and gap) or entry["bytes"] != entry["sectors"] * SECTOR):
            raise ValueError(f"Track {i:02d} has inconsistent sector positions or pregap.")
        used += gap
        if used > total:
            raise ValueError("The track positions exceed the US disc length.")
        track.update(offset=cursor, stored=stored, gap=gap, entry=entry)
        cursor = start + entry["sectors"]
        if i == 17 or tracks[i]["path"] != track["path"]:
            if track["path"].stat().st_size != cursor * SECTOR:
                raise ValueError(f"File length does not match Track {i:02d}. "
                                 "Check the US CUE and the original BIN files.")
            cursor = 0
    if used < total:
        say("The CUE contains fewer pregap sectors than the US volume length suggests. "
            "The soundtrack timing may differ. Checking every track payload.")
    return tracks


def _copy_track(track: dict, output: Path, num: int) -> None:
    entry = track["entry"]
    sha = hashlib.sha256()
    with track["path"].open("rb") as src, output.open("xb") as dst:
        src.seek(track["offset"] * SECTOR)
        if track["stored"]:
            remaining = track["stored"] * SECTOR
            while remaining:
                data = src.read(min(1024 * 1024, remaining))
                if not data:
                    raise ValueError(f"Truncated pregap on Track {num:02d}.")
                dst.write(data)
                remaining -= len(data)
        elif track["gap"]:
            dst.write(bytes(SECTOR) * track["gap"])
        remaining = entry["bytes"]
        while remaining:
            data = src.read(min(1024 * 1024, remaining))
            if not data:
                raise ValueError(f"Track {num:02d} ended early.")
            sha.update(data)
            dst.write(data)
            remaining -= len(data)
    if sha.hexdigest() != entry["sha256"]:
        raise ValueError(f"Track {num:02d} SHA-256 mismatch. Select an unmodified US Teräs Käsi disc (SLUS-00562).")


def _extract(image: Path, output: Path, entry: dict) -> None:
    # data/disc-files-us.tsv lists these as contiguous Mode 2 Form 1 files.
    # The full data track was verified before trusting the manifest's LBAs.
    remaining = entry["bytes"]
    sha = hashlib.sha256()
    with image.open("rb") as src, output.open("xb") as dst:
        src.seek(entry["lba"] * SECTOR)
        while remaining:
            sector = src.read(SECTOR)
            if len(sector) != SECTOR or sector[15] != 2 or sector[18] & 0x20:
                raise ValueError(f"Expected a Mode 2 Form 1 sector for {output.name}.")
            block = sector[24:24 + min(2048, remaining)]
            sha.update(block)
            dst.write(block)
            remaining -= len(block)
    if sha.hexdigest() != entry["sha256"]:
        raise ValueError(f"{output.name} SHA-256 mismatch. Check your disc image.")


def stage_disc(source: Path, dest: Path, manifest: dict, say=print) -> Path:
    """Verify every track and stage a portable split CUE plus the verified executable."""
    try:
        dest = dest.resolve(strict=True)
        if not dest.is_dir() or any(dest.iterdir()):
            raise ValueError("The disc staging folder must be empty.")
        tracks = _layout(source.resolve(strict=True), manifest, say)
        with tempfile.TemporaryDirectory(dir=dest) as scratch:
            root = Path(scratch)
            lines = []
            for num, track in enumerate(tracks, 1):
                name = f"track{num:02d}.bin"
                say(f"Checking and copying Track {num:02d} of 17…")
                _copy_track(track, root / name, num)
                lines.append(f'FILE "{name}" BINARY')
                lines.append(f"  TRACK {num:02d} " + ("MODE2/2352" if num == 1 else "AUDIO"))
                if track["gap"]:
                    lines.append("    INDEX 00 00:00:00")
                lines.append(f"    INDEX 01 {_msf(track['gap'])}")
            say(f"Verifying {BOOT}…")
            _extract(root / "track01.bin", root / BOOT, manifest["boot"])
            cue = root / "disc.cue"
            cue.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
            for num in range(1, 18):
                name = f"track{num:02d}.bin"
                (root / name).rename(dest / name)
            (root / BOOT).rename(dest / BOOT)
            cue.rename(dest / cue.name)
        return dest / "disc.cue"
    except (OSError, RuntimeError) as error:
        raise ValueError(f"Cannot read the disc or write the staging folder. {error}") from error
