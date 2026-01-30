# AIタスクオーケストレーター 仕様書

## 1. システム概要

AIタスクオーケストレーターは、複数のAIエージェントを協調させながら、複雑なタスクを段階的に実行するためのシステムです。YAMLファイルによる設定により、タスクの定義、AIエージェントの割り当て、実行順序、依存関係などを柔軟に管理できます。

### 3.6 コスト追跡
- トークン使用量（入力・出力）の記録
- 費用の計算（入力単価・出力単価による）
- 実行単位でのコストサマリー表示
- 使用履歴の保持とリセット

### 10.1 定数（`src/constants.py`）

| 定数名 | 説明 | デフォルト値 |
|--------|------|--------------|
| `DEFAULT_INPUT_COST_PER_MTOK` | 入力トークン単価（ドル/MTok） | 3.0 |
| `DEFAULT_OUTPUT_COST_PER_MTOK` | 出力トークン単価（ドル/MTok） | 15.0 |
| `SEPARATOR_LENGTH` | 区切り線の文字数 | 60 |

### 10.2 コスト追跡（`src/cost_tracker.py`）

- **TokenUsage**: トークン使用量を表すデータクラス
  - `input_tokens`, `output_tokens`, `total_tokens`
  - `from_dict(d)`: API応答の usage 辞書から `TokenUsage` を生成
  - `+` 演算子で使用量を合算可能

- **CostInfo**: 単価と費用計算
  - `calculate_cost(usage)`: トークン使用量から費用（ドル）を計算
  - `format_cost(cost)`: 費用の表示用フォーマット

- **CostTracker**: 実行単位でのコスト集計
  - `add_usage(agent_id, usage, task_id)`: 使用量を記録し、その回の費用を返す
  - `get_summary()`: 合計トークン数・総費用などのサマリー
  - `reset()`: 履歴のクリア

