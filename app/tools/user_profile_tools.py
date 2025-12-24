"""
ユーザープロファイル分析ユーティリティ

グローバル変数を使用せず、Stateから直接データを渡す設計。
スレッドセーフな実装。
"""

from app.models import Game


def get_user_played_games(registered_games: list[dict]) -> list[dict]:
    """
    ユーザーがプレイ済みとして登録したゲームの一覧を取得します。
    
    Args:
        registered_games: 登録ゲームのリスト（dict形式）
    
    Returns:
        登録済みゲームのリスト（スコア、レビュー付き）
    """
    return [
        {
            "name": g.get("name", ""),
            "steam_app_id": g.get("steam_app_id", ""),
            "score": g.get("score"),
            "review": g.get("review", ""),
        }
        for g in registered_games
    ]


def get_user_high_rated_games(registered_games: list[dict], min_score: int = 70) -> list[dict]:
    """
    ユーザーが高評価をつけたゲームを取得します。
    
    Args:
        registered_games: 登録ゲームのリスト（dict形式）
        min_score: 最低スコア（デフォルト70以上）
    
    Returns:
        高評価ゲームのリスト
    """
    return [
        {
            "name": g.get("name", ""),
            "steam_app_id": g.get("steam_app_id", ""),
            "score": g.get("score"),
            "review": g.get("review", ""),
        }
        for g in registered_games
        if g.get("score") is not None and g.get("score") >= min_score
    ]


def get_user_low_rated_games(registered_games: list[dict], max_score: int = 50) -> list[dict]:
    """
    ユーザーが低評価をつけたゲームを取得します（避けるべきゲームの傾向把握用）。
    
    Args:
        registered_games: 登録ゲームのリスト（dict形式）
        max_score: 最高スコア（デフォルト50以下）
    
    Returns:
        低評価ゲームのリスト
    """
    return [
        {
            "name": g.get("name", ""),
            "steam_app_id": g.get("steam_app_id", ""),
            "score": g.get("score"),
            "review": g.get("review", ""),
        }
        for g in registered_games
        if g.get("score") is not None and g.get("score") <= max_score
    ]


def analyze_user_preferences(registered_games: list[dict]) -> dict:
    """
    ユーザーの好みを分析します。
    
    Args:
        registered_games: 登録ゲームのリスト（dict形式）
    
    Returns:
        好みの分析結果
    """
    if not registered_games:
        return {"message": "登録ゲームがありません"}
    
    # スコアがあるゲームのみで計算
    scored_games = [g for g in registered_games if g.get("score") is not None]
    total_games = len(registered_games)
    scored_count = len(scored_games)
    
    avg_score = sum(g.get("score", 0) for g in scored_games) / scored_count if scored_count > 0 else 0
    
    high_rated = [g for g in scored_games if g.get("score", 0) >= 70]
    low_rated = [g for g in scored_games if g.get("score", 0) <= 50]
    
    return {
        "total_games": total_games,
        "scored_games": scored_count,
        "unscored_games": total_games - scored_count,
        "average_score": round(avg_score, 1),
        "high_rated_count": len(high_rated),
        "low_rated_count": len(low_rated),
        "high_rated_games": [
            {"name": g.get("name", ""), "score": g.get("score"), "review": g.get("review", "")} 
            for g in high_rated
        ],
        "low_rated_games": [
            {"name": g.get("name", ""), "score": g.get("score"), "review": g.get("review", "")} 
            for g in low_rated
        ],
    }


# エクスポート用（後方互換性のため空のリスト、実際にはノード内で直接関数を呼び出す）
user_profile_tools = []
