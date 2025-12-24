from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class Game(BaseModel):
    """登録済みゲーム"""
    id: int
    steam_app_id: str
    name: str
    score: Optional[int] = None  # 0-100, null = 未評価
    review: str = ""
    image_url: str = ""
    registered_at: Optional[datetime] = None


class SteamGameInfo(BaseModel):
    """Steamゲーム情報"""
    appid: str
    name: str
    developer: str = ""
    publisher: str = ""
    genres: list[str] = []
    tags: dict[str, int] = {}  # tag: vote_count
    score_rank: Optional[int] = None
    owners: str = ""
    price: Optional[int] = None  # cents
    image_url: str = ""


class WebSearchResult(BaseModel):
    """Web検索結果"""
    title: str
    link: str
    snippet: str


class ApiKeys(BaseModel):
    """フロントエンドから送信される設定（オプション）"""
    llm_provider: Optional[str] = None  # "openai" or "sambanova"
    openai_api_key: Optional[str] = None
    sambanova_api_key: Optional[str] = None
    serper_api_key: Optional[str] = None


class ChatMessage(BaseModel):
    """会話履歴の1メッセージ"""
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    """チャットリクエスト"""
    message: str
    registered_games: list[Game] = []
    api_keys: Optional[ApiKeys] = None  # フロントエンドからのAPIキー（オプション）
    conversation_history: list[ChatMessage] = []  # 過去の会話履歴


class RecommendedGame(BaseModel):
    """おすすめゲーム情報"""
    name: str
    appid: str
    image_url: str = ""
    store_url: str = ""
    reason: str = ""  # おすすめ理由


class ChatResponse(BaseModel):
    """チャットレスポンス"""
    response: str
    recommended_games: list[RecommendedGame] = []


# =============================================================================
# Steam インポート用モデル
# =============================================================================

class OwnedGame(BaseModel):
    """Steamの所有ゲーム"""
    appid: int
    name: str
    playtime_forever: int  # 総プレイ時間（分）
    img_icon_url: str = ""
    
    @property
    def image_url(self) -> str:
        return f"https://cdn.akamai.steamstatic.com/steam/apps/{self.appid}/header.jpg"


class SteamImportRequest(BaseModel):
    """Steamインポートリクエスト"""
    steam_id: str
    min_playtime_minutes: int = 60  # デフォルト: 1時間以上プレイしたゲーム


class SteamImportResponse(BaseModel):
    """Steamインポートレスポンス"""
    success: bool
    games: list[OwnedGame] = []
    total_count: int = 0
    filtered_count: int = 0  # min_playtime以上のゲーム数
    error: Optional[str] = None


