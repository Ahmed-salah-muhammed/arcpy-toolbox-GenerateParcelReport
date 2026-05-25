"""
GenerateParcelReport.pyt
Python Toolbox – Generate Parcel Report
ITI GIS Track Assignment 46

Behavior on existing table:
    If the user selects "Overwrite" (default), the existing rows are deleted
    before inserting new records so the table structure is preserved.
    If the user selects "Append", new rows are added to whatever is already there.
"""

import arcpy
import json
import os


class Toolbox:
    def __init__(self):
        self.label = "Parcel Report Toolbox"
        self.alias = "parcel_report"
        self.tools = [GenerateParcelReport]


class GenerateParcelReport:

    def __init__(self):
        self.label = "Generate Parcel Report"
        self.description = (
            "Analyses parcel and building data and writes a summary report "
            "table with building codes, total residential area, and total "
            "commercial area per parcel."
        )
        self.canRunInBackground = False

    def getParameterInfo(self):
        # 0 – Parcel layer
        parcel_layer = arcpy.Parameter(
            displayName="Parcel Layer",
            name="parcel_layer",
            datatype="GPFeatureLayer",
            parameterType="Required",
            direction="Input",
        )
        parcel_layer.filter.list = ["Polygon"]

        # 1 – Building layer
        building_layer = arcpy.Parameter(
            displayName="Building Layer",
            name="building_layer",
            datatype="GPFeatureLayer",
            parameterType="Required",
            direction="Input",
        )
        building_layer.filter.list = ["Polygon"]

        # 2 – Output table
        output_table = arcpy.Parameter(
            displayName="Output Table",
            name="output_table",
            datatype="DETable",
            parameterType="Required",
            direction="Output",
        )

        # 3 – BONUS 1: write mode
        write_mode = arcpy.Parameter(
            displayName="Write Mode (if table exists)",
            name="write_mode",
            datatype="GPString",
            parameterType="Optional",
            direction="Input",
        )
        write_mode.filter.type = "ValueList"
        write_mode.filter.list = ["Overwrite", "Append"]
        write_mode.value = "Overwrite"

        # 4 – BONUS 2: JSON output parameter (derived)
        json_output = arcpy.Parameter(
            displayName="Report JSON",
            name="json_output",
            datatype="GPString",
            parameterType="Derived",
            direction="Output",
        )

        return [parcel_layer, building_layer, output_table, write_mode, json_output]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        return

    def execute(self, parameters, messages):
        parcel_lyr = parameters[0].valueAsText
        building_lyr = parameters[1].valueAsText
        out_table = parameters[2].valueAsText
        write_mode = parameters[3].valueAsText or "Overwrite"

        arcpy.AddMessage("=" * 60)
        arcpy.AddMessage("Generate Parcel Report – started")
        arcpy.AddMessage(f"  Parcels  : {parcel_lyr}")
        arcpy.AddMessage(f"  Buildings: {building_lyr}")
        arcpy.AddMessage(f"  Output   : {out_table}")
        arcpy.AddMessage(f"  Mode     : {write_mode}")
        arcpy.AddMessage("=" * 60)

        # ---- 1. Verify inputs -----------------------------------------
        if not arcpy.Exists(parcel_lyr):
            arcpy.AddError(f"Parcel layer not found: {parcel_lyr}")
            return

        if not arcpy.Exists(building_lyr):
            arcpy.AddError(f"Building layer not found: {building_lyr}")
            return

        bld_fields = [f.name.lower() for f in arcpy.ListFields(building_lyr)]
        required_bld_fields = {"primary_use", "bld_code"}

        code_field = None
        for candidate in ("bld_code", "building_code", "code", "bldg_code"):
            if candidate in bld_fields:
                code_field = candidate
                break

        use_field = None
        for candidate in ("primary_use", "use", "bldg_use", "land_use"):
            if candidate in bld_fields:
                use_field = candidate
                break

        if code_field is None:
            arcpy.AddError(
                "Could not find a building-code field. "
                "Expected one of: bld_code, building_code, code, bldg_code"
            )
            return

        if use_field is None:
            arcpy.AddError(
                "Could not find a primary-use field. "
                "Expected one of: primary_use, use, bldg_use, land_use"
            )
            return

        arcpy.AddMessage(f"  Building code field : {code_field}")
        arcpy.AddMessage(f"  Primary use field   : {use_field}")

        prc_fields = [f.name.lower() for f in arcpy.ListFields(parcel_lyr)]
        parcel_name_field = None
        for candidate in ("parcel_name", "name", "parcel_id", "objectid", "fid"):
            if candidate in prc_fields:
                parcel_name_field = candidate
                break

        if parcel_name_field is None:
            arcpy.AddWarning(
                "No parcel name/id field found – will use OID as parcel name."
            )
            parcel_name_field = arcpy.Describe(parcel_lyr).OIDFieldName

        arcpy.AddMessage(f"  Parcel name field   : {parcel_name_field}")

        if arcpy.Exists(out_table):
            if write_mode == "Overwrite":
                arcpy.AddMessage("Table exists – deleting all rows (Overwrite mode).")
                arcpy.management.DeleteRows(out_table)
            else:
                arcpy.AddMessage("Table exists – appending new records (Append mode).")
        else:
            arcpy.AddMessage("Creating output table …")
            out_path, out_name = os.path.split(out_table)
            if not out_path:
                out_path = arcpy.env.workspace or os.getcwd()
            arcpy.management.CreateTable(out_path, out_name)

            arcpy.management.AddField(
                out_table, "Parcel_Name", "TEXT", field_length=255
            )
            arcpy.management.AddField(
                out_table, "Inside_Buildings_Code", "TEXT", field_length=2000
            )
            arcpy.management.AddField(out_table, "Total_Residential_Area", "DOUBLE")
            arcpy.management.AddField(out_table, "Total_Commercial_Area", "DOUBLE")
            arcpy.AddMessage("Output table created with required fields.")

        arcpy.AddMessage("Running spatial analysis …")

        buildings = []
        with arcpy.da.SearchCursor(
            building_lyr, ["SHAPE@", code_field, use_field, "SHAPE@AREA"]
        ) as cur:
            for row in cur:
                geom, bcode, buse, area = row
                if geom is None:
                    continue
                buildings.append(
                    {
                        "geom": geom,
                        "code": str(bcode) if bcode is not None else "",
                        "use": str(buse).strip().lower() if buse is not None else "",
                        "area": area if area is not None else 0.0,
                    }
                )

        arcpy.AddMessage(f"  Loaded {len(buildings)} buildings.")

        report_rows = []

        insert_fields = [
            "Parcel_Name",
            "Inside_Buildings_Code",
            "Total_Residential_Area",
            "Total_Commercial_Area",
        ]

        total_parcels = int(arcpy.management.GetCount(parcel_lyr)[0])
        arcpy.AddMessage(f"  Processing {total_parcels} parcels …")

        with arcpy.da.SearchCursor(
            parcel_lyr, ["SHAPE@", parcel_name_field]
        ) as p_cur, arcpy.da.InsertCursor(out_table, insert_fields) as i_cur:

            for parcel_geom, parcel_name in p_cur:
                if parcel_geom is None:
                    arcpy.AddWarning(
                        f"Parcel '{parcel_name}' has no geometry – skipped."
                    )
                    continue

                codes = []
                res_area = 0.0
                com_area = 0.0

                for bld in buildings:
                    # A building is "inside" the parcel when their intersection
                    # equals the building itself (centroid check is faster but
                    # containment is more accurate for the task spec).
                    try:
                        if parcel_geom.contains(bld["geom"]):
                            codes.append(bld["code"])
                            if bld["use"] == "resd":
                                res_area += bld["area"]
                            elif bld["use"] == "com":
                                com_area += bld["area"]
                    except Exception as e:
                        arcpy.AddWarning(
                            f"Geometry error for building '{bld['code']}': {e}"
                        )

                codes_str = ", ".join(codes) if codes else ""

                i_cur.insertRow(
                    [
                        str(parcel_name),
                        codes_str,
                        round(res_area, 4),
                        round(com_area, 4),
                    ]
                )

                report_rows.append(
                    {
                        "Parcel_Name": str(parcel_name),
                        "Inside_Buildings_Code": codes,
                        "Total_Residential_Area": round(res_area, 4),
                        "Total_Commercial_Area": round(com_area, 4),
                    }
                )

        arcpy.AddMessage(f"Inserted {len(report_rows)} records into the output table.")

        json_str = json.dumps(report_rows, ensure_ascii=False, indent=4)
        parameters[4].value = json_str
        arcpy.AddMessage("JSON report attached to output parameter 'Report JSON'.")

        arcpy.AddMessage("=" * 60)
        arcpy.AddMessage("Generate Parcel Report – completed successfully.")
        arcpy.AddMessage("=" * 60)

    def postExecute(self, parameters):
        return
