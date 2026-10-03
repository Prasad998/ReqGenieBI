"""
generate_corpus.py
-------------------
Builds the synthetic DWH enterprise corpus end-to-end:

  domain pools -> per-project documents -> real files (docx/xlsx/png)
                -> manifest.csv + document_relationships.csv + taxonomy.json
                -> facts.json (ground-truth sentences, used by the golden
                   dataset generator so answers are never invented separately)

NOTE ON SCALE: this generates the FULL 5,000-document target from the spec
(pharma DWH domain -- see domain_pools.py). COUNTS below is a plain dict,
so it can be scaled down again for a faster test run by editing it.
"""
import os
import csv
import json
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))

from domain_pools import (
    SUBJECT_AREAS, FACT_TABLES_BY_AREA, DIM_TABLES_BY_AREA, PROJECT_NAME_TEMPLATES,
    AUTHORS,
)
from content_builders import (
    make_urs, make_frs, make_sop, make_brd, make_technical,
    make_data_dictionary, make_kpi_sheet, make_image,
    render_docx, render_xlsx, render_image,
)

SEED = 42
RNG = random.Random(SEED)

# ---------------------------------------------------------------------
# CONFIG -- document counts. Set to the FULL target from the spec.
# Kept as a separate constant (not hardcoded inline) so it can be scaled
# down again by editing this dict, the same way the first (250-doc) pass
# of this project was built.
# ---------------------------------------------------------------------
COUNTS = {
    "URS": 700,
    "FRS": 800,
    "BRD": 500,
    "SOP": 500,
    "Technical": 400,
    "DataDictionary": 600,
    "KPIReference": 500,
    "Image": 1000,
}
FULL_SCALE_COUNTS = dict(COUNTS)  # this run IS the full-scale target

OUT_ROOT = os.path.join(os.path.dirname(__file__), "..", "synthetic_enterprise_dataset")
DOC_ROOT = os.path.join(OUT_ROOT, "documents")
META_ROOT = os.path.join(OUT_ROOT, "metadata")

for sub in ["docx/urs", "docx/frs", "docx/brd", "docx/sop", "docx/technical",
            "excel/data_dictionary", "excel/kpi", "images"]:
    os.makedirs(os.path.join(DOC_ROOT, sub), exist_ok=True)
os.makedirs(META_ROOT, exist_ok=True)

manifest_rows = []
relationships = []  # (parent_id, child_id, relationship_type)
all_facts = []
project_docs = {}  # project_name -> list of doc summary dicts (for relationship lookup)


def register(project_name, rec, doc_type, file_path):
    project_docs.setdefault(project_name, []).append(rec)
    manifest_rows.append({
        "document_id": rec["doc_id"],
        "document_type": doc_type,
        "domain": rec["area"],
        "project": rec["project"],
        "version": "1.0",
        "title": rec["title"],
        "created_date": "2025-01-15",
        "author": RNG.choice(AUTHORS),
        "keywords": rec.get("entity", ""),
        "file_path": os.path.relpath(file_path, OUT_ROOT).replace("\\", "/"),
    })


def build_projects():
    projects = []
    for area in SUBJECT_AREAS:
        projects.append({"name": PROJECT_NAME_TEMPLATES[area], "subject_area": area})
    return projects


def round_robin(items, n):
    out = []
    i = 0
    while len(out) < n:
        out.append(items[i % len(items)])
        i += 1
    return out


def main():
    projects = build_projects()

    # ---------------- URS ----------------
    urs_records = []
    for i, project in enumerate(round_robin(projects, COUNTS["URS"]), start=1):
        doc_id = f"URS_{i:04d}"
        rec, facts = make_urs(RNG, doc_id, project)
        path = os.path.join(DOC_ROOT, "docx", "urs", f"{doc_id}.docx")
        render_docx(path, rec["title"], rec["sections"])
        register(project["name"], rec, "URS", path)
        all_facts.extend(facts)
        urs_records.append(rec)

    # ---------------- FRS (child of URS, allow repeats to hit target count) ----------------
    frs_records = []
    for i in range(1, COUNTS["FRS"] + 1):
        parent = urs_records[(i - 1) % len(urs_records)]
        project = next(p for p in projects if p["name"] == parent["project"])
        doc_id = f"FRS_{i:04d}"
        rec, facts = make_frs(RNG, doc_id, project, parent)
        path = os.path.join(DOC_ROOT, "docx", "frs", f"{doc_id}.docx")
        render_docx(path, rec["title"], rec["sections"])
        register(project["name"], rec, "FRS", path)
        all_facts.extend(facts)
        relationships.append((parent["doc_id"], doc_id, "elaborates"))
        frs_records.append(rec)

    # ---------------- SOP (child of FRS) ----------------
    for i in range(1, COUNTS["SOP"] + 1):
        parent = frs_records[(i - 1) % len(frs_records)]
        project = next(p for p in projects if p["name"] == parent["project"])
        doc_id = f"SOP_{i:04d}"
        rec, facts = make_sop(RNG, doc_id, project, parent)
        path = os.path.join(DOC_ROOT, "docx", "sop", f"{doc_id}.docx")
        render_docx(path, rec["title"], rec["sections"])
        register(project["name"], rec, "SOP", path)
        all_facts.extend(facts)
        relationships.append((parent["doc_id"], doc_id, "operationalizes"))

    # ---------------- BRD (references multiple URS from same project) ----------------
    urs_by_project = {}
    for u in urs_records:
        urs_by_project.setdefault(u["project"], []).append(u)

    for i, project in enumerate(round_robin(projects, COUNTS["BRD"]), start=1):
        candidates = urs_by_project.get(project["name"], [])
        k = min(3, len(candidates)) or 1
        child_urs = RNG.sample(candidates, k=k) if candidates else []
        doc_id = f"BRD_{i:04d}"
        rec, facts = make_brd(RNG, doc_id, project, child_urs if child_urs else urs_records[:1])
        path = os.path.join(DOC_ROOT, "docx", "brd", f"{doc_id}.docx")
        render_docx(path, rec["title"], rec["sections"])
        register(project["name"], rec, "BRD", path)
        all_facts.extend(facts)
        for uid in rec["related"]:
            relationships.append((doc_id, uid, "references"))

    # ---------------- Technical ----------------
    tech_records = []
    for i, project in enumerate(round_robin(projects, COUNTS["Technical"]), start=1):
        doc_id = f"TECH_{i:04d}"
        rec, facts = make_technical(RNG, doc_id, project)
        path = os.path.join(DOC_ROOT, "docx", "technical", f"{doc_id}.docx")
        render_docx(path, rec["title"], rec["sections"])
        register(project["name"], rec, "Technical", path)
        all_facts.extend(facts)
        tech_records.append(rec)
        # relate to an FRS in the same project sharing the same table, if any
        match = next((f for f in frs_records if f["project"] == project["name"] and f["entity"] == rec["entity"]), None)
        if match:
            relationships.append((doc_id, match["doc_id"], "implements"))

    # ---------------- Data Dictionary (Excel) ----------------
    dd_records = []
    for i, project in enumerate(round_robin(projects, COUNTS["DataDictionary"]), start=1):
        area = project["subject_area"]
        table = RNG.choice(FACT_TABLES_BY_AREA[area] + DIM_TABLES_BY_AREA[area])
        doc_id = f"DD_{i:04d}"
        rec, facts = make_data_dictionary(RNG, doc_id, project, table)
        path = os.path.join(DOC_ROOT, "excel", "data_dictionary", f"{doc_id}.xlsx")
        render_xlsx(path, rec["sheet_name"], rec["header"], rec["rows"])
        register(project["name"], rec, "DataDictionary", path)
        all_facts.extend(facts)
        dd_records.append(rec)
        match = next((f for f in frs_records if f["project"] == project["name"] and f["entity"] == table), None)
        if match:
            relationships.append((match["doc_id"], doc_id, "documents_fields_of"))

    # ---------------- KPI Reference (Excel) ----------------
    kpi_records = []
    for i, project in enumerate(round_robin(projects, COUNTS["KPIReference"]), start=1):
        doc_id = f"KPI_{i:04d}"
        rec, facts = make_kpi_sheet(RNG, doc_id, project)
        path = os.path.join(DOC_ROOT, "excel", "kpi", f"{doc_id}.xlsx")
        render_xlsx(path, rec["sheet_name"], rec["header"], rec["rows"])
        register(project["name"], rec, "KPIReference", path)
        all_facts.extend(facts)
        kpi_records.append(rec)
        match = next((b for b in project_docs.get(project["name"], []) if b.get("entity") == rec["entity"]), None)
        if match and match["doc_id"] != doc_id:
            relationships.append((doc_id, match["doc_id"], "quantifies"))

    # ---------------- Images ----------------
    kinds = ["architecture", "er", "process"]
    for i, project in enumerate(round_robin(projects, COUNTS["Image"]), start=1):
        kind = kinds[i % len(kinds)]
        related_pool = [d["doc_id"] for d in project_docs.get(project["name"], [])]
        related = RNG.sample(related_pool, k=min(2, len(related_pool))) if related_pool else []
        doc_id = f"IMG_{i:04d}"
        rec, facts = make_image(RNG, doc_id, project, kind, related)
        path = os.path.join(DOC_ROOT, "images", f"{doc_id}.png")
        render_image(path, rec["title"], rec["boxes"])
        register(project["name"], rec, "Image", path)
        all_facts.extend(facts)
        for rid in related:
            relationships.append((doc_id, rid, "illustrates"))

    # ---------------- write manifest / relationships / taxonomy / facts ----------------
    manifest_path = os.path.join(META_ROOT, "manifest.csv")
    with open(manifest_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()))
        writer.writeheader()
        writer.writerows(manifest_rows)

    rel_path = os.path.join(META_ROOT, "document_relationships.csv")
    with open(rel_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["parent_id", "child_id", "relationship_type"])
        writer.writerows(relationships)

    taxonomy = {
        "subject_areas": SUBJECT_AREAS,
        "document_types": list(COUNTS.keys()),
        "projects": [p["name"] for p in projects],
        "counts_generated": COUNTS,
        "counts_full_scale_target": FULL_SCALE_COUNTS,
    }
    with open(os.path.join(META_ROOT, "taxonomy.json"), "w", encoding="utf-8") as f:
        json.dump(taxonomy, f, indent=2)

    with open(os.path.join(META_ROOT, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(all_facts, f, indent=2)

    print(f"Generated {len(manifest_rows)} documents across {len(projects)} projects.")
    print(f"Relationships: {len(relationships)}")
    print(f"Facts captured for golden-dataset grounding: {len(all_facts)}")


if __name__ == "__main__":
    main()
