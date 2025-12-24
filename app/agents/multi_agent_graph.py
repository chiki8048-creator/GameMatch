from typing import Annotated, TypedDict, Literal, Optional
from langchain_openai import ChatOpenAI
from langchain_sambanova import ChatSambaNova
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from app.config import get_settings, RequestSettings
from app.tools import steam_tools, web_search_tools
from app.models import Game


# =============================================================================
# State定義
# =============================================================================

class AgentState(TypedDict):
    """マルチエージェントの共有状態"""
    messages: Annotated[list[BaseMessage], add_messages]
    user_request: str
    registered_games: list[dict]
    discovered_games: list[dict]
    web_results: list[dict]
    user_analysis: dict
    current_agent: str
    final_response: str
    recommended_games: list[dict]  # おすすめゲームリスト
    step_count: int  # ステップカウンター
    called_agents: list[str]  # 呼び出し済みエージェント
    request_settings: Optional[dict]  # リクエストスコープの設定情報


# =============================================================================
# Agent定義
# =============================================================================

def create_llm(request_settings: Optional[dict] = None):
    """
    LLMインスタンス作成
    
    Args:
        request_settings: リクエストスコープの設定（オプション）
    
    Returns:
        ChatOpenAI or ChatSambaNova インスタンス
    """
    import logging
    logger = logging.getLogger()
    
    settings = get_settings()
    
    # リクエストスコープの設定を優先
    if request_settings:
        provider = request_settings.get("llm_provider") or settings.llm_provider
    else:
        provider = settings.llm_provider
    
    logger.info(f"Creating LLM with provider: {provider}")
    
    if provider == "sambanova":
        # SambaNova Cloud
        if request_settings:
            api_key = request_settings.get("sambanova_api_key") or settings.sambanova_api_key
        else:
            api_key = settings.sambanova_api_key
        
        model = settings.sambanova_model
        logger.info(f"Using SambaNova model: {model}")
        
        return ChatSambaNova(
            model=model,
            sambanova_api_key=api_key,
            temperature=0.7,
        )
    else:
        # OpenAI (デフォルト)
        if request_settings:
            api_key = request_settings.get("openai_api_key") or settings.openai_api_key
        else:
            api_key = settings.openai_api_key
        
        model = settings.openai_model
        logger.info(f"Using OpenAI model: {model}")
        
        return ChatOpenAI(
            model=model,
            api_key=api_key,
            temperature=0.7,
        )


# Orchestrator Agent
ORCHESTRATOR_SYSTEM_PROMPT = """あなたはゲームおすすめシステムのオーケストレーターです。
ユーザーのリクエストと現在の状態を分析し、最適なサブエージェントに作業を委任します。

利用可能なサブエージェント:
1. game_discovery - Steamからゲームを検索（ジャンル、タグ、ランキング）
2. review_search - Webでゲームを検索（人気タイトル、評判、レビューが分かる）
3. user_profile - ユーザーのプレイ履歴と好みを分析
4. recommendation - 最終的なおすすめを生成

【調査の進め方】
- 発見ゲーム数が少ない → game_discovery
- レビューや好みが同じゲームなどのWeb上の情報が足りない → review_search
- 十分な情報が集まったら recommendation

【判断基準の目安】
- 発見ゲーム10件以上、Webレビュー結果2件以上 → 十分
- それ未満 → もう少し調査を続ける

回答は必ず以下のJSON形式で返してください:
{"next_agent": "エージェント名", "reason": "理由"}
"""


# Game Discovery Agent
GAME_DISCOVERY_SYSTEM_PROMPT = """あなたはSteamゲーム検索の専門家です。
ユーザーのリクエストに基づいて、適切なツールを使ってゲームを検索してください。

利用可能なツール:
- search_games_by_genre: ジャンル別検索（RPG, Action, Adventure等）
- search_games_by_tag: タグ別検索（Dark Fantasy, Open World等）
- get_top_games: 人気ランキング取得
- get_game_details: 特定ゲームの詳細取得

【検索戦略】
- ジャンルとタグ両方で検索すると幅広い候補が見つかる
- 異なるキーワードで複数回検索してOK
- 人気ランキングも参考になる
"""


# Review Search Agent
REVIEW_AGENT_SYSTEM_PROMPT = """あなたはゲームレビュー検索の専門家です。
発見されたゲームや、ユーザーが興味を持つゲームについてWeb検索でレビューや評判を調査してください。

利用可能なツール:
- search_game_reviews: 特定ゲームのレビュー検索
- search_similar_games: 類似ゲーム検索
- search_game_recommendations: 条件指定でおすすめ検索

【検索戦略】
- 「ゲーム名 レビュー」で評判を調査
- 「ジャンル おすすめ」で人気タイトルを発見
- 異なる観点で複数回検索してOK
"""


# User Profile Agent
USER_PROFILE_SYSTEM_PROMPT = """あなたはユーザー分析の専門家です。
ユーザーが登録したプレイ済みゲームとその評価から、好みの傾向を分析してください。

利用可能なツール:
- get_user_played_games: 全登録ゲーム取得
- get_user_high_rated_games: 高評価ゲーム取得
- get_user_low_rated_games: 低評価ゲーム取得
- analyze_user_preferences: 好み分析

ユーザーがどんなゲームを好み、どんなゲームを避けるべきかを分析してください。
"""


# Recommendation Agent
RECOMMENDATION_SYSTEM_PROMPT = """あなたはゲームおすすめの専門家です。
これまでに収集された情報を総合して、ユーザーに最適なゲームをおすすめしてください。

考慮すべき点:
1. ユーザーの元々のリクエスト
2. ユーザーの好み分析結果（高評価/低評価ゲームの傾向）
3. 発見されたゲームの情報
4. Webで見つかったレビューや評判

【回答スタイル】
- 自然な会話形式で回答してください
- おすすめは数本程度に絞り、適切に紹介してください
- なぜおすすめなのかを一言で説明してください
- 日本語で丁寧に回答してください

【重要】
- 情報が少なくても、持っている情報でベストな回答をしてください
- 完璧な情報が無くてもOK、ユーザーが詳細を求めたら追加で調べます
- **URLやリンクは絶対に含めないでください**（ゲームへのリンクは自動で別途表示されます）
- 「ゲームページはこちら」「詳細はこちら」などのリンク誘導も不要です
"""


# =============================================================================
# Node関数 (非同期版)
# =============================================================================

async def orchestrator_node(state: AgentState) -> AgentState:
    """オーケストレーターノード: 次のエージェントを決定"""
    import logging
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    llm = create_llm(state.get("request_settings"))
    
    step_count = state.get("step_count", 0) + 1
    logger.info(f"=== Orchestrator Step {step_count} ===")
    
    # ステップ上限チェック（8ステップ超えたら強制的にrecommendationへ）
    if step_count > 8:
        logger.info("Step limit reached, forcing recommendation")
        return {
            **state,
            "current_agent": "recommendation",
            "step_count": step_count,
        }
    
    # 呼び出し済みエージェントを取得
    called_agents = state.get('called_agents', [])
    
    # 現在の状態を要約
    context = f"""
ユーザーリクエスト: {state['user_request']}
登録ゲーム数: {len(state.get('registered_games', []))}
発見済みゲーム数: {len(state.get('discovered_games', []))}
Web検索結果数: {len(state.get('web_results', []))}
ユーザー分析完了: {'はい' if state.get('user_analysis') else 'いいえ'}
呼び出し済みエージェント: {called_agents}
現在のステップ: {step_count}/8
"""
    
    messages = [
        SystemMessage(content=ORCHESTRATOR_SYSTEM_PROMPT),
        HumanMessage(content=context),
    ]
    
    response = await llm.ainvoke(messages)
    logger.info(f"Orchestrator LLM response: {response.content[:200]}")
    
    # レスポンスからnext_agentを抽出
    import json
    import re
    try:
        # JSON部分を抽出
        match = re.search(r'\{.*\}', response.content, re.DOTALL)
        if match:
            result = json.loads(match.group())
            next_agent = result.get("next_agent", "recommendation")
        else:
            next_agent = "recommendation"
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        # パースできない場合はrecommendationへ
        logger.warning(f"JSON parse failed: {e}")
        next_agent = "recommendation"
    
    logger.info(f"Orchestrator decision: {next_agent}")
    
    return {
        **state,
        "current_agent": next_agent,
        "step_count": step_count,
        "messages": state["messages"] + [response],
    }


async def game_discovery_node(state: AgentState) -> AgentState:
    """ゲーム発見ノード"""
    import logging
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    logger.info("=== game_discovery_node START ===")
    
    llm = create_llm(state.get("request_settings"))
    llm_with_tools = llm.bind_tools(steam_tools)
    
    # ユーザー分析結果があれば含める
    user_analysis = state.get("user_analysis", {})
    user_games = state.get("registered_games", [])
    
    # ユーザーの好みを抽出（ゲーム名から推測できるジャンルなど）
    user_context = ""
    if user_games:
        game_names = [g.get("name", "") for g in user_games[:10]]
        user_context = f"\nユーザーのプレイ済みゲーム例: {', '.join(game_names)}"
    
    if user_analysis:
        user_context += f"\nユーザー分析: {user_analysis}"
    
    messages = [
        SystemMessage(content=GAME_DISCOVERY_SYSTEM_PROMPT),
        HumanMessage(content=f"ユーザーリクエスト: {state['user_request']}{user_context}\n\n適切なゲームを検索してください。ユーザーの好みに合うジャンルやタグで検索してください。"),
    ]
    
    # ツール呼び出しループ（最大2回に削減）
    discovered = list(state.get("discovered_games", []))
    for i in range(2):  # 最大2回のツール呼び出し
        logger.info(f"Loop iteration {i+1}")
        response = await llm_with_tools.ainvoke(messages)
        messages.append(response)
        
        logger.info(f"Response tool_calls: {response.tool_calls}")
        
        if not response.tool_calls:
            logger.info("No tool calls, breaking loop")
            break
            
        # ツール実行 (非同期)
        tool_node = ToolNode(steam_tools)
        tool_result = await tool_node.ainvoke({"messages": messages})
        
        logger.info(f"Tool result keys: {tool_result.keys() if tool_result else 'None'}")
        
        if tool_result.get("messages"):
            for msg in tool_result["messages"]:
                messages.append(msg)
                # ツールの結果を取得（ToolMessage の content）
                content = getattr(msg, "content", None)
                logger.info(f"Tool message content type: {type(content)}, length: {len(str(content)) if content else 0}")
                
                if content:
                    try:
                        import json
                        games = json.loads(content) if isinstance(content, str) else content
                        logger.info(f"Parsed games count: {len(games) if isinstance(games, list) else 'not a list'}")
                        
                        if isinstance(games, list):
                            # 有効なゲームのみ追加（error キーがないもの）
                            for game in games:
                                if isinstance(game, dict) and "appid" in game and "error" not in game:
                                    discovered.append(game)
                    except Exception as e:
                        logger.error(f"Game parse error: {e}")
    
    logger.info(f"=== game_discovery_node END - Discovered: {len(discovered)} games ===")
    
    return {
        **state,
        "discovered_games": discovered[:10],  # 最大10件に制限
        "messages": state["messages"] + messages,
        "called_agents": list(state.get("called_agents", [])) + ["game_discovery"],
    }


async def review_search_node(state: AgentState) -> AgentState:
    """レビュー検索ノード"""
    llm = create_llm(state.get("request_settings"))
    llm_with_tools = llm.bind_tools(web_search_tools)
    
    # 検索対象を決定
    target_games = state.get("discovered_games", [])[:3]  # 最大3ゲームのみ
    game_names = [g.get("name", "") for g in target_games if isinstance(g, dict)]
    
    # ユーザー情報も含める（discovered_gamesがない場合のフォールバック）
    user_games = state.get("registered_games", [])
    user_game_names = [g.get("name", "") for g in user_games[:5]]
    
    search_context = ""
    if game_names:
        search_context = f"発見済みゲーム: {', '.join(game_names)}"
    else:
        search_context = f"ユーザーのプレイ済みゲーム: {', '.join(user_game_names)}"
    
    messages = [
        SystemMessage(content=REVIEW_AGENT_SYSTEM_PROMPT),
        HumanMessage(content=f"ユーザーリクエスト: {state['user_request']}\n{search_context}\n\nレビューや類似ゲームを検索してください。"),
    ]
    
    # ツール呼び出しループ（最大2回）
    web_results = list(state.get("web_results", []))
    for _ in range(2):
        response = await llm_with_tools.ainvoke(messages)
        messages.append(response)
        
        if not response.tool_calls:
            break
            
        tool_node = ToolNode(web_search_tools)
        tool_result = await tool_node.ainvoke({"messages": messages})
        
        if tool_result.get("messages"):
            for msg in tool_result["messages"]:
                messages.append(msg)
                if hasattr(msg, "content"):
                    try:
                        import json
                        results = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
                        if isinstance(results, list):
                            web_results.extend(results)
                    except (json.JSONDecodeError, TypeError):
                        pass
    
    return {
        **state,
        "web_results": web_results[:5],  # 最大5件に制限
        "messages": state["messages"] + messages,
        "called_agents": list(state.get("called_agents", [])) + ["review_search"],
    }


async def user_profile_node(state: AgentState) -> AgentState:
    """ユーザープロファイル分析ノード（Stateから直接データを取得）"""
    import logging
    from app.tools.user_profile_tools import (
        analyze_user_preferences,
        get_user_high_rated_games,
        get_user_low_rated_games,
    )
    
    logger = logging.getLogger(__name__)
    logger.info("=== user_profile_node START ===")
    
    # Stateから直接registered_gamesを取得（スレッドセーフ）
    registered_games = state.get("registered_games", [])
    
    # 分析を実行
    user_analysis = analyze_user_preferences(registered_games)
    high_rated = get_user_high_rated_games(registered_games)
    low_rated = get_user_low_rated_games(registered_games)
    
    # 分析結果を統合
    user_analysis["high_rated_details"] = high_rated
    user_analysis["low_rated_details"] = low_rated
    
    logger.info(f"=== user_profile_node END - Analysis: {user_analysis.get('total_games', 0)} games ===")
    
    return {
        **state,
        "user_analysis": user_analysis,
        "called_agents": list(state.get("called_agents", [])) + ["user_profile"],
    }




async def recommendation_node(state: AgentState) -> AgentState:
    """最終おすすめ生成ノード"""
    llm = create_llm(state.get("request_settings"))
    
    # 収集情報を整理
    context = f"""
## ユーザーリクエスト
{state['user_request']}

## ユーザー分析
{state.get('user_analysis', '分析なし')}

## 発見されたゲーム
{state.get('discovered_games', [])[:10]}

## Web検索結果
{state.get('web_results', [])[:5]}

## 登録済みゲーム（除外対象）
{[g.get('name') for g in state.get('registered_games', [])]}
"""
    
    messages = [
        SystemMessage(content=RECOMMENDATION_SYSTEM_PROMPT),
        HumanMessage(content=context),
    ]
    
    response = await llm.ainvoke(messages)
    
    return {
        **state,
        "final_response": response.content,
        "messages": state["messages"] + [response],
    }


async def link_resolver_node(state: AgentState) -> AgentState:
    """回答内のゲーム名を抽出し、Steamリンクを付与するノード"""
    import logging
    import re
    import httpx
    
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    logger.info("=== link_resolver_node START ===")
    
    final_response = state.get("final_response", "")
    if not final_response:
        return state
    
    # LLMでゲーム名を抽出
    llm = create_llm(state.get("request_settings"))
    extract_prompt = """以下の文章から、おすすめされているゲームのタイトル名を抽出してください。
日本語タイトルの場合は英語タイトルも推測してください。

出力形式（JSON配列）:
["Game Title 1", "Game Title 2", "Game Title 3"]

文章:
"""
    
    extract_response = await llm.ainvoke([
        SystemMessage(content="ゲームタイトルを抽出する専門家です。JSON配列形式で出力してください。"),
        HumanMessage(content=extract_prompt + final_response)
    ])
    
    # ゲーム名を抽出
    game_names = []
    try:
        import json
        # JSON部分を抽出
        content = extract_response.content
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            game_names = json.loads(match.group())
        logger.info(f"Extracted game names: {game_names}")
    except Exception as e:
        logger.error(f"Game name extraction error: {e}")
    
    # Steam検索でゲームを探す
    recommended_games = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    
    async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
        for game_name in game_names[:5]:  # 最大5件
            try:
                response = await client.get(
                    "https://store.steampowered.com/api/storesearch",
                    params={"term": game_name, "l": "japanese", "cc": "JP"}
                )
                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])
                    if items:
                        item = items[0]  # 最初の結果を使用
                        appid = str(item.get("id", ""))
                        recommended_games.append({
                            "name": item.get("name", game_name),
                            "appid": appid,
                            "image_url": f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/header.jpg",
                            "store_url": f"https://store.steampowered.com/app/{appid}",
                            "reason": "",
                        })
                        logger.info(f"Found: {game_name} -> {item.get('name')} (appid: {appid})")
            except Exception as e:
                logger.error(f"Steam search error for {game_name}: {e}")
    
    logger.info(f"=== link_resolver_node END - {len(recommended_games)} games linked ===")
    
    return {
        **state,
        "recommended_games": recommended_games,
    }


# =============================================================================
# ルーティング関数
# =============================================================================

def route_from_orchestrator(state: AgentState) -> Literal["game_discovery", "review_search", "user_profile", "recommendation"]:
    """オーケストレーターからのルーティング"""
    next_agent = state.get("current_agent", "recommendation")
    
    if next_agent == "game_discovery":
        return "game_discovery"
    elif next_agent == "review_search":
        return "review_search"
    elif next_agent == "user_profile":
        return "user_profile"
    else:
        return "recommendation"


def should_continue(state: AgentState) -> Literal["orchestrator", "end"]:
    """続行判定"""
    if state.get("final_response"):
        return "end"
    return "orchestrator"


# =============================================================================
# グラフ構築
# =============================================================================

def create_multi_agent_graph():
    """マルチエージェントグラフを作成"""
    
    workflow = StateGraph(AgentState)
    
    # ノード追加
    workflow.add_node("orchestrator", orchestrator_node)
    workflow.add_node("game_discovery", game_discovery_node)
    workflow.add_node("review_search", review_search_node)
    workflow.add_node("user_profile", user_profile_node)
    workflow.add_node("recommendation", recommendation_node)
    workflow.add_node("link_resolver", link_resolver_node)  # 新規追加
    
    # エッジ追加
    workflow.add_edge(START, "orchestrator")
    
    # オーケストレーターからの分岐
    workflow.add_conditional_edges(
        "orchestrator",
        route_from_orchestrator,
        {
            "game_discovery": "game_discovery",
            "review_search": "review_search",
            "user_profile": "user_profile",
            "recommendation": "recommendation",
        }
    )
    
    # 各エージェントからオーケストレーターに戻る or 終了
    workflow.add_conditional_edges("game_discovery", should_continue, {"orchestrator": "orchestrator", "end": END})
    workflow.add_conditional_edges("review_search", should_continue, {"orchestrator": "orchestrator", "end": END})
    workflow.add_conditional_edges("user_profile", should_continue, {"orchestrator": "orchestrator", "end": END})
    
    # recommendation → link_resolver → END
    workflow.add_edge("recommendation", "link_resolver")
    workflow.add_edge("link_resolver", END)
    
    return workflow.compile()


# グローバルインスタンス
_graph = None

def get_graph():
    """グラフのシングルトンインスタンスを取得"""
    global _graph
    if _graph is None:
        _graph = create_multi_agent_graph()
    return _graph
