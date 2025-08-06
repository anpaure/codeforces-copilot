"""Problem parser to extract test cases from problem statements."""

import re
import asyncio
from typing import List, Dict, Tuple, Optional
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Confirm, Prompt

from .lightweight_client import LightweightParsingClient

console = Console()


class ProblemParser:
    """Parses problem statements to extract test cases and problem details."""
    
    def __init__(self):
        self.client = LightweightParsingClient()
    
    def extract_examples_heuristic(self, problem_statement: str) -> Dict[str, List[str]]:
        """Use heuristic patterns to extract examples from problem statement."""
        inputs = []
        outputs = []
        
        # Simpler pattern: Look for Example blocks
        # Pattern: Example: followed by Input: then Output:
        example_pattern = r'(?:Example|Sample)[\s\S]*?Input:\s*\n(.*?)\s*\n\s*Output:\s*\n(.*?)(?=\n\n|\n[A-Z]|\Z)'
        matches = re.finditer(example_pattern, problem_statement, re.IGNORECASE | re.MULTILINE)
        
        for match in matches:
            input_text = match.group(1).strip()
            output_text = match.group(2).strip()
            
            # Simple validation - make sure they're not too long or empty
            if input_text and output_text and len(input_text) < 100 and len(output_text) < 100:
                inputs.append(input_text)
                outputs.append(output_text)
        
        # Also try without colons
        example_pattern2 = r'(?:Example|Sample)[\s\S]*?Input\s*\n(.*?)\s*\n\s*Output\s*\n(.*?)(?=\n\n|\n[A-Z]|\Z)'
        matches2 = re.finditer(example_pattern2, problem_statement, re.IGNORECASE | re.MULTILINE)
        
        for match in matches2:
            input_text = match.group(1).strip()
            output_text = match.group(2).strip()
            
            if input_text and output_text and len(input_text) < 100 and len(output_text) < 100:
                # Avoid duplicates
                if input_text not in inputs:
                    inputs.append(input_text)
                    outputs.append(output_text)
        
        return {
            'inputs': inputs,
            'outputs': outputs
        }
    
    def _extract_data_from_section(self, section_text: str, is_input: bool) -> List[str]:
        """Extract actual data from input/output sections."""
        # Remove common keywords
        keywords = ['input', 'output', 'example', 'sample', '```', 'Input:', 'Output:']
        cleaned = section_text
        for keyword in keywords:
            cleaned = re.sub(rf'\b{keyword}\b', '', cleaned, flags=re.IGNORECASE)
        
        # Look for lines that contain actual data (numbers, simple text)
        lines = cleaned.split('\n')
        data_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Skip lines that look like descriptions
            if len(line.split()) > 10:  # Probably descriptive text
                continue
            
            # Look for lines with numbers or simple data
            if re.match(r'^[\d\s\-\.]+$', line) or re.match(r'^[a-zA-Z0-9\s\-\.]{1,50}$', line):
                data_lines.append(line)
        
        return data_lines
    
    def _clean_extracted_text(self, text: str) -> str:
        """Clean up extracted text."""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text.strip())
        
        # Remove common formatting
        text = re.sub(r'^[\s\-\*\.]+', '', text)
        text = re.sub(r'[\s\-\*\.]+$', '', text)
        
        return text.strip()
    
    def _looks_like_test_data(self, text: str) -> bool:
        """Check if text looks like actual test data rather than description."""
        if not text or len(text) > 100:  # Too long, probably description
            return False
        
        # Check if it's mostly numbers, spaces, and simple punctuation
        simple_chars = sum(1 for c in text if c.isdigit() or c.isspace() or c in '.-+')
        ratio = simple_chars / len(text)
        
        # If more than 70% are simple characters, probably test data
        return ratio > 0.7
    
    async def parse_with_ai(self, problem_statement: str) -> Dict[str, List[str]]:
        """Use AI to parse problem statement for test cases with retry logic."""
        parsing_prompt = f"""Extract the sample input and output test cases from this competitive programming problem statement. Pay attention to tasks with multiple test cases, in that case several outputs separated by newlines correspond to one input.

Problem Statement:
{problem_statement}

Please identify and extract:
1. All sample/example inputs exactly as they appear
2. Their corresponding expected outputs exactly as they appear

Format your response as JSON with this structure:
{{
    "inputs": ["input1", "input2", ...],
    "outputs": ["output1", "output2", ...]
}}

Only include the actual test data, not descriptions or explanations."""

        # Try up to 5 times to parse the problem statement
        for attempt in range(5):
            try:
                console.print(f"🔄 [dim]AI parsing attempt {attempt + 1}/5...[/dim]")
                
                response = await self.client.chat([
                    {"role": "user", "content": parsing_prompt}
                ])
                
                content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                # Try to extract JSON from the response
                json_match = re.search(r'\{[\s\S]*\}', content)
                if json_match:
                    import json
                    data = json.loads(json_match.group(0))
                    result = {
                        "inputs": data.get("inputs", []),
                        "outputs": data.get("outputs", [])
                    }
                    
                    # Validate that we got some data
                    if result["inputs"] and result["outputs"]:
                        console.print(f"✅ [green]AI parsing succeeded on attempt {attempt + 1}[/green]")
                        return result
                    else:
                        console.print(f"⚠️ [yellow]Attempt {attempt + 1}: No test cases found in response[/yellow]")
                else:
                    console.print(f"⚠️ [yellow]Attempt {attempt + 1}: No JSON found in response[/yellow]")
                    
            except Exception as e:
                console.print(f"❌ [red]Attempt {attempt + 1} failed: {e}[/red]")
        
        # After 5 failed attempts, fall back to manual input
        console.print("❌ [red]AI parsing failed after 5 attempts, falling back to manual input[/red]")
        return {"inputs": [], "outputs": []}
    
    async def parse_problem(self, problem_statement: str) -> Dict[str, List[str]]:
        """Parse problem statement to extract test cases."""
        console.print("🔍 [blue]Parsing problem statement for test cases...[/blue]")
        
        # First try heuristic parsing
        heuristic_result = self.extract_examples_heuristic(problem_statement)
        
        # If heuristic parsing found something, use it
        if heuristic_result["inputs"] and heuristic_result["outputs"]:
            console.print(f"✅ [green]Found {len(heuristic_result['inputs'])} test case(s) using pattern matching[/green]")
            return heuristic_result
        
        # Fall back to AI parsing
        console.print("🤖 [blue]Using AI to parse test cases...[/blue]")
        ai_result = await self.parse_with_ai(problem_statement)
        
        if ai_result["inputs"] and ai_result["outputs"]:
            console.print(f"✅ [green]Found {len(ai_result['inputs'])} test case(s) using AI[/green]")
            return ai_result
        
        console.print("⚠️ [yellow]Could not automatically extract test cases[/yellow]")
        return {"inputs": [], "outputs": []}
    
    def verify_parsed_data(self, parsed_data: Dict[str, List[str]]) -> Tuple[List[str], List[str]]:
        """Verify parsed test cases with the user."""
        inputs = parsed_data.get("inputs", [])
        outputs = parsed_data.get("outputs", [])
        
        if not inputs and not outputs:
            console.print("❌ [red]No test cases found. You'll need to provide them manually.[/red]")
            return [], []
        
        # Display parsed test cases
        console.print("\n📋 [bold]Extracted Test Cases:[/bold]")
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Test Case", style="dim", width=12)
        table.add_column("Input", style="cyan")
        table.add_column("Expected Output", style="green")
        
        max_cases = max(len(inputs), len(outputs))
        for i in range(max_cases):
            input_val = inputs[i] if i < len(inputs) else "[red]Missing[/red]"
            output_val = outputs[i] if i < len(outputs) else "[red]Missing[/red]"
            table.add_row(f"Case {i+1}", input_val, output_val)
        
        console.print(table)
        
        # Ask for confirmation
        try:
            if Confirm.ask("\n✅ Are these test cases correct?"):
                # Ensure inputs and outputs have the same length
                min_length = min(len(inputs), len(outputs))
                return inputs[:min_length], outputs[:min_length]
            else:
                console.print("❌ [yellow]Please provide test cases manually.[/yellow]")
                return [], []
        except (KeyboardInterrupt, EOFError):
            console.print("\n❌ [yellow]Interrupted by user[/yellow]")
            return [], []
    
    def get_manual_test_cases(self) -> Tuple[List[str], List[str]]:
        """Get test cases manually from user input."""
        inputs = []
        outputs = []
        
        console.print("\n📝 [bold]Enter test cases manually:[/bold]")
        
        case_num = 1
        while True:
            console.print(f"\n[bold]Test Case {case_num}:[/bold]")
            
            # Get input
            console.print("Input (press Enter twice when done):")
            input_lines = []
            try:
                while True:
                    line = Prompt.ask("", default="")
                    if line == "":
                        break
                    input_lines.append(line)
                
                if not input_lines:
                    break
                
                # Get expected output
                output = Prompt.ask("Expected Output").strip()
            except (KeyboardInterrupt, EOFError):
                console.print("\n❌ [yellow]Interrupted by user[/yellow]")
                break
            
            inputs.append("\n".join(input_lines))
            outputs.append(output)
            
            # Ask if user wants to add more
            if not Confirm.ask("Add another test case?"):
                break
            
            case_num += 1
        
        return inputs, outputs