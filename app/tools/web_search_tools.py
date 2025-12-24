import httpx
from langchain.tools import tool
from app.config import get_settings


SERPER_API_URL = "https://google.serper.dev/search"


@tool
async def search_game_reviews(game_name: str) -> list[dict]:
    """
    ゲームのレビューや評判をWeb検索します。
    
    Args:
        game_name: ゲーム名
    
    Returns:
        検索結果のリスト
    """
    settings = get_settings()
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                SERPER_API_URL,
                headers={"X-API-KEY": settings.serper_api_key},
                json={
                    "q": f"{game_name} レビュー 評価",
                    "num": 5,
                    "gl": "jp",
                    "hl": "ja",
                }
            )
            response.raise_for_status()
            data = response.json()
            
            results = []
            for item in data.get("organic", [])[:5]:
                results.append({
                    "title": item.get("title", ""),
                    "link": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                })
            return results
        except Exception as e:
            return [{"error": f"レビュー検索エラー: {str(e)}"}]


@tool
async def search_similar_games(game_name: str) -> list[dict]:
    """
    指定したゲームに似たゲームをWeb検索します。
    
    Args:
        game_name: 基準となるゲーム名
    
    Returns:
        検索結果のリスト
    """
    settings = get_settings()
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                SERPER_API_URL,
                headers={"X-API-KEY": settings.serper_api_key},
                json={
                    "q": f"{game_name} みたいなゲーム おすすめ Steam",
                    "num": 5,
                    "gl": "jp",
                    "hl": "ja",
                }
            )
            response.raise_for_status()
            data = response.json()
            
            results = []
            for item in data.get("organic", [])[:5]:
                results.append({
                    "title": item.get("title", ""),
                    "link": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                })
            return results
        except Exception as e:
            return [{"error": f"類似ゲーム検索エラー: {str(e)}"}]


@tool
async def search_game_recommendations(query: str) -> list[dict]:
    """
    特定の条件でゲームをWeb検索します。
    
    Args:
        query: 検索クエリ（例: "協力プレイ RPG Steam おすすめ"）
    
    Returns:
        検索結果のリスト
    """
    settings = get_settings()
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                SERPER_API_URL,
                headers={"X-API-KEY": settings.serper_api_key},
                json={
                    "q": f"{query} Steam おすすめ",
                    "num": 8,
                    "gl": "jp",
                    "hl": "ja",
                }
            )
            response.raise_for_status()
            data = response.json()
            
            results = []
            for item in data.get("organic", [])[:8]:
                results.append({
                    "title": item.get("title", ""),
                    "link": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                })
            return results
        except Exception as e:
            return [{"error": f"おすすめ検索エラー: {str(e)}"}]


# ツールリスト
web_search_tools = [
    search_game_reviews,
    search_similar_games,
    search_game_recommendations,
]
