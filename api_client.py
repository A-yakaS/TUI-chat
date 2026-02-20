import os
import httpx
import json
from typing import List, Dict, AsyncGenerator
from dotenv import load_dotenv

load_dotenv()

class BaseAIClient:
    def __init__(self, api_key: str = None):
        self.api_key = api_key
        if not self.api_key:
            raise ValueError(f"API Key for {self.__class__.__name__} is missing.")

    async def chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        raise NotImplementedError

class MiniMaxClient(BaseAIClient):
    API_URL = "https://api.minimax.io/v1/text/chatcompletion_v2"

    def __init__(self, api_key: str = None):
        super().__init__(api_key or os.getenv("MINIMAX_API_KEY"))
        self.MODEL = os.getenv("MINIMAX_MODEL", "M2.5") # Defaulting to M2.5 or what the user requested

    async def chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        # Ensure we don't send 'system' if not applicable or properly format it
        # Minimax supports system, user, assistant.
        payload = {
            "model": self.MODEL,
            "messages": messages,
            "stream": True,
            "temperature": 0.7,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                async with client.stream("POST", self.API_URL, headers=headers, json=payload) as response:
                    if response.status_code != 200:
                        error_content = await response.read()
                        yield f"Error: Received status code {response.status_code}. Details: {error_content.decode()}"
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                if "choices" in data and data["choices"] is not None and len(data["choices"]) > 0:
                                    delta = data["choices"][0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        yield content
                                if "base_resp" in data and data["base_resp"].get("status_code", 0) != 0:
                                    yield f"\n[API Error: {data['base_resp'].get('status_msg')}]"
                            except json.JSONDecodeError:
                                continue
            except httpx.RequestError as e:
                yield f"Network error occurred: {str(e)}"
            except Exception as e:
                yield f"An unexpected error occurred: {str(e)}"

class DeepSeekClient(BaseAIClient):
    API_URL = "https://api.deepseek.com/chat/completions"

    def __init__(self, api_key: str = None):
        super().__init__(api_key or os.getenv("DEEPSEEK_API_KEY"))
        self.MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    async def chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        # Deepseek format is standard OpenAI format
        formatted_msgs = [{"role": m["role"], "content": m["content"]} for m in messages]
        
        payload = {
            "model": self.MODEL,
            "messages": formatted_msgs,
            "stream": True,
            "temperature": 0.7,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                async with client.stream("POST", self.API_URL, headers=headers, json=payload) as response:
                    if response.status_code != 200:
                        error_content = await response.read()
                        yield f"Error: Received status code {response.status_code}. Details: {error_content.decode()}"
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                if "choices" in data and data["choices"] is not None and len(data["choices"]) > 0:
                                    delta = data["choices"][0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        yield content
                            except json.JSONDecodeError:
                                continue
            except httpx.RequestError as e:
                yield f"Network error occurred: {str(e)}"
            except Exception as e:
                yield f"An unexpected error occurred: {str(e)}"

class AnthropicClient(BaseAIClient):
    API_URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str = None):
        super().__init__(api_key or os.getenv("ANTHROPIC_API_KEY"))
        self.MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

    async def chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        
        # Anthropic schema differs: system prompt is separate, history must alternate user/assistant.
        system_prompt = ""
        formatted_msgs = []
        for m in messages:
            if m["role"] == "system":
                system_prompt += m["content"] + "\n"
            else:
                # Ensure no consecutive same roles if Anthropic gets strict, 
                # but standard TUI usage usually alternates.
                formatted_msgs.append({"role": m["role"], "content": m["content"]})
        
        payload = {
            "model": self.MODEL,
            "messages": formatted_msgs,
            "max_tokens": 1024,
            "stream": True,
        }
        if system_prompt:
             payload["system"] = system_prompt.strip()

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                async with client.stream("POST", self.API_URL, headers=headers, json=payload) as response:
                    if response.status_code != 200:
                        error_content = await response.read()
                        yield f"Error: Received status code {response.status_code}. Details: {error_content.decode()}"
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            try:
                                data = json.loads(data_str)
                                event_type = data.get("type")
                                if event_type == "content_block_delta":
                                    delta = data.get("delta", {})
                                    if delta.get("type") == "text_delta":
                                        yield delta.get("text", "")
                                elif event_type in ["message_stop", "message_delta"]:
                                    pass # Complete
                                elif event_type == "error":
                                    yield f"\n[API Error: {data.get('error', {}).get('message')}]"
                            except json.JSONDecodeError:
                                continue
            except httpx.RequestError as e:
                yield f"Network error occurred: {str(e)}"
            except Exception as e:
                yield f"An unexpected error occurred: {str(e)}"

def get_client(model_id: str) -> BaseAIClient:
    """Factory function to get the appropriate client"""
    if model_id == "minimax":
        return MiniMaxClient()
    elif model_id == "deepseek":
        return DeepSeekClient()
    elif model_id == "claude":
        return AnthropicClient()
    else:
        # Default fallback
        return MiniMaxClient()
