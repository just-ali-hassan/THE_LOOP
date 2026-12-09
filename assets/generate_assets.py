"""Procedural offline asset generator for textures, sprites, and audio."""

from __future__ import annotations

import math
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config  # noqa: E402


def _ensure_dirs() -> None:
    for d in (
        config.TEXTURES_DIR,
        config.SPRITES_DIR,
        config.SOUNDS_DIR,
        config.MUSIC_DIR,
        config.FONTS_DIR,
        config.DATA_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)


def _add_noise(arr: np.ndarray, amount: float = 6.0, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, amount, size=arr.shape[:2])[..., None]
    out = np.clip(arr.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return out


def generate_wall_textures(size: int = config.WALL_TEXTURE_SIZE) -> None:
    """Generate clean 256x256 procedural wall and door textures."""
    s = size

    # 1. Concrete panel
    base = np.full((s, s, 3), (36, 48, 60), dtype=np.uint8)
    base = _add_noise(base, 5.5, seed=101)
    img = Image.fromarray(base, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(20, 28, 36), width=4)
    draw.line([s // 2, 0, s // 2, s], fill=(22, 30, 38), width=3)
    draw.line([0, s // 2, s, s // 2], fill=(24, 33, 42), width=2)
    draw.rectangle([16, s - 28, s - 16, s - 18], fill=(26, 36, 46))
    for rx in (18, s // 2 - 18, s // 2 + 18, s - 18):
        for ry in (18, s - 40):
            draw.ellipse([rx - 3, ry - 3, rx + 3, ry + 3], fill=(58, 76, 94))
    img.save(config.TEXTURES_DIR / "wall_concrete.png")

    # 2. Lab panel with cool blue light strip
    arr = np.full((s, s, 3), (44, 60, 76), dtype=np.uint8)
    arr = _add_noise(arr, 3.5, seed=102)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(20, 29, 38), width=4)
    draw.rectangle([12, 16, s - 12, s - 16], outline=(62, 84, 104), width=2)
    # Glowing cyan horizon band
    draw.rectangle([8, s // 2 - 8, s - 8, s // 2 + 8], fill=(26, 40, 54))
    draw.rectangle([16, s // 2 - 3, s - 16, s // 2 + 3], fill=(117, 185, 216))
    draw.rectangle([0, s - 18, s, s], fill=(22, 30, 40))
    img.save(config.TEXTURES_DIR / "wall_lab_panel.png")

    # 3. Storage ribbed wall with subtle amber caution stripe
    arr = np.full((s, s, 3), (38, 46, 54), dtype=np.uint8)
    arr = _add_noise(arr, 4.5, seed=103)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    for x in range(16, s, 32):
        draw.rectangle([x, 12, x + 12, s - 36], fill=(30, 38, 46), outline=(54, 66, 78))
    # Subtle warning stripe near bottom
    draw.rectangle([0, s - 32, s, s - 14], fill=(24, 30, 38))
    for x in range(-s, s, 28):
        draw.polygon([(x, s - 14), (x + 14, s - 14), (x + 24, s - 32), (x + 10, s - 32)], fill=(197, 139, 104))
    img.save(config.TEXTURES_DIR / "wall_storage.png")

    # 4. Observation wall (reinforced grid + cool inner frame)
    arr = np.full((s, s, 3), (28, 42, 56), dtype=np.uint8)
    arr = _add_noise(arr, 3.0, seed=104)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(16, 24, 32), width=6)
    draw.rectangle([22, 26, s - 22, s - 26], fill=(18, 32, 46), outline=(117, 185, 216), width=3)
    for gx in range(54, s - 22, 48):
        draw.line([gx, 28, gx, s - 28], fill=(42, 74, 96), width=2)
    for gy in range(64, s - 26, 48):
        draw.line([24, gy, s - 24, gy], fill=(42, 74, 96), width=2)
    img.save(config.TEXTURES_DIR / "wall_observation.png")

    # 5. Sliding Door (Unlocked)
    arr = np.full((s, s, 3), (50, 68, 84), dtype=np.uint8)
    arr = _add_noise(arr, 3.0, seed=105)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(18, 26, 34), width=8)
    draw.rectangle([16, 16, s - 16, s - 16], outline=(82, 108, 130), width=3)
    draw.line([s // 2, 16, s // 2, s - 16], fill=(16, 24, 32), width=6)
    # Cyan ready lights
    draw.rectangle([s // 2 - 26, 44, s // 2 - 12, s - 44], fill=(22, 34, 46), outline=(117, 185, 216), width=2)
    draw.rectangle([s // 2 + 12, 44, s // 2 + 26, s - 44], fill=(22, 34, 46), outline=(117, 185, 216), width=2)
    draw.rectangle([s // 2 - 22, s // 2 - 18, s // 2 - 16, s // 2 + 18], fill=(117, 185, 216))
    draw.rectangle([s // 2 + 16, s // 2 - 18, s // 2 + 22, s // 2 + 18], fill=(117, 185, 216))
    img.save(config.TEXTURES_DIR / "wall_door.png")

    # 6. Sliding Door (Locked)
    img_locked = img.copy()
    draw = ImageDraw.Draw(img_locked)
    draw.rectangle([s // 2 - 22, s // 2 - 18, s // 2 - 16, s // 2 + 18], fill=(197, 139, 104))
    draw.rectangle([s // 2 + 16, s // 2 - 18, s // 2 + 22, s // 2 + 18], fill=(197, 139, 104))
    draw.rectangle([42, s // 2 - 10, s - 42, s // 2 + 10], fill=(24, 28, 34), outline=(197, 139, 104), width=2)
    img_locked.save(config.TEXTURES_DIR / "wall_door_locked.png")

    # 7. Anomalous Mural / Continuum Diagram
    arr = np.full((s, s, 3), (26, 36, 48), dtype=np.uint8)
    arr = _add_noise(arr, 3.0, seed=107)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(16, 24, 32), width=6)
    cx, cy = s // 2, s // 2
    for r, col in [(88, (70, 110, 138)), (62, (117, 185, 216)), (36, (197, 139, 104))]:
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=3)
    draw.line([cx - 96, cy, cx + 96, cy], fill=(64, 96, 120), width=2)
    draw.line([cx, cy - 96, cx, cy + 96], fill=(64, 96, 120), width=2)
    img.save(config.TEXTURES_DIR / "wall_mural.png")

    # 8. Mirror / Distortion glass panel
    arr = np.full((s, s, 3), (30, 48, 66), dtype=np.uint8)
    arr = _add_noise(arr, 2.5, seed=108)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(18, 28, 38), width=6)
    draw.rectangle([18, 18, s - 18, s - 18], fill=(38, 62, 84), outline=(145, 205, 232), width=3)
    draw.line([36, s - 36, s - 36, 36], fill=(95, 155, 190), width=4)
    draw.line([64, s - 36, s - 36, 64], fill=(150, 210, 236), width=2)
    img.save(config.TEXTURES_DIR / "wall_mirror.png")

    # 9. Core Chamber conduit wall
    arr = np.full((s, s, 3), (18, 26, 36), dtype=np.uint8)
    arr = _add_noise(arr, 3.0, seed=109)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, s - 1, s - 1], outline=(12, 18, 26), width=6)
    for x in (48, s // 2, s - 48):
        draw.line([x, 12, x, s - 12], fill=(117, 185, 216), width=4)
    draw.rectangle([20, s // 2 - 14, s - 20, s // 2 + 14], fill=(24, 38, 52), outline=(197, 139, 104), width=2)
    img.save(config.TEXTURES_DIR / "wall_core.png")


def _new_sprite(size: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def generate_sprites(size: int = config.SPRITE_TEXTURE_SIZE) -> None:
    """Generate clean 256x256 RGBA billboard sprites."""
    s = size
    cx = s // 2

    # Note / Research Log
    img, d = _new_sprite(s)
    d.rectangle([cx - 42, 92, cx + 42, 196], fill=(34, 48, 62, 245), outline=(117, 185, 216, 255), width=3)
    d.rectangle([cx - 28, 108, cx + 28, 118], fill=(117, 185, 216, 230))
    for ly in range(132, 180, 14):
        d.line([cx - 28, ly, cx + 24, ly], fill=(228, 234, 240, 210), width=3)
    img.save(config.SPRITES_DIR / "sprite_note.png")

    # Keycard pickup
    img, d = _new_sprite(s)
    d.rounded_rectangle([cx - 46, 116, cx + 46, 174], radius=8, fill=(32, 46, 60, 250), outline=(117, 185, 216, 255), width=3)
    d.rectangle([cx - 42, 130, cx + 42, 142], fill=(117, 185, 216, 240))
    d.rectangle([cx - 32, 150, cx - 10, 164], fill=(197, 139, 104, 240))
    img.save(config.SPRITES_DIR / "sprite_keycard.png")

    # Switch pedestal (OFF and ON)
    for state, glow in [("off", (197, 139, 104, 255)), ("on", (117, 185, 216, 255))]:
        img, d = _new_sprite(s)
        d.rectangle([cx - 24, 128, cx + 24, 224], fill=(42, 54, 68, 255), outline=(20, 28, 36, 255), width=3)
        d.rectangle([cx - 34, 84, cx + 34, 136], fill=(30, 42, 54, 255), outline=(90, 112, 132, 255), width=3)
        d.ellipse([cx - 16, 94, cx + 16, 126], fill=glow)
        img.save(config.SPRITES_DIR / f"sprite_switch_{state}.png")

    # Memory Anchor (dormant vs attuned)
    for state, core_col, ring_col in [
        ("dormant", (82, 104, 124, 230), (60, 78, 96, 180)),
        ("attuned", (117, 185, 216, 255), (175, 230, 255, 230)),
    ]:
        img, d = _new_sprite(s)
        # Pedestal
        d.polygon([(cx - 36, 224), (cx + 36, 224), (cx + 22, 162), (cx - 22, 162)], fill=(34, 46, 58, 255), outline=(72, 92, 112, 255))
        # Floating diamond crystal
        d.polygon([(cx, 54), (cx + 38, 106), (cx, 154), (cx - 38, 106)], fill=core_col, outline=ring_col)
        d.ellipse([cx - 46, 94, cx + 46, 118], outline=ring_col, width=3)
        if state == "attuned":
            glow_layer = img.filter(ImageFilter.GaussianBlur(radius=6))
            img = Image.alpha_composite(glow_layer, img)
        img.save(config.SPRITES_DIR / f"sprite_memory_{state}.png")

    # Reset Console
    img, d = _new_sprite(s)
    d.rectangle([cx - 40, 130, cx + 40, 226], fill=(30, 42, 56, 255), outline=(74, 98, 120, 255), width=3)
    d.polygon([(cx - 48, 130), (cx + 48, 130), (cx + 38, 92), (cx - 38, 92)], fill=(22, 34, 46, 255), outline=(117, 185, 216, 255))
    d.arc([cx - 24, 46, cx + 24, 94], start=30, end=330, fill=(117, 185, 216, 255), width=5)
    d.polygon([(cx + 18, 52), (cx + 30, 62), (cx + 14, 68)], fill=(197, 139, 104, 255))
    img.save(config.SPRITES_DIR / "sprite_reset_console.png")

    # Pressure Plate Beacon (idle vs active)
    for state, col in [("idle", (197, 139, 104, 210)), ("active", (117, 185, 216, 255))]:
        img, d = _new_sprite(s)
        d.ellipse([cx - 64, 194, cx + 64, 232], fill=(28, 38, 48, 245), outline=col, width=5)
        d.ellipse([cx - 42, 202, cx + 42, 224], fill=col)
        d.line([cx - 36, 188, cx - 36, 204], fill=col, width=3)
        d.line([cx + 36, 188, cx + 36, 204], fill=col, width=3)
        img.save(config.SPRITES_DIR / f"sprite_plate_{state}.png")

    # Anomaly Clock
    for state, accent in [("normal", (117, 185, 216, 255)), ("drift", (197, 139, 104, 255))]:
        img, d = _new_sprite(s)
        d.rectangle([cx - 44, 62, cx + 44, 224], fill=(28, 40, 52, 255), outline=(72, 92, 112, 255), width=3)
        d.ellipse([cx - 34, 74, cx + 34, 142], fill=(16, 24, 32, 255), outline=accent, width=4)
        d.line([cx, 108, cx, 84], fill=accent, width=4)
        if state == "normal":
            d.line([cx, 108, cx + 18, 108], fill=accent, width=3)
        else:
            d.line([cx, 108, cx - 18, 96], fill=accent, width=3)
        img.save(config.SPRITES_DIR / f"sprite_clock_{state}.png")

    # Exit Conduit (locked vs open)
    for state, col in [("locked", (197, 139, 104, 220)), ("open", (117, 216, 188, 255))]:
        img, d = _new_sprite(s)
        d.rectangle([cx - 48, 42, cx + 48, 228], fill=(20, 30, 40, 235), outline=col, width=5)
        d.ellipse([cx - 28, 72, cx + 28, 178], outline=col, width=4)
        if state == "open":
            d.ellipse([cx - 20, 82, cx + 20, 168], fill=(117, 216, 188, 170))
        img.save(config.SPRITES_DIR / f"sprite_exit_{state}.png")

    # Ghost silhouette (translucent cool blue with scanlines)
    img, d = _new_sprite(s)
    # Head & torso silhouette
    d.ellipse([cx - 22, 46, cx + 22, 90], fill=(117, 185, 216, 165), outline=(210, 240, 255, 220), width=2)
    d.polygon(
        [(cx - 38, 100), (cx + 38, 100), (cx + 26, 216), (cx - 26, 216)],
        fill=(117, 185, 216, 140),
        outline=(190, 232, 252, 210),
    )
    # Scanlines for spectral clarity
    arr = np.array(img)
    arr[::4, :, 3] = (arr[::4, :, 3].astype(np.float32) * 0.45).astype(np.uint8)
    img = Image.fromarray(arr, "RGBA")
    glow = img.filter(ImageFilter.GaussianBlur(radius=4))
    img = Image.alpha_composite(glow, img)
    img.save(config.SPRITES_DIR / "sprite_ghost.png")

    # Collectible Prism / Core Stabilizer
    img, d = _new_sprite(s)
    d.polygon([(cx, 92), (cx + 32, 136), (cx, 180), (cx - 32, 136)], fill=(117, 185, 216, 235), outline=(228, 240, 248, 255))
    d.polygon([(cx, 106), (cx + 16, 136), (cx, 166), (cx - 16, 136)], fill=(197, 139, 104, 210))
    img.save(config.SPRITES_DIR / "sprite_prism.png")

    # Placement Pedestal (empty & filled)
    for filled in (False, True):
        img, d = _new_sprite(s)
        d.rectangle([cx - 34, 148, cx + 34, 224], fill=(34, 46, 58, 255), outline=(82, 104, 124, 255), width=3)
        d.rectangle([cx - 42, 134, cx + 42, 152], fill=(24, 34, 46, 255), outline=(117, 185, 216, 255), width=2)
        if filled:
            d.polygon([(cx, 72), (cx + 24, 106), (cx, 136), (cx - 24, 106)], fill=(117, 216, 188, 245), outline=(228, 245, 250, 255))
        img.save(config.SPRITES_DIR / ("sprite_pedestal_filled.png" if filled else "sprite_pedestal_empty.png"))

    # Ending Beacon Pillar
    img, d = _new_sprite(s)
    d.rectangle([cx - 36, 118, cx + 36, 226], fill=(24, 34, 46, 255), outline=(117, 185, 216, 255), width=3)
    d.ellipse([cx - 26, 54, cx + 26, 106], fill=(117, 185, 216, 200), outline=(228, 234, 240, 255), width=3)
    d.ellipse([cx - 12, 68, cx + 12, 92], fill=(197, 139, 104, 255))
    img.save(config.SPRITES_DIR / "sprite_ending_beacon.png")


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 22050) -> None:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def generate_audio(sample_rate: int = 22050) -> None:
    """Generate clean procedural offline SFX and ambient music WAV files."""
    # Footstep (short soft thud)
    t = np.linspace(0, 0.09, int(sample_rate * 0.09), endpoint=False)
    env = np.exp(-t * 42.0)
    step = (np.sin(2 * math.pi * 110 * t) * 0.6 + np.sin(2 * math.pi * 65 * t) * 0.4) * env * 0.35
    _write_wav(config.SOUNDS_DIR / "sfx_footstep.wav", step, sample_rate)

    # Interact click
    t = np.linspace(0, 0.08, int(sample_rate * 0.08), endpoint=False)
    click = np.sin(2 * math.pi * 780 * t) * np.exp(-t * 45.0) * 0.35
    _write_wav(config.SOUNDS_DIR / "sfx_interact.wav", click, sample_rate)

    # Door open chime
    t = np.linspace(0, 0.35, int(sample_rate * 0.35), endpoint=False)
    door = (np.sin(2 * math.pi * 240 * t) * 0.5 + np.sin(2 * math.pi * 360 * t) * 0.3) * np.exp(-t * 8.0) * 0.4
    _write_wav(config.SOUNDS_DIR / "sfx_door_open.wav", door, sample_rate)

    # Door locked buzz
    t = np.linspace(0, 0.22, int(sample_rate * 0.22), endpoint=False)
    locked = np.sin(2 * math.pi * 130 * t) * np.exp(-t * 14.0) * 0.4
    _write_wav(config.SOUNDS_DIR / "sfx_door_locked.wav", locked, sample_rate)

    # Clue discovered chime
    t = np.linspace(0, 0.45, int(sample_rate * 0.45), endpoint=False)
    f = np.where(t < 0.18, 523.25, 659.25)
    clue = np.sin(2 * math.pi * f * t) * np.exp(-t * 5.0) * 0.35
    _write_wav(config.SOUNDS_DIR / "sfx_clue.wav", clue, sample_rate)

    # Memory anchor attunement
    t = np.linspace(0, 0.75, int(sample_rate * 0.75), endpoint=False)
    mem = (
        np.sin(2 * math.pi * 392.0 * t) * 0.4
        + np.sin(2 * math.pi * 587.33 * t) * 0.35
        + np.sin(2 * math.pi * 783.99 * t) * 0.25
    ) * np.exp(-t * 3.5) * 0.4
    _write_wav(config.SOUNDS_DIR / "sfx_memory.wav", mem, sample_rate)

    # Reality reset sweep
    t = np.linspace(0, 1.1, int(sample_rate * 1.1), endpoint=False)
    freq = 160.0 + 380.0 * (t / 1.1) ** 2
    phase = 2 * math.pi * np.cumsum(freq) / sample_rate
    rst = np.sin(phase) * np.sin(math.pi * t / 1.1) * 0.45
    _write_wav(config.SOUNDS_DIR / "sfx_reset.wav", rst, sample_rate)

    # Puzzle solved
    t = np.linspace(0, 0.65, int(sample_rate * 0.65), endpoint=False)
    f = np.where(t < 0.16, 440.0, np.where(t < 0.32, 554.37, 659.25))
    puz = np.sin(2 * math.pi * f * t) * np.exp(-t * 4.0) * 0.4
    _write_wav(config.SOUNDS_DIR / "sfx_puzzle_solved.wav", puz, sample_rate)

    # Ambient drone loop (12 seconds, integer cycles for seamless loop)
    dur = 12.0
    t = np.linspace(0, dur, int(sample_rate * dur), endpoint=False)
    # Frequencies chosen as multiples of 1/12 Hz so loop ends at phase 0
    f1 = 65.0   # ~C2
    f2 = 97.5   # ~G2
    f3 = 146.25 # ~D3
    lfo = 0.75 + 0.25 * np.sin(2 * math.pi * (1.0 / 6.0) * t)
    drone = (
        np.sin(2 * math.pi * f1 * t) * 0.45
        + np.sin(2 * math.pi * f2 * t) * 0.30
        + np.sin(2 * math.pi * f3 * t) * 0.15
    ) * lfo * 0.22
    _write_wav(config.MUSIC_DIR / "music_ambient_loop.wav", drone, sample_rate)


def generate_all() -> None:
    """Generate all procedural textures, sprites, and audio."""
    _ensure_dirs()
    generate_wall_textures()
    generate_sprites()
    generate_audio()


if __name__ == "__main__":
    generate_all()
    print(f"Generated offline assets in {config.ASSETS_DIR}")
