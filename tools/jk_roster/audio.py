"""Clean-room WAV conditioning, Sony PSX SPU-ADPCM encoder, and OWSF v1 voice packer.

Apache-2.0 clean-room implementation targeting Python 3.10+ (requires NumPy).
Encodes user-extracted JKDF2 / MotS vocal WAV clips into PlayStation SPU 4-bit
ADPCM blocks (`16 bytes = 28 samples`) with exact one-shot framing and packs them
into OpenTerasKasi's `OWSF` v1 vocal-overlay container (`voice.bin`).
"""
from __future__ import annotations

import io
import struct
import wave
from typing import Sequence

import numpy as np

from .sith import SithAssets
from .types import FighterSpec

OWSF_MAGIC = b"OWSF"
OWSF_VERSION = 1
OWSF_MODE_OVERLAY = 1
TARGET_SAMPLE_RATE = 11025
DEFAULT_VOLUME = 128

# Standard PSX SPU-ADPCM 5-filter prediction coefficients (fixed-point / 64).
_ADPCM_FILTERS: tuple[tuple[int, int], ...] = (
    (0, 0),
    (60, 0),
    (115, -52),
    (98, -55),
    (122, -60),
)

_LEADIN_BLOCK = b"\x00" * 16
_TERMINATOR_BLOCK = b"\x00\x07" + b"\x77" * 14


def read_wav_mono_f32(data: bytes) -> tuple[np.ndarray, int]:
    """Decode an uncompressed PCM WAV byte buffer into mono float32 in [-1, 1]."""
    with wave.open(io.BytesIO(data), "rb") as wf:
        nch = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sampwidth == 1:
        pcm = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sampwidth == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        vals = (
            b[:, 0].astype(np.int32)
            | (b[:, 1].astype(np.int32) << 8)
            | (b[:, 2].astype(np.int32) << 16)
        )
        vals = np.where(vals >= 0x800000, vals - 0x1000000, vals)
        pcm = vals.astype(np.float32) / 8388608.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

    if nch > 1:
        pcm = pcm.reshape(-1, nch).mean(axis=1)
    return pcm.astype(np.float32), int(framerate)


def voice_recordings(assets: SithAssets, spec: FighterSpec, slot: int) -> list[tuple[np.ndarray, int]]:
    """Both the PCM bank and the small ADPCM overlay use the same actor.

    A take can be cut only when its entire time range exists. Treat missing
    or shorter recordings like a missing member and try the fallbacks.
    """
    found: list[tuple[np.ndarray, int]] = []
    for take in spec.voice_takes.get(slot, ()):
        data = assets.read_wav(take.member, prefer=spec.snd_game)
        if data is None:
            continue
        pcm, rate = read_wav_mono_f32(data)
        start, stop = take.start_ms * rate // 1000, take.end_ms * rate // 1000
        if not 0 <= start < stop <= len(pcm):
            continue
        cue = pcm[start:stop].copy()
        # These boundaries can be inside a sustained breath. Taper both
        # ends so neither the attack nor the release clicks.
        attack = min(len(cue) // 2, rate // 100)
        release = min(len(cue) // 2, rate * 70 // 1000)
        if attack and release:
            cue[:attack] *= np.linspace(0, 1, attack, dtype=np.float32)
            cue[-release:] *= np.linspace(1, 0, release, dtype=np.float32)
        if np.any(np.abs(cue) > 0.004):
            found.append((cue, rate))
    if found:
        return found
    for name in spec.voice_clips[slot]:
        data = assets.read_wav(name, prefer=spec.snd_game)
        if data is not None:
            return [read_wav_mono_f32(data)]
    return []


def resample_pcm(samples: np.ndarray, src_rate: int, dst_rate: int = TARGET_SAMPLE_RATE) -> np.ndarray:
    """Resample mono float32 audio from `src_rate` to `dst_rate` with light anti-aliasing."""
    if len(samples) == 0 or src_rate == dst_rate:
        return samples.astype(np.float32, copy=True)

    arr = samples.astype(np.float32, copy=False)
    # Apply a light 3-tap low-pass kernel before downsampling to suppress aliasing.
    if dst_rate < src_rate and len(arr) >= 3:
        arr = np.convolve(arr, np.array([0.25, 0.5, 0.25], dtype=np.float32), mode="same")

    dst_len = max(1, int(round(len(arr) * (dst_rate / float(src_rate)))))
    src_x = np.linspace(0.0, float(len(arr) - 1), num=len(arr), dtype=np.float64)
    dst_x = np.linspace(0.0, float(len(arr) - 1), num=dst_len, dtype=np.float64)
    return np.interp(dst_x, src_x, arr).astype(np.float32)


def condition_voice_pcm(
    samples: np.ndarray,
    sample_rate: int = TARGET_SAMPLE_RATE,
    *,
    max_seconds: float = 1.45,
    silence_thresh: float = 0.015,
    peak_target: float = 0.85,
) -> np.ndarray:
    """Trim silence, cap duration with smooth fade-out, peak-normalize, and convert to int16."""
    if len(samples) == 0:
        return np.zeros(56, dtype=np.int16)

    arr = samples.astype(np.float32, copy=True)
    # Remove any DC offset before trimming/encoding.
    arr -= float(np.mean(arr))

    peak = float(np.max(np.abs(arr)))
    if peak > 1e-5:
        active = np.flatnonzero(np.abs(arr) >= peak * silence_thresh)
        if len(active) > 0:
            pad_head = int(0.015 * sample_rate)
            pad_tail = int(0.030 * sample_rate)
            start = max(0, int(active[0]) - pad_head)
            end = min(len(arr), int(active[-1]) + 1 + pad_tail)
            arr = arr[start:end]

    max_samples = max(56, int(round(max_seconds * sample_rate)))
    if len(arr) > max_samples:
        arr = arr[:max_samples].copy()
        fade_len = min(int(0.025 * sample_rate), len(arr) // 4)
        if fade_len > 1:
            t = np.linspace(0.0, np.pi * 0.5, fade_len, dtype=np.float32)
            arr[-fade_len:] *= np.cos(t)

    peak = float(np.max(np.abs(arr)))
    if peak > 1e-5:
        arr *= peak_target / peak

    # Enforce >= 56 samples (2 ADPCM blocks) so lead/body/end flag layout matches retail.
    if len(arr) < 56:
        arr = np.pad(arr, (0, 56 - len(arr)), mode="constant")

    return np.clip(np.rint(arr * 32767.0), -32768, 32767).astype(np.int16)


def encode_psx_adpcm(pcm_i16: Sequence[int] | np.ndarray) -> bytes:
    """Encode 16-bit mono PCM into Sony PSX SPU-ADPCM with retail one-shot framing.

    Output block structure (every block is 16 bytes = 28 PCM samples):
      - Block 0:       16 zero bytes (lead-in clearing SPU filter state)
      - Block 1:       first audio block with flag `0x04` (loop start)
      - Blocks 2..N-3: audio body with flag `0x00`
      - Block N-2:     last audio block with flag `0x01` (end of sample)
      - Block N-1:     `00 07 77*14` mute terminator (`0x07` = end + loop + loop-start)
    """
    arr = np.asarray(pcm_i16, dtype=np.int16).ravel()
    if len(arr) < 56:
        arr = np.pad(arr, (0, 56 - len(arr)), mode="constant")
    rem = len(arr) % 28
    if rem:
        arr = np.pad(arr, (0, 28 - rem), mode="constant")

    num_blocks = len(arr) // 28
    out = bytearray((num_blocks + 2) * 16)
    out[0:16] = _LEADIN_BLOCK

    s1 = 0
    s2 = 0
    pcm_list = arr.tolist()

    for blk_idx in range(num_blocks):
        chunk = pcm_list[blk_idx * 28 : (blk_idx + 1) * 28]
        best_err = float("inf")
        best_filter = 0
        best_shift = 12
        best_nibbles: list[int] = [0] * 28
        best_s1 = s1
        best_s2 = s2

        for f_idx, (k0, k1) in enumerate(_ADPCM_FILTERS):
            # Estimate required shift from open-loop prediction peak.
            t1, t2 = s1, s2
            max_abs = 0
            for sample in chunk:
                pred = (t1 * k0 + t2 * k1) >> 6
                err = sample - pred
                ae = -err if err < 0 else err
                if ae > max_abs:
                    max_abs = ae
                t2, t1 = t1, sample

            # Smallest shift value (0..12) whose step = 1 << (12 - shift) covers max_abs in [-8..7].
            shift = 12
            while shift > 0 and (max_abs > (7 << (12 - shift))):
                shift -= 1

            # Evaluate candidate shifts around the open-loop estimate using exact closed-loop decode.
            cand_shifts = {shift}
            if shift > 0:
                cand_shifts.add(shift - 1)
            if shift < 12:
                cand_shifts.add(shift + 1)

            for sh in cand_shifts:
                c1, c2 = s1, s2
                step_shift = 12 - sh
                half = (1 << (step_shift - 1)) if step_shift > 0 else 0
                nibbles = [0] * 28
                sse = 0
                for j, sample in enumerate(chunk):
                    pred = (c1 * k0 + c2 * k1) >> 6
                    diff = sample - pred
                    if step_shift > 0:
                        q = (diff + half) >> step_shift if diff >= 0 else -((-diff + half) >> step_shift)
                    else:
                        q = diff
                    if q < -8:
                        q = -8
                    elif q > 7:
                        q = 7
                    nibbles[j] = q & 0x0F
                    recon = (q << step_shift) + pred
                    if recon < -32768:
                        recon = -32768
                    elif recon > 32767:
                        recon = 32767
                    d = sample - recon
                    sse += d * d
                    c2, c1 = c1, recon

                if sse < best_err:
                    best_err = sse
                    best_filter = f_idx
                    best_shift = sh
                    best_nibbles = nibbles
                    best_s1 = c1
                    best_s2 = c2

        s1, s2 = best_s1, best_s2
        flag = 0x04 if blk_idx == 0 else (0x01 if blk_idx == num_blocks - 1 else 0x00)
        off = (blk_idx + 1) * 16
        out[off] = ((best_filter & 0x0F) << 4) | (best_shift & 0x0F)
        out[off + 1] = flag
        for p in range(14):
            out[off + 2 + p] = (best_nibbles[p * 2] & 0x0F) | ((best_nibbles[p * 2 + 1] & 0x0F) << 4)

    out[(num_blocks + 1) * 16 : (num_blocks + 2) * 16] = _TERMINATOR_BLOCK
    return bytes(out)


def decode_psx_adpcm(adpcm: bytes) -> list[int]:
    """Decode a PSX SPU-ADPCM stream back to 16-bit signed PCM (for verification/tests)."""
    if len(adpcm) % 16 != 0:
        raise ValueError("PSX ADPCM length must be a multiple of 16 bytes")
    samples: list[int] = []
    s1 = 0
    s2 = 0
    num_blocks = len(adpcm) // 16
    for b in range(num_blocks):
        off = b * 16
        hdr = adpcm[off]
        flags = adpcm[off + 1]
        if flags == 0x07:
            break
        shift = min(12, hdr & 0x0F)
        f_idx = min(4, (hdr >> 4) & 0x0F)
        k0, k1 = _ADPCM_FILTERS[f_idx]
        step_shift = 12 - shift
        for p in range(14):
            byte = adpcm[off + 2 + p]
            for nib in (byte & 0x0F, (byte >> 4) & 0x0F):
                if nib >= 8:
                    nib -= 16
                pred = (s1 * k0 + s2 * k1) >> 6
                val = (nib << step_shift) + pred
                if val < -32768:
                    val = -32768
                elif val > 32767:
                    val = 32767
                samples.append(val)
                s2, s1 = s1, val
        if flags & 0x01:
            break
    return samples


def pack_owsf_v1(
    slots: Sequence[tuple[int, bytes, int, int]],
    *,
    mode: int = OWSF_MODE_OVERLAY,
) -> bytes:
    """Pack `(slot_id, adpcm_bytes, volume, sample_rate_hz)` entries into `OWSF` v1 format.

    Note: `sample_rate_hz` MUST be in Hz (e.g. `11025`), NOT SPU pitch (`0x0400`).
    """
    payload = bytearray()
    entry_rows = bytearray()
    for slot_id, blob, volume, sample_rate_hz in slots:
        if len(blob) % 16 != 0:
            raise ValueError(f"Slot {slot_id} ADPCM length {len(blob)} is not 16-byte aligned")
        offset = len(payload)
        payload.extend(blob)
        entry_rows.extend(
            struct.pack("<IIIII", slot_id, offset, len(blob), volume, sample_rate_hz)
        )
    header = struct.pack("<4sIIII", OWSF_MAGIC, OWSF_VERSION, mode, len(slots), len(payload))
    return bytes(header + entry_rows + payload)


def build_owsf_voice_bin(
    assets: SithAssets,
    spec: FighterSpec,
    budget_bytes: int,
) -> bytes:
    """Build a fighter's `voice.bin` (`OWSF` v1 vocal overlay) strictly within `budget_bytes`.

    Reads each slot `0..7` from `spec.voice_clips`, resamples to `11,025 Hz` mono,
    trims silence & normalizes, dynamically caps clip durations so the combined
    SPU-ADPCM payload fits `<= budget_bytes`, and emits `OWSF` v1 (`rate=11025 Hz`,
    `vol=128`, `mode=1` overlay).
    """
    if budget_bytes < 512:
        raise ValueError(f"Voice budget too small: {budget_bytes} B")

    raw_slots: list[tuple[int, np.ndarray]] = []
    for slot_id in sorted(spec.voice_clips.keys()):
        takes = voice_recordings(assets, spec, slot_id)
        if not takes:
            continue
        pcm_f32, sr = takes[0]
        pcm_11k = resample_pcm(pcm_f32, sr, TARGET_SAMPLE_RATE)
        raw_slots.append((slot_id, pcm_11k))

    if not raw_slots:
        return b""

    # Encode with generous default cap first, then tighten smoothly if total exceeds budget_bytes.
    # Leave a small 64-byte alignment cushion inside budget_bytes.
    usable_budget = (budget_bytes - 64) & ~15
    max_sec = 1.45
    encoded_slots: list[tuple[int, bytes, int, int]] = []
    for _attempt in range(8):
        encoded_slots = []
        total_adpcm = 0
        for slot_id, pcm_11k in raw_slots:
            # Give pain/attack slots slightly tighter cap than victory lines if tightening.
            slot_cap = max_sec if slot_id in (5, 6) else min(max_sec, 1.05)
            i16 = condition_voice_pcm(pcm_11k, TARGET_SAMPLE_RATE, max_seconds=slot_cap)
            blob = encode_psx_adpcm(i16)
            encoded_slots.append((slot_id, blob, DEFAULT_VOLUME, TARGET_SAMPLE_RATE))
            total_adpcm += len(blob)
        if total_adpcm <= usable_budget:
            break
        ratio = (usable_budget * 0.92) / float(max(1, total_adpcm))
        max_sec = max(0.28, max_sec * ratio)
    else:
        # Final hard clamp per slot if clips still exceed budget.
        per_slot_bytes = max(64, (usable_budget // len(raw_slots)) & ~15)
        max_blocks = max(2, (per_slot_bytes // 16) - 2)
        hard_sec = (max_blocks * 28) / float(TARGET_SAMPLE_RATE)
        encoded_slots = []
        for slot_id, pcm_11k in raw_slots:
            i16 = condition_voice_pcm(pcm_11k, TARGET_SAMPLE_RATE, max_seconds=hard_sec)
            blob = encode_psx_adpcm(i16[: max_blocks * 28])
            encoded_slots.append((slot_id, blob, DEFAULT_VOLUME, TARGET_SAMPLE_RATE))

    return pack_owsf_v1(encoded_slots, mode=OWSF_MODE_OVERLAY)
