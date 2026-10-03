"""
content_builders.py
--------------------
Builds structured content dicts for each DWH document type from the
domain pools, and renders them to real files (docx / xlsx / png).

Every generated sentence is captured as a "fact" record (document_id,
entity_name, text, category) so the golden-dataset generator can build
question/answer pairs that are strictly grounded in what was actually
written into the corpus -- never invented separately.
"""
import os
import random
from docx import Document
from docx.shared import Pt, Inches
import openpyxl
from PIL import Image, ImageDraw, ImageFont

from domain_pools import (
    SOURCE_SYSTEMS_BY_AREA, FACT_TABLES_BY_AREA, DIM_TABLES_BY_AREA,
    KPIS_BY_AREA, SCD_TYPES, LOAD_FREQUENCIES, DATA_TYPES, VALIDATION_RULES,
    ROLES, AUTHORS, STAGING_PREFIX, FIELD_NAMES, COMPLIANCE_CONSTRAINTS_BY_AREA,
)


def _pick(rng, pool):
    return rng.choice(pool)


# ---------------------------------------------------------------------
# URS
# ---------------------------------------------------------------------
def make_urs(rng, doc_id, project, n_reqs=4):
    area = project["subject_area"]
    table = _pick(rng, FACT_TABLES_BY_AREA[area] + DIM_TABLES_BY_AREA[area])
    system = _pick(rng, SOURCE_SYSTEMS_BY_AREA[area])
    kpi = _pick(rng, KPIS_BY_AREA[area])

    facts = []
    reqs = []
    for i in range(1, n_reqs + 1):
        scd = _pick(rng, list(SCD_TYPES.keys()))
        freq = _pick(rng, LOAD_FREQUENCIES)
        text = (
            f"FR-{doc_id[-4:]}{i:02d}: The DWH shall load {table} from {system} "
            f"using a {scd} change-data strategy ({SCD_TYPES[scd]}), refreshed via a "
            f"{freq.lower()} schedule, to support {kpi} reporting."
        )
        reqs.append(text)
        facts.append({
            "document_id": doc_id, "document_type": "URS", "project": project["name"],
            "subject_area": area, "entity_type": "table", "entity_name": table,
            "text": text, "category": "functional_requirement",
        })

    sections = [
        ("Purpose", "paragraph",
         f"This User Requirement Specification defines business requirements for the {project['name']} "
         f"initiative, specifically the ingestion and reporting needs around {table} sourced from {system}."),
        ("Scope", "paragraph",
         f"In scope: extraction, transformation, and loading of {table} into the enterprise data warehouse "
         f"to support {kpi} reporting for the {area} business domain. Out of scope: source-system changes."),
        ("Business Context", "paragraph",
         f"The {area} business unit currently relies on manual extracts from {system}. Reporting on {kpi} "
         f"is delayed and error-prone without a governed, automated warehouse feed."),
        ("Stakeholders", "bullets",
         [f"{_pick(rng, ROLES)} - {area} team" for _ in range(3)]),
        ("Functional Requirements", "bullets", reqs),
        ("Constraints", "bullets", [
            f"Source system {system} exposes data via nightly extract files only.",
            f"All PII fields in {table} must be masked in non-production environments.",
            COMPLIANCE_CONSTRAINTS_BY_AREA[area],
        ]),
        ("Acceptance Criteria", "bullets", [
            f"{table} is queryable in the DWH within 4 hours of source refresh.",
            f"{kpi} dashboard values reconcile with source system totals within 0.1%.",
        ]),
    ]
    title = f"User Requirement Specification - {table} Reporting ({project['name']})"
    return {
        "doc_id": doc_id, "title": title, "sections": sections,
        "project": project["name"], "area": area, "entity": table,
    }, facts


# ---------------------------------------------------------------------
# FRS (child of a URS)
# ---------------------------------------------------------------------
def make_frs(rng, doc_id, project, parent_urs):
    area = project["subject_area"]
    table = parent_urs["entity"]
    fields = rng.sample(FIELD_NAMES, k=4)

    facts = []
    rules = []
    for f in fields:
        dtype = _pick(rng, DATA_TYPES)
        rule = _pick(rng, VALIDATION_RULES)
        text = f"Field {table}.{f} ({dtype}) {rule}."
        rules.append(text)
        facts.append({
            "document_id": doc_id, "document_type": "FRS", "project": project["name"],
            "subject_area": area, "entity_type": "field", "entity_name": f"{table}.{f}",
            "text": text, "category": "validation_rule",
        })

    sections = [
        ("Functional Overview", "paragraph",
         f"This FRS elaborates {parent_urs['doc_id']} into system-level behavior for loading {table}."),
        ("Input/Output", "paragraph",
         f"Input: nightly extract file from source system. Output: {table} in the DWH presentation layer."),
        ("Validation Rules", "bullets", rules),
        ("Error Handling", "paragraph",
         f"Records in {table} failing validation are routed to a reject queue and retried up to 3 times "
         f"before being escalated to the Data Steward."),
        ("Acceptance Criteria", "bullets", [
            f"100% of {table} records pass validation or are logged with a reject reason.",
        ]),
    ]
    title = f"Functional Requirement Specification - {table} Load Rules ({project['name']})"
    return {
        "doc_id": doc_id, "title": title, "sections": sections,
        "project": project["name"], "area": area, "entity": table,
        "parent": parent_urs["doc_id"],
    }, facts


# ---------------------------------------------------------------------
# SOP (child of FRS)
# ---------------------------------------------------------------------
def make_sop(rng, doc_id, project, parent_frs):
    area = project["subject_area"]
    table = parent_frs["entity"]
    freq = _pick(rng, LOAD_FREQUENCIES)

    text = f"The {table} load runs on a {freq.lower()} schedule and must be monitored by the on-call Data Engineer."
    facts = [{
        "document_id": doc_id, "document_type": "SOP", "project": project["name"],
        "subject_area": area, "entity_type": "table", "entity_name": table,
        "text": text, "category": "operational_rule",
    }]

    sections = [
        ("Purpose", "paragraph", f"Defines the operational procedure for monitoring the {table} load."),
        ("Responsibilities", "bullets", [f"{_pick(rng, ROLES)} owns day-to-day monitoring."]),
        ("Procedure", "bullets", [
            text,
            f"On failure, re-run the {table} job manually from the orchestration tool and notify the Data Steward.",
        ]),
        ("Escalation", "paragraph",
         f"If {table} fails to load for 2 consecutive cycles, escalate to the DWH Architect."),
        ("Compliance", "paragraph", COMPLIANCE_CONSTRAINTS_BY_AREA[area]),
    ]
    title = f"Standard Operating Procedure - {table} Load Monitoring ({project['name']})"
    return {
        "doc_id": doc_id, "title": title, "sections": sections,
        "project": project["name"], "area": area, "entity": table,
        "parent": parent_frs["doc_id"],
    }, facts


# ---------------------------------------------------------------------
# BRD (references multiple URS)
# ---------------------------------------------------------------------
def make_brd(rng, doc_id, project, child_urs_list):
    area = project["subject_area"]
    kpi = _pick(rng, KPIS_BY_AREA[area])
    urs_ids = [u["doc_id"] for u in child_urs_list]

    text = (
        f"The {project['name']} program will improve {kpi} visibility for the {area} business unit by "
        f"consolidating {', '.join(u['entity'] for u in child_urs_list)} into the enterprise DWH."
    )
    facts = [{
        "document_id": doc_id, "document_type": "BRD", "project": project["name"],
        "subject_area": area, "entity_type": "kpi", "entity_name": kpi,
        "text": text, "category": "business_objective",
    }]

    sections = [
        ("Executive Summary", "paragraph", text),
        ("Business Problem", "paragraph",
         f"{area} stakeholders lack a single governed source of truth for {kpi}, leading to conflicting reports."),
        ("Objectives", "bullets", [
            f"Establish a governed DWH feed for {kpi}.",
            "Reduce manual reporting effort by consolidating source extracts.",
        ]),
        ("Requirements", "bullets", [f"See {uid} for detailed requirements." for uid in urs_ids]),
        ("KPIs", "bullets", [kpi]),
        ("Risks", "bullets", ["Source system schema changes without advance notice."]),
    ]
    title = f"Business Requirement Document - {project['name']}"
    return {
        "doc_id": doc_id, "title": title, "sections": sections,
        "project": project["name"], "area": area, "entity": kpi,
        "related": urs_ids,
    }, facts


# ---------------------------------------------------------------------
# Technical / Design Doc
# ---------------------------------------------------------------------
def make_technical(rng, doc_id, project):
    area = project["subject_area"]
    table = _pick(rng, FACT_TABLES_BY_AREA[area])
    system = _pick(rng, SOURCE_SYSTEMS_BY_AREA[area])
    stg = f"{STAGING_PREFIX}_{system.split()[0].upper()}_{table.split('_', 1)[1]}"

    text = f"{system} -> {stg} (staging) -> {table} (DWH presentation layer), orchestrated as a single DAG."
    facts = [{
        "document_id": doc_id, "document_type": "Technical", "project": project["name"],
        "subject_area": area, "entity_type": "table", "entity_name": table,
        "text": text, "category": "architecture_fact",
    }]

    sections = [
        ("Architecture Overview", "paragraph", text),
        ("Data Flow", "bullets", [
            f"Extract from {system} as a flat file.",
            f"Land into {stg} with row-level checksums.",
            f"Transform and load into {table}.",
        ]),
        ("Non-Functional Requirements", "bullets", [
            "End-to-end load must complete within a 4-hour SLA window.",
            "All staging tables are purged after 30 days.",
            "The pipeline must be validated per GAMP 5 computer system validation guidelines before production use.",
        ]),
    ]
    title = f"Technical Design Document - {table} Pipeline ({project['name']})"
    return {
        "doc_id": doc_id, "title": title, "sections": sections,
        "project": project["name"], "area": area, "entity": table,
    }, facts


# ---------------------------------------------------------------------
# Data Dictionary (Excel)
# ---------------------------------------------------------------------
def make_data_dictionary(rng, doc_id, project, table):
    area = project["subject_area"]
    rows = []
    facts = []
    for f in FIELD_NAMES:
        dtype = _pick(rng, DATA_TYPES)
        rule = _pick(rng, VALIDATION_RULES)
        meaning = f"Business meaning of {f} for {table} in the {area} domain."
        rows.append([f"{table}.{f}", dtype, meaning, rule, "Y" if rng.random() > 0.5 else "N"])
        facts.append({
            "document_id": doc_id, "document_type": "DataDictionary", "project": project["name"],
            "subject_area": area, "entity_type": "field", "entity_name": f"{table}.{f}",
            "text": f"{table}.{f} is a {dtype} field where the value {rule}.",
            "category": "field_definition",
        })
    return {
        "doc_id": doc_id, "title": f"Data Dictionary - {table} ({project['name']})",
        "project": project["name"], "area": area, "entity": table,
        "sheet_name": "Data Dictionary",
        "header": ["Field Name", "Data Type", "Business Meaning", "Validation Rule", "PII"],
        "rows": rows,
    }, facts


# ---------------------------------------------------------------------
# KPI Reference (Excel)
# ---------------------------------------------------------------------
def make_kpi_sheet(rng, doc_id, project):
    area = project["subject_area"]
    kpi = _pick(rng, KPIS_BY_AREA[area])
    table = _pick(rng, FACT_TABLES_BY_AREA[area])
    formula = f"SUM({table}.AMOUNT) grouped by {_pick(rng, DIM_TABLES_BY_AREA[area])}"
    owner = _pick(rng, ROLES)
    text = f"{kpi} is defined as {formula}, owned by the {owner}, refreshed {_pick(rng, LOAD_FREQUENCIES).lower()}."
    facts = [{
        "document_id": doc_id, "document_type": "KPIReference", "project": project["name"],
        "subject_area": area, "entity_type": "kpi", "entity_name": kpi,
        "text": text, "category": "kpi_definition",
    }]
    rows = [[kpi, formula, table, _pick(rng, LOAD_FREQUENCIES), owner, "Green > 90%, Red < 75%"]]
    return {
        "doc_id": doc_id, "title": f"KPI Reference - {kpi} ({project['name']})",
        "project": project["name"], "area": area, "entity": kpi,
        "sheet_name": "KPI Definitions",
        "header": ["KPI", "Formula", "Data Source", "Frequency", "Owner", "Threshold"],
        "rows": rows,
    }, facts


# ---------------------------------------------------------------------
# Image (architecture / ER / process diagram) - real PNG via PIL
# ---------------------------------------------------------------------
def make_image(rng, doc_id, project, kind, related_ids):
    area = project["subject_area"]
    if kind == "architecture":
        system = _pick(rng, SOURCE_SYSTEMS_BY_AREA[area])
        table = _pick(rng, FACT_TABLES_BY_AREA[area])
        boxes = [system, "Staging Layer", "DWH Presentation Layer", table]
        caption = f"Architecture diagram: {system} -> Staging -> {table} for {project['name']}."
    elif kind == "er":
        table = _pick(rng, FACT_TABLES_BY_AREA[area])
        dims = DIM_TABLES_BY_AREA[area]
        boxes = [table] + dims
        caption = f"ER diagram: {table} linked to {', '.join(dims)} for {project['name']}."
    else:  # process
        boxes = ["Extract", "Validate", "Transform", "Load", "Reconcile"]
        caption = f"Process flow diagram for the {project['name']} load pipeline."

    facts = [{
        "document_id": doc_id, "document_type": "Image", "project": project["name"],
        "subject_area": area, "entity_type": "diagram", "entity_name": kind,
        "text": caption, "category": "architecture_fact",
    }]
    return {
        "doc_id": doc_id, "title": caption, "project": project["name"], "area": area,
        "kind": kind, "boxes": boxes, "related": related_ids,
    }, facts


# =======================================================================
# RENDERERS
# =======================================================================
def render_docx(path, title, sections):
    doc = Document()
    doc.add_heading(title, level=1)
    for heading, kind, content in sections:
        doc.add_heading(heading, level=2)
        if kind == "paragraph":
            doc.add_paragraph(content)
        elif kind == "bullets":
            for item in content:
                doc.add_paragraph(item, style="List Bullet")
    doc.save(path)


def render_xlsx(path, sheet_name, header, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(header)
    for r in rows:
        ws.append(r)
    wb.save(path)


def render_image(path, title, boxes, size=(900, 500)):
    img = Image.new("RGB", size, color=(250, 250, 252))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    draw.text((20, 15), title[:90], fill=(20, 20, 20), font=font)

    n = len(boxes)
    box_w, box_h = 180, 70
    margin_x = (size[0] - n * box_w - (n - 1) * 40) // 2
    y = size[1] // 2 - box_h // 2
    centers = []
    for i, label in enumerate(boxes):
        x = margin_x + i * (box_w + 40)
        draw.rectangle([x, y, x + box_w, y + box_h], outline=(30, 90, 160), width=3, fill=(225, 235, 250))
        draw.text((x + 10, y + box_h // 2 - 6), label[:22], fill=(10, 10, 10), font=font)
        centers.append((x + box_w, y + box_h // 2, x, y + box_h // 2))

    for i in range(len(centers) - 1):
        x1 = centers[i][0]
        y1 = centers[i][1]
        x2 = centers[i + 1][2]
        y2 = centers[i + 1][3]
        draw.line([x1, y1, x2, y2], fill=(30, 90, 160), width=3)

    img.save(path)
