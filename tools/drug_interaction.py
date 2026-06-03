from __future__ import annotations
import json
from models.state import AgentState
from models.clinical import Flag, FlagType, FlagSeverity

def check_drug_interactions(action_input: dict, state: AgentState) -> str:
    """
    Checks discharge medications for known drug-drug interactions.
    (Mock implementation using LLM for demonstration)
    """
    from agent.llm import LLMInterface
    
    dis_text = state.extracted_sections.get("discharge_medications", "")
    if not dis_text or "[MISSING]" in dis_text:
        return "ERROR: Discharge medications must be extracted first."
        
    prompt = f"""
    You are a clinical pharmacist. Review the following discharge medications and identify any severe or moderate drug-drug interactions.
    
    Discharge Medications:
    {dis_text}
    
    Return ONLY a valid JSON object matching this schema:
    {{
        "interactions": [
            {{
                "drugs": ["drugA", "drugB"],
                "severity": "CRITICAL" | "WARNING",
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
        interactions = data.get("interactions", [])
        
        observation = []
        for ix in interactions:
            severity_str = ix.get("severity", "WARNING")
            sev = FlagSeverity.CRITICAL if severity_str == "CRITICAL" else FlagSeverity.WARNING
            
            flag = Flag(
                type=FlagType.DRUG_INTERACTION,
                severity=sev,
                section="medications",
                message=f"Interaction ({' & '.join(ix.get('drugs', []))}): {ix.get('description')}",
                requires_clinician_review=True
            )
            state.add_flag(flag)
            observation.append(f"INTERACTION FLAGGED: {ix.get('drugs')} - {ix.get('description')}")
            
        if not observation:
            return "Drug interaction check complete. No known interactions found."
            
        return "Drug interaction check complete. " + " | ".join(observation)
        
    except Exception as e:
        return f"ERROR: check_drug_interactions failed: {str(e)}"
