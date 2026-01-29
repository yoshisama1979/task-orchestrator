"""
対話インターフェース
CLIとWeb UIの両方で使用可能な共通インターフェース
"""

import asyncio
from typing import Optional, List, Dict, Any
from datetime import datetime
from src.agent_manager import AgentManager


class ChatInterface:
    """AI対話インターフェース"""
    
    def __init__(self, agent_manager: AgentManager):
        self.agent_manager = agent_manager
        self.conversation_history: List[Dict[str, Any]] = []
        self.current_agent_id: Optional[str] = None
    
    def set_agent(self, agent_id: str) -> bool:
        """使用するエージェントを設定"""
        agent = self.agent_manager.get_agent(agent_id)
        if agent:
            self.current_agent_id = agent_id
            return True
        return False
    
    def get_available_agents(self) -> Dict[str, str]:
        """利用可能なエージェントのリストを取得"""
        agents = self.agent_manager.list_agents()
        return {agent_id: agent.name for agent_id, agent in agents.items()}
    
    async def send_message(self, message: str, agent_id: Optional[str] = None) -> str:
        """メッセージを送信してAIの応答を取得"""
        # エージェントの決定
        target_agent_id = agent_id or self.current_agent_id
        
        if not target_agent_id:
            available_agents = self.get_available_agents()
            if not available_agents:
                return "エラー: 利用可能なエージェントがありません。設定ファイルを確認してください。"
            # 最初のエージェントを使用
            target_agent_id = list(available_agents.keys())[0]
            self.current_agent_id = target_agent_id
        
        agent = self.agent_manager.get_agent(target_agent_id)
        if not agent:
            return f"エラー: エージェント '{target_agent_id}' が見つかりません。"
        
        # 会話履歴に追加
        self.conversation_history.append({
            'timestamp': datetime.now().isoformat(),
            'role': 'user',
            'agent_id': target_agent_id,
            'message': message
        })
        
        try:
            # AIにメッセージを送信
            response = await agent.chat(message)
            
            # 応答を会話履歴に追加
            self.conversation_history.append({
                'timestamp': datetime.now().isoformat(),
                'role': 'assistant',
                'agent_id': target_agent_id,
                'message': response
            })
            
            return response
        except Exception as e:
            error_msg = f"エラーが発生しました: {str(e)}"
            self.conversation_history.append({
                'timestamp': datetime.now().isoformat(),
                'role': 'error',
                'agent_id': target_agent_id,
                'message': error_msg
            })
            return error_msg
    
    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """会話履歴を取得"""
        return self.conversation_history.copy()
    
    def clear_history(self) -> None:
        """会話履歴をクリア"""
        self.conversation_history = []
