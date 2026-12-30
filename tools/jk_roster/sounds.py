"""The roster's sounds: Jedi Knight's recordings as they are, for the port to play beside the game's own.

sounds.bin has a table and 16-bit samples; src/roster_sounds.c plays them. A slot below 128 stands in for that
sound of the template's own bank, so the game's program calls for it as ever. The slots from 128 on belong to the
fighter's weapons and powers, which name their sounds in arms.bin by number.
"""
from __future__ import annotations

import struct

import numpy as np

from .audio import read_wav_mono_f32, voice_recordings
from .types import FighterSpec
from .sith import SithAssets

MAGIC, VERSION, OWN = b"OSND", 1, 128
FULL = 128                          # the volume of most of the game's own sounds
LOUDEST = 0.89                      # where the peaks are brought to, as Vespera's voice clips had it


def _samples(pcm: np.ndarray, rate: int, whole: bool = False) -> tuple[bytes, int]:
    loud = np.nonzero(np.abs(pcm) > 0.004)[0]
    if len(loud) and not whole:                         # silence at the ends only costs time
        pcm = pcm[max(0, int(loud[0]) - rate // 200):int(loud[-1]) + rate // 50]
    peak = float(np.abs(pcm).max()) if len(pcm) else 0.0
    if peak > 0:
        pcm = pcm * (LOUDEST / peak)
    return np.clip(np.rint(pcm * 32767), -32768, 32767).astype("<i2").tobytes(), rate


class Sounds:
    """What one fighter brings. `prefer` says which game's recording counts if both have one of that name."""

    def __init__(self, assets: SithAssets, prefer: str) -> None:
        self.assets, self.prefer = assets, prefer
        self.table: list[tuple[int, int, bytes, int, int]] = []     # slot, rate, samples, volume, how many in turn
        self._numbers: dict[str, int] = {}

    def _read(self, name: str) -> bytes | None:
        name = name.lower()
        return self.assets.read_wav(name if name.endswith(".wav") else name + ".wav", prefer=self.prefer)

    def _put(self, slot: int, found: list[bytes], volume: int, whole: bool = False) -> None:
        for i, data in enumerate(found):
            samples, rate = _samples(*read_wav_mono_f32(data), whole)
            self.table.append((slot, rate, samples, volume, len(found) - i))

    def voices(self, spec: FighterSpec) -> None:
        for slot in spec.voice_clips:
            takes = voice_recordings(self.assets, spec, slot)
            if not takes:
                continue
            self.table = [entry for entry in self.table if entry[0] != slot]
            for i, (pcm, rate) in enumerate(takes):
                samples, rate = _samples(pcm, rate)
                self.table.append((slot, rate, samples, FULL, len(takes) - i))

    def number(self, name: str, volume: int = FULL, whole: bool = False) -> int:
        """The number of a weapon's sound, -1 if the archives do not have it.

        `a|b` takes turns, `a/b` is b if there is no a, and `a:90` is quieter. One that goes round and round has to be
        `whole`, or its end does not fit its beginning.
        """
        if not name:
            return -1
        if name not in self._numbers:
            plain, _, loud = name.partition(":")
            found = [data for turn in plain.split("|")
                     if (data := next((d for d in map(self._read, turn.split("/")) if d is not None), None)) is not None]
            if not found:
                self._numbers[name] = -1
                return -1
            number = sum(1 for n in self._numbers.values() if n >= 0)
            self._put(OWN + number, found, int(loud) if loud else volume, whole)
            self._numbers[name] = number
        return self._numbers[name]

    def instead(self, slot: int, names: list[str], volume: int = FULL, turns: bool = False) -> bool:
        """Put a recording in place of a sound of the template's: the first there is, or all of them in turn."""
        found = [data for data in map(self._read, names) if data is not None]
        if not found:
            return False
        self.table = [entry for entry in self.table if entry[0] != slot]
        self._put(slot, found if turns else found[:1], volume)
        return True

    def write(self) -> bytes:
        at = 16 + 24 * len(self.table)
        rows, body = b"", b""
        for slot, rate, samples, volume, turns in self.table:
            rows += struct.pack("<6I", slot, rate, len(samples) // 2, volume, at + len(body), turns)
            body += samples
        return MAGIC + struct.pack("<3I", VERSION, at + len(body), len(self.table)) + rows + body
