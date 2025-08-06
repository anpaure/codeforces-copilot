"""OpenRouter client for GPT-OSS-120B with harmony format support."""

import os
import httpx
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()


class OpenRouterClient:
    """Client for interacting with OpenRouter's GPT-OSS-120B model using harmony format."""
    
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.base_url = "https://openrouter.ai/api/v1"
        # Use GPT-OSS-120B model with Cerebras provider first, fallback to default routing
        self.model = "openai/gpt-oss-120b"  # Same model for both
        self.use_cerebras = True  # Try Cerebras provider first
        self.cerebras_failures = 0
        self.max_cerebras_failures = 2  # Switch to default routing after 2 failures
        
        # Set primary and fallback models for the fallback logic
        self.primary_model = self.model
        self.fallback_model = self.model
        self.current_model = self.primary_model
        
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables")
    
    def format_harmony_messages(
        self, 
        problem_statement: str, 
        previous_attempts: List[Dict[str, Any]] = None, 
        test_results: List[str] = None,
        experimental_mode: bool = False
    ) -> str:
        """Format messages using the harmony format for GPT-OSS."""
        previous_attempts = previous_attempts or []
        test_results = test_results or []
        
        # System message with harmony format
        system_message = """<|start|>system<|message|>You are ChatGPT, a large language model trained by OpenAI.
Knowledge cutoff: 2024-06
Current date: 2025-01-05
Reasoning: high
# Valid channels: analysis, commentary, final. Channel must be included for every message.
Calls to these tools must go to the commentary channel: 'functions'.<|end|>"""

        # Tool definitions in developer message
        if experimental_mode:
            instructions = """<|start|>developer<|message|># Instructions
You are an expert competitive programmer with a scientific mindset. You solve problems through careful experimentation and observation.

IMPORTANT PROCESS:
1. **Analyze** the problem and form initial hypotheses about the approach
2. **Experiment** with small code snippets to test your understanding
3. **Observe** patterns, edge cases, and behavior through experimentation  
4. **Verify** constraints and special cases with targeted tests
5. **Iterate** on your understanding based on experimental results
6. **Only then** implement your complete solution

Use experiment_code to test hypotheses and make_observation to record findings. Be curious, test assumptions, and build confidence through experimentation before committing to a final solution!

# Tools"""
        else:
            instructions = """<|start|>developer<|message|># Instructions
You are an expert competitive programmer. You solve problems step by step with careful analysis, after you come up with a solution, implement it using a tool.

# Tools"""
        
        tool_definitions = instructions
## functions
namespace functions {
// Write code solution for the competitive programming problem
type write_code = (_: {
  // Programming language to use (cpp or python)
  language: "cpp" | "python",
  // The complete solution code
  code: string,
  // Brief explanation of the approach and algorithm used
  explanation: string
}) => any;

// Analyze why a solution failed and suggest improvements
type analyze_failure = (_: {
  // Type of issue identified
  issue_type: "wrong_answer" | "time_limit" | "runtime_error" | "logic_error",
  // Root cause of the failure
  root_cause: string,
  // Specific changes to fix the issue
  suggested_fix: string
}) => any;

// View the current solution code for inspection
type view_code = (_: {
  // What to view: "full" for entire code, "function" for specific function, "lines" for line range
  view_type: "full" | "function" | "lines",
  // Function name if viewing a specific function
  function_name?: string,
  // Start line number if viewing line range (1-indexed)
  start_line?: number,
  // End line number if viewing line range (1-indexed)
  end_line?: number
}) => any;

// Edit a specific function in the current solution
type edit_function = (_: {
  // Name of the function to replace (e.g., "main", "solve", "dfs")
  function_name: string,
  // Complete new implementation of the function
  new_implementation: string,
  // Brief explanation of what was changed
  change_explanation: string
}) => any;

// Replace specific lines in the current solution
type replace_lines = (_: {
  // Start line number to replace (1-indexed)
  start_line: number,
  // End line number to replace (1-indexed)
  end_line: number,
  // New code to replace the specified lines
  new_code: string,
  // Brief explanation of what was changed
  change_explanation: string
}) => any;

// Insert new lines at a specific position
type insert_lines = (_: {
  // Line number after which to insert (1-indexed, 0 means insert at beginning)
  after_line: number,
  // New code to insert
  new_code: string,
  // Brief explanation of what was added
  change_explanation: string
}) => any;

// Generate additional test cases for the problem
type generate_test_cases = (_: {
  // Number of test cases to generate
  count: number,
  // Description of test case strategy (edge cases, large inputs, etc.)
  strategy: string,
  // The generated test cases in the expected input format
  test_cases: Array<{
    input: string,
    description: string
  }>
}) => any;

// Generate a brute force solution for verification
type generate_brute_force = (_: {
  // Programming language for the brute force solution
  language: "cpp" | "python",
  // The complete brute force solution code
  code: string,
  // Explanation of why this solution is guaranteed to be correct
  correctness_explanation: string,
  // Warning about time/space complexity
  complexity_warning: string
}) => any;

// Execute experimental code to test hypotheses and verify understanding
type experiment_code = (_: {
  // Programming language to use (cpp or python)
  language: "cpp" | "python",
  // Small experimental code snippet to test
  code: string,
  // Test input to run the code with
  test_input: string,
  // What you're trying to verify or understand
  hypothesis: string
}) => any;

// Make an observation about the problem or experimental results
type make_observation = (_: {
  // What you observed from experiments or analysis
  observation: string,
  // Whether this confirms or refutes your hypothesis
  conclusion: "confirms" | "refutes" | "unclear",
  // Next steps based on this observation
  next_steps: string
}) => any;
} // namespace functions<|end|>"""

        # User message with problem statement
        problem_message = f"""<|start|>user<|message|>Problem Statement:
{problem_statement}"""

        if previous_attempts:
            problem_message += "\n\nPrevious attempts and their results:"
            for i, attempt in enumerate(previous_attempts):
                result = test_results[i] if i < len(test_results) else "No result available"
                problem_message += f"""

Attempt {i + 1}:
Language: {attempt.get('language', 'unknown')}
Code: {attempt.get('code', '')}
Result: {result}"""
            
            problem_message += "\n\nAnalyze the failures and generate an improved solution. First use analyze_failure to understand what went wrong, then use write_code to provide an improved solution."
        else:
            problem_message += "\n\nGenerate a solution for this problem. Use the write_code tool to provide your solution."

        problem_message += "<|end|>"

        # Start assistant response
        start_assistant = "<|start|>assistant"

        return system_message + tool_definitions + problem_message + start_assistant

    async def generate_solution(
        self, 
        problem_statement: str, 
        previous_attempts: List[Dict[str, Any]] = None, 
        test_results: List[str] = None,
        experimental_mode: bool = False
    ) -> Dict[str, Any]:
        """Generate a solution for the given problem statement."""
        return await self._make_request_with_fallback(
            lambda model: self._harmony_request(model, problem_statement, previous_attempts, test_results, experimental_mode)
        )
    
    async def _harmony_request(self, model, problem_statement, previous_attempts, test_results, experimental_mode=False):
        """Make a harmony format request."""
        prompt = self.format_harmony_messages(problem_statement, previous_attempts, test_results, experimental_mode)
        
        # Prepare request data
        request_data = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 1.0,
            "max_tokens": 32000,
            "stop": ["<|return|>", "<|call|>"]
        }
        
        # Add Cerebras provider if using Cerebras
        if self.use_cerebras and self.cerebras_failures < self.max_cerebras_failures:
            request_data["provider"] = {
                "only": ["Cerebras"]
            }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=request_data,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/anthropics/claude-code",
                    "X-Title": "Codeforces Copilot"
                }
            )
            response.raise_for_status()
            return response.json()
    
    async def generate_solution_simple(
        self, 
        problem_statement: str, 
        previous_attempts: List[Dict[str, Any]] = None, 
        test_results: List[str] = None,
        stream: bool = True
    ) -> Dict[str, Any]:
        """Generate a solution using simple prompt format with optional streaming."""
        previous_attempts = previous_attempts or []
        test_results = test_results or []
        
        system_prompt = "You are an expert competitive programmer. Generate clean, efficient solutions to competitive programming problems. Don't stop your reasoning until you're completely sure that the solution is correct.\nReasoning: high."
        
        user_prompt = f"""Problem Statement:
{problem_statement}

Please provide a solution in one of these languages: C++ or Python.

Format your response with:
1. A brief explanation of your approach
2. The complete code solution wrapped in XML tags

Example format:
<code language="cpp">
// Your C++ code here
</code>

<code language="python">
# Your Python code here
</code>"""

        if previous_attempts:
            user_prompt += f"\n\nPrevious attempts failed with these results:"
            for i, (attempt, result) in enumerate(zip(previous_attempts, test_results)):
                user_prompt += f"\n\nAttempt {i+1} ({attempt.get('language', 'unknown')}):\n{attempt.get('code', '')}\nResult: {result}"
            user_prompt += "\n\nPlease fix the issues and provide an improved solution."

        if stream:
            return await self._make_request_with_fallback(
                lambda model: self._stream_response_with_model(model, system_prompt, user_prompt)
            )
        else:
            return await self._make_request_with_fallback(
                lambda model: self._simple_request(model, system_prompt, user_prompt)
            )
    
    async def _simple_request(self, model, system_prompt, user_prompt):
        """Make a simple format request."""
        # Prepare request data
        request_data = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 1.0,
            "max_tokens": 32000
        }
        
        # Add Cerebras provider if using Cerebras
        if self.use_cerebras and self.cerebras_failures < self.max_cerebras_failures:
            request_data["provider"] = {
                "only": ["Cerebras"]
            }
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=request_data,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/anthropics/claude-code",
                    "X-Title": "Codeforces Copilot"
                }
            )
            response.raise_for_status()
            return response.json()
    
    async def _make_request_with_fallback(self, request_func):
        """Make a request with Cerebras->OpenRouter fallback logic."""
        from rich.console import Console
        console = Console()
        
        try:
            # Try with Cerebras provider if enabled and under failure limit
            if self.use_cerebras and self.cerebras_failures < self.max_cerebras_failures:
                console.print(f"🧠 [blue]Using Cerebras (fast inference)...[/blue]")
            else:
                console.print(f"🔄 [yellow]Using OpenRouter default routing...[/yellow]")
                
            return await request_func(self.model)
            
        except Exception as e:
            # If using Cerebras and it fails, try without Cerebras provider
            if self.use_cerebras and self.cerebras_failures < self.max_cerebras_failures:
                self.cerebras_failures += 1
                console.print(f"⚠️ [yellow]Cerebras failed ({self.cerebras_failures}/{self.max_cerebras_failures}): {str(e)[:100]}[/yellow]")
                
                if self.cerebras_failures >= self.max_cerebras_failures:
                    console.print(f"🔄 [red]Switching to OpenRouter default routing permanently[/red]")
                else:
                    console.print(f"🔄 [yellow]Retrying with OpenRouter default routing...[/yellow]")
                
                try:
                    # Temporarily disable Cerebras for this request
                    original_cerebras_state = self.use_cerebras
                    original_failures = self.cerebras_failures
                    self.use_cerebras = False
                    result = await request_func(self.model)
                    # Restore state but keep failure count
                    if original_failures < self.max_cerebras_failures:
                        self.use_cerebras = original_cerebras_state
                    return result
                except Exception as fallback_error:
                    console.print(f"❌ [red]Both providers failed. Cerebras: {str(e)[:50]}, Fallback: {str(fallback_error)[:50]}[/red]")
                    raise fallback_error
            else:
                # Already using fallback, just raise the error
                raise e
    
    async def _stream_response_with_model(self, model, system_prompt, user_prompt):
        """Stream the response with a specific model."""
        async with httpx.AsyncClient(timeout=120.0) as client:
            return await self._stream_response(client, model, system_prompt, user_prompt)
    
    async def _stream_response(self, client, model, system_prompt, user_prompt):
        """Stream the response and display it in real-time."""
        from rich.console import Console
        from rich.live import Live
        from rich.panel import Panel
        from rich.text import Text
        
        console = Console()
        accumulated_content = ""
        
        # Prepare request data
        request_data = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 1.0,
            "max_tokens": 32000,
            "stream": True
        }
        
        # Add Cerebras provider if using Cerebras
        if self.use_cerebras and self.cerebras_failures < self.max_cerebras_failures:
            request_data["provider"] = {
                "only": ["Cerebras"]
            }
        
        with Live(Panel("🤖 [blue]AI is thinking...[/blue]", title="AI Response", border_style="blue"), 
                  console=console, refresh_per_second=10) as live:
            
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=request_data,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/anthropics/claude-code",
                    "X-Title": "Codeforces Copilot"
                }
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]  # Remove "data: " prefix
                        if data == "[DONE]":
                            break
                        
                        try:
                            import json
                            chunk = json.loads(data)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            
                            if content:
                                accumulated_content += content
                                
                                # Update the live display
                                text = Text(accumulated_content)
                                live.update(Panel(
                                    text, 
                                    title="🤖 AI Response (Streaming)", 
                                    border_style="blue"
                                ))
                        
                        except json.JSONDecodeError:
                            continue
        
        # Return in the same format as non-streaming
        return {
            "choices": [{
                "message": {
                    "content": accumulated_content,
                    "role": "assistant"
                }
            }]
        }
    
    async def chat(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        """Simple chat interface."""
        return await self._make_request_with_fallback(
            lambda model: self._chat_request(model, messages)
        )
    
    async def _chat_request(self, model, messages):
        """Make a chat request."""
        # Prepare request data
        request_data = {
            "model": model,
            "messages": messages,
            "temperature": 1.0
        }
        
        # Add Cerebras provider if using Cerebras
        if self.use_cerebras and self.cerebras_failures < self.max_cerebras_failures:
            request_data["provider"] = {
                "only": ["Cerebras"]
            }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=request_data,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/anthropics/claude-code",
                    "X-Title": "Codeforces Copilot"
                }
            )
            response.raise_for_status()
            return response.json()