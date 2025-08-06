"""Main copilot logic that orchestrates solution generation and iteration."""

import asyncio
from typing import List, Dict, Any, Optional
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.syntax import Syntax

from .solution_generator import SolutionGenerator
from .code_executor import CodeExecutor
from .extended_tester import ExtendedTester

console = Console()


class CodeforcesCopilot:
    """Main copilot that generates, tests, and iterates on solutions."""
    
    def __init__(self, stream_responses: bool = True, experimental_mode: bool = False):
        self.solution_generator = SolutionGenerator(stream_responses=stream_responses, experimental_mode=experimental_mode)
        self.code_executor = CodeExecutor()
        self.extended_tester = ExtendedTester()
        self.experimental_mode = experimental_mode
    
    async def solve_problem(
        self, 
        problem_statement: str, 
        test_inputs: List[str], 
        expected_outputs: Optional[List[str]] = None,
        max_iterations: int = 3
    ) -> Dict[str, Any]:
        """
        Solve a problem by generating, testing, and iterating on solutions.
        
        Args:
            problem_statement: The problem description
            test_inputs: List of test inputs to run
            expected_outputs: Optional expected outputs for comparison
            max_iterations: Maximum number of iterations to try
        
        Returns:
            Final solution result with all attempt history
        """
        console.print(Panel(
            problem_statement, 
            title="📋 Problem Statement", 
            border_style="blue"
        ))
        
        final_result = None
        
        for iteration in range(1, max_iterations + 1):
            console.print(f"\n🔄 [bold yellow]Iteration {iteration}/{max_iterations}[/bold yellow]")
            
            try:
                # Generate solution
                solution = await self.solution_generator.generate_solution(
                    problem_statement, 
                    max_attempts=5
                )
                
                if not solution or not solution.get("code"):
                    console.print("❌ [red]Failed to generate solution[/red]")
                    continue
                
                # Execute solution
                execution_result = await self.code_executor.execute_solution(
                    solution["code"],
                    solution["language"],
                    test_inputs
                )
                
                # Display execution results
                self.code_executor.display_results(execution_result)
                
                # Check if solution is correct
                is_correct = self._evaluate_solution(
                    execution_result, 
                    expected_outputs
                )
                
                # Add test result for next iteration
                test_result_summary = self.code_executor.format_execution_result(execution_result)
                self.solution_generator.add_test_result(test_result_summary)
                
                if is_correct:
                    console.print("🎉 [bold green]Solution appears correct![/bold green]")
                    final_result = {
                        "solution": solution,
                        "execution_result": execution_result,
                        "iteration": iteration,
                        "success": True,
                        "all_attempts": self.solution_generator.get_all_attempts()
                    }
                    
                    # Ask if user wants extended testing
                    run_extended = Confirm.ask("\n🧪 Do you want to run extended testing with additional test cases?")
                    if run_extended:
                        await self._run_extended_testing(problem_statement, solution, final_result)
                    
                    break
                else:
                    console.print("❌ [yellow]Solution needs improvement[/yellow]")
                    if iteration < max_iterations:
                        console.print("🔄 [blue]Generating improved solution...[/blue]")
                
                final_result = {
                    "solution": solution,
                    "execution_result": execution_result,
                    "iteration": iteration,
                    "success": is_correct,
                    "all_attempts": self.solution_generator.get_all_attempts()
                }
                
            except Exception as e:
                console.print(f"❌ [red]Error in iteration {iteration}: {e}[/red]")
                if iteration == max_iterations:
                    final_result = {
                        "solution": None,
                        "execution_result": None,
                        "iteration": iteration,
                        "success": False,
                        "error": str(e),
                        "all_attempts": self.solution_generator.get_all_attempts()
                    }
        
        # Display final summary
        self._display_final_summary(final_result)
        
        # Show the final solution code
        if final_result and final_result.get("solution") and final_result["solution"].get("code"):
            self._display_final_solution(final_result["solution"])
        
        return final_result
    
    def _evaluate_solution(
        self, 
        execution_result: Dict[str, Any], 
        expected_outputs: Optional[List[str]] = None
    ) -> bool:
        """Evaluate if the solution is correct."""
        if not execution_result.get("success"):
            return False
        
        outputs = execution_result.get("outputs", [])
        
        # Check for runtime errors
        for output in outputs:
            if output.get("return_code", 0) != 0:
                return False
            if "Time limit exceeded" in output.get("stderr", ""):
                return False
        
        # If expected outputs are provided, compare them
        if expected_outputs:
            if len(outputs) != len(expected_outputs):
                return False
            
            for i, (output, expected) in enumerate(zip(outputs, expected_outputs)):
                actual = output.get("output", "").strip()
                expected = expected.strip()
                
                # Normalize whitespace for comparison (handle trailing spaces on lines)
                actual_normalized = '\n'.join(line.rstrip() for line in actual.split('\n'))
                expected_normalized = '\n'.join(line.rstrip() for line in expected.split('\n'))
                
                if actual_normalized != expected_normalized:
                    console.print(f"❌ Test {i+1}: Expected '{expected}', got '{actual}'")
                    return False
            
            return True
        
        # If no expected outputs, assume success if no runtime errors
        return True
    
    def _display_final_summary(self, result: Dict[str, Any]):
        """Display a final summary of the solution process."""
        if result.get("success"):
            console.print(Panel(
                f"✅ [bold green]Solution found in {result['iteration']} iteration(s)![/bold green]\n"
                f"Language: {result['solution'].get('language', 'unknown')}\n"
                f"Total attempts: {len(result['all_attempts'])}",
                title="🎯 Success!",
                border_style="green"
            ))
        else:
            console.print(Panel(
                f"❌ [bold red]Could not find working solution[/bold red]\n"
                f"Iterations tried: {result.get('iteration', 0)}\n"
                f"Total attempts: {len(result.get('all_attempts', []))}",
                title="🥀💔 No Solution Found",
                border_style="red"
            ))
    
    def _display_final_solution(self, solution: Dict[str, Any]):
        """Display the final solution code."""
        code = solution.get("code", "")
        language = solution.get("language", "cpp")
        
        if code:
            syntax = Syntax(
                code, 
                language, 
                theme="monokai", 
                line_numbers=True,
                word_wrap=True
            )
            console.print("\n")
            console.print(Panel(
                syntax, 
                title=f"📋 Final Solution Code ({language})", 
                border_style="green"
            ))
            console.print(f"[dim]💡 You can copy this code and use it in your submission![/dim]")
    
    async def interactive_solve(self, problem_statement: str):
        """Interactive solving mode where user provides test cases."""
        console.print(Panel(
            problem_statement, 
            title="📋 Problem Statement", 
            border_style="blue"
        ))
        
        # Get test inputs from user
        test_inputs = []
        console.print("\n📝 [bold]Enter test inputs (press Enter twice when done):[/bold]")
        
        while True:
            test_input = ""
            console.print(f"\nTest case {len(test_inputs) + 1}:")
            
            while True:
                line = Prompt.ask("", default="")
                if line == "":
                    break
                test_input += line + "\n"
            
            if test_input.strip():
                test_inputs.append(test_input.strip())
                continue_input = Prompt.ask("Add another test case?", choices=["y", "n"], default="n")
                if continue_input == "n":
                    break
            else:
                break
        
        if not test_inputs:
            console.print("❌ [red]No test inputs provided[/red]")
            return
        
        # Optionally get expected outputs
        get_expected = Prompt.ask("Do you have expected outputs?", choices=["y", "n"], default="n")
        expected_outputs = None
        
        if get_expected == "y":
            expected_outputs = []
            for i in range(len(test_inputs)):
                expected = Prompt.ask(f"Expected output for test case {i+1}")
                expected_outputs.append(expected)
        
        # Solve the problem
        result = await self.solve_problem(
            problem_statement, 
            test_inputs, 
            expected_outputs
        )
        
        return result
    
    async def _run_extended_testing(self, problem_statement: str, solution: Dict[str, Any], final_result: Dict[str, Any]):
        """Run extended testing workflow."""
        try:
            extended_result = await self.extended_tester.run_extended_testing(
                problem_statement,
                solution["code"],
                solution["language"]
            )
            
            # Add extended testing results to final result
            final_result["extended_testing"] = extended_result
            
            if extended_result.get("success"):
                console.print("\n🎯 [bold green]Extended testing completed successfully![/bold green]")
            else:
                console.print(f"\n⚠️ [yellow]Extended testing encountered issues: {extended_result.get('error', 'Unknown error')}[/yellow]")
                
        except Exception as e:
            console.print(f"\n❌ [red]Extended testing failed: {e}[/red]")
            final_result["extended_testing"] = {"success": False, "error": str(e)}
    
    def cleanup(self):
        """Clean up resources."""
        self.code_executor.cleanup()