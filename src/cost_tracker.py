"""
コスト追跡モジュール
トークン使用量と費用を計算・追跡する
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime

from src.constants import DEFAULT_INPUT_COST_PER_MTOK, DEFAULT_OUTPUT_COST_PER_MTOK


@dataclass
class TokenUsage:
    """トークン使用量"""
    input_tokens: int = 0
    output_tokens: int = 0
    
    @classmethod
    def from_dict(cls, d: Dict[str, int]) -> "TokenUsage":
        """API応答の usage 辞書から TokenUsage を生成"""
        if not d:
            return cls()
        return cls(
            input_tokens=d.get("input_tokens", 0),
            output_tokens=d.get("output_tokens", 0),
        )
    
    @property
    def total_tokens(self) -> int:
        """合計トークン数"""
        return self.input_tokens + self.output_tokens
    
    def __add__(self, other: 'TokenUsage') -> 'TokenUsage':
        """トークン使用量を合計"""
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens
        )


@dataclass
class CostInfo:
    """費用情報"""
    input_cost_per_mtok: float = DEFAULT_INPUT_COST_PER_MTOK
    output_cost_per_mtok: float = DEFAULT_OUTPUT_COST_PER_MTOK
    
    def calculate_cost(self, usage: TokenUsage) -> float:
        """
        費用を計算
        
        Args:
            usage: トークン使用量
        
        Returns:
            費用（ドル）
        """
        input_cost = (usage.input_tokens / 1_000_000) * self.input_cost_per_mtok
        output_cost = (usage.output_tokens / 1_000_000) * self.output_cost_per_mtok
        return input_cost + output_cost
    
    def format_cost(self, cost: float) -> str:
        """費用をフォーマット"""
        if cost < 0.01:
            return f"${cost * 1000:.3f} (ミリドル)"
        elif cost < 1:
            return f"${cost:.3f}"
        else:
            return f"${cost:.2f}"


class CostTracker:
    """コスト追跡クラス"""
    
    def __init__(
        self,
        input_cost_per_mtok: float = DEFAULT_INPUT_COST_PER_MTOK,
        output_cost_per_mtok: float = DEFAULT_OUTPUT_COST_PER_MTOK,
    ):
        """
        初期化
        
        Args:
            input_cost_per_mtok: 入力トークンの費用（ドル/MTok）
            output_cost_per_mtok: 出力トークンの費用（ドル/MTok）
        """
        self.cost_info = CostInfo(input_cost_per_mtok, output_cost_per_mtok)
        self.total_usage = TokenUsage()
        self.usage_history: list[Dict[str, Any]] = []
    
    def add_usage(
        self,
        agent_id: str,
        usage: TokenUsage,
        task_id: Optional[str] = None,
    ) -> float:
        """
        トークン使用量を追加
        
        Args:
            agent_id: エージェントID
            usage: トークン使用量
            task_id: タスクID（オプション）
        
        Returns:
            追加された費用（ドル）
        """
        self.total_usage += usage
        cost = self.cost_info.calculate_cost(usage)
        
        self.usage_history.append({
            'timestamp': datetime.now().isoformat(),
            'agent_id': agent_id,
            'task_id': task_id,
            'input_tokens': usage.input_tokens,
            'output_tokens': usage.output_tokens,
            'total_tokens': usage.total_tokens,
            'cost': cost
        })
        
        return cost
    
    def get_total_cost(self) -> float:
        """合計費用を取得"""
        return self.cost_info.calculate_cost(self.total_usage)
    
    def get_summary(self) -> Dict[str, Any]:
        """サマリーを取得"""
        return {
            'total_input_tokens': self.total_usage.input_tokens,
            'total_output_tokens': self.total_usage.output_tokens,
            'total_tokens': self.total_usage.total_tokens,
            'total_cost': self.get_total_cost(),
            'formatted_cost': self.cost_info.format_cost(self.get_total_cost()),
            'usage_count': len(self.usage_history)
        }
    
    def reset(self) -> None:
        """リセット"""
        self.total_usage = TokenUsage()
        self.usage_history = []
