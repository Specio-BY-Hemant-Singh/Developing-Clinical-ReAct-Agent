from __future__ import annotations
import json
from models.state import AgentState
from models.clinical import Flag, FlagType, FlagSeverity, Conflict

def check_conflicts(action_input: dict, state: AgentState) -> str:
    """
    Scans extracted sections for contradictory statements.
    """
    from agent.llm import LLMInterface

    if not state.extracted_sections:
        return "ERROR: No sections extracted yet to check for conflicts."

    sections_text = json.dumps(state.extracted_sections, indent=2)

    prompt = f"""
    You are a clinical auditor. Review the following extracted sections from a patient's medical record.
    Look for explicit contradictions (e.g., one section says 'Principal Diagnosis: Pneumonia' and another says 'Principal Diagnosis: CHF').
    Do NOT flag missing information as a conflict. Only flag direct contradictions.
    
    Extracted Sections:
    {sections_text}
    
    Return ONLY a valid JSON object matching this schema:
    {{
        "conflicts": [
            {{
                "field": "...",
                "values": ["value 1", "value 2"],
                "source_docs": ["doc 1", "doc 2"],
                "description": "..."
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
        conflicts = data.get("conflicts", [])
        
        observation = []
        for c in conflicts:
            flag = Flag(
                type=FlagType.CONFLICT,
                severity=FlagSeverity.CRITICAL,
                section=c.get("field", "general"),
                message=c.get("description", "Contradiction found"),
                source_docs=c.get("source_docs", []),
                requires_clinician_review=True
            )
            conflict_obj = Conflict(
                field=c.get("field", "unknown"),
                values=c.get("values", []),
                source_docs=c.get("source_docs", []),
                flag=flag
            )
            state.add_flag(flag)
            state.conflicts.append(conflict_obj)
            observation.append(f"CONFLICT FLAGGED: {c.get('field')} - {c.get('description')}")
            
        if not observation:
            return "Conflict check complete. No contradictions found."
            
        return "Conflict check complete. " + " | ".join(observation)
        
    except Exception as e:
        return f"ERROR: check_conflicts failed: {str(e)}"
