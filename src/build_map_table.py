"""
Day 19 - Combine Detroit + Oakland into ONE table the map can use.

Every row = one property (one pin). Both counties end up with the SAME columns.
The most important column is price_basis. It says where the price came from:
  - "Real sale"          -> an actual arm's-length sale price (Detroit)
  - "Assessor estimate"  -> SEV x 2, a ballpark ONLY (Oakland has no sales file)
The app will show this label on every pin so nobody mistakes an estimate for a price.
"""
from pathlib import Path
import pandas as pd

PROC = Path("data/processed")

# Keep estimated Oakland values in a sensible range (drops $0 and mansions)
MIN_EST, MAX_EST = 40_000, 2_000_000

# ---------- 1. Load ----------
# IDs as text (dtype=str) so leading zeros survive
detroit = pd.read_csv(PROC / "detroit_sales_joined.csv", dtype={"Parcel ID": str, "Zip Code": str})
oakland = pd.read_csv(PROC / "oakland_residential.csv", dtype={"pin": str, "zip": str})

print("Detroit columns:", list(detroit.columns))
print("Oakland columns:", list(oakland.columns))

# ---------- 2. Safety check: do the columns we need exist? ----------
need_detroit = ["Parcel ID", "Address", "Sale Date", "Sale Price", "Zip Code", "Longitude",
                "Latitude", "sev", "taxable_value", "floor_area", "bedrooms",
                "full_baths", "half_baths", "year_built"]
need_oakland = ["pin", "address", "city", "zip", "lat", "lon", "sev", "taxable_value",
                "tax_district", "bedrooms", "baths", "sqft"]
for name, df, need in [("Detroit", detroit, need_detroit), ("Oakland", oakland, need_oakland)]:
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise SystemExit(f"{name} file is missing columns: {missing}. Paste me the 'columns' lines above.")

# ---------- 3. Detroit: one pin per property (use the LATEST sale) ----------
detroit["Sale Date"] = pd.to_datetime(detroit["Sale Date"], errors="coerce")
detroit = detroit.dropna(subset=["sev"])                      # need assessment to model tax
detroit = detroit.sort_values("Sale Date").drop_duplicates("Parcel ID", keep="last")

det = pd.DataFrame({
    "prop_id": detroit["Parcel ID"],
    "county": "Wayne",
    "city": "Detroit",
    "tax_district": "Detroit",
    "address": detroit["Address"],
    "zip": detroit["Zip Code"],
    "lat": detroit["Latitude"],
    "lon": detroit["Longitude"],
    "price": detroit["Sale Price"],
    "price_basis": "Real sale",
    "sale_date": detroit["Sale Date"].dt.strftime("%Y-%m-%d"),
    "sev": detroit["sev"],
    "taxable_value": detroit["taxable_value"],
    "year_built": detroit["year_built"],
    "sqft": detroit["floor_area"],
    "bedrooms": detroit["bedrooms"],
    # baths = full + half baths counted as 0.5 each
    "baths": detroit["full_baths"].fillna(0) + 0.5 * detroit["half_baths"].fillna(0),
})
print(f"\nDetroit pins: {len(det):,}")

# ---------- 4. Oakland: price is an ESTIMATE (SEV x 2) ----------
oak = oakland.dropna(subset=["lat", "lon", "sev"]).copy()
n0 = len(oak)
oak["price"] = oak["sev"] * 2
oak = oak[oak["price"].between(MIN_EST, MAX_EST)]
print(f"Oakland pins: {len(oak):,} (dropped {n0 - len(oak):,} outside ${MIN_EST:,}-${MAX_EST:,} or missing)")

oak_out = pd.DataFrame({
    "prop_id": oak["pin"],
    "county": "Oakland",
    "city": oak["city"].str.title(),
    "tax_district": oak["tax_district"],
    "address": oak["address"],
    "zip": oak["zip"],
    "lat": oak["lat"],
    "lon": oak["lon"],
    "price": oak["price"],
    "price_basis": "Assessor estimate",
    "sale_date": pd.NA,
    "sev": oak["sev"],
    "taxable_value": oak["taxable_value"],
    "year_built": pd.NA,           # not loaded for Oakland
    "sqft": oak["sqft"],
    "bedrooms": oak["bedrooms"],
    "baths": oak["baths"],
})

# ---------- 5. Stack them and save ----------
combined = pd.concat([det, oak_out], ignore_index=True)
combined.to_csv(PROC / "map_properties.csv", index=False)

# ---------- 6. Report ----------
print(f"\nCombined rows: {len(combined):,}  (should equal {len(det):,} + {len(oak_out):,})")
print("\nRows by county / price basis:")
print(combined.groupby(["county", "price_basis"]).size())
print("\nMedian price by county:")
print(combined.groupby("county")["price"].median().round(0))
print("\nOakland: top 15 cities by pin count:")
print(oak_out["city"].value_counts().head(15))
print("\nOakland: top 15 tax districts (needed for the millage lookup):")
print(oak_out["tax_district"].value_counts().head(15))