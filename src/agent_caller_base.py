"""
エージェント呼び出しの基底クラス
AIエージェントを呼び出し、応答とトークン使用量を取得する共通処理を提供
"""

from typing import Any, Tuple
from src.agent_manager import BaseAgent
from src.cost_tracker import TokenUsage


class AgentCallerBase:
    """
    エージェント呼び出しの基底クラス
    TaskPlanner, TaskExecutor が継承し、コスト追跡用の共通呼び出しを行う
    """
    
    async def _call_agent_with_usage(
        self,
        agent: BaseAgent,
        prompt: str,
        **kwargs
    ) -> Tuple[Any, TokenUsage]:
        """
        エージェントを呼び出し、応答とトークン使用量を取得する
        
        Args:
            agent: 呼び出すエージェント
            prompt: プロンプト
            **kwargs: エージェントに渡す追加引数
        
        Returns:
            (応答内容, トークン使用量)
        """
        response, usage_dict = await agent.chat_with_usage(prompt, **kwargs)
        usage = TokenUsage(
            input_tokens=usage_dict.get('input_tokens', 0),
            output_tokens=usage_dict.get('output_tokens', 0)
        )
        return response, usage
