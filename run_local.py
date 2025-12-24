"""
ローカル開発サーバー
使い方: python run_local.py
"""
import uvicorn
import os
from dotenv import load_dotenv

# 環境変数を読み込み
load_dotenv()

if __name__ == "__main__":
    print("=" * 50)
    print("Game Recommend API - Local Development Server")
    print("=" * 50)
    print(f"LLM_PROVIDER: {os.getenv('LLM_PROVIDER', 'openai')}")
    print(f"OPENAI_API_KEY: {'SET' if os.getenv('OPENAI_API_KEY') else 'NOT SET'}")
    print(f"SAMBANOVA_API_KEY: {'SET' if os.getenv('SAMBANOVA_API_KEY') else 'NOT SET'}")
    print(f"SERPER_API_KEY: {'SET' if os.getenv('SERPER_API_KEY') else 'NOT SET'}")
    print(f"STEAM_API_KEY: {'SET' if os.getenv('STEAM_API_KEY') else 'NOT SET'}")
    print("-" * 50)
    print("URL: http://localhost:8000")
    print("Docs: http://localhost:8000/docs")
    print("=" * 50)
    
    uvicorn.run(
        "app.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # ファイル変更時に自動リロード
        log_level="info"
    )
