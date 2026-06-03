import argparse
import base64
import fitz  # PyMuPDF
import sys
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn
from config import settings
from models.state import AgentState
from agent.loop import run_agent_loop
from agent.guardrail import run_guardrails
from output.formatter import save_output

console = Console()

# ── Tesseract path (standard Windows install locations) ───────────────────
TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]


def find_tesseract() -> str | None:
    import os
    for p in TESSERACT_PATHS:
        if os.path.exists(p):
            return p
    return None


def convert_pdf_to_base64_images(pdf_path: str, max_width: int = 1200) -> list[str]:
    """Convert PDF pages to compressed base64 JPEGs (one per page)."""
    doc = fitz.open(pdf_path)
    b64_images = []
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        rect = page.rect
        scale = max_width / rect.width if rect.width > max_width else 1.0
        mat = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img_bytes = pix.tobytes("jpeg", 70)
        b64_images.append(base64.b64encode(img_bytes).decode("utf-8"))
    return b64_images


def pass1_transcribe_local(state: AgentState) -> None:
    """
    Pass 1 – Local Tesseract OCR of every page.
    Fast, no API calls, no rate limits.
    """
    import pytesseract
    from PIL import Image
    import io

    tess_path = find_tesseract()
    if tess_path:
        pytesseract.pytesseract.tesseract_cmd = tess_path
        console.print(f"[dim]Using Tesseract at: {tess_path}[/dim]")
    else:
        console.print("[bold red]WARNING: Tesseract not found at standard paths![/bold red]")

    parts: list[str] = []
    n = len(state.pdf_base64_images)

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]OCR pages (local)...[/cyan]"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("ocr", total=n)
        for i, b64 in enumerate(state.pdf_base64_images, start=1):
            try:
                img_bytes = base64.b64decode(b64)
                img = Image.open(io.BytesIO(img_bytes))
                # Use page segmentation mode 6 (assume uniform block of text)
                text = pytesseract.image_to_string(img, lang="eng", config="--psm 6 --oem 3")
            except Exception as e:
                text = f"[OCR ERROR: {e}]"
            parts.append(f"=== PAGE {i} ===\n{text.strip()}")
            progress.advance(task)

    state.full_text_corpus = "\n\n".join(parts)
    print(f"[OK] OCR complete: {n} pages, {len(state.full_text_corpus):,} characters.")
    sys.stdout.flush()


def main():
    parser = argparse.ArgumentParser(description="Discharge Summary Agent")
    parser.add_argument("pdf_path", type=str, help="Path to the patient PDF file")
    args = parser.parse_args()

    if not settings.groq_api_key:
        console.print("[bold red]ERROR: GROQ_API_KEY is missing from .env[/bold red]")
        return

    console.print(f"[bold cyan]Processing PDF: {args.pdf_path}[/bold cyan]")
    try:
        # ── Step 1: Rasterise PDF → base64 images ─────────────────────
        console.print("[dim]Converting PDF pages to images...[/dim]")
        b64_images = convert_pdf_to_base64_images(args.pdf_path)
        print(f"[OK] Transcribed {len(b64_images)} pages.")
        sys.stdout.flush()

        # ── Step 2: Initialise state ───────────────────────────────────
        state = AgentState(patient_folder=args.pdf_path, pdf_base64_images=b64_images)

        # ── Step 3: Pass 1 – Local Tesseract OCR ──────────────────────
        pass1_transcribe_local(state)

        # ── Step 4: Agent ReAct loop (Groq text model) ──────────────────
        state = run_agent_loop(state)

        # ── Step 5: Post-loop guardrails ───────────────────────────────
        run_guardrails(state)

        # ── Step 6: Save outputs ───────────────────────────────────────
        save_output(state)

    except Exception as e:
        import traceback
        console.print(f"[bold red]Fatal Error:[/bold red] {str(e)}")
        traceback.print_exc()


if __name__ == "__main__":
    main()
