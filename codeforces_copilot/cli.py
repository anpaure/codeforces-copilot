"""Command-line interface for Codeforces Copilot."""

import asyncio
import sys
from pathlib import Path
from typing import List, Optional, Dict, Any

import click
from rich.console import Console

from .copilot import CodeforcesCopilot
from .problem_parser import ProblemParser

console = Console()


def save_solution(result: Dict[str, Any], filename: Optional[str] = None) -> Optional[str]:
    """Save the solution to a file and return the filename."""
    if not result or not result.get("solution") or not result["solution"].get("code"):
        return None
    
    solution = result["solution"]
    code = solution["code"]
    language = solution.get("language", "cpp")
    
    # Determine file extension
    extensions = {
        "cpp": "cpp",
        "python": "py"
    }
    ext = extensions.get(language, "txt")
    
    # Generate filename if not provided
    if not filename:
        filename = f"solution.{ext}"
    elif not filename.endswith(f".{ext}"):
        filename = f"{filename}.{ext}"
    
    # Write the file
    try:
        Path(filename).write_text(code)
        console.print(f"💾 [blue]Solution saved to {filename}[/blue]")
        return filename
    except Exception as e:
        console.print(f"❌ [red]Failed to save solution: {e}[/red]")
        return None


@click.group()
@click.version_option()
def cli():
    """Codeforces Copilot - AI-powered competitive programming assistant."""
    pass


@cli.command()
@click.option(
    "--problem-file", 
    "-f", 
    type=click.Path(exists=True, path_type=Path),
    help="File containing the problem statement"
)
@click.option(
    "--problem", 
    "-p", 
    type=str,
    help="Problem statement as a string"
)
@click.option(
    "--test-inputs", 
    "-t", 
    multiple=True,
    help="Test input cases (can be specified multiple times)"
)
@click.option(
    "--expected-outputs", 
    "-o", 
    multiple=True,
    help="Expected outputs for test cases (can be specified multiple times)"
)
@click.option(
    "--max-iterations", 
    "-i", 
    default=3,
    help="Maximum number of iterations to try (default: 3)"
)
@click.option(
    "--interactive", 
    "-I", 
    is_flag=True,
    help="Run in interactive mode"
)
@click.option(
    "--auto-parse", 
    "-A", 
    is_flag=True,
    help="Automatically parse test cases from problem statement"
)
@click.option(
    "--save", 
    "-s", 
    type=str,
    help="Save the solution to a file (optional filename)"
)
@click.option(
    "--no-save", 
    is_flag=True,
    help="Don't save the solution to a file"
)
@click.option(
    "--stream", 
    is_flag=True,
    default=True,
    help="Stream AI response in real-time (default: enabled)"
)
@click.option(
    "--no-stream", 
    is_flag=True,
    help="Disable streaming of AI response"
)
@click.option(
    "--experimental", 
    "-E",
    is_flag=True,
    help="Enable experimental mode with code verification tools"
)
def solve(
    problem_file: Optional[Path],
    problem: Optional[str],
    test_inputs: tuple,
    expected_outputs: tuple,
    max_iterations: int,
    interactive: bool,
    auto_parse: bool,
    save: Optional[str],
    no_save: bool,
    stream: bool,
    no_stream: bool,
    experimental: bool
):
    """Solve a competitive programming problem."""
    
    # Get problem statement
    if problem_file:
        problem_statement = problem_file.read_text().strip()
    elif problem:
        problem_statement = problem.strip()
    else:
        console.print("❌ [red]Please provide a problem statement using --problem-file or --problem[/red]")
        sys.exit(1)
    
    # Determine streaming preference
    enable_streaming = stream and not no_stream
    
    # Create copilot and parser
    copilot = CodeforcesCopilot(stream_responses=enable_streaming, experimental_mode=experimental)
    
    try:
        if interactive:
            # Interactive mode
            result = asyncio.run(copilot.interactive_solve(problem_statement))
        elif auto_parse:
            # Auto-parse mode
            parser = ProblemParser()
            parsed_data = asyncio.run(parser.parse_problem(problem_statement))
            parsed_inputs, parsed_outputs = parser.verify_parsed_data(parsed_data)
            
            if not parsed_inputs:
                # Fall back to manual input
                parsed_inputs, parsed_outputs = parser.get_manual_test_cases()
            
            if not parsed_inputs:
                console.print("❌ [red]No test cases available[/red]")
                sys.exit(1)
            
            result = asyncio.run(copilot.solve_problem(
                problem_statement,
                parsed_inputs,
                parsed_outputs,
                max_iterations
            ))
        else:
            # Non-interactive mode with manual test inputs
            if not test_inputs:
                console.print("❌ [red]Please provide test inputs using --test-inputs, use --auto-parse, or use --interactive mode[/red]")
                sys.exit(1)
            
            test_inputs_list = list(test_inputs)
            expected_outputs_list = list(expected_outputs) if expected_outputs else None
            
            if expected_outputs_list and len(expected_outputs_list) != len(test_inputs_list):
                console.print("❌ [red]Number of expected outputs must match number of test inputs[/red]")
                sys.exit(1)
            
            result = asyncio.run(copilot.solve_problem(
                problem_statement,
                test_inputs_list,
                expected_outputs_list,
                max_iterations
            ))
        
        # Save solution if successful and not disabled
        if result and result.get("success") and not no_save:
            save_solution(result, save)
        
        # Exit with appropriate code
        if result and result.get("success"):
            sys.exit(0)
        else:
            sys.exit(1)
            
    except KeyboardInterrupt:
        console.print("\n❌ [yellow]Interrupted by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"❌ [red]Unexpected error: {e}[/red]")
        sys.exit(1)
    finally:
        copilot.cleanup()


@cli.command()
@click.option(
    "--problem-file", 
    "-f", 
    type=click.Path(exists=True, path_type=Path),
    help="File containing the problem statement"
)
@click.option(
    "--problem", 
    "-p", 
    type=str,
    help="Problem statement as a string"
)
def parse(problem_file: Optional[Path], problem: Optional[str]):
    """Parse a problem statement to extract test cases."""
    
    # Get problem statement
    if problem_file:
        problem_statement = problem_file.read_text().strip()
    elif problem:
        problem_statement = problem.strip()
    else:
        console.print("❌ [red]Please provide a problem statement using --problem-file or --problem[/red]")
        sys.exit(1)
    
    parser = ProblemParser()
    
    try:
        parsed_data = asyncio.run(parser.parse_problem(problem_statement))
        parsed_inputs, parsed_outputs = parser.verify_parsed_data(parsed_data)
        
        if parsed_inputs:
            console.print("✅ [green]Test cases parsed successfully![/green]")
            console.print(f"📝 [blue]Found {len(parsed_inputs)} test case(s)[/blue]")
        else:
            console.print("❌ [yellow]No test cases could be extracted[/yellow]")
            sys.exit(1)
            
    except KeyboardInterrupt:
        console.print("\n❌ [yellow]Interrupted by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"❌ [red]Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.argument("problem_statement")
def generate(problem_statement: str):
    """Generate a solution without running it."""
    
    from .solution_generator import SolutionGenerator
    
    generator = SolutionGenerator()
    
    try:
        result = asyncio.run(generator.generate_solution(problem_statement))
        
        if result.get("code"):
            console.print("✅ [green]Solution generated successfully![/green]")
            
            # Save to file
            language = result.get("language", "cpp")
            extension = {
                "cpp": "cpp",
                "python": "py"
            }.get(language, "txt")
            
            filename = f"solution.{extension}"
            Path(filename).write_text(result["code"])
            console.print(f"💾 [blue]Solution saved to {filename}[/blue]")
        else:
            console.print("❌ [red]Failed to generate solution[/red]")
            sys.exit(1)
            
    except KeyboardInterrupt:
        console.print("\n❌ [yellow]Interrupted by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"❌ [red]Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.argument("code_file", type=click.Path(exists=True, path_type=Path))
@click.option("--language", "-l", type=click.Choice(["cpp", "python"]), help="Programming language")
@click.option("--test-inputs", "-t", multiple=True, help="Test input cases")
def test(code_file: Path, language: Optional[str], test_inputs: tuple):
    """Test a solution file with given inputs."""
    
    from .code_executor import CodeExecutor
    
    # Auto-detect language if not provided
    if not language:
        ext = code_file.suffix.lower()
        if ext in [".cpp", ".cc", ".cxx"]:
            language = "cpp"
        elif ext in [".py", ".python"]:
            language = "python"
        else:
            console.print("❌ [red]Could not detect language. Please specify with --language[/red]")
            sys.exit(1)
    
    if not test_inputs:
        console.print("❌ [red]Please provide test inputs using --test-inputs[/red]")
        sys.exit(1)
    
    code = code_file.read_text()
    executor = CodeExecutor()
    
    try:
        result = asyncio.run(executor.execute_solution(code, language, list(test_inputs)))
        executor.display_results(result)
        
        if result.get("success"):
            all_passed = all(output.get("return_code", 0) == 0 for output in result.get("outputs", []))
            sys.exit(0 if all_passed else 1)
        else:
            sys.exit(1)
            
    except KeyboardInterrupt:
        console.print("\n❌ [yellow]Interrupted by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"❌ [red]Error: {e}[/red]")
        sys.exit(1)
    finally:
        executor.cleanup()


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()