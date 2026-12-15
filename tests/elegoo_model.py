"""A model of how Elegoo's Neptune 4 Moonraker (metadata.py) treats a G-code file.

Written by hand from reading that file; it is NOT the firmware code. It keeps only what decides
whether the touchscreen gets a thumbnail:

  * slicer classes are tried in a fixed order against the first 512 KiB, first match wins
  * 'gimage' and 'simage' are in SUPPORTED_DATA, and extract_metadata() calls parse_<key> on the
    chosen class for every key; in the stock layout only the Cura class has parse_gimage/simage,
    so any other class raises AttributeError and the whole extraction fails
  * the Cura class reads its numbers with the regexes below, all from the first 512 KiB
"""
import re

READ_SIZE = 512 * 1024

def identify(header, orca_alias=False):
    prusa = ["PrusaSlicer", "SuperSlicer", "SliCR-3D"] + (["OrcaSlicer"] if orca_alias else [])
    for name in prusa:
        if re.search(name + r"\s(.*)\son", header):
            return "PrusaSlicer-class:" + name
    if re.search(r"Slic3r\sPrusa\sEdition\s(.*)\son", header):
        return "Slic3rPE"
    if re.search(r"Slic3r\s(\d.*)\son", header):
        return "Slic3r"
    m = re.search(r"Cura_SteamEngine\s(.*)", header)
    if m:
        return "Cura"
    if re.search(r"Simplify3D\(R\)\sVersion\s(.*)", header):
        return "Simplify3D"
    if re.search(r";\sKISSlicer", header):
        return "KISSlicer"
    if re.search(r"\sideaMaker\s(.*),", header):
        return "IdeaMaker"
    if re.search(r"<IceSL\s(.*)>", header):
        return "IceSL"
    return "Unknown"

def znp_image(pattern, data):                    # _regex_find_string_znp
    last = ";" + pattern
    out = ""
    for line in data.split("\n"):
        if last in line:
            out += line.replace(last, "")
        elif pattern in line:
            out += line.replace(pattern, "")
    return out or None

def first_float(pattern, data):
    m = re.search(pattern, data)
    try:
        return float(m.group(1)) if m else None
    except Exception:
        return None

def extract(path, stock=True):
    """Returns a dict, or raises AttributeError the way the stock firmware does."""
    with open(path, "r", newline=None) as f:     # text mode, universal newlines, like the firmware
        header = f.read(READ_SIZE)
    slicer = identify(header, orca_alias=not stock)
    md = {"slicer": slicer}
    if stock and slicer != "Cura":
        raise AttributeError("'%s' object has no attribute 'parse_gimage'" % slicer)
    md["gimage"] = znp_image(";gimage:", header)
    md["simage"] = znp_image(";simage:", header)
    if slicer == "Cura":
        m = re.search(r"Cura_SteamEngine\s(.*)", header)
        md["slicer_version"] = m.group(1)
        times = re.findall(r";TIME:.*", header)
        vals = [float(v) for t in times for v in re.findall(r"\d+\.?\d*", t)]
        md["estimated_time"] = max(vals) if vals else None
        fil = first_float(r";Filament\sused:\s(\d+\.?\d*)m", header)
        md["filament_total"] = fil * 1000 if fil is not None else None
        md["filament_weight_total"] = first_float(r";Filament\sweight\s=\s.(\d+\.\d+).", header)
        m = re.search(r";Filament\stype\s=\s(.*)", header); md["filament_type"] = m.group(1) if m else None
        m = re.search(r";Filament\sname\s=\s(.*)", header); md["filament_name"] = m.group(1) if m else None
        md["layer_height"] = first_float(r";Layer\sheight:\s(\d+\.?\d*)", header)
        md["first_layer_height"] = first_float(r";MINZ:(\d+\.?\d*)", header)
        md["object_height"] = first_float(r";MAXZ:(\d+\.?\d*)", header)
        md["nozzle_diameter"] = first_float(r";Nozzle\sdiameter\s=\s(\d+\.\d*)", header)
        m = re.search(r";LAYER_COUNT\:(\d+)", header); md["layer_count"] = int(m.group(1)) if m else None
        md["first_layer_extr_temp"] = first_float(r"M109 S(\d+\.?\d*)", header)
        md["first_layer_bed_temp"] = first_float(r"M190 S(\d+\.?\d*)", header)
    return md
