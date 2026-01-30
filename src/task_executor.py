"""
タスクエグゼキューター（実行者AI）
各サブタスクを実行する
"""

from typing import Dict, Any, Optional
from src.agent_manager import BaseAgent
from src.cost_tracker import TokenUsage
from src.agent_caller_base import AgentCallerBase


class TaskExecutor(AgentCallerBase):
    """タスクを実行するエグゼキューター"""
    
    def __init__(self, executor_id: str, executor_agent: BaseAgent):
        self.executor_id = executor_id
        self.executor_agent = executor_agent
    
    async def execute_task(self, task: Dict[str, Any], context: Optional[str] = None) -> Dict[str, Any]:
        """
        タスクを実行
        
        Args:
            task: 実行するタスク（id, description, priorityを含む）
            context: 追加のコンテキスト情報
        
        Returns:
            実行結果（task_id, result, statusを含む）
        """
        task_id = task.get('id', 'unknown')
        task_description = task.get('description', '')
        
        # 実行用プロンプト
        execution_prompt = f"""あなたはタスクエグゼキューターです。以下のタスクを実行してください。

タスクID: {task_id}
タスク説明: {task_description}
"""
        
        if context:
            execution_prompt += f"\n追加コンテキスト:\n{context}\n"
        
        execution_prompt += "\nタスクを完了し、結果を報告してください。"
        
        try:
            # エージェントを呼び出し（基底クラスで応答と使用量を取得）
            result, usage = await self._call_agent_with_usage(self.executor_agent, execution_prompt)
            
            return {
                "task_id": task_id,
                "executor_id": self.executor_id,
                "status": "completed",
                "result": result,
                "task_description": task_description,
                "usage": usage
            }
        
        except Exception as e:
            return {
                "task_id": task_id,
                "executor_id": self.executor_id,
                "status": "failed",
                "result": f"エラー: {str(e)}",
                "task_description": task_description,
                "usage": TokenUsage()  # エラー時は使用量0
            }
