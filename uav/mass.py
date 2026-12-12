"""Mass buildup summary: totals, payload, CG before and after the payload drop, and data checks."""
import pandas as pd

from uav.parsing import normalize_header

PAYLOAD_CATEGORIES = ("faydaliyuk", "payload")


def _names(df, mask, limit=8):
    names = df.loc[mask, "item"].astype(str).str.strip().tolist()
    text = ", ".join(names[:limit])
    return text + (f" and {len(names) - limit} more" if len(names) > limit else "")


def summarize_mass_table(df):
    """Returns totals, CG values and a list of data problems for a mass table from load_mass_table."""
    issues = []  # (level, message), level is "error" or "warning"
    has_mass = df["mass_g"].notna()
    if (~has_mass).any():
        issues.append(("error", f"No mass entered for: {_names(df, ~has_mass)}. These items are left out of every total."))
    df = df[has_mass]

    total_g = float(df["mass_g"].sum())

    if "category" in df.columns:
        cats = df["category"].fillna("").map(normalize_header)
        payload_mask = cats.isin(PAYLOAD_CATEGORIES)
    else:
        payload_mask = pd.Series(False, index=df.index)
        issues.append(("warning", "The mass sheet has no Kategori column, so no payload items can be found."))
    payload_g = float(df.loc[payload_mask, "mass_g"].sum())
    if not payload_mask.any():
        issues.append(("warning", "No item has category 'Faydalı Yük' / 'Payload': payload mass is 0 kg."))

    x_cg_mm = x_cg_after_mm = None
    if "x_mm" not in df.columns:
        issues.append(("error", "The mass sheet has no X (mm) column, so the CG cannot be computed."))
    else:
        has_x = df["x_mm"].notna()
        zero_x = has_x & (df["x_mm"] == 0.0)
        if (~has_x).any():
            missing_g = float(df.loc[~has_x, "mass_g"].sum())
            issues.append((
                "error",
                f"No X coordinate for: {_names(df, ~has_x)} ({missing_g:.0f} g). "
                "The CG is computed without these items.",
            ))
        if zero_x.any():
            zero_g = float(df.loc[zero_x, "mass_g"].sum())
            issues.append((
                "warning",
                f"X = 0 mm (at the datum) for {int(zero_x.sum())} items ({zero_g:.0f} g): {_names(df, zero_x)}. "
                "If 0 is a placeholder, enter the real positions; the CG uses 0 mm for them.",
            ))

        known = df[has_x]
        known_g = float(known["mass_g"].sum())
        if known_g > 0:
            x_cg_mm = float((known["mass_g"] * known["x_mm"]).sum() / known_g)
            after = known[~payload_mask[has_x]]
            after_g = float(after["mass_g"].sum())
            if after_g > 0:
                x_cg_after_mm = float((after["mass_g"] * after["x_mm"]).sum() / after_g)

    return {
        "total_g": total_g,
        "payload_g": payload_g,
        "x_cg_mm": x_cg_mm,
        "x_cg_after_drop_mm": x_cg_after_mm,
        "issues": issues,
    }
