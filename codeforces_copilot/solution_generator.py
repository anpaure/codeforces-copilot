"""Solution generator that parses harmony format responses and manages attempts."""

import json
import re
from typing import Dict, Any, List, Optional
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

from .openrouter_client import OpenRouterClient

console = Console()


class SolutionGenerator:
    """Generates and manages coding solutions using GPT-OSS-120B."""
    
    def __init__(self, stream_responses: bool = True, experimental_mode: bool = False):
        self.client = OpenRouterClient()  # Heavy model for solution generation
        self.attempts: List[Dict[str, Any]] = []
        self.test_results: List[str] = []
        self.stream_responses = stream_responses
        self.experimental_mode = experimental_mode
        self.current_code: Optional[str] = None  # Track current solution code
        self.current_language: Optional[str] = None  # Track current language
    
    async def generate_solution(self, problem_statement: str, max_attempts: int = 5) -> Dict[str, Any]:
        """Generate a solution for the given problem statement."""
        if self.experimental_mode:
            console.print("🧪 [cyan]Experimental Mode Enabled - AI will test hypotheses with code experiments[/cyan]")
        console.print("🤖 [blue]Analyzing problem statement...[/blue]")
        
        for attempt in range(1, max_attempts + 1):
            console.print(f"\n📝 [yellow]Attempt {attempt}/{max_attempts}[/yellow]")
            
            try:
                # Try simple format first
                response = await self.client.generate_solution_simple(
                    problem_statement, 
                    self.attempts, 
                    self.test_results,
                    stream=self.stream_responses
                )
                
                result = self.parse_simple_response(response)
                
                # If that fails, try harmony format
                if not result.get("code"):
                    response = await self.client.generate_solution(
                        problem_statement, 
                        self.attempts, 
                        self.test_results,
                        experimental_mode=self.experimental_mode
                    )
                    result = await self.parse_harmony_response(response)
                
                # If both fail, log the failure
                if not result.get("code"):
                    console.print("❌ [red]Failed to parse solution from response[/red]")
                    # Show first 200 chars for debugging
                    debug_content = str(response)[:200] if response else "No response"
                    console.print(f"Response preview: {debug_content}...")
                
                if result.get("code"):
                    # Store the attempt with edit information
                    attempt_data = {
                        "attempt": attempt,
                        "language": result.get("language") or self.current_language,
                        "code": result.get("code"),
                        "explanation": result.get("explanation"),
                        "analysis": result.get("analysis")
                    }
                    
                    # Add edit type information if this was an edit
                    if result.get("edit_type"):
                        attempt_data["edit_type"] = result.get("edit_type")
                        attempt_data["edit_explanation"] = result.get("explanation")
                    
                    self.attempts.append(attempt_data)
                    
                    console.print("✅ [green]Solution generated[/green]")
                    
                    if result.get("reasoning"):
                        console.print(Panel(
                            result["reasoning"], 
                            title="🧠 Reasoning", 
                            border_style="blue"
                        ))
                    
                    if result.get("explanation"):
                        console.print(Panel(
                            result["explanation"], 
                            title="💡 Approach", 
                            border_style="cyan"
                        ))
                    
                    if result.get("analysis"):
                        console.print(Panel(
                            result["analysis"], 
                            title="🔍 Analysis", 
                            border_style="magenta"
                        ))
                    
                    # Display code view if requested
                    if result.get("code_view"):
                        console.print(Panel(
                            result["code_view"], 
                            title="👁️ Code View", 
                            border_style="blue"
                        ))
                    
                    # Display edit information
                    if result.get("edit_type"):
                        edit_type = result["edit_type"]
                        title_map = {
                            "function_edit": "🔧 Function Edited",
                            "line_replacement": "📝 Lines Replaced", 
                            "line_insertion": "➕ Lines Inserted"
                        }
                        console.print(Panel(
                            result.get("explanation", "Code modified"), 
                            title=title_map.get(edit_type, "✏️ Code Modified"), 
                            border_style="yellow"
                        ))
                    
                    # Display experimental results (already handled in the tool handlers)
                    if result.get("experiment"):
                        pass  # Already displayed in _handle_experiment_code
                    
                    if result.get("observation"):
                        pass  # Already displayed in _handle_make_observation
                    
                    if result.get("code"):
                        syntax = Syntax(
                            result["code"], 
                            result.get("language", "cpp"), 
                            theme="monokai", 
                            line_numbers=True
                        )
                        console.print(Panel(
                            syntax, 
                            title=f"📄 Solution ({result.get('language', 'cpp')})", 
                            border_style="green"
                        ))
                    
                    return result
                else:
                    console.print("❌ [red]Failed to generate solution[/red]")
                    console.print(f"Response: {json.dumps(response, indent=2)}")
                    
            except Exception as error:
                console.print(f"❌ [red]Error in attempt {attempt}: {error}[/red]")
                if attempt == max_attempts:
                    raise error
        
        raise RuntimeError("Failed to generate solution after maximum attempts")
    
    async def parse_harmony_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Parse harmony format response from GPT-OSS-120B."""
        result = {
            "code": None,
            "language": None,
            "explanation": None,
            "analysis": None,
            "reasoning": None
        }
        
        # Get the response content - check both content and reasoning fields
        message = response.get("choices", [{}])[0].get("message", {})
        content = message.get("content", "")
        reasoning = message.get("reasoning", "")
        
        # If content is empty but reasoning has content, use reasoning
        if not content.strip() and reasoning.strip():
            content = reasoning
        
        # Parse analysis channel (reasoning/chain of thought)
        analysis_pattern = r"<\|channel\|>analysis<\|message\|>(.*?)(?:<\|end\|>|<\|start\|>)"
        analysis_match = re.search(analysis_pattern, content, re.DOTALL)
        if analysis_match:
            result["reasoning"] = analysis_match.group(1).strip()
        
        # Parse commentary channel (tool calls)
        commentary_pattern = r"<\|channel\|>commentary to=(functions\.\w+)(?:\s<\|constrain\|>json)?<\|message\|>(.*?)(?:<\|call\|>|<\|end\|>)"
        commentary_matches = re.finditer(commentary_pattern, content, re.DOTALL)
        
        for match in commentary_matches:
            tool_name = match.group(1)
            tool_content = match.group(2).strip()
            
            try:
                tool_args = json.loads(tool_content)
                
                if tool_name == "functions.write_code":
                    result["code"] = tool_args.get("code")
                    result["language"] = tool_args.get("language")
                    result["explanation"] = tool_args.get("explanation")
                    # Update current code state
                    self.current_code = result["code"]
                    self.current_language = result["language"]
                elif tool_name == "functions.analyze_failure":
                    result["analysis"] = f"""Issue: {tool_args.get('issue_type')}
Root cause: {tool_args.get('root_cause')}
Suggested fix: {tool_args.get('suggested_fix')}"""
                elif tool_name == "functions.view_code":
                    result["code_view"] = self._handle_view_code(tool_args)
                elif tool_name == "functions.edit_function":
                    result["code"] = self._handle_edit_function(tool_args)
                    result["edit_type"] = "function_edit"
                    result["explanation"] = tool_args.get("change_explanation", "Function edited")
                elif tool_name == "functions.replace_lines":
                    result["code"] = self._handle_replace_lines(tool_args)
                    result["edit_type"] = "line_replacement"
                    result["explanation"] = tool_args.get("change_explanation", "Lines replaced")
                elif tool_name == "functions.insert_lines":
                    result["code"] = self._handle_insert_lines(tool_args)
                    result["edit_type"] = "line_insertion"
                    result["explanation"] = tool_args.get("change_explanation", "Lines inserted")
                elif tool_name == "functions.generate_test_cases":
                    result["test_cases"] = tool_args.get("test_cases", [])
                    result["test_strategy"] = tool_args.get("strategy", "")
                    result["test_count"] = tool_args.get("count", 0)
                elif tool_name == "functions.generate_brute_force":
                    result["brute_force_code"] = tool_args.get("code")
                    result["brute_force_language"] = tool_args.get("language")
                    result["correctness_explanation"] = tool_args.get("correctness_explanation")
                    result["complexity_warning"] = tool_args.get("complexity_warning")
                elif tool_name == "functions.experiment_code":
                    # Store experiment for async execution later
                    result["experiment_pending"] = tool_args
                elif tool_name == "functions.make_observation":
                    result["observation"] = self._handle_make_observation(tool_args)
            except json.JSONDecodeError:
                console.print(f"⚠️ [yellow]Could not parse tool call JSON: {tool_content}[/yellow]")
        
        # Also check for OpenAI-style tool calls in the response
        if not result["code"]:
            choices = response.get("choices", [])
            if choices:
                message = choices[0].get("message", {})
                tool_calls = message.get("tool_calls", [])
                
                for tool_call in tool_calls:
                    tool_name = tool_call.get("function", {}).get("name")
                    if tool_name:
                        try:
                            args_str = tool_call["function"]["arguments"]
                            tool_args = json.loads(args_str)
                            
                            if tool_name == "functions.write_code":
                                result["code"] = tool_args.get("code")
                                result["language"] = tool_args.get("language")
                                result["explanation"] = tool_args.get("explanation")
                                self.current_code = result["code"]
                                self.current_language = result["language"]
                            elif tool_name == "functions.view_code":
                                result["code_view"] = self._handle_view_code(tool_args)
                            elif tool_name == "functions.edit_function":
                                result["code"] = self._handle_edit_function(tool_args)
                                result["edit_type"] = "function_edit"
                                result["explanation"] = tool_args.get("change_explanation", "Function edited")
                            elif tool_name == "functions.replace_lines":
                                result["code"] = self._handle_replace_lines(tool_args)
                                result["edit_type"] = "line_replacement"
                                result["explanation"] = tool_args.get("change_explanation", "Lines replaced")
                            elif tool_name == "functions.insert_lines":
                                result["code"] = self._handle_insert_lines(tool_args)
                                result["edit_type"] = "line_insertion"
                                result["explanation"] = tool_args.get("change_explanation", "Lines inserted")
                            elif tool_name == "functions.generate_test_cases":
                                result["test_cases"] = tool_args.get("test_cases", [])
                                result["test_strategy"] = tool_args.get("strategy", "")
                                result["test_count"] = tool_args.get("count", 0)
                            elif tool_name == "functions.generate_brute_force":
                                result["brute_force_code"] = tool_args.get("code")
                                result["brute_force_language"] = tool_args.get("language")
                                result["correctness_explanation"] = tool_args.get("correctness_explanation")
                                result["complexity_warning"] = tool_args.get("complexity_warning")
                            elif tool_name == "functions.experiment_code":
                                # Store experiment for async execution later
                                result["experiment_pending"] = tool_args
                            elif tool_name == "functions.make_observation":
                                result["observation"] = self._handle_make_observation(tool_args)
                            break
                        except json.JSONDecodeError:
                            console.print(f"⚠️ [yellow]Could not parse OpenAI tool call arguments[/yellow]")
        
        # Parse final channel response
        final_pattern = r"<\|channel\|>final<\|message\|>(.*?)(?:<\|return\|>|<\|end\|>)"
        final_match = re.search(final_pattern, content, re.DOTALL)
        if final_match and not result["explanation"]:
            result["explanation"] = final_match.group(1).strip()
        
        # Try to extract code from XML tags first
        if not result["code"]:
            xml_pattern = r"<code language=[\"']?(cpp|python|c\+\+|py)[\"']?>([\s\S]*?)</code>"
            xml_match = re.search(xml_pattern, content, re.IGNORECASE)
            if xml_match:
                lang = xml_match.group(1).lower()
                code = xml_match.group(2).strip()
                if self.is_valid_code(code):
                    result["code"] = code
                    # Normalize language names
                    if lang in ["cpp", "c++", "cxx"]:
                        result["language"] = "cpp"
                    elif lang in ["python", "py"]:
                        result["language"] = "python"
                    else:
                        result["language"] = "cpp"  # default
        
        # Execute pending experiments if any
        if result.get("experiment_pending"):
            result["experiment"] = await self._handle_experiment_code(result["experiment_pending"])
            del result["experiment_pending"]
        
        # Fallback: try to extract code from markdown code blocks
        if not result["code"]:
            # More flexible pattern that handles various markdown formats
            patterns = [
                r"```(?:python|cpp|py|c\+\+)\s*\n([\s\S]*?)\n```",  # With language and newlines
                r"```(?:python|cpp|py|c\+\+)\s*([\s\S]*?)```",      # With language, flexible whitespace
                r"```\s*\n([\s\S]*?)\n```",                         # Without language, with newlines  
                r"```([\s\S]*?)```"                                 # Basic pattern
            ]
            
            for pattern in patterns:
                code_match = re.search(pattern, content)
                if code_match:
                    code = code_match.group(1).strip()
                    if self.is_valid_code(code) and len(code) > 50:  # Must be substantial code
                        result["code"] = code
                        # Try to detect language
                        if any(keyword in code for keyword in ["#include", "cout", "std::"]):
                            result["language"] = "cpp"
                        elif any(keyword in code for keyword in ["print(", "def ", "input()", "import "]):
                            result["language"] = "python"
                        else:
                            result["language"] = "cpp"  # default
                        break
        
        return result
    
    def parse_simple_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Parse simple format response from GPT-OSS-120B."""
        result = {
            "code": None,
            "language": None,
            "explanation": None,
            "analysis": None,
            "reasoning": None
        }
        
        # Get the response content - check both content and reasoning fields
        message = response.get("choices", [{}])[0].get("message", {})
        content = message.get("content", "")
        reasoning = message.get("reasoning", "")
        
        # If content is empty but reasoning has content, use reasoning
        if not content.strip() and reasoning.strip():
            content = reasoning
        
        # Store reasoning if available
        if reasoning:
            result["reasoning"] = reasoning
        
        # Try to extract code from XML tags first
        xml_pattern = r"<code language=[\"']?(cpp|python|c\+\+|py)[\"']?>([\s\S]*?)</code>"
        xml_match = re.search(xml_pattern, content, re.IGNORECASE)
        
        if xml_match:
            lang = xml_match.group(1).lower()
            code = xml_match.group(2).strip()
            
            # Validate that the extracted code looks like actual code
            if self.is_valid_code(code):
                result["code"] = code
                # Normalize language names
                if lang in ["cpp", "c++", "cxx"]:
                    result["language"] = "cpp"
                elif lang in ["python", "py"]:
                    result["language"] = "python"
                else:
                    result["language"] = "cpp"  # default
        
        # Fallback: Extract markdown code blocks
        if not result["code"]:
            # More flexible patterns for markdown code blocks
            patterns = [
                r"```(?:python|cpp|py|c\+\+)\s*\n([\s\S]*?)\n```",  # With language and newlines
                r"```(?:python|cpp|py|c\+\+)\s*([\s\S]*?)```",      # With language, flexible whitespace
                r"```(\w+)?\s*\n([\s\S]*?)\n```",                   # Any language with newlines
                r"```(\w+)?\s*([\s\S]*?)```",                       # Any language, flexible
                r"```\s*\n([\s\S]*?)\n```",                         # No language, with newlines
                r"```([\s\S]*?)```"                                 # Basic pattern
            ]
            
            for i, pattern in enumerate(patterns):
                if i < 2:  # First two patterns capture code directly
                    code_match = re.search(pattern, content)
                    if code_match:
                        code = code_match.group(1).strip()
                        if self.is_valid_code(code) and len(code) > 50:
                            result["code"] = code
                            # Auto-detect language
                            if any(keyword in code for keyword in ["#include", "cout", "std::"]):
                                result["language"] = "cpp"
                            elif any(keyword in code for keyword in ["print(", "def ", "input()", "import "]):
                                result["language"] = "python"
                            else:
                                result["language"] = "cpp"  # default
                            break
                elif i < 4:  # Patterns with language hint
                    code_matches = re.findall(pattern, content)
                    if code_matches:
                        if len(code_matches[0]) == 2:  # (language, code) tuple
                            language_hint, code = code_matches[0]
                        else:
                            language_hint, code = None, code_matches[0]
                        
                        code = code.strip()
                        if self.is_valid_code(code) and len(code) > 50:
                            result["code"] = code
                            # Determine language
                            if language_hint and language_hint.lower() in ["python", "py"]:
                                result["language"] = "python"
                            elif language_hint and language_hint.lower() in ["cpp", "c++", "cxx"]:
                                result["language"] = "cpp"
                            else:
                                # Auto-detect from code
                                if any(keyword in code for keyword in ["#include", "cout", "std::"]):
                                    result["language"] = "cpp"
                                elif any(keyword in code for keyword in ["print(", "def ", "input()", "import "]):
                                    result["language"] = "python"
                                else:
                                    result["language"] = "cpp"  # default
                            break
                else:  # Basic patterns
                    code_match = re.search(pattern, content)
                    if code_match:
                        code = code_match.group(1).strip()
                        if self.is_valid_code(code) and len(code) > 50:
                            result["code"] = code
                            # Auto-detect language
                            if any(keyword in code for keyword in ["#include", "cout", "std::"]):
                                result["language"] = "cpp"
                            elif any(keyword in code for keyword in ["print(", "def ", "input()", "import "]):
                                result["language"] = "python"
                            else:
                                result["language"] = "cpp"  # default
                            break
        
        # Extract explanation from content (everything before the code block)
        if content:
            # Split by code block and take the first part as explanation
            explanation_match = re.split(r"```[\s\S]*?```", content)
            if explanation_match:
                result["explanation"] = explanation_match[0].strip()
        
        return result
    
    def is_valid_code(self, code: str) -> bool:
        """Check if the extracted text looks like actual programming code."""
        if not code or len(code.strip()) < 10:
            return False
        
        # Check for common programming constructs
        programming_indicators = [
            # Python
            "def ", "import ", "print(", "if __name__", "for ", "while ",
            # C++
            "#include", "int main", "cout", "cin", "std::", "using namespace"
        ]
        
        # Check for mathematical notation or documentation that's not code
        non_code_indicators = [
            "pref[i] =", "sum(l, r) =", "…", "–", "—", "≤", "≥", "∀", "∃",
            "a[0] + a[1] +", "O(n)", "Time complexity", "Memory complexity"
        ]
        
        # If it looks like mathematical notation or documentation, it's not code
        for indicator in non_code_indicators:
            if indicator in code:
                return False
        
        # If it has programming constructs, it's likely code
        for indicator in programming_indicators:
            if indicator in code:
                return True
        
        # Additional heuristics: check for basic code structure
        lines = code.split('\n')
        if len(lines) < 3:  # Very short snippets are probably not complete code
            return False
        
        # Check for basic code patterns like braces, semicolons, parentheses
        if any(char in code for char in ['{', '}', ';']) or code.count('(') > 2:
            return True
        
        return False
    
    def _handle_view_code(self, tool_args: Dict[str, Any]) -> str:
        """Handle view_code tool call."""
        if not self.current_code:
            return "No current solution code available"
        
        view_type = tool_args.get("view_type", "full")
        
        if view_type == "full":
            lines = self.current_code.split('\n')
            numbered_lines = [f"{i+1:3d}: {line}" for i, line in enumerate(lines)]
            return '\n'.join(numbered_lines)
        
        elif view_type == "function":
            function_name = tool_args.get("function_name")
            if not function_name:
                return "Function name not specified"
            return self._extract_function(function_name)
        
        elif view_type == "lines":
            start_line = tool_args.get("start_line", 1)
            end_line = tool_args.get("end_line", 1)
            lines = self.current_code.split('\n')
            
            # Convert to 0-indexed and validate bounds
            start_idx = max(0, start_line - 1)
            end_idx = min(len(lines), end_line)
            
            if start_idx >= len(lines):
                return f"Start line {start_line} is beyond code length ({len(lines)} lines)"
            
            selected_lines = lines[start_idx:end_idx]
            numbered_lines = [f"{start_line + i:3d}: {line}" for i, line in enumerate(selected_lines)]
            return '\n'.join(numbered_lines)
        
        return "Invalid view_type"
    
    def _handle_edit_function(self, tool_args: Dict[str, Any]) -> str:
        """Handle edit_function tool call."""
        if not self.current_code:
            return "No current solution code to edit"
        
        function_name = tool_args.get("function_name")
        new_implementation = tool_args.get("new_implementation")
        
        if not function_name or not new_implementation:
            return self.current_code  # Return unchanged if missing parameters
        
        # Find and replace the function
        lines = self.current_code.split('\n')
        start_idx, end_idx = self._find_function_bounds(lines, function_name)
        
        if start_idx == -1:
            # Function not found, return original code
            console.print(f"⚠️ [yellow]Function '{function_name}' not found[/yellow]")
            return self.current_code
        
        # Replace the function
        new_lines = lines[:start_idx] + new_implementation.split('\n') + lines[end_idx+1:]
        self.current_code = '\n'.join(new_lines)
        return self.current_code
    
    def _handle_replace_lines(self, tool_args: Dict[str, Any]) -> str:
        """Handle replace_lines tool call."""
        if not self.current_code:
            return "No current solution code to edit"
        
        start_line = tool_args.get("start_line", 1)
        end_line = tool_args.get("end_line", 1)
        new_code = tool_args.get("new_code", "")
        
        lines = self.current_code.split('\n')
        
        # Convert to 0-indexed and validate bounds
        start_idx = max(0, start_line - 1)
        end_idx = min(len(lines), end_line)
        
        if start_idx >= len(lines):
            console.print(f"⚠️ [yellow]Start line {start_line} is beyond code length[/yellow]")
            return self.current_code
        
        # Replace the lines
        new_lines = lines[:start_idx] + new_code.split('\n') + lines[end_idx:]
        self.current_code = '\n'.join(new_lines)
        return self.current_code
    
    def _handle_insert_lines(self, tool_args: Dict[str, Any]) -> str:
        """Handle insert_lines tool call."""
        if not self.current_code:
            return "No current solution code to edit"
        
        after_line = tool_args.get("after_line", 0)
        new_code = tool_args.get("new_code", "")
        
        lines = self.current_code.split('\n')
        
        # Convert to 0-indexed (after_line 0 means insert at beginning)
        insert_idx = max(0, min(len(lines), after_line))
        
        # Insert the lines
        new_lines = lines[:insert_idx] + new_code.split('\n') + lines[insert_idx:]
        self.current_code = '\n'.join(new_lines)
        return self.current_code
    
    def _extract_function(self, function_name: str) -> str:
        """Extract a specific function from the current code."""
        if not self.current_code:
            return "No code available"
        
        lines = self.current_code.split('\n')
        start_idx, end_idx = self._find_function_bounds(lines, function_name)
        
        if start_idx == -1:
            return f"Function '{function_name}' not found"
        
        function_lines = lines[start_idx:end_idx+1]
        numbered_lines = [f"{start_idx + i + 1:3d}: {line}" for i, line in enumerate(function_lines)]
        return '\n'.join(numbered_lines)
    
    def _find_function_bounds(self, lines: List[str], function_name: str) -> tuple[int, int]:
        """Find start and end line indices of a function."""
        # This is a simple implementation - could be made more sophisticated
        start_idx = -1
        
        # Look for function definition patterns
        for i, line in enumerate(lines):
            # C++ function patterns
            if self.current_language == "cpp":
                if (f" {function_name}(" in line or 
                    line.strip().startswith(f"{function_name}(") or
                    f"int {function_name}(" in line or
                    f"void {function_name}(" in line or
                    f"bool {function_name}(" in line or
                    f"long long {function_name}(" in line):
                    start_idx = i
                    break
            # Python function patterns
            elif self.current_language == "python":
                if f"def {function_name}(" in line:
                    start_idx = i
                    break
        
        if start_idx == -1:
            return -1, -1
        
        # Find end of function (simple heuristic)
        end_idx = start_idx
        brace_count = 0
        in_function = False
        
        for i in range(start_idx, len(lines)):
            line = lines[i]
            
            if self.current_language == "cpp":
                # Count braces to find function end
                brace_count += line.count('{') - line.count('}')
                if '{' in line:
                    in_function = True
                if in_function and brace_count == 0:
                    end_idx = i
                    break
            elif self.current_language == "python":
                # For Python, find next function or end of file
                if i > start_idx and line.strip() and not line.startswith(' ') and not line.startswith('\t'):
                    end_idx = i - 1
                    break
                end_idx = i
        
        return start_idx, end_idx
    
    
    def add_test_result(self, result: str):
        """Add a test result for the current attempt."""
        self.test_results.append(result)
    
    def get_last_attempt(self) -> Optional[Dict[str, Any]]:
        """Get the last attempt."""
        return self.attempts[-1] if self.attempts else None
    
    def get_all_attempts(self) -> List[Dict[str, Any]]:
        """Get all attempts."""
        return self.attempts
    
    def reset(self):
        """Reset all attempts and test results."""
        self.attempts = []
        self.test_results = []
    
    async def _handle_experiment_code(self, tool_args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle experiment_code tool call by executing the experimental code."""
        from .code_executor import CodeExecutor
        
        language = tool_args.get("language", "python")
        code = tool_args.get("code", "")
        test_input = tool_args.get("test_input", "")
        hypothesis = tool_args.get("hypothesis", "")
        
        if not code:
            return {"error": "No code provided for experiment"}
        
        console.print(Panel(
            f"🧪 [cyan]Hypothesis:[/cyan] {hypothesis}\n"
            f"🔬 [yellow]Experimenting with {language} code...[/yellow]",
            title="⚡ Code Experiment",
            border_style="cyan"
        ))
        
        try:
            # Execute the experimental code
            executor = CodeExecutor()
            result = await executor.execute_solution(code, language, [test_input] if test_input else [""])
            
            if result.get("success"):
                outputs = result.get("outputs", [])
                if outputs:
                    output = outputs[0].get("output", "").strip()
                    stderr = outputs[0].get("stderr", "").strip()
                    return_code = outputs[0].get("return_code", 0)
                    
                    experiment_result = {
                        "hypothesis": hypothesis,
                        "code": code,
                        "input": test_input,
                        "output": output,
                        "stderr": stderr,
                        "success": return_code == 0,
                        "return_code": return_code
                    }
                    
                    # Display result
                    if return_code == 0:
                        console.print(Panel(
                            f"✅ [green]Experiment succeeded![/green]\n"
                            f"📥 Input: {test_input}\n"
                            f"📤 Output: {output}",
                            title="🧪 Experiment Result",
                            border_style="green"
                        ))
                    else:
                        console.print(Panel(
                            f"❌ [red]Experiment failed![/red]\n"
                            f"📥 Input: {test_input}\n"
                            f"💥 Error: {stderr}",
                            title="🧪 Experiment Result",
                            border_style="red"
                        ))
                    
                    return experiment_result
            
            return {"error": "Experiment execution failed", "details": result}
            
        except Exception as e:
            console.print(f"❌ [red]Experiment error: {e}[/red]")
            return {"error": str(e)}
    
    def _handle_make_observation(self, tool_args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle make_observation tool call by recording the observation."""
        observation = tool_args.get("observation", "")
        conclusion = tool_args.get("conclusion", "unclear")
        next_steps = tool_args.get("next_steps", "")
        
        observation_data = {
            "observation": observation,
            "conclusion": conclusion,
            "next_steps": next_steps
        }
        
        # Display the observation
        conclusion_colors = {
            "confirms": "green",
            "refutes": "red", 
            "unclear": "yellow"
        }
        color = conclusion_colors.get(conclusion, "blue")
        
        console.print(Panel(
            f"📝 [bold]Observation:[/bold] {observation}\n"
            f"🎯 [bold]Conclusion:[/bold] [{color}]{conclusion.title()}[/{color}]\n"
            f"➡️ [bold]Next Steps:[/bold] {next_steps}",
            title="🔍 Analysis",
            border_style=color
        ))
        
        return observation_data