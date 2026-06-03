from __future__ import annotations
from models.state import AgentState
from models.clinical import Flag, FlagType, FlagSeverity

def flag_for_clinician_review(action_input: dict, state: AgentState) -> str:
    """
    Explicitly flags an issue for clinician attention.
    """
    section = action_input.get("section", "general")
    message = action_input.get("message", "")
    severity_str = action_input.get("severity", "WARNING").upper()
    
    if not message:
        return "ERROR: 'message' is required for flag_for_clinician_review."
        
    severity = FlagSeverity.WARNING
    if severity_str == "CRITICAL": severity = FlagSeverity.CRITICAL
    elif severity_str == "INFO": severity = FlagSeverity.INFO
    
    flag = Flag(
        type=FlagType.MISSING, # Default to MISSING, the message provides context
        severity=severity,
        section=section,
        message=message,
        requires_clinician_review=True
    )
    state.add_flag(flag)
    
    return f"Successfully flagged issue in '{section}': {message}"
