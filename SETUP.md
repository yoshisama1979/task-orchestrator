# セットアップガイド

## Conda環境の作成とセットアップ

### 1. Conda環境の作成

```bash
# Python 3.11を使用してconda環境を作成
conda create -n task-orchestrator python=3.11 -y

# 環境をアクティベート
conda activate task-orchestrator
```

### 2. 依存パッケージのインストール

```bash
# プロジェクトディレクトリに移動
cd d:\xampp\htdocs\task-orchestrator

# 依存パッケージをインストール
pip install -r requirements.txt
```

### 3. 環境変数の設定

`.env.example`をコピーして`.env`ファイルを作成し、APIキーを設定：

```bash
# .env.exampleをコピーして.envを作成
copy .env.example .env
```
### 4. 設定ファイルの作成

```bash
# 設定ファイルの例をコピー
copy config.example.yaml config.yaml
```

