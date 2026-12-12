"""Parsing helpers for propeller names and locale-formatted numbers."""
import re

import numpy as np
import pandas as pd


def parse_prop_string(p_str):
    p_str = str(p_str).upper().strip()
    # 1. Check for explicit separators like '*' or 'X' (e.g., APC12*6, APC 10x4.5)
    if "*" in p_str or "X" in p_str:
        parts = re.split(r"\*|X", p_str)
        dia_matches = re.findall(r"\d+\.?\d*", parts[0])
        pitch_matches = re.findall(r"\d+\.?\d*", parts[1])
        if dia_matches and pitch_matches:
            return float(dia_matches[-1]), float(pitch_matches[0])
    else:
        # 2. Check for 4-digit codes without separators (e.g., 9047, 8043, 1047)
        nums = re.findall(r"\d+", p_str)
        if nums:
            num_str = nums[-1]
            if len(num_str) == 4:
                dia = float(num_str[:2])
                if dia >= 20:
                    dia /= 10.0
                pitch = float(num_str[2:]) / 10.0
                return dia, pitch
    return None, None


def parse_locale_float(val):
    """Safely parses numbers formatted in either Turkish (1.250,5) or standard (1250.5) locale."""
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    match = re.search(r"[-+]?\d*\.?\d+", s)
    return float(match.group(0)) if match else np.nan


def safe_get_coef(row, key, default=0.0):
    """Safely extracts coefficient, avoiding NaN or missing column errors."""
    if key in row and pd.notna(row[key]):
        val = parse_locale_float(row[key])
        return val if pd.notna(val) else default
    return default
