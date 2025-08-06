"""Extended testing system for generating and validating additional test cases."""

import asyncio
import json
from typing import Dict, Any, List, Optional, Tuple
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Confirm

from .openrouter_client import OpenRouterClient
from .lightweight_client import LightweightParsingClient
from .code_executor import CodeExecutor

console = Console()


class ExtendedTester:
    """Handles extended testing with generated test cases and brute force validation."""
    
    def __init__(self):
        self.client = OpenRouterClient()  # Heavy model for brute force generation
        self.lightweight_client = LightweightParsingClient()  # Light model for test case generation
        self.code_executor = CodeExecutor()
    
    async def run_extended_testing(
        self, 
        problem_statement: str, 
        solution_code: str, 
        solution_language: str
    ) -> Dict[str, Any]:
        """Run the complete extended testing workflow."""
        console.print("\n🧪 [blue]Starting Extended Testing Mode[/blue]")
        
        # Step 1: Generate test cases
        console.print("📝 [yellow]Generating additional test cases...[/yellow]")
        test_cases = await self._generate_test_cases(problem_statement)
        
        if not test_cases:
            console.print("❌ [red]Failed to generate test cases[/red]")
            return {"success": False, "error": "Test case generation failed"}
        
        # Step 2: Generate brute force solution
        console.print("🐌 [yellow]Generating brute force validation solution...[/yellow]")
        brute_force = await self._generate_brute_force(problem_statement, solution_language)
        
        if not brute_force:
            console.print("❌ [red]Failed to generate brute force solution[/red]")
            console.print("📝 [blue]Running basic test execution on generated test cases only...[/blue]")
            
            # Run just the main solution on generated test cases
            validation_result = await self._run_basic_validation(
                solution_code, solution_language, test_cases
            )
            
            return {
                "success": True,
                "test_cases_generated": len(test_cases),
                "brute_force": None,
                "validation_result": validation_result,
                "note": "Brute force validation skipped due to generation failure"
            }
        
        # Step 3: Run both solutions on generated test cases
        console.print("⚡ [yellow]Running validation tests...[/yellow]")
        validation_result = await self._validate_solutions(
            solution_code, solution_language,
            brute_force["code"], brute_force["language"],
            test_cases
        )
        
        return {
            "success": True,
            "test_cases_generated": len(test_cases),
            "brute_force": brute_force,
            "validation_result": validation_result
        }
    
    async def _generate_test_cases(self, problem_statement: str) -> List[Dict[str, str]]:
        """Generate additional test cases for the problem with retry logic."""
        prompt = f"""Generate 5-7 diverse test cases for this competitive programming problem:

{problem_statement}

Please provide test cases that cover:
1. Edge cases (minimum/maximum constraints)
2. Corner cases (empty inputs, single elements) 
3. Large inputs (stress testing)
4. Tricky cases (potential algorithm gotchas)

Format your response as JSON:
{{
  "test_cases": [
    {{"input": "test input here", "description": "what this test case covers"}},
    {{"input": "another test input", "description": "edge case description"}}
  ]
}}

Provide the input exactly as it should be fed to the program."""
        
        # Try up to 5 times to generate and parse test cases
        for attempt in range(5):
            try:
                console.print(f"🔄 [dim]Test case generation attempt {attempt + 1}/5...[/dim]")
                
                response = await self.lightweight_client.chat([
                    {"role": "user", "content": prompt}
                ])
                
                # Parse JSON response
                content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
                test_cases = self._parse_json_test_cases(content)
                
                if test_cases and len(test_cases) > 0:
                    console.print(f"✅ [green]Successfully generated {len(test_cases)} test cases on attempt {attempt + 1}[/green]")
                    return test_cases
                else:
                    console.print(f"⚠️ [yellow]Attempt {attempt + 1}: No valid test cases parsed[/yellow]")
                    
            except Exception as e:
                console.print(f"❌ [red]Attempt {attempt + 1} failed: {e}[/red]")
        
        # After 5 failed attempts, fall back to manual input
        console.print("❌ [red]Failed to generate test cases after 5 attempts, falling back to manual input[/red]")
        return await self._manual_test_case_input(problem_statement)
    
    async def _generate_brute_force(self, problem_statement: str, preferred_language: str) -> Optional[Dict[str, str]]:
        """Generate a brute force solution for verification with retry logic."""
        prompt = f"""I need you to generate a BRUTE FORCE solution for verification purposes.

Problem Statement:
{problem_statement}

Requirements:
- Use a simple, naive approach that is 100% guaranteed to be correct
- Prioritize correctness over efficiency (O(n³) or O(n!) is fine)
- Use straightforward algorithms that are easy to verify
- Add comments explaining why the solution is definitely correct
- Avoid optimizations - we want the most obvious, simple approach

Use the generate_brute_force tool to provide the verification solution in {preferred_language}.
"""
        
        # Try up to 5 times to generate brute force solution
        for attempt in range(5):
            try:
                console.print(f"🔄 [dim]Brute force generation attempt {attempt + 1}/5...[/dim]")
                
                response = await self.client.generate_solution(
                    prompt,
                    previous_attempts=[],
                    test_results=[]
                )
                
                # Parse for brute force generation
                result = self._parse_brute_force_response(response)
                
                if result and result.get("code"):
                    console.print(f"✅ [green]Successfully generated brute force solution on attempt {attempt + 1}[/green]")
                    return result
                else:
                    console.print(f"⚠️ [yellow]Attempt {attempt + 1}: No valid brute force solution parsed[/yellow]")
                    
            except Exception as e:
                console.print(f"❌ [red]Attempt {attempt + 1} failed: {e}[/red]")
        
        # After 5 failed attempts, fall back to manual/skip
        console.print("❌ [red]Failed to generate brute force solution after 5 attempts[/red]")
        console.print("⚠️ [yellow]Extended testing will continue with just the generated test cases[/yellow]")
        return None
    
    def _parse_test_case_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Parse response for test case generation."""
        result = {"test_cases": []}
        
        # Check for harmony format tool calls
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        
        # Parse test case tool calls
        import re
        pattern = r"<\|channel\|>commentary to=functions\.generate_test_cases.*?<\|message\|>(.*?)(?:<\|call\|>|<\|end\|>)"
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            try:
                tool_content = match.group(1).strip()
                tool_args = json.loads(tool_content)
                result["test_cases"] = tool_args.get("test_cases", [])
                result["strategy"] = tool_args.get("strategy", "")
            except json.JSONDecodeError:
                pass
        
        return result
    
    def _parse_json_test_cases(self, content: str) -> List[Dict[str, str]]:
        """Parse JSON test cases from lightweight client response with multiple strategies."""
        # Try multiple parsing strategies in order
        strategies = [
            self._parse_json_from_markdown,
            self._parse_json_direct,
            self._parse_json_flexible,
            self._extract_test_cases_fallback
        ]
        
        for i, strategy in enumerate(strategies):
            try:
                result = strategy(content)
                if result and len(result) > 0:
                    if i > 0:  # Log which strategy worked
                        console.print(f"✅ [green]JSON parsed with strategy {i + 1}[/green]")
                    return result
            except Exception as e:
                if i == 0:  # Only show first error to avoid spam
                    console.print(f"⚠️ [yellow]JSON parsing issue: {e}[/yellow]")
                continue
        
        return []
    
    def _parse_json_from_markdown(self, content: str) -> List[Dict[str, str]]:
        """Parse JSON from markdown code blocks."""
        import re
        json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1).strip()
            data = json.loads(json_str)
            return data.get("test_cases", [])
        raise ValueError("No JSON markdown block found")
    
    def _parse_json_direct(self, content: str) -> List[Dict[str, str]]:
        """Parse JSON directly from content."""
        content_clean = content.strip()
        # Try to find JSON object
        start = content_clean.find('{')
        end = content_clean.rfind('}') + 1
        if start != -1 and end > start:
            json_str = content_clean[start:end]
            data = json.loads(json_str)
            return data.get("test_cases", [])
        raise ValueError("No JSON object found")
    
    def _parse_json_flexible(self, content: str) -> List[Dict[str, str]]:
        """Try to fix common JSON issues and parse."""
        import re
        
        # Look for test_cases array specifically
        pattern = r'"test_cases"\s*:\s*\[(.*?)\]'
        match = re.search(pattern, content, re.DOTALL)
        if match:
            array_content = match.group(1)
            # Try to build a valid JSON
            try:
                json_str = '{"test_cases": [' + array_content + ']}'
                data = json.loads(json_str)
                return data.get("test_cases", [])
            except:
                pass
        
        raise ValueError("Could not extract test cases array")
    
    def _extract_test_cases_fallback(self, content: str) -> List[Dict[str, str]]:
        """Fallback method to extract test cases from free-form text."""
        test_cases = []
        lines = content.split('\n')
        
        current_input = ""
        current_desc = ""
        
        for line in lines:
            line = line.strip()
            if line.startswith('Input:') or line.startswith('input:'):
                current_input = line.split(':', 1)[1].strip()
            elif line.startswith('Description:') or line.startswith('desc:'):
                current_desc = line.split(':', 1)[1].strip()
                if current_input and current_desc:
                    test_cases.append({
                        "input": current_input,
                        "description": current_desc
                    })
                    current_input = ""
                    current_desc = ""
        
        return test_cases
    
    def _parse_brute_force_response(self, response: Dict[str, Any]) -> Optional[Dict[str, str]]:
        """Parse response for brute force generation."""
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        
        # Parse brute force tool calls
        import re
        pattern = r"<\|channel\|>commentary to=functions\.generate_brute_force.*?<\|message\|>(.*?)(?:<\|call\|>|<\|end\|>)"
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            try:
                tool_content = match.group(1).strip()
                tool_args = json.loads(tool_content)
                return {
                    "code": tool_args.get("code"),
                    "language": tool_args.get("language"),
                    "correctness_explanation": tool_args.get("correctness_explanation"),
                    "complexity_warning": tool_args.get("complexity_warning")
                }
            except json.JSONDecodeError:
                pass
        
        return None
    
    async def _validate_solutions(
        self, 
        main_code: str, main_language: str,
        brute_code: str, brute_language: str,
        test_cases: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Run both solutions on test cases and compare results."""
        console.print(f"🔍 [blue]Testing {len(test_cases)} generated test cases...[/blue]")
        
        # Extract test inputs
        test_inputs = [tc["input"] for tc in test_cases]
        
        # Run main solution
        main_result = await self.code_executor.execute_solution(
            main_code, main_language, test_inputs
        )
        
        # Run brute force solution
        brute_result = await self.code_executor.execute_solution(
            brute_code, brute_language, test_inputs
        )
        
        # Compare results
        comparison = self._compare_results(main_result, brute_result, test_cases)
        
        # Display results
        self._display_validation_results(comparison, test_cases)
        
        return comparison
    
    def _compare_results(
        self, 
        main_result: Dict[str, Any], 
        brute_result: Dict[str, Any],
        test_cases: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Compare outputs from main and brute force solutions."""
        if not main_result.get("success") or not brute_result.get("success"):
            return {
                "success": False,
                "main_failed": not main_result.get("success"),
                "brute_failed": not brute_result.get("success"),
                "details": "One or both solutions failed to execute"
            }
        
        main_outputs = main_result.get("outputs", [])
        brute_outputs = brute_result.get("outputs", [])
        
        matches = 0
        mismatches = []
        
        for i, (main_out, brute_out, test_case) in enumerate(zip(main_outputs, brute_outputs, test_cases)):
            # Normalize outputs for comparison
            main_normalized = '\n'.join(line.rstrip() for line in main_out.get("output", "").split('\n'))
            brute_normalized = '\n'.join(line.rstrip() for line in brute_out.get("output", "").split('\n'))
            
            if main_out.get("return_code", 0) != 0 or brute_out.get("return_code", 0) != 0:
                mismatches.append({
                    "test_index": i,
                    "reason": "runtime_error",
                    "test_case": test_case,
                    "main_error": main_out.get("stderr", ""),
                    "brute_error": brute_out.get("stderr", "")
                })
            elif main_normalized != brute_normalized:
                mismatches.append({
                    "test_index": i,
                    "reason": "output_mismatch",
                    "test_case": test_case,
                    "main_output": main_normalized,
                    "brute_output": brute_normalized
                })
            else:
                matches += 1
        
        return {
            "success": len(mismatches) == 0,
            "total_tests": len(test_cases),
            "matches": matches,
            "mismatches": len(mismatches),
            "mismatch_details": mismatches
        }
    
    def _display_validation_results(self, comparison: Dict[str, Any], test_cases: List[Dict[str, str]]):
        """Display the validation results in a nice format."""
        if comparison.get("success"):
            console.print(Panel(
                f"✅ [bold green]All {comparison['total_tests']} test cases passed![/bold green]\n"
                f"Main solution and brute force produce identical outputs.\n"
                f"Your solution is very likely correct! 🎉",
                title="🧪 Extended Testing Results",
                border_style="green"
            ))
        else:
            # Create a table for mismatches
            table = Table(show_header=True, header_style="bold red")
            table.add_column("Test", style="dim", width=6)
            table.add_column("Description", style="cyan", width=20)
            table.add_column("Issue", style="red", width=15)
            table.add_column("Details", style="yellow")
            
            for mismatch in comparison.get("mismatch_details", []):
                test_idx = mismatch["test_index"]
                test_desc = test_cases[test_idx].get("description", "Generated test")
                issue = mismatch["reason"]
                
                if issue == "output_mismatch":
                    details = f"Main: '{mismatch['main_output'][:50]}...'\nBrute: '{mismatch['brute_output'][:50]}...'"
                else:
                    details = f"Main: {mismatch.get('main_error', 'OK')}\nBrute: {mismatch.get('brute_error', 'OK')}"
                
                table.add_row(f"#{test_idx+1}", test_desc, issue.replace("_", " ").title(), details)
            
            console.print(Panel(
                f"❌ [bold red]{comparison['mismatches']} out of {comparison['total_tests']} tests failed[/bold red]\n"
                f"✅ {comparison['matches']} tests passed\n\n" + 
                (str(table) if comparison.get("mismatch_details") else ""),
                title="🧪 Extended Testing Results",
                border_style="red"
            ))
    
    async def _manual_test_case_input(self, problem_statement: str) -> List[Dict[str, str]]:
        """Get test cases manually from user input."""
        from rich.prompt import Prompt, Confirm
        
        console.print("\n📝 [bold]Manual test case input required[/bold]")
        console.print("Please provide additional test cases for extended testing:")
        
        test_cases = []
        case_num = 1
        
        while True:
            console.print(f"\n[bold]Test Case {case_num}:[/bold]")
            
            try:
                # Get test input
                console.print("Input (press Enter twice when done):")
                input_lines = []
                while True:
                    line = Prompt.ask("", default="")
                    if line == "":
                        break
                    input_lines.append(line)
                
                if not input_lines:
                    break
                
                # Get description
                description = Prompt.ask("Description (what this test covers)", default="Manual test case")
                
                test_cases.append({
                    "input": "\n".join(input_lines),
                    "description": description
                })
                
                # Ask if user wants to add more
                if not Confirm.ask("Add another test case?"):
                    break
                    
                case_num += 1
                
            except (KeyboardInterrupt, EOFError):
                console.print("\n❌ [yellow]Interrupted by user[/yellow]")
                break
        
        return test_cases
    
    async def _run_basic_validation(
        self,
        solution_code: str,
        solution_language: str,
        test_cases: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Run basic validation by executing solution on test cases without brute force comparison."""
        console.print(f"🔍 [blue]Testing solution on {len(test_cases)} generated test cases...[/blue]")
        
        # Extract test inputs
        test_inputs = [tc["input"] for tc in test_cases]
        
        # Run main solution
        result = await self.code_executor.execute_solution(
            solution_code, solution_language, test_inputs
        )
        
        if not result.get("success"):
            console.print("❌ [red]Solution failed to execute on generated test cases[/red]")
            return {
                "success": False,
                "total_tests": len(test_cases),
                "execution_result": result,
                "details": "Solution execution failed"
            }
        
        # Check for runtime errors
        outputs = result.get("outputs", [])
        passed = 0
        failed = 0
        
        for i, (output, test_case) in enumerate(zip(outputs, test_cases)):
            if output.get("return_code", 0) == 0:
                passed += 1
            else:
                failed += 1
                console.print(f"❌ Test {i+1} failed: {output.get('stderr', 'Unknown error')}")
        
        # Display results
        if failed == 0:
            console.print(Panel(
                f"✅ [bold green]All {len(test_cases)} generated test cases passed![/bold green]\n"
                f"Solution executed successfully on all additional test cases.\n"
                f"Note: Brute force validation was skipped.",
                title="🧪 Basic Extended Testing Results",
                border_style="green"
            ))
        else:
            console.print(Panel(
                f"❌ [bold red]{failed} out of {len(test_cases)} tests failed[/bold red]\n"
                f"✅ {passed} tests passed\n"
                f"Note: These are execution failures, not correctness validation.",
                title="🧪 Basic Extended Testing Results",
                border_style="yellow"
            ))
        
        return {
            "success": failed == 0,
            "total_tests": len(test_cases),
            "passed": passed,
            "failed": failed,
            "execution_result": result
        }