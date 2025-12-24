import httpx
from typing import Optional
from langchain.tools import tool
from app.models import SteamGameInfo


STEAM_SEARCH_API = "https://store.steampowered.com/api/storesearch"
STEAM_FEATURED_API = "https://store.steampowered.com/api/featured"
STEAM_STORE_API_URL = "https://store.steampowered.com/api/appdetails"

# ブラウザ風のヘッダー
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8",
}


@tool
async def search_games_by_genre(genre: str) -> list[dict]:
    """
    ジャンル/キーワードでSteamゲームを検索します。
    
    Args:
        genre: 検索する. (例: "RPG", "Action", "Adventure", "Dark Souls", "Open World")
    
    Returns:
        ゲーム情報のリスト
    """
    async with httpx.AsyncClient(timeout=30.0, headers=HEADERS) as client:
        try:
            # Steam Store の検索 API を使用
            response = await client.get(
                STEAM_SEARCH_API,
                params={"term": genre, "l": "japanese", "cc": "JP"}
            )
            response.raise_for_status()
            data = response.json()
            
            games = []
            for item in data.get("items", [])[:15]:
                # 価格はセント単位なので100で割って円に変換
                price_cents = item.get("price", {}).get("final", 0) if item.get("price") else 0
                price_yen = price_cents // 100 if price_cents else 0
                games.append({
                    "appid": str(item.get("id", "")),
                    "name": item.get("name", ""),
                    "price": f"{price_yen:,}円" if price_yen > 0 else "無料",
                    "image_url": f"https://cdn.akamai.steamstatic.com/steam/apps/{item.get('id')}/header.jpg",
                })
            return games if games else [{"error": "ゲームが見つかりませんでした"}]
        except Exception as e:
            return [{"error": f"検索エラー: {str(e)}"}]


@tool
async def search_games_by_tag(tag: str) -> list[dict]:
    """
    タグ/キーワードでSteamゲームを検索します。
    
    Args:
        tag: 検索タグ（例: "Dark Fantasy", "Open World", "Multiplayer", "Roguelike"）
    
    Returns:
        ゲーム情報のリスト
    """
    # Steam Store 検索 API はジャンル検索と同じ
    return await search_games_by_genre.ainvoke({"genre": tag})


@tool
async def get_top_games(period: str = "2weeks") -> list[dict]:
    """
    人気/おすすめゲームを取得します。
    
    Args:
        period: 期間（"2weeks", "forever", "owned" - 現在は区別なし）
    
    Returns:
        人気ゲームのリスト
    """
    async with httpx.AsyncClient(timeout=30.0, headers=HEADERS) as client:
        try:
            # Steam Featured API を使用
            response = await client.get(
                STEAM_FEATURED_API,
                params={"l": "japanese", "cc": "JP"}
            )
            response.raise_for_status()
            data = response.json()
            
            games = []
            # Featured items から取得
            for item in data.get("featured_win", [])[:10]:
                price_cents = item.get("final_price", 0)
                price_yen = price_cents // 100 if price_cents else 0
                games.append({
                    "appid": str(item.get("id", "")),
                    "name": item.get("name", ""),
                    "price": f"{price_yen:,}円" if price_yen > 0 else "無料",
                    "image_url": item.get("header_image", f"https://cdn.akamai.steamstatic.com/steam/apps/{item.get('id')}/header.jpg"),
                })
            
            # Large capsules からも取得
            for item in data.get("large_capsules", [])[:10]:
                if not any(g["appid"] == str(item.get("id")) for g in games):
                    price_cents = item.get("final_price", 0)
                    price_yen = price_cents // 100 if price_cents else 0
                    games.append({
                        "appid": str(item.get("id", "")),
                        "name": item.get("name", ""),
                        "price": f"{price_yen:,}円" if price_yen > 0 else "無料",
                        "image_url": item.get("header_image", f"https://cdn.akamai.steamstatic.com/steam/apps/{item.get('id')}/header.jpg"),
                    })
            
            return games[:15] if games else [{"error": "ゲームが見つかりませんでした"}]
        except Exception as e:
            return [{"error": f"ランキング取得エラー: {str(e)}"}]


@tool
async def get_game_details(appid: str) -> dict:
    """
    特定のゲームの詳細情報を取得します。
    
    Args:
        appid: SteamアプリID
    
    Returns:
        ゲームの詳細情報
    """
    async with httpx.AsyncClient(timeout=30.0, headers=HEADERS) as client:
        try:
            response = await client.get(
                STEAM_STORE_API_URL,
                params={"appids": appid, "l": "japanese", "cc": "JP"}
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get(appid, {}).get("success"):
                game_data = data[appid]["data"]
                price_cents = game_data.get("price_overview", {}).get("final", 0) if game_data.get("price_overview") else 0
                price_yen = price_cents // 100 if price_cents else 0
                return {
                    "appid": appid,
                    "name": game_data.get("name", ""),
                    "developer": ", ".join(game_data.get("developers", [])),
                    "publisher": ", ".join(game_data.get("publishers", [])),
                    "genres": [g.get("description", "") for g in game_data.get("genres", [])],
                    "short_description": game_data.get("short_description", ""),
                    "header_image": game_data.get("header_image", f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/header.jpg"),
                    "price": f"{price_yen:,}円" if price_yen > 0 else "無料",
                }
            else:
                return {"error": f"ゲームが見つかりません: {appid}"}
        except Exception as e:
            return {"error": f"詳細取得エラー: {str(e)}"}


# ツールリスト
steam_tools = [
    search_games_by_genre,
    search_games_by_tag,
    get_top_games,
    get_game_details,
]
