from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import asyncio

from app.config import get_settings
from app.models import ChatRequest, ChatResponse, Game, SteamImportRequest, SteamImportResponse
from app.agents import get_graph, AgentState


# =============================================================================
# FastAPI App
# =============================================================================

app = FastAPI(
    title="Game Recommend API",
    description="LangGraphマルチエージェントによるゲームおすすめAPI",
    version="1.0.0",
)

# CORS設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Endpoints
# =============================================================================

@app.get("/")
async def root():
    """ヘルスチェック"""
    return {"status": "ok", "message": "Game Recommend API is running"}


@app.get("/health")
async def health_check():
    """詳細ヘルスチェック"""
    settings = get_settings()
    return {
        "status": "healthy",
        "openai_configured": bool(settings.openai_api_key),
        "serper_configured": bool(settings.serper_api_key),
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    チャットエンドポイント
    
    マルチエージェントシステムがユーザーのリクエストを処理し、
    ゲームをおすすめします。
    """
    import logging
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    logger.info(f"=== Chat Request ===")
    logger.info(f"Message: {request.message}")
    logger.info(f"Registered games count: {len(request.registered_games)}")
    for g in request.registered_games[:5]:  # 最大5件ログ
        logger.info(f"  - {g.name}: score={g.score}")
    
    try:
        # フロントエンドからの設定を取得（オプション）
        request_settings = None
        if request.api_keys:
            request_settings = {
                "llm_provider": request.api_keys.llm_provider,
                "openai_api_key": request.api_keys.openai_api_key,
                "sambanova_api_key": request.api_keys.sambanova_api_key,
                "serper_api_key": request.api_keys.serper_api_key,
            }
            provider = request.api_keys.llm_provider or "default"
            logger.info(f"Using settings from frontend request (provider: {provider})")
        
        # 会話履歴をLangChainメッセージに変換
        from langchain_core.messages import HumanMessage, AIMessage
        history_messages = []
        for msg in request.conversation_history:
            if msg.role == "user":
                history_messages.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                history_messages.append(AIMessage(content=msg.content))
        
        logger.info(f"Conversation history: {len(history_messages)} messages")
        
        # 初期状態を作成（registered_games, request_settings, 会話履歴をStateに直接含める）
        initial_state: AgentState = {
            "messages": history_messages,  # 会話履歴を含める
            "user_request": request.message,
            "registered_games": [g.model_dump() for g in request.registered_games],
            "discovered_games": [],
            "web_results": [],
            "user_analysis": {},
            "current_agent": "",
            "final_response": "",
            "recommended_games": [],
            "step_count": 0,
            "called_agents": [],
            "request_settings": request_settings,
        }
        
        # グラフ実行
        graph = get_graph()
        
        # 非同期実行
        result = await graph.ainvoke(
            initial_state,
            {"recursion_limit": 20}
        )
        
        # レスポンス生成
        # recommended_games を RecommendedGame 形式に変換
        from app.models.schemas import RecommendedGame
        games = [
            RecommendedGame(**g) for g in result.get("recommended_games", [])
        ]
        
        return ChatResponse(
            response=result.get("final_response", "おすすめを生成できませんでした。"),
            recommended_games=games
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"処理中にエラーが発生しました: {str(e)}"
        )


@app.post("/chat/simple")
async def chat_simple(request: ChatRequest):
    """
    シンプルチャットエンドポイント（デバッグ用）
    
    オーケストレーターをスキップして直接処理します。
    """
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage
    
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
    )
    
    # 登録ゲーム情報を整形
    games_info = "\n".join([
        f"- {g.name}: スコア {g.score}/100 {f'({g.review})' if g.review else ''}" if g.score is not None else f"- {g.name}: 未評価 {f'({g.review})' if g.review else ''}"
        for g in request.registered_games
    ]) or "なし"
    
    system_prompt = f"""あなたはゲームに詳しいアシスタントです。
ユーザーのプレイ履歴と好みに基づいて、Steamで購入できるゲームをおすすめしてください。

【ユーザーのプレイ済みゲームと評価】
{games_info}

以下のルールに従ってください：
1. ユーザーの好みや要望に合ったゲームを3〜5本提案
2. 各ゲームについて、なぜおすすめなのか簡潔に説明
3. プレイ済みゲームの評価傾向を考慮
4. Steamで購入可能なゲームのみを提案
5. 日本語で回答
"""
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=request.message),
    ]
    
    response = llm.invoke(messages)
    
    return ChatResponse(
        response=response.content,
        recommended_games=[]
    )


# =============================================================================
# Steam インポート
# =============================================================================

@app.post("/steam/import", response_model=SteamImportResponse)
async def import_steam_games(request: SteamImportRequest):
    """
    Steam から所有ゲームをインポート
    
    Steam Web API を使用して、指定されたユーザーの所有ゲームを取得します。
    min_playtime_minutes 以上プレイしたゲームのみを返します。
    """
    import logging
    import httpx
    
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    logger.info(f"=== Steam Import Request ===")
    logger.info(f"Steam ID: {request.steam_id}")
    logger.info(f"Min playtime: {request.min_playtime_minutes} minutes")
    
    settings = get_settings()
    
    # Steam API キーのチェック
    if not settings.steam_api_key:
        return SteamImportResponse(
            success=False,
            error="Steam API キーが設定されていません"
        )
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/",
                params={
                    "key": settings.steam_api_key,
                    "steamid": request.steam_id,
                    "include_appinfo": "true",
                    "include_played_free_games": "true",
                }
            )
            response.raise_for_status()
            data = response.json()
        
        games_data = data.get("response", {}).get("games", [])
        total_count = len(games_data)
        
        # OwnedGame オブジェクトに変換
        from app.models import OwnedGame
        all_games = [
            OwnedGame(
                appid=g.get("appid", 0),
                name=g.get("name", "Unknown"),
                playtime_forever=g.get("playtime_forever", 0),
                img_icon_url=g.get("img_icon_url", ""),
            )
            for g in games_data
        ]
        
        # プレイ時間でフィルタリング
        filtered_games = [
            g for g in all_games
            if g.playtime_forever >= request.min_playtime_minutes
        ]
        
        # プレイ時間の降順でソート
        filtered_games.sort(key=lambda g: g.playtime_forever, reverse=True)
        
        logger.info(f"Total games: {total_count}, Filtered: {len(filtered_games)}")
        
        return SteamImportResponse(
            success=True,
            games=filtered_games,
            total_count=total_count,
            filtered_count=len(filtered_games),
        )
        
    except httpx.HTTPStatusError as e:
        logger.error(f"Steam API HTTP error: {e}")
        return SteamImportResponse(
            success=False,
            error=f"Steam API エラー: {e.response.status_code}"
        )
    except Exception as e:
        logger.error(f"Steam import error: {e}")
        return SteamImportResponse(
            success=False,
            error=f"インポートエラー: {str(e)}"
        )


# =============================================================================
# Lambda Handler (AWS Lambda用)
# =============================================================================

# Mangumでラップ（Lambda用）
from mangum import Mangum
handler = Mangum(app, lifespan="off")

