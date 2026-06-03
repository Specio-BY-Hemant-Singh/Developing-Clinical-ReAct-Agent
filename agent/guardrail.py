from models.state import AgentState
from models.clinical import Flag, FlagType, FlagSeverity

def run_guardrails(state: AgentState) -> None:
    """
    Post-loop validation ensuring no unsourced claims exist.
    If a section has content but no (Source: ...) citation, add a flag.
    """
    for section_name, text in state.extracted_sections.items():
        if "[MISSING]" not in text and text.strip():
            # Check for generic source citation pattern
            if "(Source:" not in text and "(Page" not in text and "Source:" not in text:
                flag = Flag(
                    type=FlagType.MISSING,
                    severity=FlagSeverity.WARNING,
                    section=section_name,
                    message="Information extracted but lacks explicit source page citation.",
                    requires_clinician_review=True
                )
                state.add_flag(flag)
                state.extracted_sections[section_name] = f"[UNVERIFIED]\n{text}"
