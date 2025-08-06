"""Lightweight client for parsing tasks using GPT-4o-mini instead of heavy models."""

import os
import httpx
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()


class LightweightParsingClient:
    """Lightweight client for parsing that uses GPT-4o-mini instead of heavy models."""
    
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.base_url = "https://openrouter.ai/api/v1"
        # Use GPT-4.1-nano for lightweight parsing tasks
        self.model = "openai/gpt-4.1-nano-2025-04-14"
        
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables")
    
    async def chat(self, messages: List[Dict[str, str]]) -> Dict:
        """Simple chat interface using lightweight model."""
        request_data = {
            "model": self.model,
            "messages": messages,
            "temperature": 1.0,
            "max_tokens": 32000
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