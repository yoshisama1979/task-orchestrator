"""
AIエージェント管理モジュール
複数のAIプロバイダー（OpenAI、Anthropic等）を統一的に扱う
"""

import os
from typing import Dict, Optional, Any
from abc import ABC, abstractmethod
import openai
from anthropic import Anthropic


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
    
    async def chat(self, prompt: str, **kwargs) -> str:
        """Anthropic APIを呼び出して応答を取得"""
        try:
            # パラメータをマージ
            params = {**self.parameters, **kwargs}
            
            # Anthropic APIのパラメータを構築
            api_params = {
                "model": self.model,
                "max_tokens": params.get('max_tokens', 1024),
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            }
            
            # temperatureパラメータが指定されている場合は追加
            if 'temperature' in params:
                api_params['temperature'] = params['temperature']
            
            response = self.client.messages.create(**api_params)
            
            # 応答テキストを取得
            if response.content and len(response.content) > 0:
                return response.content[0].text
            else:
                return "応答が空でした。"
        except Exception as e:
            error_msg = str(e)
            # エラーメッセージをより分かりやすく
            if "credit balance" in error_msg.lower() or "too low" in error_msg.lower():
                raise Exception(
                    "Anthropic APIのクレジット残高が不足しています。\n"
                    "Anthropic Console (https://console.anthropic.com/) でクレジットを追加してください。\n"
                    f"詳細: {error_msg}"
                )
            elif "api key" in error_msg.lower() or "authentication" in error_msg.lower():
                raise Exception(
                    "Anthropic APIキーが無効です。\n"
                    ".envファイルのANTHROPIC_API_KEYが正しく設定されているか確認してください。\n"
                    f"詳細: {error_msg}"
                )
            else:
                raise Exception(f"Anthropic API呼び出しエラー: {error_msg}")
    
    async def chat_with_usage(self, prompt: str, **kwargs) -> tuple[str, Dict[str, int]]:
        """
        Anthropic APIを呼び出して応答とトークン使用量を取得
        
        Returns:
            (応答テキスト, トークン使用量辞書)
        """
        try:
            # パラメータをマージ
            params = {**self.parameters, **kwargs}
            
            # Anthropic APIのパラメータを構築
            api_params = {
                "model": self.model,
                "max_tokens": params.get('max_tokens', 1024),
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            }
            
            # temperatureパラメータが指定されている場合は追加
            if 'temperature' in params:
                api_params['temperature'] = params['temperature']
            
            response = self.client.messages.create(**api_params)
            
            # トークン使用量を取得
            usage = {
                'input_tokens': response.usage.input_tokens,
                'output_tokens': response.usage.output_tokens
            }
            
            # 応答テキストを取得
            if response.content and len(response.content) > 0:
                return response.content[0].text, usage
            else:
                return "応答が空でした。", usage
        except Exception as e:
            error_msg = str(e)
            # エラーメッセージをより分かりやすく
            if "credit balance" in error_msg.lower() or "too low" in error_msg.lower():
                raise Exception(
                    "Anthropic APIのクレジット残高が不足しています。\n"
                    "Anthropic Console (https://console.anthropic.com/) でクレジットを追加してください。\n"
                    f"詳細: {error_msg}"
                )
            elif "api key" in error_msg.lower() or "authentication" in error_msg.lower():
                raise Exception(
                    "Anthropic APIキーが無効です。\n"
                    ".envファイルのANTHROPIC_API_KEYが正しく設定されているか確認してください。\n"
                    f"詳細: {error_msg}"
                )
            else:
                raise Exception(f"Anthropic API呼び出しエラー: {error_msg}")


class AgentManager:
    """AIエージェントの管理クラス"""
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
    
    def register_agent(self, agent_config: Dict[str, Any]) -> None:
        """エージェントを登録"""
        agent_id = agent_config['id']
        agent_type = agent_config['type'].lower()
        
        # 環境変数からAPIキーを取得
        api_key_env = agent_config.get('api_key', '').replace('${', '').replace('}', '')
        api_key = os.getenv(api_key_env) or agent_config.get('api_key', '')
        
        if not api_key:
            raise ValueError(f"エージェント '{agent_id}' のAPIキーが設定されていません")
        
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
        else:
            raise ValueError(f"サポートされていないエージェントタイプ: {agent_type}")
        
        self.agents[agent_id] = agent
    
    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """エージェントを取得"""
        return self.agents.get(agent_id)
    
    def list_agents(self) -> Dict[str, BaseAgent]:
        """登録されているエージェントのリストを取得"""
        return self.agents.copy()
