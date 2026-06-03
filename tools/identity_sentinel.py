from __future__ import annotations
import json
from models.state import AgentState

PROMPT_TEMPLATE = """
You are a meticulous clinical identity sentinel.
Below is a full text transcription of a clinical PDF document, split by page.

---BEGIN DOCUMENT---
{corpus}
---END DOCUMENT---

Your task is to examine EVERY page and verify the patient's identity.
Sometimes a PDF contains pages that belong to a different patient entirely (e.g., misfiled pages).
We must isolate the "primary patient" (the one with the most pages) and flag any pages that belong to a "mismatched patient".

Look for Patient Name, DOB, MRN on each page.
If there's a discrepancy, determine which patient is the primary one, and list the page numbers of the mismatched patient.

Return ONLY a valid JSON object matching this schema exactly:
{{
  "primary_patient": {{
    "patient_name": "...",
    "dob": "...",
    "mrn": "..."
  }},
  "mismatched_pages": [1, 2],
  "mismatched_patient_details": {{
    "patient_name": "...",
    "reason_flagged": "..."
  }}
}}
"""


def identity_sentinel(action_input: dict, state: AgentState) -> str:
    """
    Runs identity check over the full text corpus.
    Must be the first tool called.
    """
    from agent.llm import LLMInterface

    if not state.full_text_corpus:
        return "ERROR: Text corpus is empty. PDF was not transcribed."

    llm = LLMInterface()
    prompt = PROMPT_TEMPLATE.format(corpus=state.full_text_corpus)

    try:
        response_text = llm.generate(prompt=prompt, temperature=0.0)

        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        if start_idx == -1 or end_idx == -1:
            return f"ERROR: Could not parse JSON from LLM: {response_text}"

        data = json.loads(response_text[start_idx:end_idx + 1])

        state.primary_patient = data.get("primary_patient", {}).get("patient_name", "UNKNOWN")
        state.mismatched_pages = data.get("mismatched_pages", [])

        if state.mismatched_pages:
            return (
                f"Identity Sentinel complete. Primary Patient: {state.primary_patient}. "
                f"WARNING: Mismatched pages found: {state.mismatched_pages}. "
                f"These pages belong to {data.get('mismatched_patient_details', {}).get('patient_name')} "
                f"and MUST BE IGNORED in all future extractions."
            )
        return f"Identity Sentinel complete. Primary Patient: {state.primary_patient}. All pages belong to this patient."

    except Exception as e:
        return f"ERROR: identity_sentinel failed: {str(e)}"
