"""
タスクオーケストレーター
設計者AIと複数の実行者AIを協調させてタスクを実行
"""

import asyncio
from typing import List, Dict, Any
from datetime import datetime

from src.agent_manager import AgentManager
from src.task_planner import TaskPlanner
from src.task_executor import TaskExecutor
from src.cost_tracker import CostTracker, TokenUsage
from src.constants import (
    DEFAULT_INPUT_COST_PER_MTOK,
    DEFAULT_OUTPUT_COST_PER_MTOK,
    SEPARATOR_LENGTH,
)


class TaskOrchestrator:
    """タスクオーケストレーター"""
    
    def __init__(self, agent_manager: AgentManager, planner_agent_id: str, executor_agent_ids: List[str]):
        """
        初期化
        
        Args:
            agent_manager: エージェントマネージャー
            planner_agent_id: プランナーエージェントのID
            executor_agent_ids: 実行者エージェントのIDリスト
        """
        self.agent_manager = agent_manager
        
        # プランナーエージェントの取得
        planner_agent = agent_manager.get_agent(planner_agent_id)
        if not planner_agent:
            raise ValueError(f"プランナーエージェント '{planner_agent_id}' が見つかりません")
        self.planner = TaskPlanner(planner_agent)
        
        # 実行者エージェントの取得
        self.executors: List[TaskExecutor] = []
        for executor_id in executor_agent_ids:
            executor_agent = agent_manager.get_agent(executor_id)
            if not executor_agent:
                raise ValueError(f"実行者エージェント '{executor_id}' が見つかりません")
            self.executors.append(TaskExecutor(executor_id, executor_agent))
        
        if not self.executors:
            raise ValueError("実行者エージェントが設定されていません")
        
        self.execution_history: List[Dict[str, Any]] = []
        self.cost_tracker = CostTracker(
            input_cost_per_mtok=DEFAULT_INPUT_COST_PER_MTOK,
            output_cost_per_mtok=DEFAULT_OUTPUT_COST_PER_MTOK,
        )
        self._sep = "=" * SEPARATOR_LENGTH
    
    async def execute(self, user_task: str) -> Dict[str, Any]:
        """
        ユーザーのタスクを実行
        
        Args:
            user_task: ユーザーが指示したタスク
        
        Returns:
            実行結果のサマリー
        """
        start_time = datetime.now()
        
        # 1. タスクの計画
        print(f"\n{self._sep}")
        print("[プランナー] タスクを分解中...")
        print(self._sep)
        
        try:
            tasks, planner_usage = await self.planner.plan_tasks(user_task, len(self.executors))
            
            if not tasks:
                raise ValueError("プランナーがタスクを生成できませんでした")
            
            # プランナーのコストを記録
            planner_cost = self.cost_tracker.add_usage("planner", planner_usage)
            print(f"\n[プランナー] ✓ {len(tasks)}個のサブタスクを作成しました")
            print(f"  [コスト] 入力: {planner_usage.input_tokens:,}トークン, 出力: {planner_usage.output_tokens:,}トークン")
            print(f"  [費用] {self.cost_tracker.cost_info.format_cost(planner_cost)}\n")
            
            for i, task in enumerate(tasks, 1):
                task_id = task.get('id', f'task-{i}')
                description = task.get('description', '説明なし')
                priority = task.get('priority', i)
                print(f"  {i}. [{task_id}] (優先度: {priority})")
                print(f"     {description[:80]}{'...' if len(description) > 80 else ''}")
        except Exception as e:
            print(f"\n[エラー] タスク計画に失敗しました: {str(e)}")
            raise
        
        # 2. タスクの実行（並列）
        print(f"\n{self._sep}")
        print(f"[実行者] {len(self.executors)}個のエージェントでタスクを実行中...")
        print(f"{self._sep}\n")
        
        try:
            task_results = await self._execute_tasks_parallel(tasks)
        except Exception as e:
            print(f"\n[エラー] タスク実行に失敗しました: {str(e)}")
            raise
        
        # 3. 結果の統合
        print(f"\n{self._sep}")
        print("[統合] 結果を統合中...")
        print(self._sep)
        
        summary = self._create_summary(user_task, tasks, task_results, start_time)
        
        # 実行履歴に追加
        self.execution_history.append({
            'timestamp': start_time.isoformat(),
            'user_task': user_task,
            'tasks': tasks,
            'results': task_results,
            'summary': summary
        })
        
        return summary
    
    async def _execute_tasks_parallel(self, tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """タスクを並列実行"""
        # 優先順位でソート
        sorted_tasks = sorted(tasks, key=lambda x: x.get('priority', 999))
        
        # 各実行者にタスクを割り当て
        results = []
        
        # 並列実行（各実行者が1つのタスクを担当）
        async def execute_with_executor(task: Dict[str, Any], executor: TaskExecutor):
            task_id = task.get('id', 'unknown')
            task_desc = task.get('description', '')[:50]
            print(f"  [{executor.executor_id}] タスク '{task_id}' を実行中...")
            print(f"      → {task_desc}{'...' if len(task.get('description', '')) > 50 else ''}")
            
            try:
                result = await executor.execute_task(task)
                status_icon = "✓" if result['status'] == 'completed' else "✗"
                status_text = "完了" if result['status'] == 'completed' else "失敗"
                
                # トークン使用量とコストを記録
                usage = result.get('usage', TokenUsage())
                executor_cost = self.cost_tracker.add_usage(result['executor_id'], usage, task_id)
                
                print(f"  [{executor.executor_id}] {status_icon} タスク '{task_id}' {status_text}")
                if usage.total_tokens > 0:
                    print(f"      [コスト] {usage.input_tokens:,}+{usage.output_tokens:,}トークン = {self.cost_tracker.cost_info.format_cost(executor_cost)}")
                
                return result
            except Exception as e:
                print(f"  [{executor.executor_id}] ✗ タスク '{task_id}' エラー: {str(e)}")
                return {
                    "task_id": task_id,
                    "executor_id": executor.executor_id,
                    "status": "failed",
                    "result": f"実行エラー: {str(e)}",
                    "task_description": task.get('description', ''),
                    "usage": TokenUsage(),
                }
        
        # タスクと実行者をマッチング（ラウンドロビン）
        execution_tasks = []
        for i, task in enumerate(sorted_tasks):
            executor = self.executors[i % len(self.executors)]
            execution_tasks.append(execute_with_executor(task, executor))
        
        # 並列実行
        results = await asyncio.gather(*execution_tasks)
        
        return results
    
    def _create_summary(self, user_task: str, tasks: List[Dict[str, Any]], 
                       results: List[Dict[str, Any]], start_time: datetime) -> Dict[str, Any]:
        """実行結果のサマリーを作成"""
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        completed = sum(1 for r in results if r['status'] == 'completed')
        failed = sum(1 for r in results if r['status'] == 'failed')
        
        # 結果を統合
        combined_result = "\n\n".join([
            f"【{r['task_id']}】\n{r['result']}"
            for r in results
        ])
        
        # コストサマリーを取得
        cost_summary = self.cost_tracker.get_summary()
        
        return {
            "user_task": user_task,
            "total_tasks": len(tasks),
            "completed": completed,
            "failed": failed,
            "duration_seconds": duration,
            "results": results,
            "combined_result": combined_result,
            "cost": {
                "total_input_tokens": cost_summary['total_input_tokens'],
                "total_output_tokens": cost_summary['total_output_tokens'],
                "total_tokens": cost_summary['total_tokens'],
                "total_cost": cost_summary['total_cost'],
                "formatted_cost": cost_summary['formatted_cost']
            }
        }
    
    def get_execution_history(self) -> List[Dict[str, Any]]:
        """実行履歴を取得"""
        return self.execution_history.copy()
    
    def get_cost_summary(self) -> Dict[str, Any]:
        """コストサマリーを取得"""
        return self.cost_tracker.get_summary()
    
    def reset_cost_tracker(self) -> None:
        """コストトラッカーをリセット"""
        self.cost_tracker.reset()
