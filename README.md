# Generate Parcel Report — Python Toolbox

> ArcGIS Pro Python Toolbox (`.pyt`) that performs spatial intersection between parcel polygons and building footprints, then writes a structured summary report table for every parcel.

**ITI — Information Technology Institute | GIS Track | Geoprocessing Scripting Assignment**

---

##  Table of Contents

- [Overview](#overview)
- [Requirements](#requirements)
- [Installation](#installation)
- [Input Parameters](#input-parameters)
- [Data Requirements](#data-requirements)
- [Output Table Structure](#output-table-structure)
- [How It Works](#how-it-works)
- [Bonus Features](#bonus-features)
- [Messages & Diagnostics](#messages--diagnostics)
- [Troubleshooting](#troubleshooting)

---

## Overview

The **Generate Parcel Report** tool:

1. Takes a **parcel layer** and a **building layer** as inputs.
2. For each parcel, identifies all building footprints **fully contained** inside it.
3. Calculates the **total residential area** and **total commercial area** per parcel.
4. Writes the results to a **summary report table** (created automatically if missing).

---

## Requirements

| Requirement | Details |
|---|---|
| ArcGIS Pro | 2.x or 3.x (any license level) |
| Python | 3.x bundled with ArcGIS Pro (`arcpy` pre-installed) |
| Extra packages | None |

---

## Installation

1. Open **ArcGIS Pro** → **Catalog Pane** (`View → Catalog Pane`).
2. Right-click **Toolboxes** → **Add Toolbox**.
3. Navigate to and select `GenerateParcelReport.pyt`.
4. Expand the toolbox and double-click **Generate Parcel Report** to open the tool dialog.

**Folder layout:**
```
project/
├── GenerateParcelReport.pyt   ← toolbox file
└── README.md                  ← this file
```

---

## Input Parameters

| # | Parameter | Type | Required | Description |
|---|---|---|---|---|
| 0 | Parcel Layer | Feature Layer (Polygon) |  Yes | Parcel polygons with a name/ID field |
| 1 | Building Layer | Feature Layer (Polygon) |  Yes | Building footprints with code and use fields |
| 2 | Output Table | Table |  Yes | Path for the report table (auto-created if missing) |
| 3 | Write Mode | String | Optional | `Overwrite` (default) or `Append` — see [Bonus Features](#bonus-features) |
| 4 | Report JSON | String (Derived) | — Output | Full report as JSON string, available after the tool runs |

---

## Data Requirements

### Building Layer fields

The tool **auto-detects** field names using these priority lists:

| Role | Accepted Field Names (in order) | Expected Values |
|---|---|---|
| Building Code | `bld_code`, `building_code`, `code`, `bldg_code` | Any string/number |
| Primary Use | `primary_use`, `use`, `bldg_use`, `land_use` | `resd` · `com` |

> **Important:** Values must be **exactly** `resd` (residential) or `com` (commercial) — lowercase, no spaces.

### Parcel Layer fields

The tool looks for a parcel name/ID using this priority list:

```
parcel_name → name → parcel_id → objectid → fid → OID (fallback)
```

---

## Output Table Structure

| Field Name | Type | Description |
|---|---|---|
| `Parcel_Name` | TEXT (255) | Name or identifier from the parcel layer |
| `Inside_Buildings_Code` | TEXT (2000) | Comma-separated list of building codes inside the parcel |
| `Total_Residential_Area` | DOUBLE | Sum of areas (m²) for buildings where `primary_use = resd` |
| `Total_Commercial_Area` | DOUBLE | Sum of areas (m²) for buildings where `primary_use = com` |

---

## How It Works

```
┌─────────────┐    ┌──────────────────┐    ┌──────────────────┐
│ Parcel Layer│    │  Building Layer  │    │   Output Table   │
│  (Polygon)  │    │   (Polygon)      │    │  (auto-created)  │
└──────┬──────┘    └────────┬─────────┘    └────────┬─────────┘
       │                    │                        │
       │   1. Load all buildings into memory         │
       │◄───────────────────┘                        │
       │                                             │
       │   2. For each parcel:                       │
       │      → parcel_geom.contains(building_geom)  │
       │      → collect building codes               │
       │      → sum residential area (resd)          │
       │      → sum commercial area (com)            │
       │                                             │
       │   3. Insert one row per parcel ────────────►│
       │                                             │
```

### Steps in detail

| Step | What happens |
|---|---|
| **1 — Validation** | Checks layers exist; auto-detects building-code and primary-use fields; stops with a clear error if not found |
| **2 — Table setup** | Creates the table with `CreateTable` + `AddField` if missing; applies Write Mode if it already exists |
| **3 — Spatial analysis** | Loads all buildings into memory (one `SearchCursor` pass); tests containment with `geometry.contains()` |
| **4 — Area calculation** | Accumulates `SHAPE@AREA` for `resd` and `com` buildings separately |
| **5 — Write output** | Inserts one row per parcel via `InsertCursor`; serialises full report to JSON |

### Key ArcPy concepts used

- `arcpy.da.SearchCursor` — read geometries and attributes
- `arcpy.da.InsertCursor` — write rows to the output table
- `arcpy.management.CreateTable` / `AddField` — create output table if missing
- `arcpy.management.DeleteRows` — clear rows in Overwrite mode
- `SHAPE@` / `SHAPE@AREA` — full geometry access and area
- `Geometry.contains()` — spatial containment check
- `arcpy.AddMessage` / `AddWarning` / `AddError` — progress and diagnostics

---

## Bonus Features

### Bonus 1 — Write Mode

The **Write Mode** parameter controls behaviour when the output table already exists:

| Mode | Behaviour |
|---|---|
| `Overwrite` *(default)* | Deletes all existing rows (`DeleteRows`), then inserts fresh data |
| `Append` | Inserts new rows without removing existing data |

### Bonus 2 — JSON Output

After the tool runs, the **Report JSON** derived parameter contains the full report as a JSON string:

```json
[
  {
    "Parcel_Name": "P-001",
    "Inside_Buildings_Code": ["B01", "B02", "B05"],
    "Total_Residential_Area": 1250.75,
    "Total_Commercial_Area": 430.0
  },
  ...
]
```

---

## Messages & Diagnostics

| Type | When it fires |
|---|---|
| `AddMessage` | Progress updates: layer paths, detected field names, record count, completion |
| `AddWarning` | No parcel name field found (OID fallback used); null parcel geometry (row skipped); building geometry error |
| `AddError` | Input layer not found; required field (building code or primary use) missing from building layer |

---

## Troubleshooting

| Problem | Solution |
|---|---|
| *"Could not find a building-code field"* | Rename the field to `bld_code`, `building_code`, `code`, or `bldg_code` |
| *"Could not find a primary-use field"* | Rename the field to `primary_use`, `use`, `bldg_use`, or `land_use` |
| Areas are `0` for all parcels | Verify `primary_use` values are exactly `resd` or `com` (lowercase, no spaces) |
| No buildings assigned to any parcel | Check that both layers share the **same coordinate system** — a mismatch causes containment checks to fail silently |
| Slow on large datasets | Pre-filter the building layer to the study area extent before running |

---

*ITI — Information Technology Institute · GIS Track · Ahmed Salah Muhammed *
