"""Parsing helpers for propeller names, locale-formatted numbers and sheet headers."""
import math
import re

import numpy as np
import pandas as pd

_SIZE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*[xX*]\s*(\d+(?:\.\d+)?)")
_NUMBER_PATTERN = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_TURKISH_MAP = str.maketrans({"ı": "i", "İ": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c"})


def parse_prop_string(p_str):
    """Returns (diameter_in, pitch_in) from names like 'APC 10x4.5', 'APC13*6.5', 'XOAR 12x6' or 'GWS8043'."""
    text = str(p_str).replace(",", ".")
    match = _SIZE_PATTERN.search(text)
    if match:
        return float(match.group(1)), float(match.group(2))

    # Four-digit codes without a separator: 1047 -> 10 x 4.7, 8043 -> 8.0 x 4.3
    codes = re.findall(r"\d{4}", text)
    if codes:
        code = codes[-1]
        dia = float(code[:2])
        if dia >= 20:
            dia /= 10.0
        return dia, float(code[2:]) / 10.0
    return None, None


def parse_locale_float(val):
    """Parses numbers written in Turkish (1.250,5 / 1,34E-01) or standard (1250.5 / 1.34e-01) format."""
    if val is None:
        return np.nan
    if isinstance(val, (int, float, np.integer, np.floating)) and not isinstance(val, bool):
        return float(val) if not math.isnan(float(val)) else np.nan
    if pd.isna(val):
        return np.nan
    s = str(val).strip().replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    match = _NUMBER_PATTERN.search(s)
    return float(match.group(0)) if match else np.nan



def normalize_header(name):
    """Lower-case, Turkish characters folded to ASCII, and only letters/digits kept: 'İç Direnç (m Ohm)' -> 'icdirencmohm'."""
    text = str(name).strip().lower().translate(_TURKISH_MAP)
    return re.sub(r"[^a-z0-9]", "", text)
