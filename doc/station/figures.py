#!/usr/bin/env python3

# lightning project, Copyright (c) 2026 Leonid Moiseichuk under MIT License

"""Draw the station proposal's pictures: doc/station/*.svg.

    python3 doc/station/figures.py    # writes the SVGs beside this file

The pictures are generated, not drawn, for the same reason the schematics in the
moisture project are: a drawing is a second copy of facts that live in the text,
and a generated one can be checked. Every label is measured with the real font
(Pillow and DejaVu Sans) and the script refuses to write a picture in which a
label overflows its box, two labels overlap, or a label leaves the canvas. The
receiver coverage curves and their worst-case numbers are computed here from
the rod geometry, the eight looks from the four boxes' axes, a box's faces from
its lean, the mast's core count from its cable list, and the thunder delays,
over kilometres and across the four microphones, from the speed of sound -- not
typed in.

Do not hand-edit the SVGs; the next run overwrites them.
"""

import math
from pathlib import Path

from PIL import ImageFont

HERE = Path(__file__).resolve().parent

FONT_FAMILY = "DejaVu Sans, Verdana, sans-serif"
REGULAR = "DejaVuSans.ttf"
BOLD = "DejaVuSans-Bold.ttf"

INK = "#1f2933"
MUTED = "#52606d"

# One palette per concern, the same in every picture: (fill, stroke).
STATION = ("#e3f0fb", "#2f6fae")
LIGHT = ("#fff6d6", "#b7791f")
SOUND = ("#e6f6ea", "#2f855a")
POWER = ("#fde8e1", "#c05621")
RADIO = ("#efe7fa", "#6b46c1")
TIME = ("#e0f4f4", "#2c7a7b")
HOUSE = ("#f2f4f6", "#7b8794")
PLAIN = ("#ffffff", "#7b8794")
# A box's slanted faces, a shade darker than its flat top, and its windows.
FACE = ("#f3dfa6", "#b7791f")
WINDOW = "#3e4c59"

_fonts = {}


def text_width(text, size, bold=False):
    """The rendered width of `text` in pixels, from the font file itself."""
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(BOLD if bold else REGULAR, size)
    return _fonts[key].getlength(text)


def escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Figure:
    def __init__(self, name, width, height):
        self.name = name
        self.width = width
        self.height = height
        self.parts = []
        # Every label's bounding box, for the overlap check at save time.
        self.labels = []

    # -- primitives -------------------------------------------------------

    def rect(self, x, y, w, h, palette, radius=8, dashed=False, stroke_width=1.6):
        fill, stroke = palette
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"{dash}/>'
        )

    def polygon(self, points, palette, stroke_width=1.6, dashed=False):
        fill, stroke = palette
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        coordinates = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        self.parts.append(
            f'<polygon points="{coordinates}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{stroke_width}" stroke-linejoin="round"{dash}/>'
        )

    def circle(self, x, y, r, palette, stroke_width=1.6, dashed=False):
        fill, stroke = palette
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        self.parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{stroke_width}"{dash}/>'
        )

    def text(self, x, y, text, size=12, bold=False, anchor="start", colour=INK, check=True, halo=False):
        width = text_width(text, size, bold)
        if anchor == "start":
            left = x
        elif anchor == "middle":
            left = x - width / 2
        else:
            left = x - width
        weight = ' font-weight="bold"' if bold else ""
        # paint-order draws the white stroke first, so it clears the lines
        # under the label without eating into the glyphs.
        outline = ' stroke="#ffffff" stroke-width="3" paint-order="stroke"' if halo else ""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}"{weight} text-anchor="{anchor}" '
            f'fill="{colour}"{outline}>{escape(text)}</text>'
        )
        # Baseline at y: the glyphs reach about 0.8 of the size above it and 0.25 below.
        box = (left, y - size * 0.8, left + width, y + size * 0.25, text)
        if check:
            self.labels.append(box)
        return box

    def line(self, points, colour=MUTED, width=1.6, dashed=False, arrow_end=False, arrow_start=False):
        coordinates = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.parts.append(
            f'<polyline points="{coordinates}" fill="none" stroke="{colour}" '
            f'stroke-width="{width}" stroke-linejoin="round"{dash}/>'
        )
        if arrow_end:
            self.arrowhead(points[-2], points[-1], colour)
        if arrow_start:
            self.arrowhead(points[1], points[0], colour)

    def arrowhead(self, start, end, colour):
        """A filled triangle at `end`, pointing away from `start`."""
        angle = math.atan2(end[1] - start[1], end[0] - start[0])
        length, half = 10, 4.5
        back = (end[0] - length * math.cos(angle), end[1] - length * math.sin(angle))
        left = (back[0] + half * math.sin(angle), back[1] - half * math.cos(angle))
        right = (back[0] - half * math.sin(angle), back[1] + half * math.cos(angle))
        coordinates = " ".join(f"{x:.1f},{y:.1f}" for x, y in (end, left, right))
        self.parts.append(f'<polygon points="{coordinates}" fill="{colour}"/>')

    def raw(self, svg):
        self.parts.append(svg)

    # -- composites -------------------------------------------------------

    def box(self, x, y, w, title, lines=(), palette=STATION, dashed=False, height=None):
        """A rounded box with a bold title and smaller lines under it.

        The height follows the number of lines unless given. Raises if any line
        is wider than the box, so a long label is caught here and not on the glass.
        """
        title_size, line_size, padding, pitch = 14, 12, 12, 18
        needed = 30 + pitch * len(lines) + 4
        if height is None:
            height = needed
        if height < needed:
            raise ValueError(f"{self.name}: box '{title}' needs {needed} px of height, has {height}")
        for text, size, bold in [(title, title_size, True)] + [(line, line_size, False) for line in lines]:
            room = w - 2 * padding
            if text_width(text, size, bold) > room:
                raise ValueError(
                    f"{self.name}: '{text}' is {text_width(text, size, bold):.0f} px in a {room:.0f} px box"
                )
        self.rect(x, y, w, height, palette, dashed=dashed)
        # Box text is fenced by the width check above, so it is kept out of the
        # overlap check, which is for free-standing labels.
        self.text(x + padding, y + 22, title, title_size, bold=True, colour=palette[1], check=False)
        for index, line in enumerate(lines):
            self.text(x + padding, y + 22 + pitch * (index + 1), line, line_size, check=False)
        return {
            "left": (x, y + height / 2),
            "right": (x + w, y + height / 2),
            "top": (x + w / 2, y),
            "bottom": (x + w / 2, y + height),
            "x": x,
            "y": y,
            "w": w,
            "h": height,
        }

    def callout(self, x, y, text, target, anchor="start", size=12, colour=INK):
        """A label with a thin leader from its near end to the thing it names."""
        left, top, right, bottom, _ = self.text(x, y, text, size, anchor=anchor, colour=colour)
        middle = (top + bottom) / 2
        start = (right + 4, middle) if anchor == "end" else (left - 4, middle)
        self.line([start, target], MUTED, width=1.0)
        self.circle(target[0], target[1], 2.2, (MUTED, MUTED), stroke_width=0)

    # -- output -----------------------------------------------------------

    def check(self):
        for left, top, right, bottom, text in self.labels:
            if left < 2 or top < 2 or right > self.width - 2 or bottom > self.height - 2:
                raise ValueError(f"{self.name}: '{text}' leaves the canvas")
        for index, first in enumerate(self.labels):
            for second in self.labels[index + 1:]:
                apart = first[2] <= second[0] or second[2] <= first[0] or first[3] <= second[1] or second[3] <= first[1]
                if not apart:
                    raise ValueError(f"{self.name}: '{first[4]}' overlaps '{second[4]}'")

    def save(self):
        self.check()
        header = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}" font-family="{FONT_FAMILY}">\n'
            f"<!-- Generated by doc/station/figures.py. Do not edit; the next run overwrites it. -->\n"
            f'<rect width="{self.width}" height="{self.height}" fill="#ffffff"/>\n'
        )
        path = HERE / f"{self.name}.svg"
        path.write_text(header + "\n".join(self.parts) + "\n</svg>\n")
        return path


# -- the receivers' geometry -------------------------------------------------


def rod_response(rod_degrees, bearing_degrees):
    """How much of a distant strike's field one ferrite rod reads, 0 to 1.

    A distant return stroke's magnetic field is horizontal and square to the
    bearing; the rod reads only the part along its own axis. A rod pointing
    straight at the strike therefore reads nothing: its null.
    """
    return abs(math.sin(math.radians(bearing_degrees - rod_degrees)))


def best_response(rods, bearing_degrees):
    return max(rod_response(rod, bearing_degrees) for rod in rods)


def decibels(amplitude):
    if amplitude <= 0:
        return -math.inf
    return 20 * math.log10(amplitude)


def coverage(rods):
    """(worst bearing in dB, share of the horizon 6 dB or more down), over a 0.1 degree sweep."""
    samples = [best_response(rods, step / 10) for step in range(3600)]
    worst = decibels(min(samples))
    six_down = sum(1 for sample in samples if decibels(sample) <= -6) / len(samples)
    return worst, six_down


ROD_SETS = [
    ("1 board", [0], "#9aa5b1", 2.0),
    ("2 boards", [0, 90], "#c05621", 2.0),
    ("4 boards", [0, 45, 90, 135], "#2f6fae", 3.0),
]


# -- the flash boxes' geometry -------------------------------------------------

# The four boxes face the cardinal points, each on its own PCA9548A channel: the
# receivers take channels 0-3, the boxes 4-7. Each box's two looks sit
# LOOK_OFFSET either side of its arm, so the four boxes give eight looks 45
# degrees apart.
BOXES = [("N", 0, 4), ("E", 90, 5), ("S", 180, 6), ("W", 270, 7)]
LOOK_OFFSET = 22.5
# Each face leans back this far from vertical, so its window looks this far up.
LOOK_TILT = 20.0
# Sizes in centimetres, all approx. in the text: the pad, the arms, one box.
PAD_SIDE, PAD_HEIGHT, ARM_LENGTH = 25.0, 10.0, 20.0
BOX_WIDTH, BOX_DEPTH, BOX_HEIGHT = 12.0, 10.0, 6.0
# The microphones' ports in a box's floor, in from its back: the MS3625's, then the MAX4466's.
MIC_PORTS = (1.8, 3.6)
COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
NUMBER_WORDS = {4: "four", 8: "eight"}


def looks():
    """Every look as (its box's name, 'A' or 'B', its bearing in degrees).

    Look A sits on the left of its box's arm, seen from the pad; look B on the right.
    """
    result = []
    for name, axis, _ in BOXES:
        result.append((name, "A", (axis - LOOK_OFFSET) % 360))
        result.append((name, "B", (axis + LOOK_OFFSET) % 360))
    return result


def compass_name(bearing):
    return COMPASS[round(bearing / 22.5) % 16]


def angular_distance(first, second):
    difference = abs(first - second) % 360
    return min(difference, 360 - difference)


def box_outlines():
    """One box in its own frame, in centimetres: x to the right of its arm, y outward from its back.

    Seen from above, the front is a shallow V: two faces, each square to its look,
    meeting on the box's axis. Each face leans back LOOK_TILT, so the flat top's
    front is the footprint's front pulled back by the lean. Returns the footprint,
    the flat top, how far out the side walls reach, and how far the lean pulls the
    top's front back along the axis.
    """
    half = BOX_WIDTH / 2
    shoulder = BOX_DEPTH - half * math.tan(math.radians(LOOK_OFFSET))
    lean = BOX_HEIGHT * math.tan(math.radians(LOOK_TILT))
    # Pulling a face in by `lean` along its own normal moves the V back by
    # lean / cos(LOOK_OFFSET) along the axis.
    setback = lean / math.cos(math.radians(LOOK_OFFSET))
    footprint = [(-half, 0.0), (half, 0.0), (half, shoulder), (0.0, BOX_DEPTH), (-half, shoulder)]
    top = [(-half, 0.0), (half, 0.0), (half, shoulder - setback), (0.0, BOX_DEPTH - setback), (-half, shoulder - setback)]
    return footprint, top, shoulder, setback


def window_centre(side):
    """A window's place in plan, in the box's frame: side -1 is look A's face, +1 look B's.

    The middle of its face: halfway between the side wall and the axis, halfway up the lean.
    """
    _, _, shoulder, setback = box_outlines()
    return side * BOX_WIDTH / 4, (shoulder + BOX_DEPTH) / 2 - setback / 2


# -- the mast's cables -----------------------------------------------------------

# Every core up the mast, cable by cable, in groups that share a source in the
# core box and a destination on the pad: (cores, from, to, spare). A spare is
# tied to its cable's ground at both ends.
MAST = [
    ("Quiet", [
        (["pad +", "pad GND"], "the pad's switch, cell 1", "the pad's 3.3 V regulator", False),
        (["rail +", "rail GND"], "the rail's switch, cell 2", "a PTC per lane, the lanes", False),
        (["IRQ 1", "IRQ 2", "IRQ 3", "IRQ 4"], "four GPIOs", "the four SEN0290s' IRQs", False),
        (["RESET"], "a GPIO", "the PCA9548A's RESET", False),
        (["spare"], "the pad's ground", "the pad's ground", True),
    ]),
    ("Bus", [
        (["SDA", "SCL", "GND"], "bus B; cell 2's gauge", "the PCA9548A, the pigtail", False),
        (["spare"], "that ground", "that ground", True),
    ]),
]
LANE_CORES = ["rail +", "GND", "SDA", "SCL"]
PIGTAIL_CORES = ["3.3 V", "GND", "SDA", "SCL"]


def mast_counts():
    """(cores up the mast, cores used): every spare is a core, and not a used one."""
    cores = sum(len(group[0]) for _, groups in MAST for group in groups)
    spares = sum(len(group[0]) for _, groups in MAST for group in groups if group[3])
    return cores, cores - spares


def core_colour(core):
    if core.endswith("+") or core == "3.3 V":
        return POWER[1]
    if core in ("GND", "spare") or core.endswith("GND"):
        return MUTED
    if core in ("TX", "RX", "PPS"):
        return TIME[1]
    return STATION[1]


# -- the speed of sound --------------------------------------------------------


def speed_of_sound(celsius):
    return 331.3 + 0.606 * celsius


# -- drawing helpers ---------------------------------------------------------------


def bolt(figure, x, y):
    """A lightning bolt centred on (x, y), about 44 px tall."""
    shape = [(0, -22), (-9, 2), (-1, 2), (-7, 22), (10, -4), (2, -4), (8, -22)]
    coordinates = " ".join(f"{x + dx:.1f},{y + dy:.1f}" for dx, dy in shape)
    figure.raw(f'<polygon points="{coordinates}" fill="#f6c343" stroke="{LIGHT[1]}" stroke-width="1.2"/>')


def window_mark(figure, x, y, length, angle_degrees):
    """A box's window seen from above: a dark slot along its face."""
    figure.raw(
        f'<rect x="{-length / 2:.1f}" y="-3" width="{length:.1f}" height="6" rx="2" fill="{WINDOW}" '
        f'transform="translate({x:.1f} {y:.1f}) rotate({angle_degrees:.1f})"/>'
    )


# -- the pictures ----------------------------------------------------------------


def overview():
    figure = Figure("overview", 1040, 570)
    figure.text(20, 30, "The station listens on the roof; the panel shows and logs", 16, bold=True)

    figure.rect(20, 50, 250, 500, HOUSE, radius=12, dashed=True)
    figure.text(36, 76, "House", 14, bold=True, colour=HOUSE[1])
    panel = figure.box(
        40, 245, 210, "Panel",
        ["XIAO ESP32-C3, 7.5\" e-paper", "screen, CSV log, console", "its SEN0290: indoor tests"],
        PLAIN,
    )

    figure.rect(300, 50, 720, 500, HOUSE, radius=12, dashed=True)
    figure.text(316, 76, "Roof: low, away from the ridge, white ASA boxes", 14, bold=True, colour=HOUSE[1])

    pad = figure.box(
        340, 90, 240, "The pad, 50 cm up",
        ["4 × SEN0290, rods 45° apart", "PCA9548A: a channel each", "the SHT45 just below it"], STATION
    )
    flash_boxes = figure.box(
        700, 84, 240, f"{len(BOXES)} flash boxes",
        ["ESP32-S3 Super Mini", "two looks: a BPW34 each", "a sky TEMT6000", "MAX4466, MS3625", "on all the time"],
        LIGHT,
    )
    core = figure.box(
        510, 245, 240, "FireBeetle 2 ESP32-P4",
        ["P4: receivers, boxes, time, log", "on-board C6: the radio", "64 GB card: the log, as files"],
        STATION,
    )
    time = figure.box(
        320, 405, 230, "Time and weather",
        ["GNSS, always on: the core box", "DS3231: the core box", "SHT45: under the pad"],
        TIME,
    )
    power = figure.box(
        590, 405, 410, "Power",
        [
            "solar panel on the core box → the chargers",
            "cell 1, four 18650s: the core",
            "cell 2, four 18650s: the boxes",
            "3.3 V regulator on the pad",
            "cell 1 straight into the FireBeetle's VCC",
        ],
        POWER,
    )

    # The boxes to the pad: a lane each, on a channel of the PCA9548A.
    lane_y = 128
    figure.line([(flash_boxes["x"], lane_y), (pad["x"] + pad["w"], lane_y)], LIGHT[1], arrow_end=True)
    figure.text(640, lane_y - 8, f"{len(BOXES)} lanes", 12, anchor="middle", colour=LIGHT[1])
    # The pad to the core: the mast's cables.
    cores, used = mast_counts()
    figure.line([(545, pad["y"] + pad["h"]), (545, core["y"])], STATION[1], arrow_end=True)
    figure.text(555, 226, f"up the mast: {cores} cores, {used} used", 12, colour=STATION[1])
    # The link to the panel.
    link_y = 305
    figure.line([(panel["x"] + panel["w"], link_y), (core["x"], link_y)], RADIO[1], width=2.4,
                arrow_end=True, arrow_start=True)
    figure.text(380, link_y - 9, "Wi-Fi or ESP-NOW", 12, bold=True, anchor="middle", colour=RADIO[1])
    figure.text(380, link_y + 20, "no wire to the house", 12, anchor="middle", colour=RADIO[1])
    # Time and power to the core, the switched rail to the boxes.
    core_bottom = core["y"] + core["h"]
    figure.line([(530, time["y"]), (530, core_bottom)], TIME[1], arrow_end=True)
    figure.text(538, 375, "UART + PPS, I2C A and B", 12, colour=TIME[1])
    figure.line([(720, power["y"]), (720, core_bottom)], POWER[1], arrow_end=True)
    figure.text(728, 375, "cell 1", 12, colour=POWER[1])
    figure.line([(910, power["y"]), (910, flash_boxes["y"] + flash_boxes["h"])], POWER[1], arrow_end=True)
    figure.text(918, 385, "switched rail", 12, colour=POWER[1])
    return figure.save()


def layout():
    figure = Figure("layout", 1000, 720)
    figure.text(20, 30, "The station from the south, roughly to scale: the noise below, the ears 50 cm up", 16,
                bold=True)
    scale = 5.0          # pixels per centimetre
    centre_x, roof_y = 500, 660
    # A magnetic near field falls as the cube of the distance: how much quieter the
    # FireBeetle is at 50 cm than beside the plate, at 10 cm.
    near, far = 0.10, 0.50
    quieter_db = 20 * math.log10((far / near) ** 3)

    # The roof, the core box on it, and the solar panel on the box's lid.
    figure.line([(30, roof_y), (970, roof_y)], MUTED, width=2)
    figure.text(40, 690, "the roof: keep the pad's top below the ridge line", 12, colour=MUTED)
    core_w, core_h = 30 * scale, 20 * scale
    core_top = roof_y - core_h
    figure.rect(centre_x - core_w / 2, core_top, core_w, core_h, STATION, radius=4)
    figure.text(centre_x, core_top + 30, "core box", 13, bold=True, anchor="middle", colour=STATION[1], check=False)
    panel_w, panel_top = 36 * scale, core_top - 12
    figure.rect(centre_x - panel_w / 2, panel_top, panel_w, 7, POWER, radius=2)
    for x in (centre_x - panel_w / 2 + 24, centre_x + panel_w / 2 - 24):
        figure.line([(x, panel_top + 7), (x, core_top)], POWER[1], width=1.6)
    figure.text(centre_x - panel_w / 2 - 10, panel_top + 8, "solar panel on the lid", 12, bold=True, anchor="end",
                colour=POWER[1])
    # The GNSS on the lid too, at the panel's end.
    figure.rect(centre_x + panel_w / 2 - 26, panel_top - 6, 22, 6, TIME, radius=1)
    figure.text(centre_x + panel_w / 2 + 6, panel_top + 2, "GNSS", 12, bold=True, colour=TIME[1])

    # The mast: a tube about 2 cm across, 50 cm from the panel to the pad.
    mast_top = panel_top - 50 * scale
    figure.rect(centre_x - scale, mast_top, 2 * scale, panel_top - mast_top, PLAIN, radius=2)
    figure.line([(530, panel_top), (530, mast_top)], MUTED, width=1.2, arrow_end=True, arrow_start=True)
    figure.text(540, 430, "50 cm", 12, bold=True)
    figure.text(540, 458, "a tube, 16 mm bore or more;", 12)
    figure.text(540, 475, "two sheathed cables inside", 12)

    # The pad.
    pad_w, pad_h = PAD_SIDE * scale, PAD_HEIGHT * scale
    pad_left, pad_top = centre_x - pad_w / 2, mast_top - pad_h
    figure.rect(pad_left, pad_top, pad_w, pad_h, STATION, radius=4)
    figure.text(centre_x, pad_top + 30, "the pad", 13, bold=True, anchor="middle", colour=STATION[1], check=False)

    # The SHT45's radiation shield on the mast, 10 cm under the pad, on its pigtail.
    shield_top = mast_top + 10 * scale
    for index in range(3):
        y = shield_top + index * 9
        figure.line([(centre_x - 62 + index * 4, y), (centre_x - 14 - index * 4, y)], INK, width=2.4)
    figure.line([(centre_x - 30, mast_top), (centre_x - 38, shield_top)], MUTED, width=1.2)
    figure.text(424, shield_top + 4, "SHT45 in a radiation shield,", 12, anchor="end")
    figure.text(424, shield_top + 20, "just under the pad, on a", 12, anchor="end")
    figure.text(424, shield_top + 36, "pigtail outside the tube", 12, anchor="end")

    # Two of the four arms, east and west, each with its box: seen from the side,
    # a box is a trapezoid whose front leans back LOOK_TILT.
    footprint, top, shoulder, setback = box_outlines()
    arm_y = pad_top + pad_h / 2
    for side in (-1, 1):
        inner = centre_x + side * pad_w / 2
        back = inner + side * ARM_LENGTH * scale
        figure.line([(inner, arm_y), (back, arm_y)], INK, width=3)

        def at(y_cm, z_cm):
            return back + side * y_cm * scale, arm_y + BOX_HEIGHT * scale / 2 - z_cm * scale

        figure.polygon([at(0, 0), at(BOX_DEPTH, 0), at(BOX_DEPTH - setback, BOX_HEIGHT), at(0, BOX_HEIGHT)], LIGHT,
                       stroke_width=1.4)
        # The near face, between the side wall's front edge and the apex.
        figure.polygon([at(shoulder, 0), at(BOX_DEPTH, 0), at(BOX_DEPTH - setback, BOX_HEIGHT),
                        at(shoulder - setback, BOX_HEIGHT)], FACE, stroke_width=1.0)
        window_x, window_y = at(window_centre(1)[1], BOX_HEIGHT / 2)
        figure.circle(window_x, window_y, 2.6, (WINDOW, WINDOW), stroke_width=0)
        rise = math.radians(LOOK_TILT)
        reach = 64
        figure.line([(window_x, window_y),
                     (window_x + side * reach * math.cos(rise), window_y - reach * math.sin(rise))],
                    LIGHT[1], arrow_end=True)
        # The sky window on the flat top; the microphones' ports in the floor.
        sky_x, sky_y = at(3.2, BOX_HEIGHT)
        figure.line([(sky_x, sky_y), (sky_x, sky_y - 34)], LIGHT[1], arrow_end=True)
        for y_cm in MIC_PORTS:
            port_x, port_y = at(y_cm, 0)
            figure.rect(port_x - 4, port_y, 8, 3, SOUND, radius=1, stroke_width=1.2)
        if side > 0:
            figure.text(window_x + reach * math.cos(rise) + 8, window_y - reach * math.sin(rise) + 4,
                        "two windows, 20° up", 12, colour=LIGHT[1])
            figure.text(sky_x + 8, sky_y - 26, "sky TEMT6000", 12, colour=LIGHT[1])
            figure.text(back - 12, arm_y + 34, "microphones underneath", 12, colour=SOUND[1])
    figure.text(560, 328, f"{NUMBER_WORDS[len(BOXES)]} arms, about {ARM_LENGTH:.0f} cm; 2 shown", 12)
    figure.text(560, 346, "a lane cable along each arm", 12)

    figure.box(20, 60, 300, "The pad",
               [f"{PAD_SIDE:.0f} cm square, {PAD_HEIGHT:.0f} cm tall (approx.)", "4 × SEN0290 on one plate",
                "PCA9548A, 3.3 V regulator", "a PTC per lane; nothing else"], STATION)
    figure.box(680, 60, 300, "A flash box on each arm",
               [f"{BOX_WIDTH:.0f} wide, {BOX_DEPTH:.0f} deep, {BOX_HEIGHT:.0f} cm tall (approx.)",
                f"its front leans back {LOOK_TILT:.0f}°",
                f"two windows, {LOOK_OFFSET}° either side",
                "TEMT6000 on top, microphones under"], LIGHT)
    figure.box(720, 370, 260, "Why this way",
               ["the FireBeetle: 50 cm from the plate",
                f"near field ∝ 1/r³: {quieter_db:.0f} dB under 10 cm",
                "the panel shades the cells",
                "no wire leaves the station"],
               PLAIN)
    figure.box(645, 530, 340, "Core box",
               ["FireBeetle 2, DS3231, SEN0253 on its base", "the GNSS on its lid, by the panel",
                "cell 1 and cell 2: four 18650s each", "CN3065s, MAX17043s, NTCs",
                "switches: the pad, the GNSS, the rail"], STATION)
    return figure.save()


def receivers():
    figure = Figure("receivers", 900, 560)
    figure.text(20, 30, "Four rods at 45° steps leave no blind bearing", 16, bold=True)

    # Left: the plate, top view, north up.
    figure.text(40, 62, "One plastic plate, top view", 13, bold=True, colour=STATION[1])
    figure.rect(40, 75, 360, 360, PLAIN, radius=14)
    centres = [(140, 175, 0), (300, 175, 45), (140, 335, 90), (300, 335, 135)]
    for x, y, rod in centres:
        # The board is drawn with its rod pointing north, then turned to its
        # bearing: SVG's rotate() turns clockwise on a y-down canvas, which is
        # the sense a compass bearing turns.
        figure.raw(
            f'<g transform="translate({x} {y}) rotate({rod})">'
            f'<rect x="-26" y="-34" width="52" height="68" rx="4" fill="{STATION[0]}" '
            f'stroke="{STATION[1]}" stroke-width="1.6"/>'
            f'<rect x="-5" y="-27" width="10" height="54" rx="3" fill="#3e4c59"/>'
            f"</g>"
        )
        figure.text(x, y + 62, f"rod {rod}°", 12, anchor="middle")
    # The spacing between two boards.
    figure.line([(140, 112), (300, 112)], MUTED, width=1.2, arrow_end=True, arrow_start=True)
    figure.text(220, 104, "10 cm or more", 12, anchor="middle", colour=MUTED)
    # North.
    figure.line([(375, 128), (375, 92)], INK, width=1.6, arrow_end=True)
    figure.text(375, 145, "N", 12, bold=True, anchor="middle")
    figure.text(40, 462, "Tune one board at a time: the self-test's 500 kHz", 12, colour=MUTED)
    figure.text(40, 480, "oscillation is heard by its neighbours.", 12, colour=MUTED)

    # Right: the best board's response by bearing, computed.
    centre_x, centre_y, radius, floor = 660, 255, 165, -24.0
    figure.text(470, 62, "Best board's response by bearing", 13, bold=True, colour=STATION[1])

    def to_point(bearing, level_db):
        level = max(level_db, floor)
        r = radius * (1 - level / floor)
        angle = math.radians(bearing)
        return centre_x + r * math.sin(angle), centre_y - r * math.cos(angle)

    for ring_db in (0, -6, -12, -18):
        r = radius * (1 - ring_db / floor)
        figure.raw(
            f'<circle cx="{centre_x}" cy="{centre_y}" r="{r:.1f}" fill="none" stroke="#cbd2d9" stroke-width="1"/>'
        )
        figure.text(centre_x + 4, centre_y - r + 13, f"{ring_db} dB", 10, colour=MUTED, check=False, halo=True)
    for bearing, label in ((0, "N"), (90, "E"), (180, "S"), (270, "W")):
        x, y = to_point(bearing, 0)
        dx, dy = math.sin(math.radians(bearing)) * 14, -math.cos(math.radians(bearing)) * 14
        figure.text(x + dx, y + dy + 4, label, 12, bold=True, anchor="middle")

    legend_y = 478
    for index, (label, rods, colour, width) in enumerate(ROD_SETS):
        points = [to_point(step, decibels(best_response(rods, step))) for step in range(0, 361)]
        coordinates = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        figure.raw(
            f'<polyline points="{coordinates}" fill="none" stroke="{colour}" stroke-width="{width}" '
            f'stroke-linejoin="round"/>'
        )
        worst, six_down = coverage(rods)
        if math.isinf(worst):
            summary = f"{label}: a null; {six_down * 100:.0f} % of the horizon 6 dB or more down"
        else:
            summary = f"{label}: worst bearing {worst:.1f} dB; {six_down * 100:.0f} % 6 dB or more down"
        y = legend_y + 22 * index
        figure.line([(470, y - 4), (500, y - 4)], colour, width=width)
        figure.text(508, y, summary, 12)
    return figure.save()


def boxes():
    figure = Figure("boxes", 780, 840)
    figure.text(20, 30, "Four flash boxes on the pad's arms: two looks each, eight looks 45° apart", 16, bold=True)
    centre_x, centre_y, scale = 390, 410, 5.0
    wedge_inner, wedge_outer, bolt_radius = 248, 304, 330
    footprint, top, _, _ = box_outlines()

    def at(bearing, r):
        angle = math.radians(bearing)
        return centre_x + r * math.sin(angle), centre_y - r * math.cos(angle)

    def box_point(axis, x_cm, y_cm):
        """A point of the box on the arm at `axis`, from the box's own frame."""
        angle = math.radians(axis)
        outward = (math.sin(angle), -math.cos(angle))
        right = (math.cos(angle), math.sin(angle))
        r = PAD_SIDE / 2 + ARM_LENGTH + y_cm
        return (centre_x + (outward[0] * r + right[0] * x_cm) * scale,
                centre_y + (outward[1] * r + right[1] * x_cm) * scale)

    # The eight looks' sectors, each 45° wide, shaded by box: a box's two looks share a shade.
    for name, letter, bearing in looks():
        start, end = bearing - 22.5, bearing + 22.5
        outer_start, outer_end = at(start, wedge_outer), at(end, wedge_outer)
        inner_start, inner_end = at(start, wedge_inner), at(end, wedge_inner)
        fill = LIGHT[0] if name in ("N", "S") else "#fdfaf0"
        figure.raw(
            f'<path d="M {inner_start[0]:.1f} {inner_start[1]:.1f} L {outer_start[0]:.1f} {outer_start[1]:.1f} '
            f'A {wedge_outer} {wedge_outer} 0 0 1 {outer_end[0]:.1f} {outer_end[1]:.1f} '
            f'L {inner_end[0]:.1f} {inner_end[1]:.1f} '
            f'A {wedge_inner} {wedge_inner} 0 0 0 {inner_start[0]:.1f} {inner_start[1]:.1f} Z" '
            f'fill="{fill}" stroke="#e2c27a" stroke-width="1"/>'
        )
        x, y = at(bearing, (wedge_inner + wedge_outer) / 2)
        figure.text(x, y + 5, compass_name(bearing), 13, bold=True, anchor="middle", colour=LIGHT[1])

    # The arms, each carrying its lane: a star, so a broken or wet cable costs one box.
    for name, axis, channel in BOXES:
        figure.line([at(axis, PAD_SIDE / 2 * scale), at(axis, (PAD_SIDE / 2 + ARM_LENGTH) * scale)], INK, width=3)

    half = PAD_SIDE / 2 * scale
    figure.rect(centre_x - half, centre_y - half, 2 * half, 2 * half, STATION, radius=6)
    figure.text(centre_x, centre_y - 26, "The pad", 14, bold=True, anchor="middle", colour=STATION[1], check=False)
    figure.text(centre_x, centre_y - 6, "SEN0290 plate", 12, anchor="middle", check=False)
    figure.text(centre_x, centre_y + 10, "PCA9548A, GNSS", 12, anchor="middle", check=False)
    figure.text(centre_x, centre_y + 26, "a PTC per lane", 12, anchor="middle", check=False)

    windows = {}
    for name, axis, channel in BOXES:
        figure.polygon([box_point(axis, x, y) for x, y in footprint], FACE, stroke_width=1.4)
        figure.polygon([box_point(axis, x, y) for x, y in top], LIGHT, stroke_width=1.0)
        sky = box_point(axis, 0, 3.2)
        figure.circle(sky[0], sky[1], 3.2, ("#ffffff", LIGHT[1]), stroke_width=1.2)
        for side, letter in ((-1, "A"), (1, "B")):
            x_cm, y_cm = window_centre(side)
            window = box_point(axis, x_cm, y_cm)
            windows[(name, letter)] = window
            figure.circle(window[0], window[1], 3.0, (WINDOW, WINDOW), stroke_width=0)
            look_bearing = axis + side * LOOK_OFFSET
            direction = (math.sin(math.radians(look_bearing)), -math.cos(math.radians(look_bearing)))
            figure.line([window, (window[0] + 30 * direction[0], window[1] + 30 * direction[1])], LIGHT[1],
                        width=1.4, arrow_end=True)

    # Each box's name and channel, beside its arm.
    middle = (PAD_SIDE / 2 + ARM_LENGTH / 2) * scale
    labels = {
        "N": (centre_x + 10, centre_y - middle + 4, "start"),
        "E": (centre_x + middle, centre_y + 22, "middle"),
        "S": (centre_x - 10, centre_y + middle + 4, "end"),
        "W": (centre_x - middle, centre_y - 12, "middle"),
    }
    for name, axis, channel in BOXES:
        x, y, anchor = labels[name]
        figure.text(x, y, f"box {name}, ch {channel}", 12, bold=True, anchor=anchor)

    # Two flashes: the two looks nearest each, the two brightest, give its bearing.
    flashes = []
    for flash_bearing in (10, 55):
        bolt_x, bolt_y = at(flash_bearing, bolt_radius)
        nearest = sorted(looks(), key=lambda look: angular_distance(look[2], flash_bearing))[:2]
        for name, letter, _ in nearest:
            figure.line([(bolt_x, bolt_y), windows[(name, letter)]], LIGHT[1], width=1.2, dashed=True)
        bolt(figure, bolt_x, bolt_y)
        owners = [name for name, _, _ in nearest]
        if owners[0] == owners[1]:
            flashes.append(f"at {flash_bearing}°, box {owners[0]} compares its own two looks")
        else:
            order = [name for name, _, _ in BOXES]
            first, second = sorted(owners, key=order.index)
            flashes.append(f"at {flash_bearing}°, the FireBeetle compares box {first}'s and box {second}'s")

    figure.line([(30, 748), (70, 748)], INK, width=3)
    figure.text(80, 753, "a lane, along an arm: 4 wires (rail +, GND, SDA, SCL), its own PCA9548A channel and PTC", 12)
    figure.text(30, 778, "Every box answers at 0x10: the channel is its place; each reports its own id.", 12)
    figure.text(30, 800, f"The two brightest looks give a flash's bearing: {flashes[0]};", 12)
    figure.text(30, 822, f"{flashes[1]}.", 12)
    return figure.save()


def flash_box():
    figure = Figure("flash_box", 1040, 640)
    figure.text(20, 30, "One flash box: where its sensors sit", 16, bold=True)
    footprint, top, shoulder, setback = box_outlines()
    scale = 22.0

    # -- From above: box N, its back on the arm, north up. --
    plan_x, plan_y = 300, 430

    def plan(x_cm, y_cm):
        return plan_x + x_cm * scale, plan_y - y_cm * scale

    figure.text(168, 74, "Box N from above", 13, bold=True, colour=LIGHT[1])
    figure.text(168, 92, f"about {BOX_WIDTH:.0f} × {BOX_DEPTH:.0f} × {BOX_HEIGHT:.0f} cm (approx.)", 12, colour=MUTED)
    figure.line([plan(0, -0.4), plan(0, -3.2)], INK, width=3)
    figure.polygon([plan(x, y) for x, y in footprint], FACE, stroke_width=1.6)
    figure.polygon([plan(x, y) for x, y in top], LIGHT, stroke_width=1.2)
    # Hidden inside, dashed: the light-tight walls, the two amplifiers, the board, the microphones' ports.
    wall_y = 4.8
    figure.line([plan(0, BOX_DEPTH - 0.3), plan(0, wall_y)], MUTED, width=1.4, dashed=True)
    figure.line([plan(-BOX_WIDTH / 2 + 0.3, wall_y), plan(BOX_WIDTH / 2 - 0.3, wall_y)], MUTED, width=1.4, dashed=True)
    amplifiers = []
    for side in (-1, 1):
        left, upper = plan(side * 3 - 1.2, 6.6)
        figure.rect(left, upper, 2.4 * scale, 1.2 * scale, ("none", MUTED), radius=2, dashed=True, stroke_width=1.2)
        amplifiers.append((left + 1.2 * scale, upper + 0.6 * scale))
    board_left, board_top = plan(2.8 - 0.9, 2.2 + 1.175)
    figure.rect(board_left, board_top, 1.8 * scale, 2.35 * scale, ("none", STATION[1]), radius=2, dashed=True,
                stroke_width=1.4)
    ports = [plan(-3.0, y_cm) for y_cm in MIC_PORTS]
    for x, y in ports:
        figure.circle(x, y, 9, ("none", SOUND[1]), stroke_width=1.4, dashed=True)
    sky_x, sky_y = plan(0, 3.2)
    figure.circle(sky_x, sky_y, 15, ("#ffffff", LIGHT[1]), stroke_width=1.6)
    gland_left, gland_top = plan(-0.8, 0.4)
    figure.rect(gland_left, gland_top, 1.6 * scale, 0.8 * scale, PLAIN, radius=2)
    # The two windows, each square to its look, and the looks themselves.
    plan_windows = {}
    for side, letter in ((-1, "A"), (1, "B")):
        x_cm, y_cm = window_centre(side)
        x, y = plan(x_cm, y_cm)
        plan_windows[letter] = (x, y)
        window_mark(figure, x, y, 30, side * LOOK_OFFSET)
        bearing = side * LOOK_OFFSET
        end = (x + 70 * math.sin(math.radians(bearing)), y - 70 * math.cos(math.radians(bearing)))
        figure.line([(x, y), end], LIGHT[1], arrow_end=True)
    figure.text(plan_windows["A"][0] - 32, 184, f"look A: {compass_name(-LOOK_OFFSET % 360)}", 12, bold=True,
                anchor="end", colour=LIGHT[1])
    figure.text(plan_windows["B"][0] + 32, 184, f"look B: {compass_name(LOOK_OFFSET)}", 12, bold=True,
                colour=LIGHT[1])
    figure.callout(150, 250, "window A: a BPW34", (plan_windows["A"][0] - 8, plan_windows["A"][1] - 4), anchor="end")
    figure.callout(150, 296, "its amplifier behind it", amplifiers[0], anchor="end")
    figure.callout(150, 330, "light-tight walls", plan(-4.6, wall_y), anchor="end")
    figure.callout(150, 380, "MAX4466, MS3625:", ports[1], anchor="end")
    figure.text(150, 396, "ports in the floor", 12, anchor="end")
    figure.callout(450, 250, "window B: a BPW34", (plan_windows["B"][0] + 8, plan_windows["B"][1] - 4))
    figure.callout(450, 326, "sky window: TEMT6000", (sky_x + 13, sky_y - 7))
    figure.callout(450, 384, "ESP32-S3 Super Mini", (board_left + 1.8 * scale, board_top + 20))
    figure.callout(450, 436, "lane gland, TVS array", (gland_left + 1.6 * scale + 2, gland_top + 8))
    figure.text(plan_x - 8, 488, "the arm", 12, anchor="end", colour=MUTED)

    # -- From the side: box N seen from the east, its front to the right. --
    side_x, side_y = 668, 420

    def side(y_cm, z_cm):
        return side_x + y_cm * scale, side_y - z_cm * scale

    figure.text(618, 74, "From the side", 13, bold=True, colour=LIGHT[1])
    figure.text(618, 92, f"each face leans back {LOOK_TILT:.0f}°, so it looks {LOOK_TILT:.0f}° up", 12, colour=MUTED)
    arm_z = BOX_HEIGHT / 2
    figure.line([side(-3.0, arm_z), side(-0.3, arm_z)], INK, width=3)
    figure.polygon([side(0, 0), side(BOX_DEPTH, 0), side(BOX_DEPTH - setback, BOX_HEIGHT), side(0, BOX_HEIGHT)], LIGHT,
                   stroke_width=1.6)
    figure.polygon([side(shoulder, 0), side(BOX_DEPTH, 0), side(BOX_DEPTH - setback, BOX_HEIGHT),
                    side(shoulder - setback, BOX_HEIGHT)], FACE, stroke_width=1.0)
    gland_left, gland_top = side(-0.3, arm_z + 0.4)
    figure.rect(gland_left, gland_top, 0.6 * scale, 0.8 * scale, PLAIN, radius=2)
    # Hidden inside: the wall, look B's amplifier, the board lying near the floor.
    figure.line([side(wall_y, 0.1), side(wall_y, BOX_HEIGHT - 0.1)], MUTED, width=1.4, dashed=True)
    left, upper = side(5.4, 4.2)
    figure.rect(left, upper, 1.2 * scale, 2.2 * scale, ("none", MUTED), radius=2, dashed=True, stroke_width=1.2)
    left, upper = side(1.0, 0.9)
    figure.rect(left, upper, 2.35 * scale, 0.3 * scale, ("none", STATION[1]), radius=1, dashed=True, stroke_width=1.4)
    # Window B and its look, 20° up.
    window_x, window_y = side(window_centre(1)[1], BOX_HEIGHT / 2)
    figure.raw(
        f'<ellipse cx="{window_x:.1f}" cy="{window_y:.1f}" rx="6" ry="13" fill="{WINDOW}" '
        f'transform="rotate({-math.degrees(math.atan2(setback, BOX_HEIGHT)):.1f} {window_x:.1f} {window_y:.1f})"/>'
    )
    rise = math.radians(LOOK_TILT)
    look_end = (window_x + 92 * math.cos(rise), window_y - 92 * math.sin(rise))
    figure.line([(window_x, window_y), look_end], LIGHT[1], arrow_end=True)
    figure.text(look_end[0] + 6, look_end[1] + 4, f"look B: {LOOK_TILT:.0f}° up", 12, bold=True, colour=LIGHT[1])
    # The sky window, a small dome on the flat top, and its look straight up.
    dome_x, dome_y = side(3.2, BOX_HEIGHT)
    figure.raw(
        f'<path d="M {dome_x - 15:.1f} {dome_y:.1f} A 15 7 0 0 1 {dome_x + 15:.1f} {dome_y:.1f} Z" '
        f'fill="#ffffff" stroke="{LIGHT[1]}" stroke-width="1.6"/>'
    )
    figure.line([(dome_x, dome_y - 8), (dome_x, dome_y - 66)], LIGHT[1], arrow_end=True)
    figure.text(dome_x + 10, dome_y - 50, "TEMT6000: the sky", 12, bold=True, colour=LIGHT[1])
    # The microphones' ports under the floor, behind a membrane; sound reaches them from below.
    for y_cm in MIC_PORTS:
        x, y = side(y_cm, 0)
        figure.rect(x - 10, y, 20, 6, SOUND, radius=2, stroke_width=1.2)
        figure.line([(x, y + 40), (x, y + 10)], SOUND[1], arrow_end=True)
    figure.text(side(MIC_PORTS[0], 0)[0] - 6, side_y + 58, "MS3625", 12, bold=True, anchor="end",
                colour=SOUND[1])
    figure.text(side(MIC_PORTS[1], 0)[0] + 6, side_y + 58, "MAX4466's electret", 12, bold=True,
                colour=SOUND[1])
    figure.text(side_x - 70, side_y + 80, "facing down, behind a membrane, foam, fur and mesh", 12, colour=SOUND[1])
    figure.callout(922, 404, "the wall", side(wall_y, 0.6))
    figure.callout(922, 384, "look B's amplifier", side(6.0, 2.0))
    figure.callout(646, 404, "Super Mini", side(1.0, 0.75), anchor="end")
    figure.text(side_x - 76, side(0, arm_z)[1] - 10, "the arm", 12, anchor="middle", colour=MUTED)

    figure.box(20, 520, 320, "Dark inside",
               ["the Super Mini's three LEDs come off", "walls keep each look to its window",
                "a dark test before it goes up"], PLAIN)
    figure.box(360, 520, 320, "Out of the rain",
               ["microphones face down", "a breathing vent and desiccant", "1 mm stainless mesh on every port"],
               PLAIN)
    figure.box(700, 520, 320, "At the board",
               ["the analog supply on its own wire", "the one GND pin: the star point",
                "the lane's TVS array at the gland"], PLAIN)
    return figure.save()


def box_signals():
    figure = Figure("box_signals", 1060, 800)
    figure.text(20, 30, "One flash box's signals: two looks, the sky, two microphones, on an ESP32-S3 Super Mini",
                16, bold=True)
    chip_x, chip_top, chip_bottom, chip_w = 820, 45, 640, 220
    figure.rect(chip_x, chip_top, chip_w, chip_bottom - chip_top, STATION, radius=10)
    figure.text(chip_x + 14, chip_top + 26, "ESP32-S3 Super Mini", 15, bold=True, colour=STATION[1], check=False)

    def port(y, label):
        if text_width(label, 12) > chip_w - 24:
            raise ValueError(f"port label '{label}' overflows the chip")
        figure.text(chip_x + 12, y + 4, label, 12, check=False)

    # The two looks: a photodiode, its transimpedance amplifier, AC coupling and a
    # peak detector. One dual op-amp per look is both amplifiers.
    gain_y = 170
    for look, row, peak_pin, ac_pin in (("A", 90, "GPIO1", "GPIO2"), ("B", 226, "GPIO5", "GPIO6")):
        top = row - 26
        photodiode = figure.box(30, top, 140, f"BPW34, look {look}", ["behind its window"], LIGHT)
        amplifier = figure.box(196, top, 204, "Transimpedance amp", ["its op-amp, half A; day, night"], LIGHT)
        coupling = figure.box(426, top, 130, "AC coupling", ["corner ~1 kHz"], LIGHT)
        peak = figure.box(586, top, 204, "Peak detector", ["its op-amp, half B; ~1 ms"], LIGHT)
        figure.line([photodiode["right"], amplifier["left"]], LIGHT[1], arrow_end=True)
        figure.line([amplifier["right"], coupling["left"]], LIGHT[1], arrow_end=True)
        figure.line([coupling["right"], peak["left"]], LIGHT[1], arrow_end=True)
        figure.line([peak["right"], (chip_x, row)], LIGHT[1], arrow_end=True)
        branch_x, branch_y = 571, row + 50
        figure.line([(branch_x, row), (branch_x, branch_y), (chip_x, branch_y)], LIGHT[1], arrow_end=True)
        figure.text(696, branch_y - 7, "later strokes, their shape", 12, anchor="middle", colour=LIGHT[1])
        port(row, f"{peak_pin}, ADC: look {look} peak")
        port(branch_y, f"{ac_pin}, ADC: look {look} AC")
    # One gain line for both looks: an analog switch per look changes its feedback resistor.
    figure.line([(chip_x, gain_y), (300, gain_y), (300, 116)], INK, width=1.4, arrow_end=True)
    figure.line([(300, gain_y), (300, 200)], INK, width=1.4, arrow_end=True)
    figure.text(560, gain_y - 7, "an analog switch per look: both gains", 12, anchor="middle", colour=INK)
    port(gain_y, "GPIO8: both looks' gain")

    temt = figure.box(30, 300, 250, "TEMT6000, on the top", ["phototransistor: the sky"], LIGHT)
    microphone = figure.box(30, 375, 250, "MAX4466 + electret", ["gain by trimmer, 25–125×"], SOUND)
    digital = figure.box(30, 450, 250, "MS3625", ["I2S, for close strikes"], SOUND)
    supply = figure.box(30, 525, 250, "Analog supply", ["its own wire, filtered"], POWER)
    for item, label, colour, pin in (
        (temt, "day or night: it sets both gains", LIGHT[1], "GPIO7, ADC: TEMT6000"),
        (microphone, "thunder: decimated to 1 kHz, 5–300 Hz", SOUND[1], "GPIO4, ADC: MAX4466"),
        (digital, "SD, WS, BCLK", SOUND[1], "GPIO11–13: I2S"),
    ):
        y = item["right"][1]
        figure.line([item["right"], (chip_x, y)], colour, arrow_end=True)
        figure.text(555, y - 7, label, 12, anchor="middle", colour=colour)
        port(y, pin)
    supply_y = supply["right"][1]
    figure.line([(chip_x, supply_y), supply["right"]], POWER[1], arrow_end=True)
    figure.text(555, supply_y - 7, "a ferrite or 10–100 Ω, tens of µF; the MAX4466 its own RC", 12,
                anchor="middle", colour=POWER[1])
    port(supply_y, "3V3 pin: the analog supply")
    port(590, "GPIO9, 10: I2C slave")
    port(615, "5V pin: the lane's rail in")

    # The lane leaves the bottom of the board.
    figure.line([(930, chip_bottom), (930, 668)], INK, width=3)
    figure.text(920, 676, "lane: rail + to the 5V pin, GND, SDA, SCL", 12, bold=True, anchor="end")

    figure.box(30, 696, 310, "Awake all the time",
               ["80 MHz; faster only if it must", "datasheet: 22–43 mA at 80 MHz",
                "ADC: 6 channels, 83 kS/s in all"],
               PLAIN)
    figure.box(355, 696, 330, "Reports, polled over I2C",
               ["flash: time, look, peak, rise, length", "thunder: onset, level, 3 bands", "about 12 and 16 bytes"],
               PLAIN)
    figure.box(700, 696, 340, "Lane and time",
               ["address 0x10 on every box", "time marks in two steps", "1.5 kΩ pull-ups here, to its own 3V3"],
               PLAIN)
    return figure.save()


def mast():
    cores, used = mast_counts()
    figure = Figure("mast", 1100, 540)
    figure.text(20, 30, f"Up the mast: {cores} cores in {len(MAST)} cables, {used} of them used", 16, bold=True)
    left_x, left_w, pad_x, pad_w = 20, 230, 650, 230
    sheath_left, sheath_right = 330, 570
    top, pitch, gap = 120, 18, 44
    figure.rect(left_x, 60, left_w, 400, STATION, radius=10)
    figure.text(left_x + 12, 84, "Core box", 14, bold=True, colour=STATION[1], check=False)
    figure.rect(pad_x, 60, pad_w, 400, STATION, radius=10)
    figure.text(pad_x + 12, 84, "The pad", 14, bold=True, colour=STATION[1], check=False)

    y = top
    for cable, groups in MAST:
        first = y
        count = sum(len(group[0]) for group in groups)
        figure.rect(sheath_left, first - 11, sheath_right - sheath_left, (count - 1) * pitch + 22, ("#f5f7fa", MUTED),
                    radius=10, stroke_width=1.2)
        figure.text(sheath_left + 4, first - 17, f"{cable}: {count} cores", 12, bold=True, colour=MUTED)
        for cores_in_group, source, destination, spare in groups:
            group_first = y
            for core in cores_in_group:
                figure.line([(left_x + left_w, y), (pad_x, y)], core_colour(core), width=1.8, dashed=spare)
                figure.text((sheath_left + sheath_right) / 2, y + 4, core, 12, anchor="middle", colour=INK, halo=True)
                y += pitch
            middle = (group_first + y - pitch) / 2
            figure.text(left_x + left_w - 10, middle + 4, source, 12, anchor="end")
            figure.text(pad_x + 10, middle + 4, destination, 12)
        y += gap

    # What the pad sends on: a lane to each box, and the pigtail down to the SHT45.
    out_x = pad_x + pad_w
    for index, (name, axis, channel) in enumerate(BOXES):
        bundle_y = 124 + index * 52
        for wire in range(len(LANE_CORES)):
            figure.line([(out_x, bundle_y + wire * 5), (out_x + 40, bundle_y + wire * 5)],
                        core_colour(LANE_CORES[wire]), width=1.4)
        figure.text(out_x + 48, bundle_y + 12, f"box {name}, channel {channel}", 12, bold=True)
    figure.text(out_x + 8, 340, f"each lane: {', '.join(LANE_CORES)}", 12)
    figure.text(out_x + 8, 358, "behind its PTC and its channel", 12)
    for wire in range(len(PIGTAIL_CORES)):
        figure.line([(out_x, 400 + wire * 5), (out_x + 40, 400 + wire * 5)], core_colour(PIGTAIL_CORES[wire]),
                    width=1.4)
    figure.text(out_x + 48, 412, "the pigtail", 12, bold=True)
    figure.text(out_x + 8, 438, f"{', '.join(PIGTAIL_CORES)}:", 12)
    figure.text(out_x + 8, 456, "the SHT45", 12)

    figure.text(20, 490,
                f"{cores} cores up the mast, {used} used; then {len(BOXES)} × {len(LANE_CORES)} along the arms and "
                f"{len(PIGTAIL_CORES)} down the pigtail. Dashed: a spare, tied to its cable's ground at both ends.", 12)
    figure.text(20, 512, "Only DC and static lines share the IRQs' jacket: SDA and SCL ride in a cable of their "
                "own. The GNSS sits in the core box.", 12)
    return figure.save()


def thunder_direction(celsius=25, azimuth=60, elevation=30):
    figure = Figure("thunder_direction", 1000, 470)
    speed = speed_of_sound(celsius)
    figure.text(20, 30, "Thunder's direction: the four boxes' microphones hear it in turn", 16, bold=True)
    # Each box's MS3625 sits on its axis, MIC_PORTS[0] in from the box's back.
    radius = (PAD_SIDE / 2 + ARM_LENGTH + MIC_PORTS[0]) / 100
    centre_x, centre_y, scale = 250, 265, 380.0          # pixels per metre
    half = PAD_SIDE / 200
    toward = (math.sin(math.radians(azimuth)), math.cos(math.radians(azimuth)))   # east, north

    def at(east, north):
        return centre_x + east * scale, centre_y - north * scale

    # The pad and its arms, faint: only the microphones matter here.
    left, top = at(-half, half)
    figure.rect(left, top, 2 * half * scale, 2 * half * scale, ("#f5f7fa", "#cbd2d9"), radius=4, stroke_width=1.2)
    figure.text(centre_x, centre_y + 5, "the pad", 12, anchor="middle", colour=MUTED, check=False)
    arrivals, places = {}, {}
    for name, axis, _ in BOXES:
        east, north = radius * math.sin(math.radians(axis)), radius * math.cos(math.radians(axis))
        figure.line([at(half * math.sin(math.radians(axis)), half * math.cos(math.radians(axis))), at(east, north)],
                    "#cbd2d9", width=2)
        places[name] = at(east, north)
        # A plane wave from (azimuth, elevation) reaches a microphone earlier the
        # further it sits toward the source: its distance along the source's
        # horizontal direction, times the cosine of the elevation, over the speed of sound.
        arrivals[name] = -(east * toward[0] + north * toward[1]) * math.cos(math.radians(elevation)) / speed
    first = min(arrivals.values())

    # The wavefronts, square to the direction the sound travels, and that direction.
    along = (toward[0], -toward[1])           # toward the source, on the page
    across = (toward[1], toward[0])
    for distance in (170, 200, 230):
        middle = (centre_x + along[0] * distance, centre_y + along[1] * distance)
        figure.line([(middle[0] - across[0] * 70, middle[1] - across[1] * 70),
                     (middle[0] + across[0] * 70, middle[1] + across[1] * 70)], SOUND[1], width=1.6, dashed=True)
    start = (centre_x + along[0] * 262, centre_y + along[1] * 262)
    end = (centre_x + along[0] * 150, centre_y + along[1] * 150)
    figure.line([start, end], SOUND[1], width=2.2, arrow_end=True)
    figure.text(start[0] + 23, start[1] - 24, f"from {azimuth}°, {elevation}° up", 12, bold=True, anchor="middle",
                colour=SOUND[1], halo=True)

    offsets = {"N": (0, -18, "middle"), "E": (16, 4, "start"), "S": (0, 30, "middle"), "W": (-16, 4, "end")}
    for name, axis, _ in BOXES:
        x, y = places[name]
        figure.circle(x, y, 6, (SOUND[0], SOUND[1]), stroke_width=1.8)
        delay = arrivals[name] - first
        label = f"{name}: first" if delay == 0 else f"{name}: +{delay * 1000:.2f} ms"
        dx, dy, anchor = offsets[name]
        figure.text(x + dx, y + dy, label, 12, bold=True, anchor=anchor, colour=SOUND[1])

    span = 2 * radius
    close, distant = 20e-6, 0.3e-3

    def error_degrees(seconds):
        return math.degrees(speed * seconds / span)

    figure.box(560, 64, 420, "What the delays give",
               [f"across {span * 100:.0f} cm, at most {span / speed * 1000:.1f} ms apart",
                f"{close * 1e6:.0f} µs of timing error: about {error_degrees(close):.1f}°",
                f"{distant * 1e3:.1f} ms of timing error: about {error_degrees(distant):.0f}°",
                "the bearing, and the elevation, since it comes from above",
                "with the flash-to-bang distance: a point in 3D"], PLAIN)
    figure.box(560, 250, 420, "How it is measured",
               ["each box keeps its MS3625's 16 kHz samples,", "stamped in station time to tens of µs;",
                "at an onset the FireBeetle takes 0.1 s from each,", "about 3 KB, and cross-correlates them"], PLAIN)
    figure.text(20, 448, f"Delays computed for a plane wave from {azimuth}° and {elevation}° up, at {celsius} °C. "
                "A close strike's crack times to tens of µs; a distant rumble only to tenths of a millisecond.", 12)
    return figure.save()


def power():
    figure = Figure("power", 1060, 540)
    figure.text(20, 30, "Power: one panel, two packs, and no switching converter of its own", 16, bold=True)

    solar = figure.box(20, 115, 150, "Solar panel", ["5–6 V", "on the core box's lid"], POWER, height=70)
    rows = []
    chargers = {2: ("2 × CN3065", ["in parallel: 2 A", "IN and BAT only"]),
                1: ("CN3065", ["linear charger", "IN and BAT only"])}
    for number, top, role, bus in ((2, 60, "the rail", "B"), (1, 170, "the core", "A")):
        thermostat = figure.box(215, top, 190, f"Thermostat {number}", ["KSD9700, 45 °C, NC", f"taped to cell {number}"],
                                POWER, height=70)
        title, lines = chargers[number]
        charger = figure.box(440, top, 170, title, lines, POWER, height=70)
        cell = figure.box(645, top, 190, f"Cell {number}: 4 × 18650", [f"{role}: 30–44 Wh", f"NTC; MAX17043, bus {bus}"],
                          POWER, height=70)
        figure.line([thermostat["right"], charger["left"]], POWER[1], arrow_end=True)
        figure.line([charger["right"], cell["left"]], POWER[1], arrow_end=True)
        rows.append((thermostat, cell))
    # The panel feeds both chargers, each through its own thermostat.
    figure.line([solar["right"], (192, 150)], POWER[1])
    figure.line([(192, 95), (192, 205)], POWER[1])
    figure.line([(192, 95), rows[0][0]["left"]], POWER[1], arrow_end=True)
    figure.line([(192, 205), rows[1][0]["left"]], POWER[1], arrow_end=True)
    figure.text(20, 268, "each thermostat opens above 45 °C and closes near 35 °C: it works if the firmware hangs",
                12, colour=POWER[1])

    # Cell 2, on top, feeds the switched rail down the right; cell 1 feeds the core
    # and the pad from below. The two lines never cross.
    core_bus_y = 300
    core_cell = rows[1][1]
    figure.line([core_cell["bottom"], (core_cell["bottom"][0], core_bus_y), (445, core_bus_y)], POWER[1], width=2.4)
    figure.line([rows[0][1]["right"], (955, 95), (955, 330)], POWER[1], width=2.4, arrow_end=True)
    regulator = figure.box(340, 330, 210, "3.3 V regulator", ["on the pad, behind", "a switch: off at reset"], POWER)
    boost = figure.box(580, 330, 220, "Straight from cell 1", ["into the FireBeetle's VCC", "a 5 V boost in reserve"], POWER)
    switch = figure.box(870, 330, 170, "Switched rail", ["AO3401A + AO3400", "on all the time"], POWER)
    for x in (445, 690):
        figure.line([(x, core_bus_y), (x, 330)], POWER[1], arrow_end=True)
    loads = figure.box(340, 440, 210, "The pad", ["SEN0290s, SHT45, PCA9548A,", "bus B's pull-ups"], STATION)
    beetle = figure.box(580, 440, 220, "FireBeetle 2", ["3.3 V: GNSS, DS3231, SEN0253"], STATION)
    nodes = figure.box(870, 440, 170, f"{len(BOXES)} flash boxes", ["a PTC on each lane"], LIGHT)
    figure.line([(445, 330 + regulator["h"]), (445, loads["y"])], POWER[1], arrow_end=True)
    figure.line([(690, 330 + boost["h"]), (690, beetle["y"])], POWER[1], arrow_end=True)
    figure.line([(955, 330 + switch["h"]), (955, nodes["y"])], POWER[1], arrow_end=True)

    figure.box(20, 330, 290, "Why not a 150 kHz module",
               ["3rd harmonic at 450 kHz", "a cheap oscillator drifts", "pulse skipping at light load",
                "drops into the AS3935's band"],
               PLAIN)
    return figure.save()


def lane():
    figure = Figure("lane", 960, 450)
    figure.text(20, 30, f"The switched rail: the {NUMBER_WORDS[len(BOXES)]} lanes, off at reset, then on all the time",
                16, bold=True)
    pull_up, series, miller = 100e3, 10e3, 220e-9
    # Assumptions for the switch-on estimate, marked approx. in the text: the
    # AO3401A's gate sits about 1.2 V below its source while the rail rises (its
    # Miller plateau at a small load), and each box puts about 10 µF on the rail.
    plateau, lane_capacitance, cell_high = 1.2, len(BOXES) * 10e-6, 4.2

    def resistor(x, top, bottom, label, label_side):
        figure.rect(x - 13, top, 26, bottom - top, PLAIN, radius=3)
        if label_side == "left":
            figure.text(x - 20, (top + bottom) / 2 + 4, label, 12, anchor="end")
        else:
            figure.text(x + 20, (top + bottom) / 2 + 4, label, 12)

    def ground(x, y):
        figure.line([(x - 18, y), (x + 18, y)], INK, width=2)
        figure.line([(x - 10, y + 6), (x + 10, y + 6)], INK, width=2)

    # Cell 2, the P-channel switch on the high side, then up the mast.
    figure.text(40, 85, "cell 2 +", 13, bold=True)
    figure.line([(108, 80), (420, 80)], INK, width=2)
    figure.box(420, 52, 140, "AO3401A", ["P-channel"], POWER, height=56)
    figure.text(414, 74, "S", 11, bold=True, anchor="end")
    figure.text(566, 74, "D", 11, bold=True)
    figure.text(498, 124, "G", 11, bold=True)
    figure.line([(560, 80), (920, 80)], INK, width=2, arrow_end=True)
    figure.text(800, 70, "switched rail, up the mast", 12, anchor="middle")
    figure.text(800, 100, f"to {len(BOXES)} lanes, a PTC on each", 11, anchor="middle", colour=MUTED)

    # The gate: 100 kΩ to the cell holds it off; 10 kΩ in series from the driver
    # pulls it on; 220 nF from gate to drain slows the rail's rise (a Miller soft start).
    gate_y = 190
    figure.line([(490, 108), (490, gate_y)], INK, width=1.6)
    figure.line([(300, 80), (300, 105)], INK, width=1.6)
    resistor(300, 105, 165, "100 kΩ", "left")
    figure.line([(300, 165), (300, gate_y), (490, gate_y)], INK, width=1.6)
    figure.line([(600, 80), (600, 122)], INK, width=1.6)
    figure.line([(584, 122), (616, 122)], INK, width=2.4)
    figure.line([(584, 132), (616, 132)], INK, width=2.4)
    figure.line([(600, 132), (600, gate_y), (490, gate_y)], INK, width=1.6)
    figure.text(624, 132, "220 nF", 12)
    for x in (300, 490, 600):
        figure.raw(f'<circle cx="{x}" cy="{gate_y}" r="3.5" fill="{INK}"/>')
    figure.raw(f'<circle cx="600" cy="80" r="3.5" fill="{INK}"/>')
    figure.line([(490, gate_y), (490, 210)], INK, width=1.6)
    resistor(490, 210, 262, "10 kΩ", "right")
    figure.line([(490, 262), (490, 285)], INK, width=1.6)

    # The driver: an N-channel the FireBeetle's 3.3 V pin can switch fully.
    figure.box(420, 285, 140, "AO3400", ["N-channel"], POWER, height=56)
    figure.text(498, 281, "D", 11, bold=True)
    figure.text(498, 358, "S", 11, bold=True)
    figure.text(414, 309, "G", 11, bold=True, anchor="end")
    figure.line([(490, 341), (490, 372)], INK, width=1.6)
    ground(490, 372)
    figure.line([(110, 313), (420, 313)], INK, width=1.6, arrow_end=True)
    figure.text(110, 303, "FireBeetle pin: high = rail on", 12)
    figure.raw(f'<circle cx="250" cy="313" r="3.5" fill="{INK}"/>')
    figure.line([(250, 313), (250, 325)], INK, width=1.6)
    resistor(250, 325, 372, "100 kΩ", "left")
    figure.line([(250, 372), (250, 386)], INK, width=1.6)
    ground(250, 386)

    on_fraction = pull_up / (pull_up + series)
    gate_current = (cell_high - plateau) / series - plateau / pull_up
    slew = gate_current / miller
    inrush = lane_capacitance * slew
    figure.box(640, 160, 300, "What it does",
               [
                   "at boot: 100 kΩ holds the AO3400 off",
                   f"gate when on: −{3.0 * on_fraction:.1f} to −{4.2 * on_fraction:.1f} V",
                   "AO3401A: specified down to −2.5 V",
                   f"rail rises ~{slew / 1000:.1f} V/ms: ~{inrush * 1000:.0f} mA into {lane_capacitance * 1e6:.0f} µF",
                   "power the rail, then the channels",
                   "cut: the channels first, then power",
                   "never a box's USB on a lane",
               ],
               PLAIN)
    return figure.save()


def timing(celsius=25):
    figure = Figure("timing", 1000, 380)
    speed = speed_of_sound(celsius)
    seconds_per_km = 1000 / speed
    figure.text(20, 30, f"A flash opens a 60 s window; thunder arrives {seconds_per_km:.2f} s per km later", 16,
                bold=True)
    left, right, axis_y, span = 90, 950, 230, 60.0

    def x_of(seconds):
        return left + (right - left) * seconds / span

    # PPS marks: one a second; each box is given station time over its lane.
    for second in range(0, 61):
        figure.line([(x_of(second), 92), (x_of(second), 102)], TIME[1], width=1.2)
    figure.text(left, 82, "Station time: the GNSS's PPS, on all the time; the DS3231's 1 Hz without a fix; each box "
                "gets it in two steps", 12, colour=TIME[1])

    figure.line([(left, axis_y), (right, axis_y)], INK, width=1.6, arrow_end=True)
    for second in range(0, 61, 10):
        figure.line([(x_of(second), axis_y), (x_of(second), axis_y + 6)], INK, width=1.2)
        figure.text(x_of(second), axis_y + 22, f"{second} s", 12, anchor="middle")

    # The flash, at zero.
    figure.line([(x_of(0), 112), (x_of(0), axis_y)], LIGHT[1], width=3)
    figure.text(x_of(0) + 8, 128, "flash: light at the boxes in nanoseconds;", 12, colour=LIGHT[1])
    figure.text(x_of(0) + 8, 145, "each look's peak detector holds it ~1 ms for the ADC", 12, colour=LIGHT[1])

    for distance in (1, 5, 10, 16):
        arrival = distance * seconds_per_km
        x = x_of(arrival)
        figure.line([(x, 165), (x, axis_y)], SOUND[1], width=2)
        figure.text(x, 160, f"{distance} km", 12, bold=True, anchor="middle", colour=SOUND[1])
        figure.text(x + 6, 196, f"{arrival:.1f} s", 11, colour=SOUND[1])

    window_y = 275
    figure.rect(x_of(0), window_y, x_of(60) - x_of(0), 18, SOUND, radius=4)
    figure.text(x_of(30), window_y + 13, "listening window: 60 s after each flash", 12, anchor="middle",
                colour=SOUND[1], check=False)
    figure.text(left, 322,
                f"Sound at {celsius} °C: 331.3 + 0.606 × {celsius} = {speed:.1f} m/s; the SHT45 supplies the temperature.",
                12)
    figure.text(left, 342, "Thunder carries about 16 km in quiet air. Two flashes in one window are ambiguous:"
                " pair single-flash windows first.", 12)
    figure.text(left, 362, "A 10 m/s wind along the path still costs about 3 %.", 12)
    return figure.save()


def main():
    paths = [overview(), layout(), receivers(), boxes(), flash_box(), box_signals(), mast(), thunder_direction(),
             lane(), power(), timing()]
    for path in paths:
        print(path.relative_to(HERE.parent.parent))


if __name__ == "__main__":
    main()
