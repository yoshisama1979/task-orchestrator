"""
AIエージェント管理モジュール
複数のAIプロバイダー（OpenAI、Anthropic、Gemini等）を統一的に扱う
"""

import os
from typing import Dict, Optional, Any
from abc import ABC, abstractmethod
import openai
from anthropic import Anthropic

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None

# type ごとのAPIキー用環境変数名（api_key は指定せず、ここから取得）
DEFAULT_API_KEY_ENV: Dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class BaseAgent(ABC):
    """AIエージェントの基底クラス"""
    
    def __init__(self, agent_id: str, name: str, model: str, **kwargs):
        self.agent_id = agent_id
        self.name = name
        self.model = model
        self.parameters = kwargs.get('parameters', {})
    
    @abstractmethod
    async def chat(self, prompt: str, **kwargs) -> str:
        """AIと対話する"""
        pass
    
    async def chat_with_usage(self, prompt: str, **kwargs) -> tuple[str, Dict[str, int]]:
        """
        AIと対話してトークン使用量も取得（デフォルト実装）
        
        Returns:
            (応答テキスト, トークン使用量辞書)
        """
        # デフォルト実装: chatを呼び出して使用量0を返す
        response = await self.chat(prompt, **kwargs)
        return response, {'input_tokens': 0, 'output_tokens': 0}


class OpenAIAgent(BaseAgent):
    """OpenAIエージェント"""
    
    def __init__(self, agent_id: str, name: str, model: str, api_key: str, **kwargs):
        super().__init__(agent_id, name, model, **kwargs)
        self.client = openai.OpenAI(api_key=api_key)
    
    async def chat(self, prompt: str, **kwargs) -> str:
        """OpenAI APIを呼び出して応答を取得"""
        try:
            # パラメータをマージ
            params = {**self.parameters, **kwargs}
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                **params
            )
            
            return response.choices[0].message.content
        except Exception as e:
            raise Exception(f"OpenAI API呼び出しエラー: {str(e)}")


class AnthropicAgent(BaseAgent):
    """Anthropic（Claude）エージェント"""
    
    def __init__(self, agent_id: str, name: str, model: str, api_key: str, **kwargs):
        super().__init__(agent_id, name, model, **kwargs)
        self.client = Anthropic(api_key=api_key)
    
    def _build_api_params(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Anthropic API用のパラメータを構築"""
        params = {**self.parameters, **kwargs}
        api_params: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": params.get('max_tokens', 1024),
            "messages": [{"role": "user", "content": prompt}],
        }
        if 'temperature' in params:
            api_params['temperature'] = params['temperature']
        return api_params
    
    @staticmethod
    def _handle_error(e: Exception) -> None:
        """Anthropic APIエラーを分かりやすいメッセージに変換して再送出"""
        error_msg = str(e)
        if "credit balance" in error_msg.lower() or "too low" in error_msg.lower():
            raise Exception(
                "Anthropic APIのクレジット残高が不足しています。\n"
                "Anthropic Console (https://console.anthropic.com/) でクレジットを追加してください。\n"
                f"詳細: {error_msg}"
            ) from e
        if "api key" in error_msg.lower() or "authentication" in error_msg.lower():
            raise Exception(
                "Anthropic APIキーが無効です。\n"
                ".envファイルのANTHROPIC_API_KEYが正しく設定されているか確認してください。\n"
                f"詳細: {error_msg}"
            ) from e
        raise Exception(f"Anthropic API呼び出しエラー: {error_msg}") from e
    
    async def chat_with_usage(self, prompt: str, **kwargs) -> tuple[str, Dict[str, int]]:
        """
        Anthropic APIを呼び出して応答とトークン使用量を取得
        
        Returns:
            (応答テキスト, トークン使用量辞書)
        """
        try:
            api_params = self._build_api_params(prompt, **kwargs)
            response = self.client.messages.create(**api_params)
            usage = {
                'input_tokens': response.usage.input_tokens,
                'output_tokens': response.usage.output_tokens,
            }
            text = (
                response.content[0].text
                if response.content and len(response.content) > 0
                else "応答が空でした。"
            )
            return text, usage
        except Exception as e:
            self._handle_error(e)
    
    async def chat(self, prompt: str, **kwargs) -> str:
        """Anthropic APIを呼び出して応答を取得"""
        text, _ = await self.chat_with_usage(prompt, **kwargs)
        return text


class GeminiAgent(BaseAgent):
    """Google Gemini エージェント（google-genai SDK 使用）"""

    def __init__(self, agent_id: str, name: str, model: str, api_key: str, **kwargs):
        super().__init__(agent_id, name, model, **kwargs)
        if genai is None:
            raise ImportError("Gemini を使用するには pip install google-genai が必要です")
        self._client = genai.Client(api_key=api_key)

    def _build_generate_config(self) -> Optional[Any]:
        """parameters から GenerateContentConfig を構築（genai 未導入時は None）"""
        if not self.parameters or genai_types is None:
            return None
        return genai_types.GenerateContentConfig(
            max_output_tokens=self.parameters.get("max_tokens", 2048),
            temperature=self.parameters.get("temperature", 0.7),
        )

    async def chat_with_usage(self, prompt: str, **kwargs) -> tuple[str, Dict[str, int]]:
        """
        Gemini APIを呼び出して応答とトークン使用量を取得
        
        Returns:
            (応答テキスト, トークン使用量辞書)
        """
        config = self._build_generate_config()
        response = await self._client.aio.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config,
        )
        text = response.text or ""
        usage_meta = getattr(response, "usage_metadata", None) or {}
        input_tokens = getattr(usage_meta, "prompt_token_count", 0) or 0
        output_tokens = getattr(usage_meta, "candidates_token_count", 0) or 0
        usage = {"input_tokens": input_tokens, "output_tokens": output_tokens}
        return text, usage

    async def chat(self, prompt: str, **kwargs) -> str:
        """Gemini APIを呼び出して応答を取得"""
        text, _ = await self.chat_with_usage(prompt, **kwargs)
        return text


def _get_api_key_from_env(agent_type: str) -> tuple[str, str]:
    """
    type に応じた環境変数からAPIキーを取得する。
    Returns:
        (api_key, error_hint) キーが空のときのエラーメッセージ用ヒント
    """
    agent_type = agent_type.lower()
    env_var = DEFAULT_API_KEY_ENV.get(agent_type)
    if not env_var:
        return "", f"サポートされていないエージェントタイプ: {agent_type}"
    api_key = (os.getenv(env_var) or "").strip()
    hint = f"環境変数 {env_var} を設定してください"
    return api_key, hint


class AgentManager:
    """AIエージェントの管理クラス"""
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
    
    def register_agent(self, agent_config: Dict[str, Any]) -> None:
        """エージェントを登録"""
        agent_id = agent_config['id']
        agent_type = agent_config['type'].lower()
        
        api_key, key_hint = _get_api_key_from_env(agent_type)
        if not api_key:
            if "サポートされていない" in key_hint:
                raise ValueError(key_hint)
            raise ValueError(f"エージェント '{agent_id}' のAPIキーが設定されていません（{key_hint}）")
        
        # エージェントタイプに応じてインスタンスを作成
        if agent_type == 'openai':
            agent = OpenAIAgent(
                agent_id=agent_id,
                name=agent_config.get('name', agent_id),
                model=agent_config.get('model', 'gpt-3.5-turbo'),
                api_key=api_key,
                parameters=agent_config.get('parameters', {})
            )
        elif agent_type == 'anthropic':
            agent = AnthropicAgent(
                agent_id=agent_id,
                name=agent_config.get('name', agent_id),
                model=agent_config.get('model', 'claude-3-haiku-20240307'),
                api_key=api_key,
                parameters=agent_config.get('parameters', {})
            )
        elif agent_type == 'gemini':
            agent = GeminiAgent(
                agent_id=agent_id,
                name=agent_config.get('name', agent_id),
                model=agent_config.get('model', 'gemini-2.5-flash'),
                api_key=api_key,
                parameters=agent_config.get('parameters', {})
            )
        else:
            raise ValueError(f"サポートされていないエージェントタイプ: {agent_type}")
        
        self.agents[agent_id] = agent
    
    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """エージェントを取得"""
        return self.agents.get(agent_id)
    
    def list_agents(self) -> Dict[str, BaseAgent]:
        """登録されているエージェントのリストを取得"""
        return self.agents.copy()
