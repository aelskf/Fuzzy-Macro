"""Find the pollen bar row and its filled and empty colours in a capture.

Usage:
    python tools/find_pollen_bar.py pollen_card.png

The image can be a crop of the pollen card (295x40 logical pixels) or the full
Honey and Pollen capture (650x100 logical pixels). Retina captures are fine;
results are printed in card-local logical pixels (card is 295x40).
"""

import sys
from collections import Counter

from PIL import Image

REFERENCE_CAPTURE = (650, 100)
# (left, top, right, bottom) of the pollen card inside the reference capture.
POLLEN_CARD = (320, 0, 615, 40)
CARD_SIZE = (POLLEN_CARD[2] - POLLEN_CARD[0], POLLEN_CARD[3] - POLLEN_CARD[1])
BACKGROUND_TOLERANCE = 30
COLOUR_TOLERANCE = 30


def colour_diff(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def quantise(rgb, step=16):
    return tuple((c // step) * step for c in rgb)


def longest_run(pixels, background):
    """Return (start, end, length) of the longest run of non-background pixels."""
    best = (0, 0, 0)
    start = None
    for x, rgb in enumerate(pixels):
        if colour_diff(rgb, background) > BACKGROUND_TOLERANCE:
            if start is None:
                start = x
        elif start is not None:
            if x - start > best[2]:
                best = (start, x - 1, x - start)
            start = None
    if start is not None and len(pixels) - start > best[2]:
        best = (start, len(pixels) - 1, len(pixels) - start)
    return best


def load_card(path):
    image = Image.open(path)
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        flat = Image.new("RGB", image.size, (0, 0, 0))
        flat.paste(image, mask=image.split()[-1])
        image = flat
    else:
        image = image.convert("RGB")
    width, height = image.size
    if width > height * 4:
        # The full Honey and Pollen capture: crop the pollen card.
        scale_x = width / float(REFERENCE_CAPTURE[0])
        scale_y = height / float(REFERENCE_CAPTURE[1])
        box = (
            int(round(POLLEN_CARD[0] * scale_x)),
            int(round(POLLEN_CARD[1] * scale_y)),
            int(round(POLLEN_CARD[2] * scale_x)),
            int(round(POLLEN_CARD[3] * scale_y)),
        )
        image = image.crop(box)
    return image


def find_bar(image):
    width, height = image.size
    scale_x = width / float(CARD_SIZE[0])
    scale_y = height / float(CARD_SIZE[1])
    pixels = image.load()

    counts = Counter(quantise(pixels[x, y]) for y in range(height) for x in range(width))
    background = counts.most_common(1)[0][0]

    rows = []
    for y in range(height):
        start, end, length = longest_run([pixels[x, y] for x in range(width)], background)
        if length >= width * 0.4:
            rows.append((y, start, end, length))
    if not rows:
        raise SystemExit("No bar row found. Is this a capture of the pollen card?")

    rows.sort(key=lambda row: row[3], reverse=True)
    y, x_start, x_end, _length = rows[0]
    run = [pixels[x, y] for x in range(x_start, x_end + 1)]
    filled = run[min(2, len(run) - 1)]
    empty = run[max(0, len(run) - 3)]
    boundary = next((x for x, rgb in enumerate(run) if colour_diff(rgb, filled) > COLOUR_TOLERANCE), len(run))
    return {
        "rows": rows,
        "scale_x": scale_x,
        "scale_y": scale_y,
        "y": y / scale_y,
        "x_left": x_start / scale_x,
        "x_right": x_end / scale_x,
        "filled": filled,
        "empty": empty,
        "boundary": (x_start + boundary) / scale_x,
    }


def main(argv):
    if len(argv) != 2:
        raise SystemExit("Usage: python tools/find_pollen_bar.py <capture.png>")
    bar = find_bar(load_card(argv[1]))
    print("Bar rows (card y, x start, x end, run length in image pixels):")
    for row in sorted(bar["rows"]):
        print("  y=%.1f x=%.1f..%.1f length=%d" % (row[0] / bar["scale_y"], row[1] / bar["scale_x"],
                                                     row[2] / bar["scale_x"], row[3]))
    print()
    print("Card-local logical coordinates (card is 295x40, inset 6 px from each side):")
    print("  bar_y   = %.1f" % bar["y"])
    print("  x_left  = %.1f" % bar["x_left"])
    print("  x_right = %.1f" % bar["x_right"])
    print("  filled colour = %s" % (bar["filled"],))
    print("  empty colour  = %s" % (bar["empty"],))
    if colour_diff(bar["filled"], bar["empty"]) <= COLOUR_TOLERANCE:
        print("  Both ends have the same colour: the bar is full or empty in this capture.")
        print("  Take another capture at a different fill level to get both colours.")
    else:
        fill = (bar["boundary"] - bar["x_left"]) / (bar["x_right"] - bar["x_left"])
        print("  fill in this capture = %.1f%%" % (fill * 100.0))
    print()
    print("Inside the 650x100 reference capture, add 320 to the x values.")


if __name__ == "__main__":
    main(sys.argv)
