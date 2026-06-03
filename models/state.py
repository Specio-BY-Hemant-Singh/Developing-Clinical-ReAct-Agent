from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Optional
from models.clinical import Flag, Conflict, Medication, DischargeSummary

@dataclass
class TraceEntry:
    """One step in the agent's reasoning trace."""
    step: int
    thought: str = ""
    action: str = ""
    action_input: dict = field(default_factory=dict)
    observation: str = ""
    error: Optional[str] = None
    success: bool = True
    raw_llm_output: str = ""

@dataclass
class AgentState:
    """Mutable state passed through the agent loop."""
    patient_folder: str = ""

    # ── Document inventory ────────────────────────────────────────────
    # For Gemini File API, we store the file reference URI
    file_ref_uri: str = ""
    pdf_base64_images: list[str] = field(default_factory=list)
    full_text_corpus: str = ""  # Pass-1 vision transcription of all pages
    available_pdfs: list[str] = field(default_factory=list)

    # pdf_name → extracted text (if needed, though Gemini File API holds it)
    pdf_texts: dict[str, str] = field(default_factory=dict)

    # ── Extracted clinical data ────────────────────────────────────────
    # section_name → raw extracted text (pre-formatting)
    extracted_sections: dict[str, str] = field(default_factory=dict)
    admission_medications: list[Medication] = field(default_factory=list)
    discharge_medications: list[Medication] = field(default_factory=list)

    # ── Safety metadata ────────────────────────────────────────────────
    flags: list[Flag] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    mismatched_pages: list[int] = field(default_factory=list)
    primary_patient: str = ""

    # ── Trace log ─────────────────────────────────────────────────────
    trace: list[TraceEntry] = field(default_factory=list)
    steps_taken: int = 0

    # ── Final output (populated at the end) ───────────────────────────
    discharge_summary: Optional[DischargeSummary] = None

    def add_flag(self, flag: Flag) -> None:
        self.flags.append(flag)

    def mark_pdf_read(self, filename: str, text: str) -> None:
        self.pdf_texts[filename] = text

    def set_section(self, section: str, content: str) -> None:
        self.extracted_sections[section] = content
