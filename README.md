# Multi-Source Candidate Data Transformer

Ingests candidate data from **multiple heterogeneous sources** (structured + unstructured), merges them into a single **canonical JSON profile**, normalizes all fields, tracks provenance, assigns confidence scores - and reshapes the output on-the-fly via a runtime config with zero code changes.

---

## Pipeline

```
CSV + GitHub  →  Detect  →  Extract  →  Normalize  →  Merge  →  Conflict Report  →  Confidence  →  Project  →  Validate  →  JSON Output
```

| Stage | Description |
|---|---|
| **Detect** | Identify source type (CSV file, GitHub username/URL) |
| **Extract** | Parse each source into an intermediate `RawRecord` |
| **Normalize** | Phone → E.164 · Dates → YYYY-MM · Country → ISO-3166 · Skills → canonical |
| **Merge** | Conflict resolution by source priority (CSV > GitHub) + array union + dedup |
| **Conflict Report** | ⭐ Compare sources field-by-field before winners are picked; emit a `conflicts[]` audit trail with fuzzy similarity scores and resolution reasoning |
| **Confidence** | Per-field scores → `overall_confidence` (0–1) |
| **Project** | Apply runtime config: select fields, rename, re-normalize, handle missing values |
| **Validate** | Validate output against the canonical JSON Schema |
| **Output** | Write schema-valid JSON to file or stdout |

---

## Sources Supported

| Type | Source | Fields extracted |
|---|---|---|
| **Structured** | Recruiter CSV | `name, email, phone, current_company, title, location, skills, linkedin_url, years_experience` |
| **Unstructured** | GitHub REST API | `name, bio, location, blog, html_url` + language distribution from repos |

---

## Quick Start

### 1. Create & activate a virtual environment

```bash
cd /path/to/data-transformer
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run - Default Output (all fields, confidence + provenance + conflicts)

```bash
python run.py \
  --csv sample_inputs/recruiter.csv \
  --github RiteshKumaran \
  --name "Ritesh Kumaran" \
  --output sample_outputs/default_output.json
```

### 3. Run - Custom Config (field selection, renaming, on_missing control)

```bash
python run.py \
  --csv sample_inputs/recruiter.csv \
  --github RiteshKumaran \
  --config configs/custom_config.json \
  --output sample_outputs/custom_output.json
```

### 4. Run - GitHub username from a .txt file

```bash
python run.py \
  --csv sample_inputs/recruiter.csv \
  --github sample_inputs/github_username.txt
```

### 5. Run - Single source (CSV only)

```bash
python run.py --csv sample_inputs/recruiter.csv
```

### Optional: GitHub Token (avoids 60 req/hr rate limit)

```bash
export GITHUB_TOKEN=ghp_your_token_here
python run.py --csv sample_inputs/recruiter.csv --github RiteshKumaran
```

### Verbose logging

```bash
python run.py --csv sample_inputs/recruiter.csv --github RiteshKumaran -v
```

---

## CLI Reference

```
usage: data-transformer [-h] [--csv PATH] [--github USERNAME_OR_URL_OR_TXT]
                        [--name CANDIDATE_NAME] [--config PATH]
                        [--output PATH] [--verbose]

Sources (provide at least one):
  --csv PATH            Path to the recruiter CSV file
  --github USERNAME     GitHub username, URL, or .txt file containing the username

Options:
  --name CANDIDATE_NAME Candidate name to fuzzy-match in CSV (default: first row)
  --config PATH         Output config JSON (default: configs/default_config.json)
  --output PATH         Write JSON to this file (default: stdout)
  -v, --verbose         Enable debug logging
```

---

## Default Output Schema

```json
{
  "candidate_id": "87cf4648-b02b-59d7-bd4b-88d7bd46d557",
  "full_name": "Ritesh Kumaran",
  "emails": ["riteshkumaran.dev@gmail.com"],
  "phones": ["+916383458849"],
  "location": { "city": "Chennai", "region": null, "country": "IN" },
  "links": {
    "linkedin": "https://linkedin.com/in/riteshkumaran",
    "github": "https://github.com/RiteshKumaran",
    "portfolio": "https://riteshkumaran.dev",
    "other": []
  },
  "headline": "Software Engineer at xyz Corp",
  "years_experience": 2.0,
  "skills": [
    { "name": "JavaScript", "confidence": 0.82, "sources": ["csv", "github"] },
    { "name": "React",      "confidence": 0.85, "sources": ["csv"] },
    { "name": "TypeScript", "confidence": 0.79, "sources": ["github"] }
  ],
  "experience": [{ "company": "xyz Corp", "title": "Software Engineer", "start": null, "end": null, "summary": null }],
  "education": [],
  "conflicts": [
    {
      "field": "full_name",
      "label": "Full name",
      "values": { "csv": "Ritesh Kumaran", "github": "Ritesh Kumaran S" },
      "similarity": 0.93,
      "resolution": "csv_wins",
      "resolution_reason": "Source priority: csv(1) > github(2)",
      "winner": "Ritesh Kumaran",
      "confidence_delta": 0.05
    },
    {
      "field": "headline",
      "label": "Headline / bio",
      "values": {
        "csv": "Software Engineer at xyz Corp",
        "github": "Final year in CSE at SRM Ramapuram"
      },
      "similarity": 0.41,
      "resolution": "csv_wins",
      "resolution_reason": "Source priority: csv(1) > github(2)",
      "winner": "Software Engineer at xyz Corp",
      "confidence_delta": 0.05
    }
  ],
  "provenance": [
    { "field": "full_name", "source": "csv",   "method": "direct"            },
    { "field": "phones",    "source": "csv",   "method": "direct"            },
    { "field": "skills",    "source": "multi", "method": "union+canonicalize" }
  ],
  "overall_confidence": 0.82
}
```

---

## ⭐ Conflict Report

The **Conflict Report** is an additional pipeline stage (not in the original spec) that runs immediately after sources are extracted - before any winner is picked - and compares every scalar field across sources.

Each conflict entry contains:

| Key | Meaning |
|---|---|
| `field` | Which canonical field has a disagreement |
| `values` | The raw value from every source that had this field |
| `similarity` | Fuzzy similarity score between the two values (0 = totally different, 1 = identical) |
| `resolution` | Which source won and why (`csv_wins`, etc.) |
| `resolution_reason` | Human-readable priority order |
| `winner` | The value that was written to the canonical profile |
| `confidence_delta` | `winner_confidence − loser_confidence` - negative means we picked a *less* confident value due to priority |
| `warning` *(optional)* | Appears when the winner has lower confidence than the loser - suggests manual review |

**Why this matters:** A low `similarity` score (like `0.41` for the headline conflict above) signals that the sources are giving genuinely different information - not just formatting differences. That's worth a recruiter's attention, and is now surfaced explicitly instead of being silently discarded.

---

## Runtime Config System

The pipeline has a **clean internal canonical record** (always fully computed) and a separate **projection layer** that reshapes the output - no code changes needed.

### Config schema

```json
{
  "fields": [
    {
      "path": "output_key",            // key name in output JSON
      "from": "canonical.path",        // optional: path into canonical record
      "type": "string | string[] | number | object",
      "required": true,                // on_missing=error will raise if this is absent
      "normalize": "E164 | canonical"  // optional per-field re-normalization
    }
  ],
  "include_confidence": true,          // include overall_confidence in output
  "include_provenance": true,          // include provenance array in output
  "on_missing": "null | omit | error"
}
```

### Path expression syntax

| Expression | Meaning |
|---|---|
| `"full_name"` | Direct field access |
| `"emails[0]"` | First element of array |
| `"links.github"` | Nested object access |
| `"skills[].name"` | Map over array, pick `name` from each item |

### Example: custom_config.json

```json
{
  "fields": [
    { "path": "full_name",     "type": "string",      "required": true },
    { "path": "primary_email", "from": "emails[0]",   "type": "string", "required": true },
    { "path": "phone",         "from": "phones[0]",   "type": "string", "normalize": "E164" },
    { "path": "skill_names",   "from": "skills[].name", "type": "string[]", "normalize": "canonical" },
    { "path": "github_url",    "from": "links.github", "type": "string" }
  ],
  "include_confidence": true,
  "include_provenance": false,
  "on_missing": "null"
}
```

**Custom output produced:**
```json
{
  "full_name": "Ritesh Kumaran",
  "primary_email": "riteshkumaran.dev@gmail.com",
  "phone": "+916383458849",
  "skill_names": ["React", "Node.js", "JavaScript", "Python", "TypeScript", "CSS", "Jupyter"],
  "github_url": "https://github.com/RiteshKumaran",
  "overall_confidence": 0.82
}
```

---

## Running Tests

```bash
python -m pytest tests/ -v
```

**102 tests, 102 passing** covering:
- `test_normalizer.py` - phone E.164, date YYYY-MM, ISO-3166 country, skill canonicalization
- `test_merger.py` - conflict resolution, array union/dedup, skill merging, UUID5 candidate_id
- `test_conflict_reporter.py` - no-conflict cases, conflict detection, similarity scoring, confidence delta, warning flag
- `test_projector.py` - field select, rename, path expressions, on_missing modes
- `test_pipeline.py` - end-to-end integration (mocked GitHub API): happy path, CSV-only, GitHub failure, malformed CSV, custom config, error cases

---

## Project Structure

```
data-transformer/
├── run.py                          # CLI entry point
├── requirements.txt
├── sample_inputs/
│   ├── recruiter.csv               # structured source
│   └── github_username.txt         # "RiteshKumaran"
├── sample_outputs/
│   ├── default_output.json         # produced by default config
│   └── custom_output.json          # produced by custom config
├── configs/
│   ├── default_config.json         # all fields, confidence + provenance + conflicts on
│   └── custom_config.json          # field selection + renaming example
├── schemas/
│   └── canonical_schema.json       # JSON Schema for output validation
├── data/
│   └── skill_aliases.json          # canonical skill name → aliases map
├── src/
│   ├── models.py                   # RawField, RawRecord dataclasses
│   ├── detector.py                 # source type detection
│   ├── extractors/
│   │   ├── base.py                 # BaseExtractor ABC (safe_extract wrapper)
│   │   ├── csv_extractor.py        # recruiter CSV parser
│   │   └── github_extractor.py     # GitHub REST API client
│   ├── normalizer.py               # phone, date, country, skill normalization
│   ├── merger.py                   # merge + dedup + UUID5 id
│   ├── conflict_reporter.py        # ⭐ cross-source field conflict detection
│   ├── confidence.py               # overall_confidence computation
│   ├── projector.py                # runtime config projection layer
│   ├── validator.py                # JSON Schema validation
│   └── pipeline.py                 # orchestrates all stages
└── tests/
    ├── test_normalizer.py
    ├── test_merger.py
    ├── test_conflict_reporter.py
    ├── test_projector.py
    └── test_pipeline.py
```

---

## Design Decisions

| Decision | Reasoning |
|---|---|
| **Wrong-but-confident is worse than null** | Missing fields produce `null` + no provenance entry. We never invent values. |
| **Conflict report as a separate stage** | Runs *before* winners are picked so it can compare all raw values. A `similarity < 0.5` score tells a recruiter the sources genuinely disagree - not just formatting differences. |
| **UUID5 for `candidate_id`** | Deterministic: same GitHub login always produces the same ID. Reproducible runs. |
| **CSV priority > GitHub** | Recruiter manually validated the CSV; GitHub is self-reported public data. |
| **Skills from repo languages are "inferred"** | Lower confidence (0.75) than explicitly stated skills (0.85). |
| **401 retry without token** | Handles environments where `GITHUB_TOKEN` is set but invalid; falls back to unauthenticated API. |
| **Projection is a pure function** | `project(canonical, config)` - no state, no side effects, easily testable and swappable. |

---

## Assumptions & Descoped Items

- **LinkedIn scraping**: Descoped - requires auth and violates ToS.
- **Resume PDF/DOCX**: Descoped under time pressure - architecture supports adding via a new extractor subclass.
- **ATS JSON**: Simplified to 2-source design (CSV + GitHub) per clarification.
- **`years_experience`**: Taken from CSV directly; could also be computed from experience entries (future improvement).
