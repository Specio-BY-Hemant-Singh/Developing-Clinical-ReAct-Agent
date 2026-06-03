import json
import re
from pathlib import Path
from models.clinical import DischargeSummary, Flag, FlagSeverity, FlagType, Conflict, Medication, MedChange, PatientDemographics

def parse_trace_for_sections():
    with open("output_files/trace.json", "r", encoding="utf-8") as f:
        trace = json.load(f)
    
    sections = {}
    for entry in trace:
        action = entry.get("action", "")
        action_input = entry.get("action_input", {})
        obs = entry.get("observation", "")
        
        if action == "extract_section" and "section" in action_input:
            sec = action_input["section"]
            prefix = f"Extraction for '{sec}' complete. Observation: "
            if obs.startswith(prefix):
                content = obs[len(prefix):]
            else:
                content = obs
            sections[sec] = content
            
    return sections

def main():
    sections = parse_trace_for_sections()
    
    # Load existing draft.json to get flags, conflicts, and basic fields
    with open("output_files/draft.json", "r", encoding="utf-8") as f:
        orig_draft = json.load(f)
        
    flags_data = orig_draft.get("flags", [])
    conflicts_data = orig_draft.get("conflicts", [])
    
    flags = [Flag(**f) for f in flags_data]
    conflicts = []
    for c in conflicts_data:
        # Pydantic Flag mapping
        f_data = c.get("flag", {})
        f_obj = Flag(**f_data) if f_data else None
        conflicts.append(Conflict(
            field=c.get("field", "unknown"),
            values=c.get("values", []),
            source_docs=c.get("source_docs", []),
            flag=f_obj
        ))
        
    # Reconstruct patient demographics from demographics string
    demo_str = sections.get("demographics", "")
    patient_name = orig_draft.get("patient_name", "Not available")
    dob = "[MISSING — requires clinician input]"
    mrn = "[MISSING — requires clinician input]"
    gender = "[MISSING — requires clinician input]"
    
    if demo_str and demo_str != "[MISSING]":
        try:
            match = re.search(r"\{.*\}", demo_str, re.DOTALL)
            if match:
                demo_data = json.loads(match.group(0))
                patient_name = demo_data.get("patient_name") or patient_name
                dob = demo_data.get("dob") or dob
                mrn = demo_data.get("mrn") or mrn
                gender = demo_data.get("gender") or gender
        except Exception as e:
            print("Failed to parse demographics JSON:", e)

    # Reconstruct secondary diagnoses
    sec_diag_str = sections.get("secondary_diagnoses", "")
    sec_diags = []
    if sec_diag_str and sec_diag_str != "[MISSING]":
        for line in sec_diag_str.splitlines():
            line = line.strip()
            if not line:
                continue
            # Remove numbering: e.g. "1. Urinary Tract Infection (Source: Page 1)" -> "Urinary Tract Infection (Source: Page 1)"
            cleaned = re.sub(r'^\d+[\.\)-]\s*', '', line).strip()
            # Remove bullet: e.g. "* Urinary..." -> "Urinary..."
            cleaned = cleaned.lstrip("* ").strip()
            if cleaned and not cleaned.lower().startswith("based on") and not cleaned.lower().startswith("note:"):
                sec_diags.append(cleaned)
                
    # Reconstruct procedures
    proc_str = sections.get("procedures", "")
    procs = []
    if proc_str and proc_str != "[MISSING]":
        for line in proc_str.splitlines():
            line = line.strip()
            if not line:
                continue
            cleaned = re.sub(r'^\d+[\.\)-]\s*', '', line).strip()
            cleaned = cleaned.lstrip("* ").strip()
            if cleaned and not cleaned.lower().startswith("based on") and not cleaned.lower().startswith("note:"):
                procs.append(cleaned)

    # Reconstruct pending results
    pending_str = sections.get("pending_results", "")
    pendings = []
    if pending_str and pending_str != "[MISSING]":
        for line in pending_str.splitlines():
            line = line.strip()
            if not line:
                continue
            cleaned = re.sub(r'^\d+[\.\)-]\s*', '', line).strip()
            cleaned = cleaned.lstrip("* ").strip()
            if cleaned and not cleaned.lower().startswith("based on") and not cleaned.lower().startswith("note:"):
                pendings.append(cleaned)

    # Reconstruct medications list
    adm_meds = []
    adm_med_str = sections.get("admission_medications", "")
    if adm_med_str and adm_med_str != "[MISSING]":
        try:
            match = re.search(r"\[.*\]", adm_med_str, re.DOTALL)
            if match:
                med_list = json.loads(match.group(0))
                for m in med_list:
                    adm_meds.append(Medication(
                        name=m.get("name") or "Unknown",
                        dose=m.get("dose") or "[MISSING]",
                        route=m.get("route") or "[MISSING]",
                        frequency=m.get("frequency") or "[MISSING]"
                    ))
        except Exception as e:
            print("Failed to parse admission meds:", e)

    dis_meds = []
    dis_med_str = sections.get("discharge_medications", "")
    if dis_med_str and dis_med_str != "[MISSING]":
        try:
            match = re.search(r"\[.*\]", dis_med_str, re.DOTALL)
            if match:
                med_list = json.loads(match.group(0))
                for m in med_list:
                    dis_meds.append(Medication(
                        name=m.get("name") or "Unknown",
                        dose=m.get("dose") or "[MISSING]",
                        route=m.get("route") or "[MISSING]",
                        frequency=m.get("frequency") or "[MISSING]"
                    ))
        except Exception as e:
            print("Failed to parse discharge meds:", e)

    # Populate summary object
    summary = DischargeSummary(
        patient_name=patient_name,
        date_of_birth=dob,
        mrn=mrn,
        gender=gender,
        admission_date=orig_draft.get("admission_date", "[MISSING]"),
        discharge_date=orig_draft.get("discharge_date", "[MISSING]"),
        principal_diagnosis=orig_draft.get("principal_diagnosis", "[MISSING]"),
        secondary_diagnoses=sec_diags,
        hospital_course=orig_draft.get("hospital_course", "[MISSING]"),
        procedures=procs,
        allergies=[sections.get("allergies", "[MISSING]")],
        lab_results=sections.get("lab_results", "[MISSING]"),
        follow_up_instructions=sections.get("follow_up", "[MISSING]"),
        discharge_condition=sections.get("discharge_condition", "[MISSING]"),
        admission_medications=adm_meds,
        discharge_medications=dis_meds,
        pending_results=pendings,
        flags=flags,
        conflicts=conflicts,
        agent_step_count=orig_draft.get("agent_step_count", 0),
        is_draft=True
    )
    
    # Save back to draft.json
    with open("output_files/draft.json", "w", encoding="utf-8") as f:
        f.write(summary.model_dump_json(indent=2))
        
    # Reformat draft.md using the updated summary object
    md = f"# Discharge Summary Draft (Patient: {summary.patient_name})\n\n"
    md += f"**Admission Date:** {summary.admission_date}\n"
    md += f"**Discharge Date:** {summary.discharge_date}\n\n"
    
    md += f"**Age/Gender:** {summary.gender} (DOB: {summary.date_of_birth})\n"
    md += f"**MRN:** {summary.mrn}\n\n"
    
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
    
    if summary.secondary_diagnoses:
        md += "## Secondary Diagnoses\n"
        for sd in summary.secondary_diagnoses:
            md += f"- {sd}\n"
        md += "\n"
        
    md += "## Hospital Course\n"
    md += f"{summary.hospital_course}\n\n"

    md += "## Laboratory Results\n"
    md += f"{summary.lab_results}\n\n"
    
    if summary.procedures:
        md += "## Procedures Performed\n"
        for p in summary.procedures:
            md += f"- {p}\n"
        md += "\n"
        
    md += "## Allergies\n"
    for al in summary.allergies:
        md += f"{al}\n"
    md += "\n"
    
    md += "## Medications (Admission vs Discharge)\n"
    md += "### Admission Medications\n"
    if summary.admission_medications:
        md += "| Name | Dose | Route | Frequency |\n"
        md += "| --- | --- | --- | --- |\n"
        for m in summary.admission_medications:
            md += f"| {m.name} | {m.dose} | {m.route} | {m.frequency} |\n"
    else:
        md += f"{sections.get('admission_medications', '[MISSING]')}\n"
    md += "\n"
    
    md += "### Discharge Medications\n"
    if summary.discharge_medications:
        md += "| Name | Dose | Route | Frequency |\n"
        md += "| --- | --- | --- | --- |\n"
        for m in summary.discharge_medications:
            md += f"| {m.name} | {m.dose} | {m.route} | {m.frequency} |\n"
    else:
        md += f"{sections.get('discharge_medications', '[MISSING]')}\n"
    md += "\n"
    
    md += "## Follow-up & Discharge Condition\n"
    md += f"**Condition at Discharge:** {summary.discharge_condition}\n\n"
    md += f"**Follow-up Instructions:**\n{summary.follow_up_instructions}\n\n"
    
    if summary.pending_results:
        md += "## Pending Results\n"
        for pr in summary.pending_results:
            md += f"- {pr}\n"
        md += "\n"

    with open("output_files/draft.md", "w", encoding="utf-8") as f:
        f.write(md)
        
    print("Successfully regenerated draft.json and draft.md with structured lists!")

if __name__ == "__main__":
    main()
