"""
設定ファイル（YAML）の読み込みと検証
"""

import os
import yaml
from typing import Dict, Any, List
from pathlib import Path
from dotenv import load_dotenv


class ConfigLoader:
    """設定ファイルの読み込みクラス"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = {}
        
        # 環境変数を読み込み
        load_dotenv()
    
    def load(self) -> Dict[str, Any]:
        """設定ファイルを読み込む"""
        if not self.config_path.exists():
            raise FileNotFoundError(f"設定ファイルが見つかりません: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)
        
        # 設定の検証
        self._validate()
        
        return self.config
    
    def _validate(self) -> None:
        """設定ファイルの検証"""
        if not isinstance(self.config, dict):
            raise ValueError("設定ファイルの形式が正しくありません")
        
        # 必須フィールドのチェック
        if 'agents' not in self.config:
            raise ValueError("'agents'セクションが見つかりません")
        
        if not isinstance(self.config['agents'], list):
            raise ValueError("'agents'はリストである必要があります")
        
        # エージェントの検証
        for agent in self.config['agents']:
            required_fields = ['id', 'type', 'model']
            for field in required_fields:
                if field not in agent:
                    raise ValueError(f"エージェント設定に必須フィールド '{field}' がありません")
    
    def get_agents(self) -> List[Dict[str, Any]]:
        """エージェント設定を取得"""
        return self.config.get('agents', [])
    
    def get_tasks(self) -> List[Dict[str, Any]]:
        """タスク設定を取得"""
        return self.config.get('tasks', [])
