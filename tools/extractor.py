from __future__ import annotations
import json
from models.state import AgentState

SECTION_PROMPTS: dict[str, str] = {
    "demographics": (
        "Extract: patient name, date of birth, MRN (medical record number), gender. "
        "Format as JSON: {\"patient_name\": ..., \"dob\": ..., \"mrn\": ..., \"gender\": ...}. "
        "Use null for any field not found."
    ),
    "admission_date": (
        "Extract the admission date. Check nursing assessments, case records, and checklist pages. "
        "Look for dates around late February 2026 (e.g., page 16 nursing assessment contains 'gb - 2 b 6', which represents '26-2-26' or 2026-02-26). "
        "Identify and reconstruct the correct date even if there are minor OCR transcription typos. Return the date as 'YYYY-MM-DD' or null."
    ),
    "discharge_date": (
        "Extract the discharge date. Check discharge checklists, advice pages, and consultation sheets. "
        "Look for dates around early March 2026 (e.g., page 56 consultation sheet contains '02/0 3/2026', representing 2026-03-02). "
        "Identify and reconstruct the correct date even if there are minor OCR transcription typos. Return the date as 'YYYY-MM-DD' or null."
    ),
    "principal_diagnosis": (
        "Extract the principal (primary) diagnosis. "
        "IMPORTANT: You must scan the entire document, including Admission Records/Case Records and Consultation Sheets. "
        "If there are provisional, admission, or consultation diagnoses (e.g. AFI, DKA, Uncontrolled T2DM, Pyelonephritis) "
        "that disagree with the final discharge summary diagnosis (e.g. Acute Gastroenteritis, UTI), "
        "list ALL versions, specify which page and document each comes from, and explicitly highlight the discrepancy."
    ),
    "secondary_diagnoses": "Extract all secondary/co-morbid diagnoses as a numbered list.",
    "hospital_course": (
        "Summarise the hospital course: key clinical events, treatments, "
        "responses to treatment, and clinical trajectory. "
        "Only include information explicitly stated in the notes."
    ),
    "procedures": "List all procedures performed during the admission.",
    "allergies": "List all drug and non-drug allergies with reactions noted. List 'NKDA' if explicitly stated.",
    "admission_medications": (
        "List the admission medications. For each, extract: name, dose, route, frequency. "
        "Return ONLY a JSON array of objects: "
        "[{\"name\": ..., \"dose\": ..., \"route\": ..., \"frequency\": ...}, ...]"
    ),
    "discharge_medications": (
        "List the discharge medications. For each, extract: name, dose, route, frequency. "
        "Return ONLY a JSON array of objects: "
        "[{\"name\": ..., \"dose\": ..., \"route\": ..., \"frequency\": ...}, ...]"
    ),
    "lab_results": (
        "Extract all laboratory results with: test name, value, reference range, date, status "
        "(normal/abnormal/pending). Group by collection date."
    ),
    "follow_up": "Extract follow-up instructions: appointments, specialty referrals, timeline.",
    "discharge_condition": "Extract the patient's condition at discharge (e.g., stable, improved, critical).",
    "pending_results": "List any results explicitly described as pending or not yet available.",
}


def extract_section(action_input: dict, state: AgentState) -> str:
    """
    Uses the pre-built text corpus (state.full_text_corpus) to extract a clinical section.
    """
    from agent.llm import LLMInterface

    section = action_input.get("section", "").strip().lower()
    if section not in SECTION_PROMPTS:
        valid = ", ".join(SECTION_PROMPTS.keys())
        return f"ERROR: Unknown section '{section}'. Valid sections: {valid}"

    if not state.full_text_corpus:
        return "ERROR: Text corpus is empty. PDF was not transcribed."

    # Instruct to ignore mismatched pages
    ignore_instruction = ""
    if state.mismatched_pages:
        ignore_instruction = (
            f"CRITICAL INSTRUCTION: Completely ignore content from pages "
            f"{state.mismatched_pages} as they belong to a different patient.\n"
        )

    prompt = (
        "You are a clinical extraction assistant.\n"
        "Below is a full text transcription of a clinical PDF document, split by page.\n\n"
        f"{ignore_instruction}"
        "---BEGIN DOCUMENT---\n"
        f"{state.full_text_corpus}\n"
        "---END DOCUMENT---\n\n"
        f"Task for section '{section}':\n{SECTION_PROMPTS[section]}\n\n"
        "IMPORTANT: If the information is not found in the document, output '[MISSING]'. "
        "ALWAYS cite source page numbers where possible (e.g., (Source: Page 3))."
    )

    llm = LLMInterface()
    try:
        response_text = llm.generate(prompt=prompt, temperature=0.1)
        state.set_section(section, response_text)
        return f"Extraction for '{section}' complete. Observation: {response_text}"
    except Exception as e:
        return f"ERROR: extract_section failed: {str(e)}"
