"""Google Sheets IDs and loaders for the motor, propeller and mass sheets.

Columns are found by name, not by position. Every header is normalized (lower case,
Turkish letters folded, punctuation and spaces removed) and compared with a list of
accepted names, so 'İç Direnç (m Ohm)' and 'İç Direnç (mOhm)' both match. The header
row itself is the first row that contains all required columns.
"""
import re

import pandas as pd
import streamlit as st

from uav.parsing import normalize_header, parse_locale_float

design_sheet_id = "1ksGFylLwYRefZ5e4smVkHqotms8hJYrnHfDF-Msib30"
design_sheet_gid = "2084851165"

database_sheet_id = "1XaC-NVIDd16O-uIKxHvFW03QlGsIyrw7jBEeMRYMFBY"
motor_sheet_gid = "1771767346"
propeller_sheet_gid = "31584601"

MASS_COLUMNS = {
    "item": {"urun", "urunadi", "item", "part", "parca", "bilesen", "component"},
    "category": {"kategori", "category"},
    "mass_g": {"agirlikgr", "agirlik", "kutlegr", "kutle", "massg", "mass", "weightg", "weight"},
    "x_mm": {"xmm", "x"},
    "y_mm": {"ymm", "y"},
    "z_mm": {"zmm", "z"},
}
MASS_REQUIRED = ("item", "mass_g")
MASS_NUMERIC = ("mass_g", "x_mm", "y_mm", "z_mm")

MOTOR_COLUMNS = {
    "maker": {"uretici", "manufacturer", "marka", "brand"},
    "model": {"model"},
    "kv": {"kv"},
    "mass_g": {"agirlik", "agirlikgr", "massg", "mass", "weight"},
    "max_current_a": {"maxamper", "maxakim", "maxcurrent", "maxcurrenta"},
    "max_power_w": {"maxguc", "maxpower", "maxpowerw"},
    "no_load_current_a": {"bosakim", "bostaakim", "noloadcurrent", "noloadcurrenta", "i0"},
    "cell_count": {"cellcount", "hucresayisi"},
    "resistance_mohm": {"icdirencmohm", "icdirenc", "resistancemohm", "rmmohm"},
    "props": {"propellers", "pervaneler", "uyumlupervaneler"},
}
MOTOR_REQUIRED = ("maker", "model", "kv")
MOTOR_NUMERIC = ("kv", "mass_g", "max_current_a", "max_power_w", "no_load_current_a", "cell_count", "resistance_mohm")

PROP_COLUMNS = {
    "maker": {"uretici", "manufacturer", "marka", "brand"},
    "diameter_in": {"diameter", "diameterin", "cap"},
    "pitch_in": {"pitch", "pitchin", "hatve"},
    "blades": {"palsayisi", "blades", "bladecount"},
    **{f"ct_{c}": {f"ctvsj{c}"} for c in "abcd"},
    **{f"cp_{c}": {f"cpvsj{c}"} for c in "abcd"},
}
PROP_REQUIRED = ("diameter_in", "pitch_in", "ct_d", "cp_d")
PROP_NUMERIC = ("diameter_in", "pitch_in", "blades", *(f"ct_{c}" for c in "abcd"), *(f"cp_{c}" for c in "abcd"))


# A number typed as "4.5" in a Turkish-locale sheet becomes the date 4 May; exported it reads "04.05.2026".
_DATE_LIKE = re.compile(r"^\s*\d{1,2}[./-]\d{1,2}[./-]\d{2,4}(\s.*)?$|^\s*\d{4}-\d{2}-\d{2}")


def _sheet_url(sheet_id, gid):
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"


def _match_field(header, spec):
    norm = normalize_header(header)
    for field, aliases in spec.items():
        if norm in aliases:
            return field
    return None


def _find_header_row(raw, spec, required):
    for idx in range(len(raw)):
        fields = {_match_field(cell, spec) for cell in raw.iloc[idx] if pd.notna(cell)}
        if all(r in fields for r in required):
            return idx
    raise ValueError(f"No header row with the required columns ({', '.join(required)}) was found.")


def _map_columns(header_cells, spec):
    mapping, duplicates = {}, {}
    for pos, cell in enumerate(header_cells):
        if pd.isna(cell):
            continue
        field = _match_field(cell, spec)
        if field is None:
            continue
        if field in mapping:
            duplicates.setdefault(field, [header_cells[mapping[field]]]).append(cell)
        else:
            mapping[field] = pos
    if duplicates:
        detail = "; ".join(f"{f}: {', '.join(map(str, cols))}" for f, cols in duplicates.items())
        raise ValueError(f"More than one column matches the same field ({detail}). Rename or remove the extra column.")
    return mapping


def _read_table(sheet_id, gid, spec, required, numeric, list_field=None):
    """Reads a sheet as text, finds its header row, and returns
    (DataFrame with canonical column names, missing optional fields, date-like cells in numeric columns).

    Date-like cells are left empty instead of being misread as numbers.
    """
    raw = pd.read_csv(_sheet_url(sheet_id, gid), header=None, dtype=str)
    header_idx = _find_header_row(raw, spec, required)
    header_cells = list(raw.iloc[header_idx])
    mapping = _map_columns(header_cells, spec)
    body = raw.iloc[header_idx + 1 :].reset_index(drop=True)

    df = pd.DataFrame({field: body.iloc[:, pos] for field, pos in mapping.items() if field != list_field})
    date_cells = []
    for field in numeric:
        if field in df.columns:
            dates = df[field].astype(str).str.match(_DATE_LIKE) & df[field].notna()
            for idx in df.index[dates]:
                date_cells.append(f"{header_cells[mapping[field]]} row {header_idx + idx + 2}: {df.at[idx, field]}")
            df.loc[dates, field] = None
            df[field] = df[field].apply(parse_locale_float)

    if list_field and list_field in mapping:
        # The list column and the unnamed columns right after it hold one entry each.
        start = mapping[list_field]
        end = start + 1
        while end < len(header_cells) and (pd.isna(header_cells[end]) or not str(header_cells[end]).strip()):
            end += 1
        block = body.iloc[:, start:end]
        df[list_field] = [
            [str(v).strip() for v in row if pd.notna(v) and str(v).strip()] for row in block.itertuples(index=False)
        ]

    missing = [f for f in spec if f not in mapping]
    return df, missing, date_cells


@st.cache_data(ttl=300)
def load_motor_table(sheet_id, gid):
    df, missing, date_cells = _read_table(sheet_id, gid, MOTOR_COLUMNS, MOTOR_REQUIRED, MOTOR_NUMERIC, list_field="props")
    df = df[df["model"].notna() & df["kv"].notna()].reset_index(drop=True)
    return df, missing, date_cells


@st.cache_data(ttl=300)
def load_prop_table(sheet_id, gid):
    df, missing, date_cells = _read_table(sheet_id, gid, PROP_COLUMNS, PROP_REQUIRED, PROP_NUMERIC)
    df = df[df["diameter_in"].notna() & df["pitch_in"].notna()].reset_index(drop=True)
    return df, missing, date_cells


@st.cache_data(ttl=60)
def load_mass_table(sheet_id, gid):
    df, missing, date_cells = _read_table(sheet_id, gid, MASS_COLUMNS, MASS_REQUIRED, MASS_NUMERIC)
    df = df[df["item"].notna() & df["item"].astype(str).str.strip().ne("")]
    df = df[~df["item"].astype(str).str.strip().str.lower().isin(["toplam", "total"])]
    return df.reset_index(drop=True), missing, date_cells
