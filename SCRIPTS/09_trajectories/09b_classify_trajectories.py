# Class of each observed trajectory by the ordered rules of docs/trajectory_rules.png: the
# rules are tested in order and the first one that holds gives the class. The rules look at
# persistence, the origin of the pixel (forest or secondary vegetation) and the class of 2024.
# The trajectory classes are then mapped through a lookup table from trajectory id to class.
#
# Usage: python SCRIPTS/09_trajectories/09b_classify_trajectories.py
# Input: outputs of 09a
# Output: results/trajectories/classified_trajectories.csv and .xlsx (with the rule applied to
#         each trajectory), class_summary.csv, rule_summary.csv (trajectories, pixels and area
#         per rule), top100_trajectories.csv and .xlsx,
#         trajectory_classes.tif and trajectory_classes_style.qml (QGIS style)

import os
from collections import Counter
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

in_table = "results/trajectories/observed_trajectories.csv"
in_raster = "data/trajectory_id.tif"
out_dir = "results/trajectories"
out_map = "results/trajectories/trajectory_classes.tif"
ROWS_PER_STRIP = 1024
TOP_N = 100

# class name of a trajectory with the same class in all years
PERSISTENT = {
    "AGPE": "Small-scale agriculture", "AGUA": "Water", "AL": "Seasonally flooded areas",
    "DMC": "Clear-cut deforestation", "DMF": "Fire-driven deforestation",
    "PA": "Shrubby pasture", "PH": "Herbaceous pasture", "PSI": "Fish ponds", "SE": "Bare soil",
    "URB": "Urban area", "VSA": "Advanced secondary vegetation",
    "VSI": "Early secondary vegetation", "FLO": "Forest", "NFLO": "Non-forest",
}

# class of 2024 -> name of the deforested class
DEFORESTED = {
    "PA": "Deforested pasture", "PH": "Deforested pasture", "AGPE": "Deforested agriculture",
    "PSI": "Deforestation for other uses", "URB": "Deforestation for other uses",
    "SE": "Deforestation for other uses",
}

# map value, class name, colour
MAP_CLASSES = [
    (1, "Forest", "#275e24"),
    (2, "Non-forest", "#868686"),
    (3, "Advanced secondary vegetation", "#317829"),
    (4, "Early secondary vegetation", "#40ff00"),
    (5, "Persistent secondary vegetation", "#5c9e3a"),
    (6, "Shrubby pasture", "#ffd588"),
    (7, "Herbaceous pasture", "#e5ff00"),
    (8, "Managed pasture", "#f3df4f"),
    (9, "Regenerating pasture", "#bde27a"),
    (10, "Small-scale agriculture", "#ff7b00"),
    (11, "Agriculture with fallow", "#c98a2b"),
    (12, "Agriculture converted to pasture or fallow", "#ffb36b"),
    (13, "Agriculture converted to herbaceous pasture", "#f5b800"),
    (14, "Active agriculture", "#d9530b"),
    (15, "Deforestation of the year", "#ff1f3d"),
    (16, "Deforestation for other uses", "#a3161b"),
    (17, "Deforested pasture", "#f08c7e"),
    (18, "Deforested agriculture", "#ff5a1f"),
    (22, "Water", "#3333e6"),
    (23, "Water dynamics", "#6a5acd"),
    (24, "Seasonally flooded areas", "#240086"),
    (25, "Fish ponds", "#3feaff"),
    (26, "Urban area", "#e973ef"),
    (27, "Recently urbanized", "#b04fb8"),
    (28, "Bare soil", "#7a0ca6"),
    (29, "Soil preparation for pasture", "#c7a3c9"),
    (30, "Clear-cut deforestation", "#dc1010"),
    (31, "Fire-driven deforestation", "#701b1c"),
    (32, "Other trajectories (residual)", "#bfbfbf"),
    (33, "Forest regeneration", "#1fbf4a"),
    (34, "Pasture converted to agriculture", "#e88a3c"),
    (35, "Pasture converted to fish ponds", "#8fd9cf"),
]
CLASS_VALUE = {name: value for value, name, _ in MAP_CLASSES}


def water_recurrent(s):
    """AGUA appears, disappears and appears again."""
    idx = [i for i, x in enumerate(s) if x == "AGUA"]
    return len(idx) >= 2 and (idx[-1] - idx[0] + 1) > len(idx)


def natural_origin(s):
    """FLO or VSA in any year, or VSI preceded by FLO, VSA or VSI (or VSI in 2018)."""
    for i, x in enumerate(s):
        if x in ("FLO", "VSA"):
            return True
        if x == "VSI" and (i == 0 or s[i - 1] in ("VSA", "FLO", "VSI")):
            return True
    return False


def years_of_last_class(s):
    """Number of consecutive years, from 2024 backwards, with the class of 2024."""
    n = 1
    for x in reversed(s[:-1]):
        if x != s[-1]:
            break
        n += 1
    return n


def agpe_then_only_pa(s):
    """After the first AGPE only PA and/or AGPE occur, with at least one PA."""
    if "AGPE" not in s:
        return False
    after = s[s.index("AGPE") + 1:]
    return "PA" in after and set(after) <= {"PA", "AGPE"}


def agpe_then_ph(s):
    """PH occurs after the first AGPE and no AGPE occurs after that PH."""
    if "AGPE" not in s or "PH" not in s:
        return False
    first_agpe = s.index("AGPE")
    ph_after = [j for j, x in enumerate(s) if x == "PH" and j > first_agpe]
    if not ph_after:
        return False
    last_agpe = max(i for i, x in enumerate(s) if x == "AGPE")
    return last_agpe < ph_after[0]


def agpe_between_regrowth(s):
    """An AGPE that is not in 2018 or 2024 has VSA, VSI or PA in the year before or after."""
    for i in range(1, len(s) - 1):
        if s[i] == "AGPE" and (s[i - 1] in ("VSA", "VSI", "PA") or s[i + 1] in ("VSA", "VSI", "PA")):
            return True
    return False


def pasture_then_only(s, new):
    """Starts with PA or PH, only PA, PH and the new class occur, and after the first year of the
    new class only the new class occurs."""
    if s[0] not in ("PA", "PH") or new not in s or not set(s) <= {"PA", "PH", new}:
        return False
    return set(s[s.index(new):]) == {new}


def agpe_2018_regrowth(s):
    """AGPE in 2018, then only AGPE, PA, VSI and VSA, with VSI or VSA in a later year."""
    return (s[0] == "AGPE" and set(s) <= {"AGPE", "PA", "VSI", "VSA"}
            and ("VSI" in s or "VSA" in s))


def single_change(s):
    """The same class in all years but one."""
    counts = Counter(s).most_common()
    return len(counts) == 2 and counts[0][1] == len(s) - 1


def opening(s):
    """Opening of natural vegetation: DMC or DMF in any year, or a single AGPE year after natural
    vegetation followed by a new class in 2024."""
    return ("DMC" in s or "DMF" in s or
            (s.count("AGPE") == 1 and natural_origin(s) and years_of_last_class(s) == 1
             and s[-1] in DEFORESTED))


def regrowth_after_use(s):
    """Only FLO, VSA or VSI before the first PA or PH, only PA or PH after it, and only VSI or VSA
    in at least the last two years."""
    use = [i for i, x in enumerate(s) if x in ("PA", "PH")]
    if not use or use[0] == 0 or not set(s[:use[0]]) <= {"FLO", "VSA", "VSI"}:
        return False
    after = s[use[-1] + 1:]
    return (len(after) >= 2 and set(after) <= {"VSI", "VSA"}
            and set(s[use[0]:use[-1] + 1]) <= {"PA", "PH"})


def pa_years_before_2024(s):
    """Consecutive years of PA immediately before 2024."""
    n = 0
    for x in reversed(s[:-1]):
        if x != "PA":
            break
        n += 1
    return n


def classify(s):
    """Returns (class, rule) for a trajectory given as a list of class acronyms (2018 first)."""
    dm = [i for i, x in enumerate(s) if x in ("DMC", "DMF")]
    before = s[:dm[0]] if dm else []

    if len(set(s)) == 1:
        return PERSISTENT[s[0]], "01 same class in all years"
    if s.count("AGUA") > 4 or water_recurrent(s):
        return "Water", "02 AGUA in more than four years or recurrent"
    if s[-1] == "FLO":
        return "Forest", "03a FLO in 2024"
    if set(s) <= {"FLO", "VSA", "VSI"} and "FLO" in s and s[-2:] != ["VSI", "VSI"]:
        return "Forest", "03b only FLO, VSA and VSI, not VSI in 2023 and 2024"
    if s.count("URB") >= 5 and s[0] not in ("FLO", "VSA", "VSI"):
        return "Urban area", "04 URB in five or more years, 2018 not FLO, VSA or VSI"
    if s[-1] == "URB" and s.count("URB") >= 2:
        return "Recently urbanized", "05 URB in 2024 and in another year"
    if "NFLO" in s:
        return "Non-forest", "06 NFLO in any year"
    if set(s) <= {"FLO", "VSA", "VSI"}:
        return "Persistent secondary vegetation", "07 only VSA and VSI, or VSI in 2023 and 2024"

    if set(s[-5:]) <= {"VSI", "VSA"}:
        return "Forest regeneration", "08a only VSI and VSA in the last five years"
    if regrowth_after_use(s):
        return ("Forest regeneration",
                "08b FLO, VSA or VSI, then PA or PH, VSI or VSA in the last two years")
    if s[-1] in ("VSI", "VSA") and "PA" in s and set(s) <= {"PA", "VSI", "VSA"}:
        return "Regenerating pasture", "09a only PA, VSI and VSA, VSI or VSA in 2024"
    if s[-1] in ("VSI", "VSA") and 1 <= pa_years_before_2024(s) <= 5:
        return "Regenerating pasture", "09b VSI or VSA in 2024 after 1 to 5 years of PA"
    if s[-1] in ("DMF", "DMC") and s[-2] in ("FLO", "VSA"):
        return "Deforestation of the year", "10 DMC or DMF in 2024 after FLO or VSA"

    if set(s) == {"PA", "PH"}:
        return "Managed pasture", "11a only PA and PH"
    if ("VSI" in s and set(s) <= {"PA", "PH", "VSI"} and s[0] in ("PA", "PH")
            and s[-1] in ("PA", "PH")):
        return "Managed pasture", "11b only PA, PH and VSI, PA or PH in 2018 and 2024"
    if dm and any(x not in ("FLO", "VSA", "VSI") for x in before):
        if any(before[i] in ("PA", "PH") and before[i + 1] in ("PA", "PH")
               for i in range(len(before) - 1)):
            return "Managed pasture", "11c PA or PH in two consecutive years before DMC or DMF"
        if (("PA" in before or "PH" in before) and "AGPE" in before) or any(
                before[i] == "AGPE" and before[i + 1] == "AGPE" for i in range(len(before) - 1)):
            return ("Active agriculture",
                    "12 AGPE with PA or PH, or in two consecutive years, before DMC or DMF")

    if not opening(s):
        if set(s) == {"AGPE", "PA"}:
            return "Agriculture converted to pasture or fallow", "13a only AGPE and PA"
        if agpe_then_only_pa(s):
            return ("Agriculture converted to pasture or fallow",
                    "13b only PA and AGPE after the first AGPE")
        if agpe_then_ph(s):
            return ("Agriculture converted to herbaceous pasture",
                    "14 PH after AGPE, no AGPE after it")
    if pasture_then_only(s, "AGPE"):
        return "Pasture converted to agriculture", "15 PA or PH, then only AGPE"
    if pasture_then_only(s, "PSI"):
        return "Pasture converted to fish ponds", "16 PA or PH, then only PSI"
    if not opening(s):
        if s.count("AGPE") > 1:
            vsa_valid = "VSA" in s and not (s[5] == "VSA" and s[6] == "VSA")
            if "VSI" in s or "PA" in s or vsa_valid:
                return ("Agriculture with fallow",
                        "17a AGPE in two or more years with VSI, PA or VSA")
        if agpe_between_regrowth(s):
            return "Agriculture with fallow", "17b AGPE between years, one with VSA, VSI or PA"
        if agpe_2018_regrowth(s):
            return ("Agriculture with fallow",
                    "17c AGPE in 2018, then PA, VSI or VSA, with VSI or VSA")

    if dm:
        if all(x in ("FLO", "VSA", "VSI") for x in before):
            return (DEFORESTED.get(s[-1], "Deforestation for other uses"),
                    "18a only FLO, VSA or VSI before DMC or DMF")
        return "Deforestation for other uses", "18b other classes before DMC or DMF"
    if opening(s):
        return DEFORESTED[s[-1]], "18c one AGPE year, natural origin, new class in 2024"
    if natural_origin(s) and s[-1] in DEFORESTED:
        return DEFORESTED[s[-1]], "18d natural origin and class of 2024 in use"

    if "AL" in s:
        i = s.index("AL")
        if i > 0 and s[i - 1] in ("VSA", "VSI", "FLO"):
            return PERSISTENT[s[i - 1]], "19 class of the year before AL"
    if "SE" in s and "AGUA" not in s and set(s) <= {"SE", "PA", "PH"}:
        return "Soil preparation for pasture", "20 only SE, PA and PH"
    if "AL" in s:
        return "Water dynamics", "21a AL without natural class before it"
    if "AGUA" in s and "SE" in s:
        return "Water dynamics", "21b AGUA and SE"
    if set(s) == {"FLO", "AGUA"}:
        return "Water dynamics", "21c only FLO and AGUA"
    if single_change(s):
        return (PERSISTENT[Counter(s).most_common(1)[0][0]],
                "22 one year with another class, treated as classification error")

    return "Other trajectories (residual)", "23 no rule"


def write_qml(path):
    entries = "\n".join(
        f'        <paletteEntry value="{v}" color="{c}" alpha="255" label="{n}"/>'
        for v, n, c in MAP_CLASSES)
    with open(path, "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">\n'
                '<qgis version="3.0">\n  <pipe>\n'
                '    <rasterrenderer type="paletted" opacity="1" alphaBand="-1" band="1">\n'
                '      <colorPalette>\n' + entries + '\n      </colorPalette>\n'
                '    </rasterrenderer>\n  </pipe>\n</qgis>\n')


os.makedirs(out_dir, exist_ok=True)

df = pd.read_csv(in_table)
result = df["trajectory"].str.split("|").apply(classify)
df["trajectory_class"] = result.str[0]
df["rule"] = result.str[1]
df["class_value"] = df["trajectory_class"].map(CLASS_VALUE)

total = df["n_pixels"].sum()
stable_forest = df.loc[df["trajectory"] == "|".join(["FLO"] * 7), "n_pixels"].sum()
df["pct_area_without_stable_forest"] = np.where(
    df["trajectory"] == "|".join(["FLO"] * 7), np.nan,
    np.round(100 * df["n_pixels"] / (total - stable_forest), 6))

summary = (df.groupby(["class_value", "trajectory_class"], as_index=False)
             .agg(n_trajectories=("trajectory", "size"), n_pixels=("n_pixels", "sum"),
                  area_ha=("area_ha", "sum"))
             .sort_values("n_pixels", ascending=False))
summary["area_ha"] = summary["area_ha"].round(2)
summary["pct_area"] = (100 * summary["n_pixels"] / total).round(6)
rules = (df.groupby(["rule", "trajectory_class"], as_index=False)
           .agg(n_trajectories=("trajectory", "size"), n_pixels=("n_pixels", "sum"),
                area_ha=("area_ha", "sum"))
           .sort_values("rule"))
rules["area_ha"] = rules["area_ha"].round(2)

top = df.nsmallest(TOP_N, "trajectory_id")[
    ["trajectory_id", "trajectory", "n_pixels", "area_ha", "pct_area",
     "pct_area_without_stable_forest", "trajectory_class", "rule"]]

df.to_csv(os.path.join(out_dir, "classified_trajectories.csv"), index=False)
summary.to_csv(os.path.join(out_dir, "class_summary.csv"), index=False)
rules.to_csv(os.path.join(out_dir, "rule_summary.csv"), index=False)
top.to_csv(os.path.join(out_dir, f"top{TOP_N}_trajectories.csv"), index=False)

with pd.ExcelWriter(os.path.join(out_dir, "classified_trajectories.xlsx")) as xl:
    df.to_excel(xl, sheet_name="trajectories", index=False)
    summary.to_excel(xl, sheet_name="classes", index=False)
    rules.to_excel(xl, sheet_name="rules", index=False)
with pd.ExcelWriter(os.path.join(out_dir, f"top{TOP_N}_trajectories.xlsx")) as xl:
    top.to_excel(xl, sheet_name=f"top{TOP_N}", index=False)
    top.groupby("trajectory_class", as_index=False).agg(
        n_trajectories=("trajectory", "size"), n_pixels=("n_pixels", "sum"),
        area_ha=("area_ha", "sum")).sort_values("n_pixels", ascending=False).to_excel(
        xl, sheet_name="classes", index=False)
print(summary.to_string(index=False))

if not os.path.exists(in_raster):
    raise SystemExit(f"{in_raster} not found: run 09a_observed_trajectories.py first")

# map: trajectory id -> class value
lookup = np.zeros(int(df["trajectory_id"].max()) + 1, dtype=np.uint8)
lookup[df["trajectory_id"].to_numpy()] = df["class_value"].to_numpy()

with rasterio.open(in_raster) as src:
    profile = src.profile.copy()
    profile.update(dtype="uint8", nodata=0, compress="lzw", tiled=True, blockxsize=512,
                   blockysize=512)
    with rasterio.open(out_map, "w", **profile) as dst:
        for row0 in range(0, src.height, ROWS_PER_STRIP):
            win = Window(0, row0, src.width, min(ROWS_PER_STRIP, src.height - row0))
            dst.write(lookup[src.read(1, window=win)], 1, window=win)

write_qml(out_map.replace(".tif", "_style.qml"))
print(f"Saved: {out_map}")
