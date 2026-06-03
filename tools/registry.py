from __future__ import annotations
from models.state import AgentState
from tools.identity_sentinel import identity_sentinel
from tools.extractor import extract_section
from tools.med_reconcile import reconcile_medications
from tools.conflict_check import check_conflicts
from tools.drug_interaction import check_drug_interactions
from tools.escalation import flag_for_clinician_review

TOOL_DESCRIPTIONS = """
AVAILABLE TOOLS
===============

1. identity_sentinel
   Purpose : Scans all pages of the uploaded PDF to verify patient identity. It isolates the primary patient and flags mismatched pages.
   Input   : {}
   Example : ACTION: identity_sentinel
             ACTION_INPUT: {}

2. extract_section
   Purpose : Extract a specific clinical section from the PDF. You MUST run identity_sentinel BEFORE this tool.
   Input   : {"section": "<section_name>"}
   Sections: demographics | admission_date | discharge_date | principal_diagnosis
             | secondary_diagnoses | hospital_course | procedures | allergies
             | admission_medications | discharge_medications | lab_results
             | follow_up | discharge_condition | pending_results
   Example : ACTION: extract_section
             ACTION_INPUT: {"section": "principal_diagnosis"}

3. reconcile_medications
   Purpose : Compare admission vs discharge medications and identify changes. MUST be run AFTER extracting admission_medications and discharge_medications.
   Input   : {}
   Example : ACTION: reconcile_medications
             ACTION_INPUT: {}

4. check_conflicts
   Purpose : Scan extracted sections for contradictions across documents. MUST be run AFTER all extractions are done.
   Input   : {}
   Example : ACTION: check_conflicts
             ACTION_INPUT: {}

5. check_drug_interactions
   Purpose : Check discharge medications for known drug-drug interactions. MUST be run AFTER extracting discharge_medications.
   Input   : {}
   Example : ACTION: check_drug_interactions
             ACTION_INPUT: {}

6. flag_for_clinician_review
   Purpose : Explicitly flag an issue for clinician attention. Use when you cannot safely resolve an ambiguity.
   Input   : {"section": "...", "message": "...", "severity": "INFO|WARNING|CRITICAL"}
   Example : ACTION: flag_for_clinician_review
             ACTION_INPUT: {"section": "medications",
                            "message": "Warfarin dose was halved with no documented reason",
                            "severity": "WARNING"}

7. FINISH
   Purpose : End the agent loop. Use when all sections have been extracted and all required checks (reconcile_medications, check_conflicts, check_drug_interactions) have been performed.
   Input   : {}
"""

def execute_tool(action: str, action_input: dict, state: AgentState) -> str:
    """
    Routes the ACTION to the corresponding python function.
    """
    action = action.strip().lower()

    try:
        if action == "identity_sentinel":
            return identity_sentinel(action_input, state)
        elif action == "extract_section":
            return extract_section(action_input, state)
        elif action == "reconcile_medications":
            return reconcile_medications(action_input, state)
        elif action == "check_conflicts":
            return check_conflicts(action_input, state)
        elif action == "check_drug_interactions":
            return check_drug_interactions(action_input, state)
        elif action == "flag_for_clinician_review":
            return flag_for_clinician_review(action_input, state)
        else:
            return (
                f"ERROR: Unknown tool '{action}'. "
                f"Choose from: identity_sentinel, extract_section, "
                f"reconcile_medications, check_conflicts, check_drug_interactions, "
                f"flag_for_clinician_review, FINISH"
            )
    except Exception as exc:
        return f"ERROR: Tool '{action}' raised an unexpected exception: {exc}"
