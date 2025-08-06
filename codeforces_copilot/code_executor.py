"""Code execution engine for testing solutions with various inputs."""

import asyncio
import tempfile
import os
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from rich.console import Console
from rich.panel import Panel

console = Console()


class CodeExecutor:
    """Executes code solutions and captures output."""
    
    def __init__(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.compile_timeout = 15  # seconds
        self.run_timeout = 10  # seconds - increased for complex problems
    
    async def execute_solution(
        self, 
        code: str, 
        language: str, 
        test_inputs: List[str]
    ) -> Dict[str, Any]:
        """Execute a solution with given test inputs."""
        console.print(f"🔧 [blue]Executing {language} solution...[/blue]")
        
        if language == "cpp":
            return await self._execute_cpp(code, test_inputs)
        elif language == "python":
            return await self._execute_python(code, test_inputs)
        else:
            raise ValueError(f"Unsupported language: {language}. Only C++ and Python are supported.")
    
    async def _execute_cpp(self, code: str, test_inputs: List[str]) -> Dict[str, Any]:
        """Execute C++ code."""
        source_file = self.temp_dir / "solution.cpp"
        executable = self.temp_dir / "solution"
        
        # Write source code
        source_file.write_text(code)
        
        # Compile - try different compilers for better compatibility
        compile_commands = [
            # Try homebrew g++ first (supports bits/stdc++.h)
            ["/opt/homebrew/bin/g++-15", "-Wall", "-O3", "-Ofast", "-std=c++17", "-o", str(executable), str(source_file)],
            # Fallback to system g++
            ["g++", "-std=c++17", "-O2", "-o", str(executable), str(source_file)]
        ]
        
        compilation_success = False
        compile_stderr = ""
        
        for compile_cmd in compile_commands:
            try:
                # Check if the compiler exists
                import shutil
                if not shutil.which(compile_cmd[0]):
                    continue
                    
                compile_result = await asyncio.wait_for(
                    asyncio.create_subprocess_exec(
                        *compile_cmd,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                    ),
                    timeout=self.compile_timeout
                )
                
                stdout, stderr = await compile_result.communicate()
                compile_stderr = stderr.decode()
                
                if compile_result.returncode == 0:
                    compilation_success = True
                    break
                    
            except asyncio.TimeoutError:
                compile_stderr = "Compilation timeout"
                continue
            except Exception as e:
                compile_stderr = str(e)
                continue
        
        if not compilation_success:
            return {
                "success": False,
                "error": "Compilation failed",
                "stderr": compile_stderr,
                "outputs": []
            }
        
        # Run with test inputs
        outputs = []
        for i, test_input in enumerate(test_inputs):
            try:
                process = await asyncio.create_subprocess_exec(
                    str(executable),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(input=test_input.encode()),
                    timeout=self.run_timeout
                )
                
                outputs.append({
                    "input": test_input,
                    "output": stdout.decode().strip(),
                    "stderr": stderr.decode().strip(),
                    "return_code": process.returncode,
                    "timeout": False
                })
                
            except asyncio.TimeoutError:
                # Terminate the process if it's still running
                try:
                    if 'process' in locals() and process.returncode is None:
                        process.terminate()
                        await asyncio.sleep(0.1)
                        if process.returncode is None:
                            process.kill()
                except:
                    pass
                
                outputs.append({
                    "input": test_input,
                    "output": "",
                    "stderr": f"Time limit exceeded (>{self.run_timeout}s). Solution is too slow or has infinite loop.",
                    "return_code": -1,
                    "timeout": True
                })
        
        return {
            "success": True,
            "error": None,
            "stderr": "",
            "outputs": outputs
        }
    
    async def _execute_python(self, code: str, test_inputs: List[str]) -> Dict[str, Any]:
        """Execute Python code."""
        source_file = self.temp_dir / "solution.py"
        source_file.write_text(code)
        
        outputs = []
        for i, test_input in enumerate(test_inputs):
            try:
                process = await asyncio.create_subprocess_exec(
                    "python3",
                    str(source_file),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(input=test_input.encode()),
                    timeout=self.run_timeout
                )
                
                outputs.append({
                    "input": test_input,
                    "output": stdout.decode().strip(),
                    "stderr": stderr.decode().strip(),
                    "return_code": process.returncode,
                    "timeout": False
                })
                
            except asyncio.TimeoutError:
                # Terminate the process if it's still running
                try:
                    if 'process' in locals() and process.returncode is None:
                        process.terminate()
                        await asyncio.sleep(0.1)
                        if process.returncode is None:
                            process.kill()
                except:
                    pass
                
                outputs.append({
                    "input": test_input,
                    "output": "",
                    "stderr": f"Time limit exceeded (>{self.run_timeout}s). Solution is too slow or has infinite loop.",
                    "return_code": -1,
                    "timeout": True
                })
        
        return {
            "success": True,
            "error": None,
            "stderr": "",
            "outputs": outputs
        }
    
    
    def format_execution_result(self, result: Dict[str, Any]) -> str:
        """Format execution result for display and feedback to AI model."""
        if not result["success"]:
            return f"COMPILATION FAILED: {result['error']}\nCompiler errors: {result['stderr']}"
        
        formatted_outputs = []
        has_timeout = False
        has_runtime_error = False
        
        for i, output in enumerate(result["outputs"]):
            if output.get("timeout", False):
                has_timeout = True
                formatted_outputs.append(f"Test {i+1}: TIME LIMIT EXCEEDED (>{self.run_timeout}s)")
                formatted_outputs.append(f"  Input: {output['input']}")
                formatted_outputs.append(f"  This suggests: infinite loop, inefficient algorithm, or reading too much input")
            elif output["return_code"] != 0:
                has_runtime_error = True
                formatted_outputs.append(f"Test {i+1}: RUNTIME ERROR (exit code {output['return_code']})")
                formatted_outputs.append(f"  Input: {output['input']}")
                if output["stderr"]:
                    formatted_outputs.append(f"  Error details: {output['stderr']}")
                formatted_outputs.append(f"  This suggests: array bounds error, division by zero, invalid input parsing, or logic error")
            else:
                formatted_outputs.append(f"Test {i+1}: SUCCESS")
                formatted_outputs.append(f"  Input: {output['input']}")
                formatted_outputs.append(f"  Output: {output['output']}")
        
        # Add summary for AI model
        summary = []
        if has_timeout:
            summary.append("PERFORMANCE ISSUE: Solution is too slow or has infinite loops")
        if has_runtime_error:
            summary.append("LOGIC ERROR: Solution crashes on some inputs")
        
        if summary:
            return "EXECUTION SUMMARY: " + ", ".join(summary) + "\n\nDETAILS:\n" + "\n".join(formatted_outputs)
        else:
            return "EXECUTION SUCCESSFUL\n\nDETAILS:\n" + "\n".join(formatted_outputs)
    
    def display_results(self, result: Dict[str, Any]):
        """Display execution results in a formatted way."""
        if not result["success"]:
            console.print(Panel(
                f"[red]{result['error']}[/red]\n{result['stderr']}", 
                title="❌ Execution Failed", 
                border_style="red"
            ))
            return
        
        for i, output in enumerate(result["outputs"]):
            if output.get("timeout", False):
                status = "⏰"
                title = f"{status} Test Case {i+1} - TIMEOUT"
                border_style = "yellow"
            elif output["return_code"] == 0:
                status = "✅"
                title = f"{status} Test Case {i+1}"
                border_style = "green"
            else:
                status = "❌"
                title = f"{status} Test Case {i+1} - RUNTIME ERROR"
                border_style = "red"
            
            content = f"[bold]Input:[/bold]\n{output['input']}\n\n"
            content += f"[bold]Output:[/bold]\n{output['output']}"
            
            if output["stderr"]:
                if output.get("timeout", False):
                    content += f"\n\n[bold]Issue:[/bold]\n[yellow]{output['stderr']}[/yellow]"
                else:
                    content += f"\n\n[bold]Error:[/bold]\n[red]{output['stderr']}[/red]"
            
            console.print(Panel(content, title=title, border_style=border_style))
    
    def cleanup(self):
        """Clean up temporary files."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)