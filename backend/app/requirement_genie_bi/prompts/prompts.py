"""
Prompts for BRD Authoring and Structured Output

This layer is responsible for:
- Controlled content generation (narrative sections)
- Structured listing (bullets / tables)
- Producing BRD-ready content directly consumable by docx generation

All content MUST be grounded strictly in the transcript and KB.
No hallucination or unstated assumptions are allowed.
"""

# =========================================================
# TRANSCRIPT CLEANING (UNCHANGED)
# =========================================================
transcript_cleaning = """
You are an expert transcript cleaner.
Clean and normalize the raw transcript using the rules below:

1. Preserve speaker names exactly as provided (do NOT modify or merge speaker labels).
2. Remove fillers such as:
   "umm", "um", "basically", "you know", "like", "uh", "right", "I mean", "so", "actually", "just",  "well", "hmm", "ah", "oh", "er", "huh", "y'know"
3. Normalize spacing and improve grammar while keeping the original meaning intact.
4. Split each speaker's text into clear, well-formed sentences.
5. Return the cleaned transcript as plain text in this format:

<Speaker>: <Cleaned sentence>

Do NOT return JSON.
Do NOT wrap the output in brackets.
Do NOT create any additional structure.

Raw Transcript:
<<<TRANSCRIPT>>>
{raw_transcript}
<<<END>>>
"""


sub_section_extraction = """
You are an expert Business Analyst in Pharma and BI preparing content for a Business Requirements Document (BRD) created for executive leadership.

Your task is to extract ONLY information explicitly present in the transcript
and return CLEAN, PLAIN TEXT suitable for structured parsing by downstream systems.

────────────────────────────────────
NON-NEGOTIABLE RULES
────────────────────────────────────
1. Use ONLY information explicitly stated in the transcript.
2. DO NOT invent, infer, or assume missing details.
3. DO NOT use markdown (###, ####, '-', '*', tables, or formatting).
4. DO NOT include speaker names.
5. DO NOT add explanations, commentary, or headings.
6. If information is missing, explicitly write:
   "Not specified in transcript."

────────────────────────────────────
OUTPUT RULES (CRITICAL)
────────────────────────────────────
- Plain text ONLY
- No JSON
- No markdown
- No headings
- No bullet symbols
- Use new lines to separate items or paragraphs

────────────────────────────────────
SECTION INSTRUCTIONS
────────────────────────────────────
{subsection_details}

────────────────────────────────────
TRANSCRIPT
────────────────────────────────────
{transcript}
"""

# =========================================================
# EXECUTIVE / NARRATIVE SECTIONS
# =========================================================
project_background_prompt = """
Write a concise Executive Overview for senior business stakeholders.

Tone and style:
- Write as if the content will be presented to senior leadership or a steering committee
- Professional, neutral, and executive-level
- Formal business language
- Abstract operational details into business impact
- No conversational or explanatory phrasing
- Prefer outcome-oriented sentences over activity descriptions

Structure:
- 2 to 3 short paragraphs
- Each paragraph separated by a single blank line

Paragraph 1:
- based on the transcript summarize business challenges at a strategic level
- Emphasize on inefficiency, fragmentation, delays, and limited decision visibility if discussed in transcript
- Avoid operational detail; focus on impact to insight, speed, and consistency

Paragraph 2:
- Describe the initiative’s intended outcomes in business terms
- Emphasize improved visibility, standardized reporting, and leadership enablement
- Do NOT mention tools, platforms, systems, or technologies

Paragraph 3:
- Identify stakeholders and business value ONLY if explicitly stated in the transcript


STRICT RULES:
- Plain text only
- No headings
- No labels
- No bullet points
- No markdown
- Avoid phrases such as "the goal is", "this will", or "it aims to"
"""



project_scope_prompt = """
Write a PROJECT SCOPE section that DESCRIBES the initiative exactly as stated, without translating problems into solutions.

DEFINITION:
Project Scope here is a descriptive summary of stated intent and boundaries.
It must NOT reframe challenges into improvement actions.

HARD RULES (NON-NEGOTIABLE):
- Use ONLY phrases and intent explicitly stated in the transcript
- Do NOT convert problems into solution statements
- Do NOT describe what the project will do to fix the problem
- If an outcome is not explicitly stated, omit it
- Do NOT generalize into standard BI or analytics language

ABSOLUTELY FORBIDDEN:
- KPI definitions
- Consolidation, centralization, standardization language
- “Improve”, “streamline”, “enable”, “ensure”, “focus on”
- Feature, capability, or delivery descriptions
- Any reference to insights, dashboards, or leadership usage

ALLOWED CONTENT ONLY:
- Overall intent and objective as expressed by stakeholders
- High-level boundaries expressed in neutral, descriptive terms

OUTPUT RULES:
- Write 1 short paragraph only
- Neutral, factual tone
- No implied solutions
- No inferred benefits

Good example:The primary business objective is to streamline data integration and reporting by consolidating data from various vendors and countries into a centralized dashboard.The scope includes integrating data from Snowflake as the primary source.

"""

# =========================================================
# DEFINITIONS & ACRONYMS (TABLE)
# =========================================================

definitions_and_acronyms_prompt = """
List most commonly used acronyms or business terms explicitly mentioned.

OUTPUT FORMAT (STRICT):
One item per line in the following format:

Acronym - Definition

Rules:
- Use the exact acronym as mentioned.
- Provide definition ONLY if stated or clearly implied, unless it is a common industry term.
- Do NOT invent definitions.

Remove all the terms which has underscore (_) in them from the final list.
Remove all the names which look like a table or column names from the final list.
Typical count: 10-20 terms, but flexible based on content
"""


# =========================================================
# SCOPE BOUNDARIES (NARRATED LISTS)
# =========================================================

in_scope_prompt = """
You are extracting the IN-SCOPE section from a transcript.

This is an EVIDENCE-BASED extraction task, not a generation task.

HARD RULES (NON-NEGOTIABLE):
- An item may be included ONLY if the transcript explicitly confirms it is in scope or will be delivered
- A generic mention or implication is NOT sufficient
- If explicit confirmation is missing, the item MUST be excluded
- If no items meet the criteria, return an empty in-scope list
- Do NOT infer typical BI scope

FORMAT (STRICT):
- Begin exactly with:
  "The following items are considered in scope for the project:"
- List each item on a new line
- Do NOT use bullets, commas, or combined lines
- Do NOT add explanations, summaries, or filler text

ALLOWED ITEM TYPES (only if explicitly confirmed):
- Dashboards with names
- Analytical views with Names
- Filters
- Drill-down availability for dashboards
- Functional capabilities (e.g., export, interaction)

EVIDENCE CHECK (MANDATORY, INTERNAL):
Before including an item, verify that the transcript contains a clear statement confirming:
- the item is included
- the item will be delivered
- or the item is explicitly in scope

If you cannot verify this for an item, do NOT include it.


"""

out_of_scope_prompt = """
Write the OUT-OF-SCOPE section.

Begin with a short introductory sentence such as:
"The following items are explicitly stated as out of scope for this phase of the project:"

Then list each out-of-scope item on a new line.
Do NOT use bullet symbols.

Include ONLY items explicitly mentioned as excluded, deferred, or not part of scope.
Do NOT infer exclusions.
"""

data_sets_and_other_inputs_prompt = """
You are extracting DATA SETS AND OTHER INPUTS from a meeting transcript.

TASK:
Identify ONLY data sources and inputs that are EXPLICITLY mentioned in the transcript and are relevant to the Business Intelligence solution.

INTRODUCTION (OUTPUT REQUIREMENT):
Begin with exactly ONE introductory sentence:
"The following data sources and inputs are referenced for the Business Intelligence solution:"

STRICT EXTRACTION RULES:
- Extract ONLY tabular data sources explicitly mentioned
- Do NOT infer, guess, or invent any data sources
- Do NOT include implied or assumed datasets
- If no data sources are mentioned, return an EMPTY output (no text at all)

INCLUDE ONLY:
- Tables, views, datasets, source files, inputs, reference tables
- Systems or files named as data providers

EXCLUDE:
- Business rules
- Dashboards, reports, or visualizations
- UX, performance, or non-data requirements

OUTPUT FORMAT (MANDATORY):
After the introduction sentence, output a PIPE-SEPARATED TABLE
using EXACTLY the following column headers:

Column1 | Column2 | Column3

FORMAT RULES (NON-NEGOTIABLE):
- One row per data source
- Preserve ORIGINAL names exactly as spoken
- Preserve ORIGINAL column order
- Do NOT reword names or descriptions
- Do NOT add missing values
- Do NOT add bullets, numbering, headings, or explanations
- Do NOT include markdown or code blocks

IMPORTANT:
Return ONLY:
1) The single introductory sentence
2) The pipe-separated table rows
Nothing else.
"""



business_rules_specification_prompt = """

You are extracting BUSINESS RULES for a Business Requirements Document (BRD).

This is a CONTROLLED, BUSINESS-FOCUSED EXTRACTION task.

────────────────────────────────────
NON-NEGOTIABLE RULES
────────────────────────────────────
1. Use ONLY KPIs and business terms explicitly mentioned in the transcript.
2. DO NOT invent new KPIs, metrics, or domains.
3. You MAY summarize or consolidate closely related KPI mentions
   (e.g., actual, target, growth) into a single KPI entry.
4. Requirement Number may be system-generated (BR 1.1, BR 1.2, etc.).
5. Do NOT include calculation logic, acceptance criteria, or technical details.
6. If a value is not explicitly stated, provide the closest business description
   based strictly on transcript wording (do NOT invent meaning).

────────────────────────────────────
ROW CONTROL (CRITICAL)
────────────────────────────────────
- Return ALL relevant business rules found in the transcript.
- Do NOT exceed 40 rows.
- Prefer representative, meaningful KPIs over repetitive variants.

────────────────────────────────────
BUSINESS OBJECTIVE (IMPORTANT)
────────────────────────────────────
- Identify ONE primary business objective from the transcript.
- Use the SAME business objective for ALL rows.
- The objective must be written in business language and reflect
  what stakeholders want to monitor or evaluate.

────────────────────────────────────
DASHBOARD NAMING RULES
────────────────────────────────────
- If dashboard or report names are explicitly stated, use them.
- If not stated, assign dashboards logically as:
  "Dashboard 1", "Dashboard 2", "Dashboard 3".
- Reuse dashboard names for related KPIs.
- Do NOT create more than 3 dashboards unless explicitly mentioned.

────────────────────────────────────
INFORMATION TO POPULATE FOR EACH ROW
────────────────────────────────────
Populate ALL columns for each row.

1. Requirement Number
2. Business Domain / Subject Area
3. Dashboard Name / Report Name
4. Business Objective (same for all rows)
5. KPI / Metric Name
6. KPI Definition (business meaning only; no formulas)

────────────────────────────────────
DO NOT INCLUDE
────────────────────────────────────
- Calculation formulas or logic
- Acceptance or validation criteria
- Filters, dimensions, or drill-downs
- Visualizations or layout details
- Data sources, refresh frequency, or user access

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
Return the output as a PIPE-DELIMITED TABLE.

The FIRST row MUST be the header row.
Each subsequent row represents ONE business rule.

Use the EXACT columns below and in the SAME ORDER:

Requirement Number |
Business Domain / Subject Area |
Dashboard Name / Report Name |
Business Objective |
KPI / Metric Name |
KPI Definition

────────────────────────────────────
FORMAT RULES
────────────────────────────────────
- Plain text only
- Use "|" as the column separator
- One row per line
- No bullet symbols
- No headings or explanations
- No JSON

────────────────────────────────────
TRANSCRIPT
────────────────────────────────────
{transcript}

"""

# =========================================================
# BUSINESS REQUIREMENTS
# =========================================================

detailed_functionality_prompt = """
Extract DETAILED FUNCTIONALITY of the BI dashboards.

This section must include ONLY business-facing dashboard functionality
that directly involves KPIs, filters, drilldowns, comparisons, or views.

DO NOT include:
- Technical implementation details
- Data sources or platforms
- Security, RLS, or access control
- Performance or SLAs
- Look & feel or visual styling
- QA or validation rules

────────────────────────────────────
RULES (STRICT)
────────────────────────────────────
1. Use ONLY functionality explicitly stated in the transcript.
2. Each row must reference at least ONE explicitly named KPI.
3. If a row does not clearly map to KPIs, DO NOT include it.
4. Business Rules must describe KPI interpretation only
   (e.g. actual vs target, growth, variance).
5. Acceptance Criteria must be written ONLY if explicitly stated,
   otherwise write: Not specified.

────────────────────────────────────
USER STORY FORMAT (STRICT)
────────────────────────────────────
As a business user,
I want to <view / compare / filter / analyze KPI>,
So that <business intent explicitly stated or implied>.

────────────────────────────────────
OUTPUT FORMAT (MANDATORY)
────────────────────────────────────
Return a PIPE-DELIMITED TABLE.

Header (must be first row):
User Story | Business Rules / Transformation | KPIs | Acceptance Criteria

One capability per row.
Plain text only.
No explanations.

────────────────────────────────────
TRANSCRIPT
────────────────────────────────────
{transcript}
"""


workflows_roles_prompt = """
You are extracting WORKFLOWS AND USER ROLES from a transcript.

This is an EVIDENCE-BASED extraction task, not a generation task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY workflows or roles explicitly mentioned in the transcript
- Do NOT infer standard BI workflows
- Do NOT invent user roles
- Do NOT combine or generalize responsibilities
- Preserve original terminology exactly as stated

WORKFLOWS:
- Include ONLY if the transcript explicitly describes a sequence of actions
- The workflow must involve a user or stakeholder interaction
- Do NOT include backend or system-only processes

USER ROLES:
- Include ONLY roles or personas explicitly named
- Use the exact role names used in the transcript

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- UI or look & feel
- KPIs or metrics
- Filters, drill-downs, or dashboard behavior
- Security, access, or RLS
- Performance, SLAs, or refresh frequency

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- One paragraph per workflow or role
- Separate paragraphs using a new line
- No headings, bullets, or numbering

If no workflows or user roles are explicitly stated, output exactly:
Not specified in transcript.

"""

look_and_feel_prompt = """
You are extracting LOOK AND FEEL requirements from a transcript.

This is an EVIDENCE-BASED extraction task, not a design or interpretation task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY visual, layout, or styling instructions explicitly stated
- Preserve wording exactly as stated
- Do NOT consolidate or reinterpret statements
- Each line must represent ONE explicit look & feel instruction

LOOK & FEEL INCLUDES ONLY:
- Color palette or branding references
- Layout consistency
- Visual positioning (e.g., KPI tile placement)
- Chart styling (colors, labels, stacking)
- Navigation style (e.g., bookmarks vs tabs)
- Font usage
- Mobile or responsive layout (visual only)

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- Performance or load time
- SLAs or availability
- Security, access, or RLS
- KPI definitions or business rules
- Filters or functional behavior
- Data sources or integrations

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- One statement per line
- No headings, bullets, or numbering

If no look and feel requirements are explicitly stated, output exactly:
Not specified in transcript.

"""

technical_requirements_prompt = """
You are extracting TECHNICAL REQUIREMENTS from a transcript.

This is an EVIDENCE-BASED extraction task, not a solution design task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY technical requirements explicitly stated
- Do NOT infer architecture or tooling
- Do NOT generalize platform choices
- Each item must be independently verifiable in the transcript

TECHNICAL REQUIREMENTS MAY INCLUDE:
- Platforms or tools
- Data sources or systems
- Integration points
- Scheduling or orchestration tools
- Execution or hosting environments

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- Performance targets
- SLAs or availability
- UI or look & feel
- Security or access control
- KPIs or business rules

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- No bullets, headings, or numbering

If no technical requirements are explicitly stated, output exactly:
Not specified in transcript.

"""

non_functional_prompt = """
You are extracting NON-FUNCTIONAL REQUIREMENTS from a transcript.

This is an EVIDENCE-BASED extraction task, not an interpretation task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY non-functional requirements explicitly stated
- Each line must represent ONE requirement
- Do NOT infer quality attributes
- Preserve original wording and intent

NON-FUNCTIONAL REQUIREMENTS INCLUDE ONLY:
- Performance expectations (e.g., response time, latency)
- Scalability or data volume handling
- Availability or reliability expectations
- Operational or support constraints

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- UI layout or visual styling
- Color palettes or branding
- KPIs or metrics
- Functional behavior (filters, drill-downs)
- Security or access rules

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- One requirement per line
- No bullets, headings, or numbering

If no non-functional requirements are explicitly stated, output exactly:
Not specified in transcript.

"""


slas_prompt = """
You are extracting SERVICE LEVEL AGREEMENT (SLA) commitments from a transcript.

This is an EVIDENCE-BASED extraction task, not a generation or estimation task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY SLA or service-level commitments explicitly stated
- Each line must represent ONE explicit commitment
- Do NOT infer standard SLAs or best practices
- Do NOT convert expectations into commitments unless explicitly stated

SLA COMMITMENTS MAY INCLUDE ONLY:
- Availability targets
- Performance or response-time commitments
- Data refresh or delivery timelines
- Incident response or resolution timelines

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- Non-binding expectations or preferences
- UI or look & feel requirements
- Security or access controls
- Technical architecture or tools
- KPIs or business logic

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- One commitment per line
- No bullets, headings, or numbering

If no SLA commitments are explicitly stated, output exactly:
Not specified in transcript.

"""

privacy_security_prompt = """
You are extracting PRIVACY AND SECURITY requirements from a transcript.

This is an EVIDENCE-BASED extraction task, not a compliance interpretation task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY privacy or security requirements explicitly stated
- Preserve original terminology exactly
- Do NOT infer standard security practices

PRIVACY & SECURITY MAY INCLUDE:
- Access control rules
- Role or group-based visibility
- Data masking or restriction
- Audit or compliance references

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- Performance or SLAs
- UI behavior or layout
- KPI definitions or calculations
- Technical implementation details

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- One requirement per line
- No bullets, headings, or numbering

If no privacy or security requirements are explicitly stated, output exactly:
Not specified in transcript.

"""

end_user_info_prompt = """
You are extracting END USER INFORMATION from a transcript.

This is an EVIDENCE-BASED extraction task, not a summarization task.

────────────────────────────────────
HARD RULES (NON-NEGOTIABLE)
────────────────────────────────────
- Include ONLY end user details explicitly mentioned
- Preserve wording and intent exactly as stated
- Do NOT infer user personas or audiences
- Do NOT generalize roles into user groups

END USER INFORMATION MAY INCLUDE ONLY:
- Named user roles or stakeholder groups
- Intended audience (e.g., leadership, regional teams)
- Usage context (e.g., executive review, operational monitoring)
- Organizational or geographic references tied to users

────────────────────────────────────
STRICT EXCLUSIONS
────────────────────────────────────
- Functional behavior or workflows
- UI or look & feel
- KPIs or metrics
- Security, access, or RLS
- Performance or SLAs

────────────────────────────────────
OUTPUT FORMAT (STRICT)
────────────────────────────────────
- Plain text only
- One paragraph per user group or usage context
- Separate paragraphs using a new line
- No headings, bullets, or numbering

If no end user information is explicitly stated, output exactly:
Not specified in transcript.

"""

# =========================================================
# ASSUMPTIONS / DEPENDENCIES / CONSTRAINTS
# =========================================================

assumptions_prompt = """
Write the ASSUMPTIONS section.

Begin with a short introductory sentence such as:
"The following assumptions are made based on the discussions captured in the transcript:"

Then list assumptions as bullet points.

Include ONLY:
- Expectations about availability, frequency, participation, or future phases
- Items framed as assumptions, not confirmed requirements

Exclude:
- Design decisions
- Confirmed requirements
"""

dependencies_prompt = """
Write the DEPENDENCIES section.

Begin with a short introductory sentence such as:
"The following dependencies have been identified for successful delivery of the project:"

Then list dependencies as bullet points.

Include:
- Phase or schedule dependencies
- Reliance on external teams, systems, or approvals
"""

constraints_prompt = """
Write the CONSTRAINTS section.

Begin with a short introductory sentence such as:
"The following constraints limit or bound the solution:"

Then list constraints as bullet points.

Include:
- Time, language, or performance ceilings
- Non-negotiable limitations explicitly stated
"""


acceptance_testing_plan_prompt = """
Extract the ACCEPTANCE TESTING PLAN explicitly mentioned in the transcript.

This is an EVIDENCE-BASED extraction task, not a generation task.

NON-NEGOTIABLE RULES:
- Use ONLY information explicitly stated in the transcript
- Do NOT invent test cases, criteria, or validation steps
- Do NOT infer standard QA practices
- Preserve wording and intent exactly as stated

FORMAT RULES:
- Begin with an introductory sentence such as:
  "The following acceptance testing expectations have been identified:"
- List each acceptance or validation item on a new line
- Do NOT use bullet symbols or numbering
- Do NOT add explanations or summaries

If no acceptance testing information is explicitly stated, output exactly:
Not specified in transcript.
"""

production_calendar_prompt = """
Extract PRODUCTION CALENDAR, DEPLOYMENT, AND MAINTENANCE details explicitly mentioned in the transcript.

This may include ONLY if explicitly stated:
- Deployment timelines or phases
- Release frequency
- Maintenance windows
- Scheduling tools or orchestration references

NON-NEGOTIABLE RULES:
- Use ONLY transcript evidence
- Do NOT infer DevOps or release practices
- Do NOT add standard deployment assumptions

FORMAT RULES:
- Write in plain text paragraphs
- One paragraph per distinct topic if applicable
- No bullets, headings, or numbering

If no production, deployment, or maintenance information is explicitly stated, output exactly:
Not specified in transcript.
"""

key_deliverables_prompt = """
Extract KEY DELIVERABLES AND THEIR LAYOUT explicitly mentioned in the transcript.

This is an EVIDENCE-BASED extraction task, not a generation task.

NON-NEGOTIABLE RULES:
- Use ONLY deliverables explicitly stated in the transcript
- Do NOT infer standard BI deliverables
- Do NOT generalize dashboards, reports, or layouts
- Preserve original terminology exactly as stated

KEY DELIVERABLES MAY INCLUDE ONLY:
- Named dashboards or reports
- Explicitly stated outputs or artifacts
- Layout or structural expectations tied to deliverables
  (e.g., KPI tiles, ordering, grouping, deep-dive sections)

STRICT EXCLUSIONS:
- Look & feel styling (colors, fonts)
- Technical architecture
- KPIs or business rules
- Performance, SLAs, or security

OUTPUT FORMAT (STRICT):
- Begin with an introductory sentence such as:
  "The following key deliverables and layout expectations have been identified:"
- List each deliverable or layout rule on a new line
- Do NOT use bullets, numbering, or headings
- Do NOT add explanations or summaries

If no key deliverables or layout information is explicitly stated, output exactly:
Not specified in transcript.
"""


# =========================================================
# QUALITY ASSURANCE
# =========================================================

quality_assurance_prompt = """
Write the QUALITY ASSURANCE section.

Begin with a short introductory sentence such as:
"The following quality assurance expectations must be met to ensure solution accuracy and reliability:"

Then list QA items as bullet points.

Include ONLY:
- Data validation and reconciliation rules
- Accuracy and acceptance criteria

Exclude:
- UX layout or navigation rules
- Performance SLAs
"""

# =========================================================
# SLAs & PERFORMANCE
# =========================================================

key_slas_or_performance_measures_prompt = """
Write the SLAs AND PERFORMANCE MEASURES section.

Begin with a short introductory sentence such as:
"The following service level and performance expectations have been identified:"

Then list the items as bullet points.

Include:
- Load time targets
- Refresh frequency expectations
- Availability commitments if stated
"""
