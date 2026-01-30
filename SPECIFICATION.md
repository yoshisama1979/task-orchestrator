# AIタスクオーケストレーター 仕様書

## システム概要

AIタスクオーケストレーターは、複数のAIエージェントを協調させながら、複雑なタスクを段階的に実行するためのシステムです。YAMLファイルによる設定により、タスクの定義、AIエージェントの割り当て、実行順序、依存関係などを柔軟に管理できます。


### コスト追跡
- トークン使用量（入力・出力）の記録
- 費用の計算（入力単価・出力単価による）
- 実行単位でのコストサマリー表示
- 使用履歴の保持とリセット


```yaml
# config.yaml
version: "1.0"
name: "プロジェクト名"
description: "プロジェクトの説明"

# AIエージェントの定義
agents:
  - id: "agent-1"
    name: "OpenAI GPT-4"
    type: "openai"
    api_key: "${OPENAI_API_KEY}"
    model: "gpt-4"
    parameters:
      temperature: 0.7
      max_tokens: 2000
  
  - id: "agent-2"
    name: "Claude"
    type: "anthropic"
    api_key: "${ANTHROPIC_API_KEY}"
    model: "claude-3-opus"
    parameters:
      temperature: 0.5
  
  - id: "agent-3"
    name: "Gemini"
    type: "gemini"
    api_key: "${GOOGLE_API_KEY}"
    model: "gemini-1.5-flash"
    parameters:
      temperature: 0.7
      max_tokens: 2048

# タスクの定義
tasks:
  - id: "task-1"
    name: "データ収集"
    description: "必要なデータを収集する"
    agent_id: "agent-1"
    prompt: |
      以下の情報を収集してください：
      {{context}}
    inputs:
      context: "初期コンテキスト"
    outputs:
      - name: "collected_data"
        type: "string"
    
  - id: "task-2"
    name: "データ分析"
    description: "収集したデータを分析する"
    agent_id: "agent-2"
    depends_on:
      - "task-1"
    prompt: |
      以下のデータを分析してください：
      {{task-1.collected_data}}
    outputs:
      - name: "analysis_result"
        type: "string"
    
  - id: "task-3"
    name: "レポート生成"
    description: "分析結果を基にレポートを生成"
    agent_id: "agent-1"
    depends_on:
      - "task-2"
    prompt: |
      分析結果を基にレポートを作成してください：
      {{task-2.analysis_result}}
    outputs:
      - name: "report"
        type: "string"
```

### 詳細な設定項目

#### エージェント設定
- `id`: エージェントの一意識別子
- `name`: エージェントの表示名
- `type`: AIプロバイダーの種類（`openai`, `anthropic`, `gemini`）
- `api_key`: APIキー（環境変数参照可。例: `${GOOGLE_API_KEY}`）
- `model`: 使用するモデル名
- `parameters`: モデル固有のパラメータ（temperature, max_tokens 等）
- `rate_limit`: レート制限設定（オプション）

**Gemini の設定例**

```yaml
  - id: "gemini-agent"
    name: "Gemini"
    type: "gemini"
    api_key: "${GOOGLE_API_KEY}"
    model: "gemini-1.5-flash"
    parameters:
      temperature: 0.7
      max_tokens: 2048
```
| 定数名 | 説明 | デフォルト値 |
|--------|------|--------------|
| `DEFAULT_INPUT_COST_PER_MTOK` | 入力トークン単価（ドル/MTok） | 3.0 |
| `DEFAULT_OUTPUT_COST_PER_MTOK` | 出力トークン単価（ドル/MTok） | 15.0 |
| `SEPARATOR_LENGTH` | 区切り線の文字数 | 60 |

### コスト追跡（`src/cost_tracker.py`）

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

