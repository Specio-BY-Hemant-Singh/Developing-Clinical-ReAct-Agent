import re
import json
import time
from rich.console import Console
from rich.panel import Panel
from config import settings
from models.state import AgentState, TraceEntry
from agent.prompts import SYSTEM_PROMPT
from agent.llm import LLMInterface
from tools.registry import execute_tool

console = Console()

def parse_llm_output(output: str) -> tuple[str, str, dict]:
    """Extracts THOUGHT, ACTION, ACTION_INPUT from the LLM text."""
    thought_match = re.search(r"THOUGHT:\s*(.*?)(?=ACTION:|$)", output, re.DOTALL | re.IGNORECASE)
    action_match = re.search(r"ACTION:\s*(.*?)(?=ACTION_INPUT:|$)", output, re.DOTALL | re.IGNORECASE)
    action_input_match = re.search(r"ACTION_INPUT:\s*(\{.*\}|.*)", output, re.DOTALL | re.IGNORECASE)

    thought = thought_match.group(1).strip() if thought_match else ""
    action = action_match.group(1).strip() if action_match else ""
    
    action_input_str = action_input_match.group(1).strip() if action_input_match else "{}"
    action_input = {}
    try:
        if action_input_str:
            # Handle potential markdown code blocks
            action_input_str = re.sub(r"^```json\s*", "", action_input_str)
            action_input_str = re.sub(r"\s*```$", "", action_input_str)
            action_input = json.loads(action_input_str)
    except json.JSONDecodeError:
        pass # Return empty dict if parsing fails, tool will handle missing inputs

    return thought, action, action_input

def run_agent_loop(state: AgentState) -> AgentState:
    llm = LLMInterface()
    messages = [
        {"role": "user", "parts": [SYSTEM_PROMPT]}
    ]
    
    console.print(Panel(f"Starting Agent Loop for {state.patient_folder}", style="bold blue"))
    
    for step in range(1, settings.max_steps + 1):
        state.steps_taken = step
        console.print(f"\n[bold green]Step {step}/{settings.max_steps}[/bold green]")
        
        # 1. Ask LLM what to do
        try:
            # Construct a full prompt from the message history
            full_prompt = "\n\n".join(
                [f"{msg['role'].upper()}: {msg['parts'][0]}" for msg in messages]
            )
            raw_response = llm.generate(prompt=full_prompt)
        except Exception as e:
            raw_response = f"ERROR fetching from LLM: {str(e)}"
            console.print(f"[bold red]{raw_response}[/bold red]")
            break

        thought, action, action_input = parse_llm_output(raw_response)
        
        console.print(f"[dim blue]RAW:[/dim blue] {raw_response}")
        console.print(f"[cyan]THOUGHT:[/cyan] {thought}")
        console.print(f"[magenta]ACTION:[/magenta] {action}")
        console.print(f"[yellow]INPUT:[/yellow] {action_input}")

        if not action:
            observation = "ERROR: Could not parse ACTION from your response. Please follow the format strictly."
            messages.append({"role": "model", "parts": [raw_response]})
            messages.append({"role": "user", "parts": [f"OBSERVATION: {observation}"]})
            time.sleep(4)
            continue

        if action.upper() == "FINISH":
            mandatory_tools = ["identity_sentinel", "reconcile_medications", "check_drug_interactions", "check_conflicts"]
            run_tools = [t.action.lower() for t in state.trace]
            missing_tools = [t for t in mandatory_tools if t not in run_tools]
            
            required_sections = [
                "demographics", "admission_date", "discharge_date", "principal_diagnosis",
                "secondary_diagnoses", "hospital_course", "procedures", "allergies",
                "admission_medications", "discharge_medications", "lab_results",
                "follow_up", "discharge_condition", "pending_results"
            ]
            missing_sections = [sec for sec in required_sections if sec not in state.extracted_sections]
            
            if missing_tools or missing_sections:
                errors = []
                if missing_sections:
                    errors.append(f"required sections have not been extracted: {', '.join(missing_sections)}")
                if missing_tools:
                    errors.append(f"mandatory validation tools have not been executed: {', '.join(missing_tools)}")
                
                observation = "ERROR: You cannot FINISH yet. " + " and ".join(errors) + ". Please complete these tasks first."
                console.print(f"[bold red]{observation}[/bold red]")
                messages.append({"role": "model", "parts": [raw_response]})
                messages.append({"role": "user", "parts": [f"OBSERVATION: {observation}"]})
                time.sleep(4)
                continue
            
            console.print("[bold green]Agent decided to FINISH.[/bold green]")
            state.trace.append(TraceEntry(step=step, thought=thought, action="FINISH", raw_llm_output=raw_response))
            break
            
        # 2. Execute Tool
        observation = execute_tool(action, action_input, state)
        console.print(f"[dim white]OBSERVATION: {observation[:200]}...[/dim white]")
        
        # 3. Log Trace
        state.trace.append(TraceEntry(
            step=step,
            thought=thought,
            action=action,
            action_input=action_input,
            observation=observation,
            raw_llm_output=raw_response,
            success=not observation.startswith("ERROR:")
        ))
        
        # 4. Update memory for next turn
        messages.append({"role": "model", "parts": [raw_response]})
        messages.append({"role": "user", "parts": [f"OBSERVATION: {observation}"]})
        
        # Rate-limit guard
        time.sleep(4)

    return state
