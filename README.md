# 🤖 Codeforces Copilot

An AI-powered competitive programming assistant that automatically solves Codeforces problems using OpenAI's GPT-OSS-120B reasoning model. It parses problem statements, generates solutions, tests them, and iteratively improves based on feedback.

![Demo](https://img.shields.io/badge/Status-Production%20Ready-brightgreen)
![Python](https://img.shields.io/badge/Python-3.11+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## ✨ Features

- 🔍 **Smart Problem Parsing**: Automatically extracts test cases from problem statements
- 🧠 **AI Solution Generation**: Uses GPT-OSS-120B reasoning model with Cerebras acceleration
- 🔄 **Iterative Improvement**: Tests solutions and learns from failures to generate better code
- ⏰ **Robust Error Handling**: 10-second timeouts with detailed failure analysis
- 🎨 **Beautiful CLI**: Rich terminal interface with syntax highlighting and real-time feedback
- 💾 **Auto-Save Solutions**: Saves working solutions to files automatically
- 🔧 **Multi-Language Support**: C++ and Python execution
- 🛡️ **Extended Testing**: Brute force validation and additional test case generation
- 🚀 **Fast Inference**: Cerebras-first with OpenRouter fallback for reliability

## 📋 Requirements

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- OpenRouter API key
- System dependencies for code execution:
  - `g++` (for C++ solutions)
  - `python3` (for Python solutions)

## 🚀 Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd codeforces_pilot

# Install dependencies with uv
uv sync

# Install in development mode (makes cf-copilot command available)
uv pip install -e .
```

### 2. Setup API Key

Get your OpenRouter API key from [openrouter.ai](https://openrouter.ai) and add it to the `.env` file:

```bash
echo "OPENROUTER_API_KEY=your-api-key-here" > .env
```

### 3. Basic Usage

```bash
# Solve a problem with auto-parsed test cases (recommended!)
uv run cf-copilot solve --auto-parse --problem "Write a program that reads two integers A and B, and outputs their sum."

# Solve from a file
uv run cf-copilot solve --auto-parse --problem-file problem.txt

# Interactive mode (input test cases manually)
uv run cf-copilot solve --interactive --problem "Your problem statement"
```

## 📖 Detailed Usage

### Command Overview

```bash
uv run cf-copilot --help
```

**Available Commands:**
- `solve` - Solve a competitive programming problem
- `parse` - Parse test cases from a problem statement
- `generate` - Generate a solution without running it
- `test` - Test an existing solution file

### Solve Command

The main command for solving problems:

```bash
uv run cf-copilot solve [OPTIONS]
```

**Options:**
- `-f, --problem-file PATH` - File containing the problem statement
- `-p, --problem TEXT` - Problem statement as a string
- `-A, --auto-parse` - **Automatically parse test cases from problem statement (recommended)**
- `-I, --interactive` - Run in interactive mode
- `-t, --test-inputs TEXT` - Manual test input cases (can specify multiple times)
- `-o, --expected-outputs TEXT` - Expected outputs for test cases
- `-i, --max-iterations INTEGER` - Maximum iterations to try (default: 3)
- `-s, --save TEXT` - Save solution to file (optional filename)
- `--no-save` - Don't save the solution
- `--stream` - Stream AI response in real-time (default: enabled)
- `--no-stream` - Disable streaming

### Examples

#### 1. Auto-Parse Mode (Recommended)

```bash
# From a problem statement string
uv run cf-copilot solve --auto-parse --problem "
A. Sum of Two Numbers

Write a program that reads two integers A and B, and outputs their sum.

Input:
The first line contains two integers A and B (1 ≤ A, B ≤ 100).

Output:
Output the sum A + B.

Example:
Input:
3 5

Output:
8
"

# From a file
uv run cf-copilot solve --auto-parse --problem-file codeforces_problem.txt
```

#### 2. Manual Test Cases

```bash
uv run cf-copilot solve \
  --problem "Add two numbers" \
  --test-inputs "3 5" \
  --expected-outputs "8" \
  --save "addition_solution"
```

#### 3. Interactive Mode

```bash
uv run cf-copilot solve --interactive --problem "Your problem statement"
```

You'll be prompted to enter test cases manually.

#### 4. Complex Problems

```bash
# For harder problems, increase iterations
uv run cf-copilot solve \
  --auto-parse \
  --problem-file graph_problem.txt \
  --max-iterations 5 \
  --save "graph_solution"
```

### Parse Command

Extract and verify test cases from problem statements:

```bash
# Parse test cases to see what the AI found
uv run cf-copilot parse --problem-file problem.txt

# Parse from string
uv run cf-copilot parse --problem "Your problem statement with examples"
```

### Generate Command

Generate a solution without testing:

```bash
uv run cf-copilot generate "Write a program that finds the maximum element in an array"
```

### Test Command

Test an existing solution file:

```bash
# Auto-detect language
uv run cf-copilot test solution.cpp --test-inputs "5\n1 2 3 4 5"

# Specify language explicitly
uv run cf-copilot test solution.py --language python --test-inputs "3 5"
```

## 🎯 Workflow Examples

### Typical Codeforces Contest Workflow

1. **Copy problem statement** to a file or use directly:
   ```bash
   # Save problem to file
   pbpaste > problem.txt  # macOS
   # or manually create problem.txt
   ```

2. **Solve with auto-parsing**:
   ```bash
   uv run cf-copilot solve --auto-parse --problem-file problem.txt --save "contest_A"
   ```

3. **Review the solution** that gets displayed and saved:
   ```bash
   cat contest_A.py  # or .cpp, .js depending on language chosen
   ```

4. **Copy and submit** the solution to Codeforces

### Debugging Failed Solutions

If a solution fails, the system will:
- Show detailed error messages
- Automatically try to fix issues
- Display timeout/runtime error analysis
- Generate improved solutions

You can also increase iterations for harder problems:
```bash
uv run cf-copilot solve --auto-parse --problem-file hard_problem.txt --max-iterations 5
```

### Extended Testing

After finding a successful solution, the system will offer extended testing:

```bash
🧪 Do you want to run extended testing with additional test cases? [y/n]: y
```

Extended testing provides additional validation by:
- **Generating diverse test cases**: Edge cases, large inputs, corner cases
- **Creating brute force validation**: Simple, guaranteed-correct solution for comparison
- **Cross-validation**: Comparing your solution against the brute force on all test cases
- **Comprehensive coverage**: Ensuring your solution works beyond the provided examples

## 🔧 Advanced Configuration

### Provider Configuration

The system uses Cerebras for fast inference with OpenRouter fallback:

- **Primary**: `cerebras/gpt-oss-120b` (faster, may fail)
- **Fallback**: `openai/gpt-oss-120b` (more reliable)

The system automatically switches to fallback after 2 Cerebras failures.

### Timeout Settings

- **Compilation**: 15 seconds
- **Execution**: 10 seconds per test case
- **API Requests**: 120 seconds

### File Extensions

Solutions are saved with appropriate extensions:
- C++: `.cpp`
- Python: `.py`

## 🎨 Output Features

### Real-Time Feedback

- 🧠 **Provider Status**: Shows whether using Cerebras or OpenRouter
- 📝 **Progress Tracking**: Real-time iteration and attempt counters
- 🔍 **Test Results**: Detailed test case execution with color coding
- ⏰ **Timeout Handling**: Clear timeout indicators with suggestions

### Rich Terminal Display

- **Syntax Highlighting**: Color-coded solution display
- **Structured Panels**: Organized output with borders and titles
- **Error Analysis**: Detailed failure breakdown for AI learning
- **Final Code Display**: Clean, copy-ready solution at the end

## 🐛 Troubleshooting

### Common Issues

1. **API Key Error**:
   ```
   ValueError: OPENROUTER_API_KEY not found in environment variables
   ```
   **Solution**: Add your API key to `.env` file

2. **Compilation Errors**:
   - Ensure `g++` and `python3` are installed
   - Check that your system PATH includes these tools

3. **Timeout Issues**:
   - Increase max iterations for complex problems
   - Use `--max-iterations 5` or higher

4. **Parsing Failures**:
   - Use manual test cases: `--test-inputs "input" --expected-outputs "output"`
   - Try interactive mode: `--interactive`

### Debug Information

Run with verbose output:
```bash
uv run cf-copilot solve --auto-parse --problem-file problem.txt --max-iterations 1
```

The system will show:
- Which AI provider is being used
- Detailed error messages
- Test execution results
- Reasoning process (when streaming)

## 🤝 Contributing

This project uses:
- **uv** for dependency management
- **Rich** for terminal UI
- **Click** for CLI interface
- **httpx** for async HTTP requests

### Architecture

- **OpenRouterClient**: Heavy model (Cerebras GPT-OSS-120B) for solution generation
- **LightweightParsingClient**: Light model (GPT-4.1-nano) for parsing tasks
- **ExtendedTester**: Generates additional test cases and brute force validation
- **SolutionGenerator**: Manages solution generation with code editing tools
- **CodeExecutor**: Compiles and runs solutions with comprehensive error handling
- **ProblemParser**: Extracts test cases from problem statements with retry logic

### Development Setup

```bash
# Install development dependencies
uv sync

# Run linting
uv run ruff check .

# Run formatting
uv run black .
```

## 📄 License

MIT License - see LICENSE file for details.

## 🙏 Acknowledgments

- OpenAI for GPT-OSS-120B reasoning model
- OpenRouter for API access and routing
- Cerebras for fast inference
- Rich library for beautiful terminal output

---

**Happy competitive programming! 🚀**

For issues or questions, please check the troubleshooting section above or open an issue.