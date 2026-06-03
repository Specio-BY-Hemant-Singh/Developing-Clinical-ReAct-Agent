from __future__ import annotations
import json
from models.state import AgentState
from models.clinical import Flag, FlagType, FlagSeverity

def reconcile_medications(action_input: dict, state: AgentState) -> str:
    """
    Compares admission vs discharge medications.
    Uses LLM to analyze the strings and return structured changes.
    """
    from agent.llm import LLMInterface
    
    adm_text = state.extracted_sections.get("admission_medications", "")
    dis_text = state.extracted_sections.get("discharge_medications", "")
    
    if not adm_text or not dis_text or adm_text.strip() == "[MISSING]" or dis_text.strip() == "[MISSING]":
        return "ERROR: Both admission and discharge medications must be extracted first before reconciliation."

    prompt = f"""
    You are a clinical pharmacist. Compare the following admission and discharge medication lists.
    Identify any medications that were ADDED, STOPPED, or changed in dose/route/frequency (CHANGED).
    
    Admission Medications:
    {adm_text}
    
    Discharge Medications:
    {dis_text}
    
    Return ONLY a valid JSON object matching this schema:
    {{
        "changes": [
            {{
                "medication_name": "...",
                "change_type": "ADDED" | "STOPPED" | "CHANGED",
                "details": "..." // e.g., "Dose increased from 10mg to 20mg",
                "reason_documented": false // true if a reason is explicitly stated in the provided text
            }}
        ]
    }}
    """
    
    llm = LLMInterface()
    try:
        response_text = llm.generate(prompt=prompt, temperature=0.0)
        
        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        if start_idx == -1 or end_idx == -1:
            return f"ERROR: Could not parse JSON from LLM: {response_text}"
            
        data = json.loads(response_text[start_idx:end_idx+1])
        
        changes = data.get("changes", [])
        observation = []
        for change in changes:
            if not change.get("reason_documented"):
                flag = Flag(
                    type=FlagType.MED_CHANGE_NO_REASON,
                    severity=FlagSeverity.WARNING,
                    section="medications",
                    message=f"{change['change_type']}: {change['medication_name']}. {change.get('details', '')}. No documented reason.",
                    requires_clinician_review=True
                )
                state.add_flag(flag)
                observation.append(f"FLAGGED: {change['change_type']} {change['medication_name']} without reason.")
            else:
                observation.append(f"RESOLVED: {change['change_type']} {change['medication_name']} with documented reason.")
                
        if not observation:
            return "Reconciliation complete. No changes found."
            
        return "Reconciliation complete. " + " | ".join(observation)
        
    except Exception as e:
        return f"ERROR: reconcile_medications failed: {str(e)}"
