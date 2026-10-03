"""
domain_pools.py
----------------
Static domain knowledge used to generate a COHERENT synthetic PHARMA
enterprise universe, instead of independently-random documents. Every
project below is assigned a fixed subset of these pools, so facts
generated within a project are internally consistent and
cross-referenceable (the same table/KPI/system names recur across a
project's URS -> FRS -> SOP -> Data Dictionary -> Images).

Domain: a pharmaceutical company's internal data warehouse (DWH) program,
covering the subject areas a pharma DWH typically has to integrate:
clinical operations, manufacturing/GMP, regulatory affairs,
pharmacovigilance (drug safety), quality assurance, and supply chain.
"""

SUBJECT_AREAS = [
    "ClinicalOperations", "Manufacturing", "RegulatoryAffairs",
    "Pharmacovigilance", "QualityAssurance", "SupplyChain",
]

SOURCE_SYSTEMS_BY_AREA = {
    "ClinicalOperations": ["Medidata Rave EDC", "Veeva Vault CTMS"],
    "Manufacturing": ["SAP QM", "Werum PAS-X MES"],
    "RegulatoryAffairs": ["Veeva Vault RIM", "SAP DMS"],
    "Pharmacovigilance": ["Oracle Argus Safety", "ArisGlobal LifeSphere"],
    "QualityAssurance": ["TrackWise QMS", "SAP QM"],
    "SupplyChain": ["SAP EWM", "Controlant Cold-Chain Monitoring"],
}

FACT_TABLES_BY_AREA = {
    "ClinicalOperations": ["FACT_CLINICAL_VISIT", "FACT_PROTOCOL_DEVIATION"],
    "Manufacturing": ["FACT_BATCH_RECORD", "FACT_YIELD"],
    "RegulatoryAffairs": ["FACT_SUBMISSION", "FACT_HEALTH_AUTHORITY_QUERY"],
    "Pharmacovigilance": ["FACT_ADVERSE_EVENT", "FACT_CASE_INTAKE"],
    "QualityAssurance": ["FACT_DEVIATION", "FACT_CAPA"],
    "SupplyChain": ["FACT_SHIPMENT", "FACT_COLD_CHAIN_EXCURSION"],
}

DIM_TABLES_BY_AREA = {
    "ClinicalOperations": ["DIM_PATIENT", "DIM_SITE", "DIM_STUDY"],
    "Manufacturing": ["DIM_BATCH", "DIM_PRODUCT", "DIM_EQUIPMENT"],
    "RegulatoryAffairs": ["DIM_HEALTH_AUTHORITY", "DIM_PRODUCT"],
    "Pharmacovigilance": ["DIM_PATIENT", "DIM_DRUG_PRODUCT", "DIM_REPORTER"],
    "QualityAssurance": ["DIM_SITE", "DIM_PRODUCT"],
    "SupplyChain": ["DIM_WAREHOUSE", "DIM_DISTRIBUTOR"],
}

STAGING_PREFIX = "STG"

KPIS_BY_AREA = {
    "ClinicalOperations": ["Patient Enrollment Rate", "Protocol Deviation Rate", "Time to Database Lock"],
    "Manufacturing": ["Batch Release Cycle Time", "First Pass Yield", "Out-of-Specification Rate"],
    "RegulatoryAffairs": ["Submission Cycle Time", "Health Authority Approval Rate"],
    "Pharmacovigilance": ["Serious Adverse Event Rate", "Case Processing Time"],
    "QualityAssurance": ["CAPA Closure Rate", "Deviation Recurrence Rate"],
    "SupplyChain": ["On-Time Delivery Rate", "Cold-Chain Excursion Rate"],
}

SCD_TYPES = {
    "Type 1": "overwrite the existing record with no history retained",
    "Type 2": "insert a new row with a new surrogate key and effective/expiry dates to preserve full history",
    "Type 3": "add a 'previous value' column to retain only the immediately prior value",
}

LOAD_FREQUENCIES = [
    "Nightly batch (02:00 UTC)",
    "Hourly micro-batch",
    "Near-real-time via CDC (Change Data Capture)",
    "Weekly full refresh (Sunday 01:00 UTC)",
]

DATA_TYPES = ["VARCHAR(100)", "VARCHAR(255)", "DECIMAL(18,2)", "INTEGER", "DATE", "TIMESTAMP", "BOOLEAN"]

VALIDATION_RULES = [
    "must not be NULL",
    "must be unique within the source system",
    "must match a value in the corresponding dimension table",
    "must fall within a predefined reference list",
    "must be greater than zero",
    "must conform to ISO 8601 date format",
]

FIELD_NAMES = ["ID", "CODE", "STATUS", "AMOUNT", "CREATED_DATE", "UPDATED_DATE", "SITE_ID", "OWNER_ID", "COUNTRY"]

ROLES = [
    "Data Engineer", "Clinical Data Manager", "QA Specialist",
    "Regulatory Affairs Associate", "Pharmacovigilance Officer",
    "DWH Architect", "Data Steward", "Validation Engineer",
]

AUTHORS = ["A. Mehta", "R. Fernandes", "S. Kapoor", "P. Chaudhari", "N. Iyer", "K. Bansal", "T. Rao", "L. Fontaine"]

PROJECT_NAME_TEMPLATES = {
    "ClinicalOperations": "DWH Clinical Operations Analytics",
    "Manufacturing": "DWH Manufacturing Quality Analytics",
    "RegulatoryAffairs": "DWH Regulatory Submissions Tracking",
    "Pharmacovigilance": "DWH Pharmacovigilance Safety Analytics",
    "QualityAssurance": "DWH Quality Management Analytics",
    "SupplyChain": "DWH Cold-Chain Supply Visibility",
}

# GxP / regulatory compliance phrases used in Constraints sections, to make
# the corpus read as genuinely pharma rather than generic-DWH-with-renamed-tables.
COMPLIANCE_CONSTRAINTS_BY_AREA = {
    "ClinicalOperations": "All patient-level data must comply with GCP (Good Clinical Practice) and be de-identified before leaving the clinical data warehouse layer.",
    "Manufacturing": "All batch genealogy data is subject to GMP (Good Manufacturing Practice) record-retention rules and 21 CFR Part 11 electronic-record requirements.",
    "RegulatoryAffairs": "Submission records must retain full audit trail per 21 CFR Part 11 and be retained for the product's full regulatory lifecycle.",
    "Pharmacovigilance": "Adverse event data is subject to ICH E2B(R3) reporting timelines and cannot be modified after case lock without a documented amendment.",
    "QualityAssurance": "Deviation and CAPA records must remain immutable after closure per GxP audit-trail requirements.",
    "SupplyChain": "Cold-chain temperature excursion records must be retained per GDP (Good Distribution Practice) and linked to the affected batch genealogy.",
}
