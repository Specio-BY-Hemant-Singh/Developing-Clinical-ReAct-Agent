# Clinical Discharge Summary Agent

A production-grade, clinically safe ReAct (Reasoning and Action) Agent designed to ingest messy, scanned clinical notes, extract key clinical details, perform medication reconciliation, verify safety details (identity matching & drug-drug interactions), and output a structured discharge summary draft with zero-fabrication guarantees.

---

## 1. System Architecture & Loop Design

The system implements a transparent, custom **ReAct (Reasoning and Action) agent loop** in Python without relying on heavy or opaque orchestration frameworks. 

```
+-------------------------------------------------------------+
|                          Start                              |
+-------------------------------------------------------------+
                               |
                               v
               [ Step 1: Local Tesseract OCR ]
               (Transcribes all 71 pages of PDF)
                               |
                               v
               [ Step 2: Agent ReAct Loop ]
               (Active steps 1 to MAX_STEPS)
                               |
                               v
                     +---------+---------+
                     |  For each ReAct Step:  |
                     +---------+---------+
                               |
                               v
                [ Reason -> Choose Tool & Inputs ]
                               |
                               v
              [ Execute Tool (API or Python) ]
                               |
                               v
                    [ Parse Observation ]
                               |
                               v
                      +--------+--------+
                      |   Is Tool FINISH?  |
                      +--------+--------+
                               |
                      +--------+--------+
                Yes   |  Verify Guardrails?  |   No (Go to next step)
             +--------+--------+--------+
             |                 |
             v (Pass)          v (Fail)
     [ Exit Loop ]      [ Loop Blocked / Error ]
             |          (Enforce missing steps)
             v
 [ Step 3: Run Guardrails & Format output ]
             |
             v
           End (Generate Markdown & JSON Drafts)
```

### Agent Loop Execution Steps:
1. **Local OCR Ingestion (Pass-1)**: Scans every page of the clinical document locally using Tesseract OCR, saving text corpus in memory. This eliminates API rate limits during OCR ingestion.
2. **ReAct Loop Execution (Pass-2)**: The agent cycles through steps using a strict `THOUGHT -> ACTION -> ACTION_INPUT` format.
3. **Execution Guardrails**: The agent is blocked from calling the `FINISH` action unless:
   * **All 4 mandatory safety tools** have successfully run: `identity_sentinel`, `reconcile_medications`, `check_drug_interactions`, and `check_conflicts`.
   * **All 14 required clinical sections** are present in the extraction state: *demographics*, *admission_date*, *discharge_date*, *principal_diagnosis*, *secondary_diagnoses*, *hospital_course*, *procedures*, *allergies*, *admission_medications*, *discharge_medications*, *lab_results*, *follow_up*, *discharge_condition*, and *pending_results*.

---

## 2. No-Fabrication Guardrails

In clinical environments, hallucinations are unacceptable. The system implements a multi-tiered guardrail system:
1. **Low Temperature**: All extraction calls are run with a strict temperature of `0.0` to `0.1` to promote deterministic parsing.
2. **Strict Prompts & Default Missing Indicators**: Every extraction prompt instructs the LLM that any detail not explicitly stated must return `[MISSING]` rather than a guess.
3. **Contextual Isolation**: Pages flagged by the `identity_sentinel` as belonging to a different patient are appended to a `mismatched_pages` list. The system feeds an ignore instruction to all subsequent extractions so that data from those pages is excluded from the context.
4. **Post-Loop Verification**: A post-loop formatter checks the extraction schema. Any missing fields are marked as `[MISSING — requires clinician input]` in both `draft.md` and `draft.json`.

---

## 3. Failure & Conflict Handling

### API Robustness & Dual-Provider Interface
To remain resilient against rate limits and socket hangs:
* The system utilizes a **Dual-Provider LLM Interface** ([agent/llm.py](agent/llm.py)).
* **NVIDIA API** (Llama-3.3-70B-Instruct) serves as the primary text engine.
* If a timeout or error occurs, the engine automatically catches the exception, sleeps for an exponential backoff period, and falls back to **Groq API** (Llama-3.3-70B-Versatile).
* Request-level timeouts are capped at `45.0` seconds to prevent socket hanging.

### Conflict Detection & Reconciliation
* **Medication Reconciliation**: The `reconcile_medications` tool compares admission versus discharge medications, generating structured warning flags for additions, discontinuations, and dose modifications that lack documented reasons.
* **Clinical Conflict Sentinel**: The `check_conflicts` tool scans all extracted information. For example, it detects if provisional or consultation records (e.g., *DKA*, *Pyelonephritis*, *Cholelithiasis*) contradict the final diagnoses listed in the discharge summary (e.g., *Acute Gastroenteritis*, *UTI*) and flags them explicitly under a **Conflicts Detected** banner.

---

## 4. Limitations & What We Would Do With More Time

1. **Table-Structured PDF Parsing**: Pure OCR text sometimes struggles with complex multi-column tables. We would implement layout-aware parsers (e.g., LayoutLM, Table Transformer) to reconstruct tabular medication schedules.
2. **Context-Aware Date Re-construction**: Handwritten dates can sometimes be transcribed with typos (e.g., `gb - 2 b 6`). While we used custom prompt logic to reconstruct `2026-02-26`, a structured chronological graph mapping would make date inference more robust.
3. **Doctor-in-the-Loop Feedback (Part 2)**: With more time, we would integrate preference tuning (DPO/RLHF) where clinical edits are recorded as diffs, converting clinical corrections into a reinforcement signal to adapt the system's template and prompt choices.

---

## 5. How to Run

### Prerequisites
* Python 3.10+
* Tesseract OCR installed on your system (standard path `C:\Program Files\Tesseract-OCR\tesseract.exe` for Windows).

### Setup
1. Clone the repository and navigate into the folder:
   ```bash
   git clone <repo-url>
   cd clinical-discharge-summary-agent
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On Linux/macOS:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Create a `.env` file in the root with your API keys:
   ```env
   NVIDIA_API_KEY=your-nvidia-api-key
   GROQ_API_KEY=your-groq-api-key
   MAX_STEPS=25
   ```

### Execution
Run the agent script by passing the path of the PDF:
```bash
python main.py "patient 2 (1).pdf"
```

### Outputs
* **`output_files/draft.md`**: Markdown draft of the summary containing review flags and clinical conflicts.
* **`output_files/draft.json`**: Structured JSON representation matching the schema.
* **`output_files/trace.json`**: Detailed execution trace logging the agent's thoughts, actions, and observations at every step.
