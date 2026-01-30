"""
タスクプランナー（設計者AI）
ユーザーのタスクを複数のサブタスクに分解する
"""

import json
import re
from typing import List, Dict, Any, Optional, Tuple
from src.agent_manager import BaseAgent
from src.cost_tracker import TokenUsage
from src.agent_caller_base import AgentCallerBase


class TaskPlanner(AgentCallerBase):
    """タスクを分解するプランナー"""
    
    def __init__(self, planner_agent: BaseAgent):
        self.planner_agent = planner_agent
    
    async def plan_tasks(self, user_task: str, num_executors: int = 3) -> Tuple[List[Dict[str, Any]], TokenUsage]:
        """
        ユーザーのタスクを複数のサブタスクに分解
        
        Args:
            user_task: ユーザーが指示したタスク
            num_executors: 使用可能な実行者AIの数
        
        Returns:
            サブタスクのリスト
        """
        planning_prompt = f"""あなたはタスクプランナーです。ユーザーから与えられたタスクを、{num_executors}個の実行者AIが協力して実行できるように、適切なサブタスクに分解してください。

ユーザーのタスク:
{user_task}

以下のJSON形式で、サブタスクのリストを返してください。各サブタスクは独立して実行可能で、明確な目的を持つ必要があります。

```json
{{
  "tasks": [
    {{
      "id": "task-1",
      "description": "サブタスクの詳細な説明",
      "priority": 1
    }},
    {{
      "id": "task-2",
      "description": "サブタスクの詳細な説明",
      "priority": 2
    }}
  ]
}}
```

重要:
- 各タスクは明確で実行可能なものにしてください
- priorityは実行順序を表します（1が最初）
- タスク間の依存関係がある場合は、descriptionに明記してください
- 上記のJSON形式のみを返し、説明文や追加のテキストは不要です
- 必ず{num_executors}個のタスクを作成してください
"""
        
        # エージェントを呼び出し（基底クラスで応答と使用量を取得）
        response, usage = await self._call_agent_with_usage(self.planner_agent, planning_prompt)
        
        # JSONを抽出
        tasks = self._parse_json_response(response)
        
        if not tasks:
            error_msg = (
                f"\n{'='*60}\n"
                f"エラー: プランナーがタスクを生成できませんでした\n"
                f"{'='*60}\n"
                f"プランナーの応答からJSON形式のタスクリストを抽出できませんでした。\n"
                f"\n応答内容（最初の500文字）:\n{response[:500]}\n"
                f"\n期待される形式:\n"
                f'```json\n{{"tasks": [{{"id": "task-1", "description": "...", "priority": 1}}]}}\n```\n'
                f"{'='*60}\n"
            )
            raise ValueError(error_msg)
        
        # タスク数の検証
        if len(tasks) != num_executors:
            print(f"警告: プランナーが{len(tasks)}個のタスクを生成しましたが、{num_executors}個の実行者が利用可能です。")
        
        return tasks, usage
    
    def _parse_json_response(self, response: str) -> List[Dict[str, Any]]:
        """AIの応答からJSONを抽出"""
        # コードブロック内のJSONを探す
        code_block_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response, re.DOTALL)
        if code_block_match:
            try:
                data = json.loads(code_block_match.group(1))
                if isinstance(data, dict) and 'tasks' in data:
                    return data['tasks']
                elif isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                pass
        
        # JSONブロックを探す（ネストされた括弧に対応）
        json_patterns = [
            r'\{[^{}]*"tasks"\s*:\s*\[.*?\]\s*\}',  # シンプルなパターン
            r'\{.*?"tasks"\s*:\s*\[.*?\].*?\}',  # より柔軟なパターン
        ]
        
        for pattern in json_patterns:
            json_match = re.search(pattern, response, re.DOTALL)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                    if isinstance(data, dict) and 'tasks' in data:
                        tasks = data['tasks']
                        if isinstance(tasks, list) and len(tasks) > 0:
                            return tasks
                except json.JSONDecodeError:
                    continue
        
        # 全体がJSONの場合
        try:
            data = json.loads(response.strip())
            if isinstance(data, dict) and 'tasks' in data:
                tasks = data['tasks']
                if isinstance(tasks, list) and len(tasks) > 0:
                    return tasks
            elif isinstance(data, list) and len(data) > 0:
                return data
        except json.JSONDecodeError:
            pass
        
        return []
    
