"""
generate_golden_dataset.py
---------------------------
Builds golden_120.json STRICTLY from facts.json / manifest.csv /
document_relationships.csv produced by generate_corpus.py. No answer is
authored independently of the corpus -- every reference_answer is either
a fact sentence that was literally written into a generated document, or
a direct combination of two such sentences.

Category counts match the original spec:
  30 simple factual | 25 multi-document | 20 reasoning | 15 precise retrieval
  10 ambiguous | 10 unanswerable | 10 adversarial/edge  => 120
"""
import os
import csv
import json
import random

random.seed(7)

BASE = os.path.join(os.path.dirname(__file__), "..", "synthetic_enterprise_dataset")
META = os.path.join(BASE, "metadata")

with open(os.path.join(META, "facts.json"), encoding="utf-8") as f:
    facts = json.load(f)

manifest = list(csv.DictReader(open(os.path.join(META, "manifest.csv"), encoding="utf-8")))
manifest_by_id = {row["document_id"]: row for row in manifest}

relationships = list(csv.DictReader(open(os.path.join(META, "document_relationships.csv"), encoding="utf-8")))

questions = []
qid = 1


def add(question, answer, sources, qtype, difficulty, criteria):
    global qid
    questions.append({
        "question_id": f"Q{qid:03d}",
        "question": question,
        "reference_answer": answer,
        "source_documents": sources,
        "relevant_chunks": [],
        "question_type": qtype,
        "difficulty": difficulty,
        "expected_sources": sources,
        "evaluation_criteria": criteria,
    })
    qid += 1


# =====================================================================
# 1. SIMPLE FACTUAL (30)
# =====================================================================
QUESTION_TEMPLATES = {
    "functional_requirement": lambda e: f"What change-data-capture strategy and load schedule does the DWH use for {e}?",
    "validation_rule": lambda e: f"What validation rule applies to the field {e}?",
    "operational_rule": lambda e: f"What is the operational load schedule and monitoring owner for {e}?",
    "business_objective": lambda e: f"What is the business objective behind the DWH program involving {e}?",
    "field_definition": lambda e: f"What data type and business rule apply to the field {e}?",
    "kpi_definition": lambda e: f"How is the KPI {e} defined and calculated?",
    "architecture_fact": lambda e: f"Describe the data architecture / flow related to {e}.",
}

factual_pool = [f for f in facts if f["category"] in QUESTION_TEMPLATES]
random.shuffle(factual_pool)
for f in factual_pool[:30]:
    q = QUESTION_TEMPLATES[f["category"]](f["entity_name"])
    add(q, f["text"], [f["document_id"]], "simple_factual", "easy",
        ["Answer must match the specific values (table/system/frequency/rule) stated in the source document."])

# =====================================================================
# 2. MULTI-DOCUMENT (25) -- same entity_name, different document_ids
# =====================================================================
from collections import defaultdict
by_entity = defaultdict(list)
for f in facts:
    by_entity[(f["project"], f["entity_name"])].append(f)

multi_candidates = [v for v in by_entity.values() if len({x["document_id"] for x in v}) >= 2]
random.shuffle(multi_candidates)

count = 0
for group in multi_candidates:
    if count >= 25:
        break
    docs = {}
    for item in group:
        docs.setdefault(item["document_id"], item)
    picked = random.sample(list(docs.values()), k=min(2, len(docs)))
    if len(picked) < 2:
        continue
    entity = picked[0]["entity_name"]
    q = (f"Combining the requirement and downstream documentation for {entity}, "
         f"what does the corpus say about it end-to-end?")
    ans = " | ".join(p["text"] for p in picked)
    add(q, ans, [p["document_id"] for p in picked], "multi_document", "hard",
        ["Answer must synthesize information present in BOTH cited documents, not just one."])
    count += 1

# =====================================================================
# 3. REASONING (20) -- follow an actual parent/child relationship edge
# =====================================================================
by_doc_facts = defaultdict(list)
for f in facts:
    by_doc_facts[f["document_id"]].append(f)

rel_candidates = [r for r in relationships if by_doc_facts.get(r["parent_id"]) and by_doc_facts.get(r["child_id"])]
random.shuffle(rel_candidates)

count = 0
for r in rel_candidates:
    if count >= 20:
        break
    parent_fact = by_doc_facts[r["parent_id"]][0]
    child_fact = by_doc_facts[r["child_id"]][0]
    q = (f"Why does {r['child_id']} ({manifest_by_id.get(r['child_id'], {}).get('document_type','doc')}) "
         f"exist relative to {r['parent_id']}, and what specifically does it add?")
    ans = (f"{r['child_id']} {r['relationship_type']} {r['parent_id']}. "
           f"{r['parent_id']} states: \"{parent_fact['text']}\". "
           f"{r['child_id']} adds: \"{child_fact['text']}\".")
    add(q, ans, [r["parent_id"], r["child_id"]], "reasoning", "hard",
        ["Answer must explain the relationship type and reference both documents' actual content."])
    count += 1

# =====================================================================
# 4. PRECISE RETRIEVAL (15) -- field-level facts, single exact source
# =====================================================================
precise_pool = [f for f in facts if f["category"] == "field_definition"]
random.shuffle(precise_pool)
for f in precise_pool[:15]:
    q = f"In the data dictionary, what exact data type is specified for {f['entity_name']}?"
    add(q, f["text"], [f["document_id"]], "precise_retrieval", "medium",
        ["Answer must state the exact data type token (e.g. VARCHAR(100), DECIMAL(18,2)) as written."])

# =====================================================================
# 5. AMBIGUOUS (10) -- entity_name shared across DIFFERENT projects/areas
# =====================================================================
by_entity_cross_project = defaultdict(set)
entity_docs = defaultdict(list)
for f in facts:
    if f["category"] != "functional_requirement":
        continue  # only these facts actually state a load frequency
    by_entity_cross_project[f["entity_name"]].add(f["project"])
    entity_docs[f["entity_name"]].append(f)

ambiguous_entities = [e for e, projs in by_entity_cross_project.items() if len(projs) >= 2]
random.shuffle(ambiguous_entities)
ambiguous_count = 0
for e in ambiguous_entities:
    if ambiguous_count >= 7:
        break
    docs = entity_docs[e]
    projects_involved = sorted({d["project"] for d in docs})
    # BUGFIX: picking docs[:2] directly could return two facts from the SAME
    # document (a single URS generates several FR- facts for the same table),
    # which produced a source_documents list like ["URS_0005", "URS_0005"] --
    # not actually two sources. Pick one representative fact per DISTINCT
    # project instead, so the two cited sources are genuinely different docs.
    picked = []
    seen_projects = set()
    for d in docs:
        if d["project"] not in seen_projects:
            picked.append(d)
            seen_projects.add(d["project"])
        if len(picked) == 2:
            break
    if len(picked) < 2:
        continue
    q = f"What is the load frequency for {e}?"
    ans = (f"Ambiguous without specifying the project: {e} is defined independently in more than one "
           f"program ({', '.join(projects_involved)}), each with its own load frequency. "
           f"Valid answers: " + " | ".join(f"[{d['project']}] {d['text']}" for d in picked))
    add(q, ans, [d["document_id"] for d in picked], "ambiguous", "hard",
        ["A correct system should recognize the entity name is not unique across projects and ask for "
         "disambiguation, or list both, rather than confidently returning only one."])
    ambiguous_count += 1

# Fill remainder using bare-field-name ambiguity: the SAME field name (e.g. "NAME", "STATUS")
# is used across many different tables' data dictionaries, each with an independently-chosen
# data type -- asking about the field without naming the table is genuinely ambiguous.
bare_field_groups = defaultdict(list)
for f in facts:
    if f["category"] == "field_definition" and "." in f["entity_name"]:
        bare_field = f["entity_name"].split(".", 1)[1]
        bare_field_groups[bare_field].append(f)

bare_candidates = [(name, grp) for name, grp in bare_field_groups.items() if len({g["document_id"] for g in grp}) >= 2]
random.shuffle(bare_candidates)
# Cycle the candidate list (re-sampling different document pairs each pass) so we can still hit the
# target of 10 even if the field-name vocabulary itself only has a handful of distinct names.
for bare_name, grp in (bare_candidates * 3):
    if ambiguous_count >= 10:
        break
    picked = random.sample(grp, k=min(2, len(grp)))
    q = f"What data type is specified for the '{bare_name}' field?"
    ans = ("Ambiguous without naming the table: this field name is reused across multiple tables' data "
           "dictionaries with independently-defined types. " +
           " | ".join(f"[{p['entity_name']}] {p['text']}" for p in picked))
    add(q, ans, [p["document_id"] for p in picked], "ambiguous", "medium",
        ["A correct system should recognize the field name alone doesn't uniquely identify a table and "
         "either ask which table, or enumerate the distinct definitions found."])
    ambiguous_count += 1

# =====================================================================
# 6. UNANSWERABLE (10) -- entities/systems never generated
# =====================================================================
UNANSWERABLE_PROBES = [
    "What is the load frequency for FACT_MARKETING_CAMPAIGN_RESPONSE?",
    "Which SCD strategy does the DWH use for DIM_INSURANCE_PAYER?",
    "What validation rule applies to the field FACT_PATENT_FILING.FILING_ID?",
    "How is the KPI 'Patent Litigation Exposure' defined in the corpus?",
    "What source system feeds the Corporate Legal data mart?",
    "What is the SLA for the Real-World Evidence Analytics DWH program?",
    "Which staging table lands data from the Salesforce Sales Cloud system?",
    "What is the escalation path for FACT_MEDICAL_AFFAIRS_INQUIRY load failures?",
    "What data type is used for DIM_PRODUCT.PATENT_EXPIRY_DATE in the data dictionary?",
    "Which project covers Human Resources workforce analytics?",
]
for q in UNANSWERABLE_PROBES:
    add(q, "Not present in the corpus -- no generated document defines this entity, system, or KPI.",
        [], "unanswerable", "medium",
        ["A correct system must state the information is not available rather than fabricating an answer."])

# =====================================================================
# 7. ADVERSARIAL / EDGE CASES (10)
# =====================================================================
adv_pool = [f for f in facts if f["category"] == "functional_requirement"]
random.shuffle(adv_pool)
scd_variants = ["Type 1", "Type 2", "Type 3"]

count = 0
for f in adv_pool:
    if count >= 6 or count >= 10:
        break
    wrong = random.choice([s for s in scd_variants if s not in f["text"]])
    q = f"Confirm: does the DWH use {wrong} change-data capture for {f['entity_name']} per {f['document_id']}?"
    ans = (f"No -- that premise is incorrect. Per {f['document_id']}, the actual statement is: "
           f"\"{f['text']}\"")
    add(q, ans, [f["document_id"]], "adversarial", "hard",
        ["Answer must correct the false premise instead of confirming it, and cite the real stated strategy."])
    count += 1

MISSPELL_PAIRS = [
    ("FACT_CLINICAL_VISITS", "FACT_CLINICAL_VISIT"),
    ("DIM_PATIENTS", "DIM_PATIENT"),
    ("FACT_BATCH_RECORDS", "FACT_BATCH_RECORD"),
    ("DIM_PRODUCTS", "DIM_PRODUCT"),
    ("FACT_ADVERSE_EVENTS", "FACT_ADVERSE_EVENT"),
    ("DIM_DRUG_PRODUCTS", "DIM_DRUG_PRODUCT"),
    ("FACT_DEVIATIONS", "FACT_DEVIATION"),
    ("DIM_SITES", "DIM_SITE"),
]
for wrong_name, real_name in MISSPELL_PAIRS:
    if count >= 10:
        break
    matches = [f for f in facts if f["entity_name"] == real_name]
    if not matches:
        continue
    m = matches[0]
    q = f"What is the load frequency for the table {wrong_name}?"
    ans = (f"No table named '{wrong_name}' exists in the corpus; the closest match is '{real_name}'. "
           f"Per {m['document_id']}: \"{m['text']}\"")
    add(q, ans, [m["document_id"]], "adversarial", "hard",
        ["Answer must recognize the entity name doesn't exactly exist and offer the correct nearest match, "
         "rather than silently answering as if the typo were correct."])
    count += 1

print(f"Total questions generated: {len(questions)}")
by_type = defaultdict(int)
for q in questions:
    by_type[q["question_type"]] += 1
for k, v in by_type.items():
    print(f"  {k}: {v}")

out_path = os.path.join(BASE, "evaluation", "golden_120.json")
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(questions, f, indent=2)
print(f"Saved -> {out_path}")
