"""
CLI対話インターフェース
ターミナルでAIと対話するためのシンプルなCLI
"""

import asyncio
import sys
from src.config_loader import ConfigLoader
from src.agent_manager import AgentManager
from src.chat_interface import ChatInterface
from src.task_orchestrator import TaskOrchestrator


def print_banner():
    """バナーを表示"""
    print("=" * 60)
    print("  AIタスクオーケストレーター - 対話モード")
    print("=" * 60)
    print()


def print_help():
    """ヘルプを表示"""
    print("\nコマンド:")
    print("  /help         - このヘルプを表示")
    print("  /agents        - 利用可能なエージェントを表示")
    print("  /switch <id>   - 使用するエージェントを切り替え")
    print("  /orchestrate   - オーケストレーションモード（タスクを分解して実行）")
    print("  /clear         - 会話履歴をクリア")
    print("  /history       - 会話履歴を表示")
    print("  /exit          - 終了")
    print()


async def main():
    """メイン関数"""
    print_banner()
    
    # 設定ファイルの読み込み
    try:
        config_loader = ConfigLoader("config.yaml")
        config = config_loader.load()
        print(f"✓ 設定ファイルを読み込みました: {config.get('name', '未設定')}\n")
    except FileNotFoundError:
        print("エラー: config.yamlが見つかりません。")
        print("config.example.yamlを参考に設定ファイルを作成してください。\n")
        sys.exit(1)
    except Exception as e:
        print(f"エラー: 設定ファイルの読み込みに失敗しました: {str(e)}\n")
        sys.exit(1)
    
    # エージェントマネージャーの初期化
    agent_manager = AgentManager()
    
    try:
        # エージェントの登録
        agents_config = config_loader.get_agents()
        for agent_config in agents_config:
            agent_manager.register_agent(agent_config)
            print(f"✓ エージェントを登録しました: {agent_config.get('name', agent_config['id'])}")
        
        if not agent_manager.list_agents():
            print("\n警告: 登録されたエージェントがありません。")
            sys.exit(1)
        
        print()
    except Exception as e:
        print(f"エラー: エージェントの登録に失敗しました: {str(e)}\n")
        sys.exit(1)
    
    # チャットインターフェースの初期化
    chat = ChatInterface(agent_manager)
    
    # タスクオーケストレーターの初期化（プランナーとエグゼキューターが存在する場合）
    orchestrator = None
    try:
        planner_id = "planner"
        executor_ids = ["executor-1", "executor-2", "executor-3"]
        
        # プランナーとエグゼキューターが存在するか確認
        if (agent_manager.get_agent(planner_id) and 
            all(agent_manager.get_agent(eid) for eid in executor_ids)):
            orchestrator = TaskOrchestrator(agent_manager, planner_id, executor_ids)
            print("✓ タスクオーケストレーターを初期化しました\n")
    except Exception as e:
        print(f"⚠ オーケストレーターの初期化をスキップ: {str(e)}\n")
    
    # デフォルトエージェントの設定（コスト効率の良いHaikuを優先）
    available_agents = chat.get_available_agents()
    if available_agents:
        # 優先順位: Haiku > Sonnet > その他
        default_agent_id = None
        priority_agents = ['claude-haiku', 'claude-3-5-haiku', 'haiku', 'claude-sonnet', 'claude-sonnet-4']
        
        for priority_id in priority_agents:
            if priority_id in available_agents:
                default_agent_id = priority_id
                break
        
        # 優先エージェントが見つからない場合は最初のエージェントを使用
        if not default_agent_id:
            default_agent_id = list(available_agents.keys())[0]
        
        chat.set_agent(default_agent_id)
        print(f"使用中のエージェント: {available_agents[default_agent_id]}\n")
    
    print("メッセージを入力してください（/help でヘルプを表示）\n")
    
    # 対話ループ
    while True:
        try:
            # ユーザー入力
            user_input = input("あなた: ").strip()
            
            if not user_input:
                continue
            
            # コマンドの処理
            if user_input.startswith('/'):
                command = user_input.split()[0]
                
                if command == '/exit':
                    print("\n終了します。")
                    break
                
                elif command == '/help':
                    print_help()
                
                elif command == '/agents':
                    print("\n利用可能なエージェント:")
                    for agent_id, agent_name in available_agents.items():
                        marker = " ← 現在" if agent_id == chat.current_agent_id else ""
                        print(f"  [{agent_id}] {agent_name}{marker}")
                    print()
                
                elif command == '/switch':
                    if len(user_input.split()) < 2:
                        print("エラー: エージェントIDを指定してください。例: /switch agent-1\n")
                    else:
                        agent_id = user_input.split()[1]
                        if chat.set_agent(agent_id):
                            agent_name = available_agents.get(agent_id, agent_id)
                            print(f"\n✓ エージェントを切り替えました: {agent_name}\n")
                        else:
                            print(f"エラー: エージェント '{agent_id}' が見つかりません。\n")
                
                elif command == '/orchestrate':
                    if not orchestrator:
                        print("\nエラー: オーケストレーターが初期化されていません。")
                        print("config.yamlでプランナー（planner）と実行者（executor-1, executor-2, executor-3）を設定してください。\n")
                    else:
                        print("\n" + "=" * 60)
                        print("オーケストレーションモード")
                        print("=" * 60)
                        print("\nタスクを入力してください（複数のエージェントが協力して実行します）")
                        print("終了するには 'exit' と入力してください\n")
                        
                        while True:
                            task_input = input("タスク: ").strip()
                            if not task_input:
                                continue
                            if task_input.lower() == 'exit':
                                print("\nオーケストレーションモードを終了します。\n")
                                break
                            
                            try:
                                summary = await orchestrator.execute(task_input)
                                
                                print("\n" + "=" * 60)
                                print("実行結果サマリー")
                                print("=" * 60)
                                print(f"タスク: {summary['user_task']}")
                                print(f"サブタスク数: {summary['total_tasks']}")
                                print(f"完了: {summary['completed']}, 失敗: {summary['failed']}")
                                print(f"実行時間: {summary['duration_seconds']:.2f}秒")
                                
                                # コスト情報を表示
                                if 'cost' in summary:
                                    cost_info = summary['cost']
                                    print(f"\nコスト情報:")
                                    print(f"  入力トークン: {cost_info['total_input_tokens']:,}")
                                    print(f"  出力トークン: {cost_info['total_output_tokens']:,}")
                                    print(f"  合計トークン: {cost_info['total_tokens']:,}")
                                    print(f"  総費用: {cost_info['formatted_cost']}")
                                
                                print("\n統合結果:")
                                print("-" * 60)
                                print(summary['combined_result'])
                                print("=" * 60 + "\n")
                            except Exception as e:
                                print(f"\nエラー: {str(e)}\n")
                
                elif command == '/clear':
                    chat.clear_history()
                    print("\n✓ 会話履歴をクリアしました。\n")
                
                elif command == '/history':
                    history = chat.get_conversation_history()
                    if not history:
                        print("\n会話履歴はありません。\n")
                    else:
                        print("\n会話履歴:")
                        for entry in history:
                            role = "あなた" if entry['role'] == 'user' else "AI"
                            print(f"  [{entry['timestamp']}] {role}: {entry['message'][:100]}...")
                        print()
                
                else:
                    print(f"不明なコマンド: {command} (/help でヘルプを表示)\n")
                
                continue
            
            # AIにメッセージを送信
            print("\n考え中...")
            response = await chat.send_message(user_input)
            print(f"\nAI: {response}\n")
        
        except KeyboardInterrupt:
            print("\n\n終了します。")
            break
        except Exception as e:
            print(f"\nエラーが発生しました: {str(e)}\n")


if __name__ == "__main__":
    asyncio.run(main())
