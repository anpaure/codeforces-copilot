# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Codeforces Copilot is an AI-powered competitive programming assistant that uses OpenAI's GPT-OSS-120B reasoning model to generate, test, and iterate on solutions for competitive programming problems.

## Development Setup

This project uses Python 3.11+ with uv for dependency management.

### Installation
```bash
# Install dependencies
uv sync

# Install in development mode
uv pip install -e .
```

### Running the CLI
```bash
# Using uv
uv run cf-copilot --help

# Or after installation
cf-copilot --help
```

## Common Commands

### Solve a problem interactively
```bash
uv run cf-copilot solve --interactive --problem "Your problem statement here"
```

### Solve with predefined test cases
```bash
uv run cf-copilot solve --problem "Problem statement" --test-inputs "input1" --test-inputs "input2"
```

### Generate solution only (no execution)
```bash
uv run cf-copilot generate "Problem statement"
```

### Test an existing solution
```bash
uv run cf-copilot test solution.cpp --test-inputs "test input"
```

## Architecture

### Core Components

- **OpenRouterClient**: Handles communication with GPT-OSS-120B using the harmony response format
- **SolutionGenerator**: Manages solution generation and parsing of tool use responses
- **CodeExecutor**: Executes solutions in C++, Python, or JavaScript with test inputs
- **CodeforcesCopilot**: Main orchestrator that coordinates generation, testing, and iteration
- **CLI**: Click-based command-line interface

### Project Structure
```
codeforces_copilot/
├── openrouter_client.py    # API client with harmony format support
├── solution_generator.py   # AI solution generation and parsing
├── code_executor.py        # Code compilation and execution
├── copilot.py             # Main iteration logic
└── cli.py                 # Command-line interface
```

## Harmony Response Format

The GPT-OSS-120B model uses a special harmony format for responses with channels:
- `analysis`: Chain-of-thought reasoning (not shown to users)
- `commentary`: Tool calls and function responses
- `final`: User-facing responses

Tool calls are formatted as:
```
<|channel|>commentary to=functions.write_code <|constrain|>json<|message|>{"language": "cpp", "code": "...", "explanation": "..."}<|call|>
```

## Environment Variables

Required environment variables in `.env`:
- `OPENROUTER_API_KEY`: Your OpenRouter API key for accessing GPT-OSS-120B

## Dependencies

The project requires these system dependencies for code execution:
- `g++` for C++ compilation
- `python3` for Python execution  
- `node` for JavaScript execution

## Linting and Formatting

```bash
# Format code
uv run black .

# Check linting
uv run ruff check .
```