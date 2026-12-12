"""Google Sheets IDs and loaders for the motor, propeller and mass databases."""
import pandas as pd
import streamlit as st

from uav.parsing import parse_locale_float

design_sheet_id = "1ksGFylLwYRefZ5e4smVkHqotms8hJYrnHfDF-Msib30"
design_sheet_gid = "2084851165"

database_sheet_id = "1XaC-NVIDd16O-uIKxHvFW03QlGsIyrw7jBEeMRYMFBY"
motor_sheet_gid = "1771767346"
propeller_sheet_gid = "31584601"


@st.cache_data(ttl=300)
def load_gsheet_csv(sheet_id, gid, header_row=0):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    try:
        return pd.read_csv(url, header=header_row, decimal=",")
    except Exception as e:
        st.error(f"Failed to load database. Ensure the sheet is public. Error: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=60)
def load_and_clean_mass_table(sheet_id: str, gid: str):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    raw_df = pd.read_csv(url, header=None)

    header_idx = None
    for idx, row in raw_df.iterrows():
        row_vals = [str(x).strip().lower() for x in row.dropna().tolist()]
        if any("ürün" in v or "urun" in v or "kategori" in v for v in row_vals):
            header_idx = idx
            break

    if header_idx is None:
        raise ValueError("Tablo başlık satırı bulunamadı.")

    df = raw_df.iloc[header_idx + 1 :].copy()
    df.columns = [str(c).strip() for c in raw_df.iloc[header_idx]]
    df = df.dropna(how="all", axis=1).dropna(how="all", axis=0)

    def normalize_str(s):
        return (
            str(s)
            .strip()
            .lower()
            .replace("ı", "i")
            .replace("ğ", "g")
            .replace("ü", "u")
            .replace("ş", "s")
            .replace("ö", "o")
            .replace("ç", "c")
            .replace(" ", "")
        )

    urun_col, kategori_col, weight_col = None, None, None
    x_col, y_col, z_col = None, None, None

    for col in df.columns:
        norm = normalize_str(col)
        if any(k in norm for k in ["urun", "item", "part"]):
            urun_col = col
        elif any(k in norm for k in ["kategori", "category"]):
            kategori_col = col
        elif any(k in norm for k in ["agirlik", "mass", "weight"]):
            weight_col = col
        elif norm.startswith("x"):
            x_col = col
        elif norm.startswith("y"):
            y_col = col
        elif norm.startswith("z"):
            z_col = col

    if not weight_col or not urun_col:
        raise KeyError(
            f"Zorunlu sütunlar bulunamadı. Mevcut sütunlar: {list(df.columns)}"
        )

    df = df[df[urun_col].notna()]
    df = df[~df[urun_col].astype(str).str.contains("Toplam|Total", case=False)]

    for col in [weight_col, x_col, y_col, z_col]:
        if col and col in df.columns:
            df[col] = df[col].apply(parse_locale_float)

    rename_map = {urun_col: "Ürün", weight_col: "Ağırlık(gr)"}
    if kategori_col:
        rename_map[kategori_col] = "Kategori"
    if x_col:
        rename_map[x_col] = "X (mm)"
    if y_col:
        rename_map[y_col] = "Y (mm)"
    if z_col:
        rename_map[z_col] = "Z (mm)"
    df = df.rename(columns=rename_map)

    return df
