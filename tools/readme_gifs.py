"""Makes the README's GIFs and stills in docs/img from the frames gui_test records.

    MDMI_README_FRAMES=<folder> build/cmake/gui_test.exe "MDMI Slot.clap" <folder>/gui
    python tools/readme_gifs.py <folder> docs/img

gui_test writes <scene>-NNN.bmp and frames.txt (scene, frame, mouse x, y, button). This draws the
mouse pointer on each frame and joins a scene's frames into one GIF. Needs Pillow.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

FRAME_MS = 85
SCENES = ["all", "tour", "fm", "psg", "dac", "drop", "undo", "bank", "rom", "export"]
# Stills: name -> (scene, frame).
STILLS = {"all": ("all", 40), "rom-tv": ("rom", 58), "rom-av": ("rom", 85)}
# Scenes kept at every second frame: the TV looks change every pixel each frame, so their GIF is big.
STEP = {"rom": 2}
ARROW = [(0, 0), (0, 15), (4, 11), (7, 18), (10, 17), (7, 10), (12, 10)]


def pointer(image, x, y, pressed):
    if x < 0:
        return image
    image = image.copy()
    draw = ImageDraw.Draw(image)
    if pressed:
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), outline=(238, 204, 102), width=2)
    draw.polygon([(x + dx, y + dy) for dx, dy in ARROW], fill=(255, 255, 255), outline=(0, 0, 0))
    return image


def main():
    frames_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = {}
    for line in (frames_dir / "frames.txt").read_text().split("\n"):
        if line.strip():
            scene, frame, x, y, pressed = line.split()
            scenes.setdefault(scene, []).append((int(frame), int(x), int(y), int(pressed) != 0))
    for scene in SCENES:
        images = []
        step = STEP.get(scene, 1)
        for frame, x, y, pressed in scenes[scene][::step]:
            image = Image.open(frames_dir / f"{scene}-{frame:03d}.bmp").convert("RGB")
            images.append(pointer(image, x, y, pressed))
        for name, (still_scene, index) in STILLS.items():
            if still_scene == scene:
                frame, _, _, _ = scenes[scene][index]
                Image.open(frames_dir / f"{scene}-{frame:03d}.bmp").convert("RGB").save(out_dir / f"{name}.png", optimize=True)
        paletted = [image.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for image in images]
        path = out_dir / f"{scene}.gif"
        paletted[0].save(path, save_all=True, append_images=paletted[1:], duration=FRAME_MS * step, loop=0, optimize=True, disposal=1)
        print(f"{path}: {len(images)} frames, {path.stat().st_size / 1e6:.2f} MB")


main()
