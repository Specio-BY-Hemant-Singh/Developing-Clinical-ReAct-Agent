from __future__ import annotations
import json
import dataclasses
from pathlib import Path
from models.state import AgentState
from models.clinical import DischargeSummary, FlagSeverity

def build_summary_from_state(state: AgentState) -> DischargeSummary:
    """Creates a structured DischargeSummary from the extracted state sections."""
    return DischargeSummary(
        patient_name=state.primary_patient,
        admission_date=state.extracted_sections.get("admission_date", "[MISSING]"),
        discharge_date=state.extracted_sections.get("discharge_date", "[MISSING]"),
        principal_diagnosis=state.extracted_sections.get("principal_diagnosis", "[MISSING]"),
        hospital_course=state.extracted_sections.get("hospital_course", "[MISSING]"),
        allergies=[state.extracted_sections.get("allergies", "[MISSING]")],
        lab_results=state.extracted_sections.get("lab_results", "[MISSING]"),
        discharge_condition=state.extracted_sections.get("discharge_condition", "[MISSING]"),
        flags=state.flags,
        conflicts=state.conflicts,
        agent_step_count=state.steps_taken
    )

def save_output(state: AgentState) -> None:
    """Writes the draft.md, draft.json, and trace.json to the output folder."""
    out_dir = Path("output_files")
    out_dir.mkdir(exist_ok=True)
    
    # Write JSON trace
    trace_dict = [dataclasses.asdict(t) for t in state.trace]
    with open(out_dir / "trace.json", "w", encoding="utf-8") as f:
        json.dump(trace_dict, f, indent=2)

    # Build and write draft.json
    summary = build_summary_from_state(state)
    with open(out_dir / "draft.json", "w", encoding="utf-8") as f:
        f.write(summary.model_dump_json(indent=2))

    # Write draft.md
    md = f"# Discharge Summary Draft (Patient: {summary.patient_name})\n\n"
    md += f"**Admission Date:** {summary.admission_date}\n"
    md += f"**Discharge Date:** {summary.discharge_date}\n\n"
    
    if summary.flags:
        md += "## ⚠️ FLAGS FOR CLINICIAN REVIEW\n"
        for flag in summary.flags:
            icon = "🚨" if flag.severity == FlagSeverity.CRITICAL else "⚠️"
            md += f"- {icon} **{flag.section.upper()}**: {flag.message}\n"
        md += "\n"

    if summary.conflicts:
        md += "## ❌ CONFLICTS DETECTED\n"
        for c in summary.conflicts:
            md += f"- **{c.field}**: Contradictory values: {c.values}\n"
        md += "\n"

    md += "## Principal Diagnosis\n"
    md += f"{summary.principal_diagnosis}\n\n"
    
    md += "## Hospital Course\n"
    md += f"{summary.hospital_course}\n\n"

    md += "## Laboratory Results\n"
    md += f"{summary.lab_results}\n\n"
    
    md += "## Medications (Admission vs Discharge)\n"
    md += "### Admission\n"
    md += f"{state.extracted_sections.get('admission_medications', '[MISSING]')}\n\n"
    md += "### Discharge\n"
    md += f"{state.extracted_sections.get('discharge_medications', '[MISSING]')}\n\n"
    
    md += "## Follow-up & Discharge Condition\n"
    md += f"Condition: {summary.discharge_condition}\n\n"
    md += f"{state.extracted_sections.get('follow_up', '[MISSING]')}\n\n"

    with open(out_dir / "draft.md", "w", encoding="utf-8") as f:
        f.write(md)
        
    print(f"\nOutputs written to {out_dir}/")
