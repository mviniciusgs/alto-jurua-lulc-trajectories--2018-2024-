# Figure of the trajectory rules of 09b_classify_trajectories.py. Each diamond is a rule,
# tested in numerical order; "yes" gives the class on the right, "no" leads to the next rule.
# Columns are linked by the circled letters.
#
# Usage: python SCRIPTS/09_trajectories/09c_rules_figure.py [output.png]
# Output: docs/trajectory_rules.png

import os
import sys
import logging
import textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch, Polygon, Rectangle

out_png = sys.argv[1] if len(sys.argv) > 1 else "docs/trajectory_rules.png"
os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams["font.family"] = ["Carlito", "Calibri", "Arial", "DejaVu Sans"]

INK, MUTED, LINE = "#222222", "#666666", "#555555"
BOX, BOX_EDGE = "#F2F2F2", "#9A9A9A"
DEF = "Deforested + class of 2024*"

COL = {
    "multi": "#9A9A9A", "forest": "#275e24", "water": "#3333e6", "urbarea": "#e973ef",
    "urb": "#b04fb8", "nflo": "#868686", "psv": "#5c9e3a", "fregen": "#1fbf4a", "reg": "#bde27a",
    "man": "#f3df4f", "doy": "#ff1f3d", "act": "#d9530b", "conv": "#ffb36b", "convph": "#f5b800",
    "p2a": "#e88a3c", "p2f": "#8fd9cf", "fallow": "#c98a2b", "def": "#f08c7e",
    "prep": "#c7a3c9", "wdyn": "#6a5acd", "res": "#bfbfbf",
}

# (question, class, colour key); a question of None is the last box
RULES = [
    ("Same class in all years?", "Name of the class (e)", "multi"),
    ("AGUA in more than four years, or recurrent?", "Water", "water"),
    ("FLO in 2024, or only FLO, VSA and VSI?", "Forest (a)", "forest"),
    ("URB in 5+ years, 2018 not FLO, VSA or VSI?", "Urban area", "urbarea"),
    ("URB in 2024 and in another year?", "Recently urbanized", "urb"),
    ("NFLO in any year?", "Non-forest", "nflo"),
    ("Only VSA and VSI?", "Persistent secondary vegetation (a)", "psv"),
    ("VSI or VSA in the last years after FLO, VSA, VSI, PA or PH?", "Forest regeneration (b)",
     "fregen"),
    ("VSI or VSA in 2024 after PA?", "Regenerating pasture (c)", "reg"),
    ("DMC or DMF in 2024, after FLO or VSA?", "Deforestation of the year", "doy"),
    ("Only PA and PH, or PA or PH before DMC or DMF?", "Managed pasture (d)", "man"),
    ("AGPE before DMC or DMF?", "Active agriculture (d)", "act"),
    ("Only PA and AGPE after the first AGPE\u2020?", "Agriculture converted to pasture or fallow",
     "conv"),
    ("PH after AGPE, and no AGPE after it\u2020?", "Agriculture converted to herbaceous pasture",
     "convph"),
    ("PA or PH, then only AGPE?", "Pasture converted to agriculture", "p2a"),
    ("PA or PH, then only PSI?", "Pasture converted to fish ponds", "p2f"),
    ("AGPE alternating with VSI, VSA or PA\u2020?", "Agriculture with fallow (f)", "fallow"),
    ("DMC or DMF, or natural origin\u2021 and use in 2024?", "Deforested + class of 2024*", "def"),
    ("AL after FLO, VSA or VSI?", "Class of the year before AL", "multi"),
    ("Only SE, PA and PH?", "Soil preparation for pasture", "prep"),
    ("AL, AGUA and SE, or only FLO and AGUA?", "Water dynamics", "wdyn"),
    ("One year with another class?", "Class of the other six years", "multi"),
    (None, "Other trajectories (residual)", "res"),
]
NOTES = [
    "(a) Forest: FLO in 2024, or only FLO, VSA and VSI with FLO and without VSI in 2023 and 2024; "
    "persistent secondary vegetation: only VSA and VSI, or VSI in 2023 and 2024. (b) Only VSI and VSA in "
    "the last five years, or only FLO, VSA or VSI before PA or PH, and only VSI or VSA in at least the "
    "last two years. (c) Only PA, VSI and VSA, ending in VSI or VSA, or VSI or VSA in 2024 after 1 to 5 "
    "years of PA. (d) Managed pasture: only PA and PH; only PA, PH and VSI, with PA or PH in 2018 and "
    "2024; or PA or PH in two consecutive years before DMC or DMF. Active agriculture: AGPE with PA or "
    "PH, or in two consecutive years, before DMC or DMF. (e) For example, URB in all years: urban area. "
    "(f) AGPE in two or more years with VSI, PA or VSA (VSA counts only if 2023 and 2024 are not both "
    "VSA); AGPE between years, one with VSA, VSI or PA; or AGPE in 2018 followed by PA, VSI or VSA, "
    "with VSI or VSA.",
    "* PA or PH in 2024, deforested pasture; AGPE, deforested agriculture; other classes, or other "
    "classes before DMC or DMF, deforestation for other uses. \u2020 Only without opening of natural "
    "vegetation: no DMC or DMF, and not a single AGPE year after natural vegetation followed by a new "
    "class in 2024. \u2021 Natural origin: FLO or VSA in any year, or VSI preceded by FLO, VSA or VSI.",
]

FW = 7.4
NCOL, PER = 2, 12
CWID = FW / NCOL
DW, DH = 1.60, 0.54            # diamond width and height
BW = 1.62                      # class box width
STEP = 0.70                    # vertical distance between diamonds
FS_Q, FS_K, FS_NUM, FS_NOTE = 6.6, 6.6, 6.0, 6.2
LH = FS_K * 1.18 / 72
TOP = -0.78
FH = 0.78 + STEP * (PER - 1) + DH / 2 + 0.45 + 0.80

fig = plt.figure(figsize=(FW, FH))
ax = fig.add_axes([0, 0, 1, 1])
ax.axis("off")
ax.set_xlim(0, FW)
ax.set_ylim(-FH, 0)


def text(x, y, s, fs, color=INK, weight="normal", ha="center", va="center", z=6):
    ax.text(x, y, s, fontsize=fs, color=color, fontweight=weight, ha=ha, va=va, zorder=z,
            linespacing=1.12)


def arrow(p1, p2, color=INK, lw=0.8):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=6, lw=lw, color=color,
                                 shrinkA=0, shrinkB=0, zorder=3))


def class_box(x, yc, label, key, w=BW):
    lines = textwrap.wrap(label, 30)
    h = max(len(lines) * LH + 0.08, 0.22)
    ax.add_patch(FancyBboxPatch((x, yc - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.04",
                                fc=BOX, ec=BOX_EDGE, lw=0.7, zorder=4))
    ax.add_patch(Rectangle((x + 0.004, yc - h / 2 + 0.004), 0.045, h - 0.008, fc=COL[key],
                           ec="none", zorder=5))
    text(x + 0.075, yc, "\n".join(lines), FS_K, ha="left")


pos = [divmod(i, PER) for i in range(len(RULES))]
centres = []
for i, ((q, label, key), (c, r)) in enumerate(zip(RULES, pos), start=1):
    xd = c * CWID + 0.06 + DW / 2
    yc = TOP - r * STEP
    if q is None:
        class_box(xd - DW / 2 + 0.06, yc, label, key, w=DW - 0.12)
        centres.append((xd, yc, True))
        continue
    ax.add_patch(Polygon([(xd - DW / 2, yc), (xd, yc + DH / 2), (xd + DW / 2, yc), (xd, yc - DH / 2)],
                         closed=True, fc="white", ec=LINE, lw=0.9, zorder=4))
    text(xd, yc, "\n".join(textwrap.wrap(q, 19)), FS_Q)
    ax.add_patch(Circle((xd - DW / 2 + 0.02, yc + DH / 2 - 0.08), 0.085, fc=LINE, ec="white",
                        lw=0.6, zorder=6))
    text(xd - DW / 2 + 0.02, yc + DH / 2 - 0.08, str(i), FS_NUM, color="white", weight="bold", z=7)
    xb = xd + DW / 2 + 0.18
    arrow((xd + DW / 2, yc), (xb, yc))
    text(xd + DW / 2 + 0.09, yc + 0.07, "Yes", FS_NUM, weight="bold")
    class_box(xb, yc, label, key)
    centres.append((xd, yc, False))

# "no" links: down within a column, lettered connectors between columns
for i in range(len(RULES) - 1):
    (c0, _), (c1, _) = pos[i], pos[i + 1]
    x0, y0, _ = centres[i]
    x1, y1, last = centres[i + 1]
    end_off = 0.14 if last else DH / 2
    if c0 == c1:
        arrow((x0, y0 - DH / 2), (x1, y1 + end_off), color=LINE)
        text(x0 + 0.06, (y0 - DH / 2 + y1 + end_off) / 2, "No", FS_NUM, color=LINE, weight="bold",
             ha="left")
    else:
        tag = "AB"[c0]
        yb = y0 - DH / 2 - 0.20
        arrow((x0, y0 - DH / 2), (x0, yb + 0.075), color=LINE)
        text(x0 + 0.06, y0 - DH / 2 - 0.07, "No", FS_NUM, color=LINE, weight="bold", ha="left")
        ax.add_patch(Circle((x0, yb), 0.075, fc="white", ec=LINE, lw=0.9, zorder=5))
        text(x0, yb, tag, FS_NUM, color=LINE, weight="bold", z=7)
        yt = y1 + end_off + 0.22
        ax.add_patch(Circle((x1, yt), 0.075, fc="white", ec=LINE, lw=0.9, zorder=5))
        text(x1, yt, tag, FS_NUM, color=LINE, weight="bold", z=7)
        arrow((x1, yt - 0.075), (x1, y1 + end_off), color=LINE)

text(0.06, -0.10, "Rules are tested in numerical order on the 2018\u20132024 sequence of each pixel.",
     FS_Q, color=MUTED, ha="left")

yn = TOP - (PER - 1) * STEP - DH / 2 - 0.42
for note in NOTES:
    lines = textwrap.wrap(note, 168)
    text(0.06, yn, "\n".join(lines), FS_NOTE, color=MUTED, ha="left", va="top")
    yn -= len(lines) * FS_NOTE * 1.18 / 72 + 0.05

fig.savefig(out_png, dpi=700, bbox_inches="tight", pad_inches=0.05, facecolor="white")
