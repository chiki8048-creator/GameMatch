from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional, Literal
from dataclasses import dataclass


class Settings(BaseSettings):
    """アプリケーション設定"""
    
    # LLMプロバイダー設定 ("openai" or "sambanova")
    llm_provider: Literal["openai", "sambanova"] = "openai"
    
    # OpenAI設定
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    
    # SambaNova Cloud設定
    sambanova_api_key: str = ""
    sambanova_model: str = "Llama-3.3-Swallow-70B-Instruct-v0.4"
    
    # その他のAPIキー
    serper_api_key: str = ""
    steam_api_key: str = ""
    
    # AWS設定（Lambda用）
    aws_region: str = "ap-northeast-1"
    
    # アプリ設定
    debug: bool = False
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # 未定義の環境変数を無視


@lru_cache()
def get_settings() -> Settings:
    """設定のシングルトンインスタンスを取得"""
    return Settings()


@dataclass
class RequestSettings:
    """リクエストスコープの設定（フロントエンドからの設定をオーバーライド）"""
    llm_provider: str
    openai_api_key: str
    openai_model: str
    sambanova_api_key: str
    sambanova_model: str
    serper_api_key: str


def get_request_settings(
    llm_provider: Optional[str] = None,
    openai_api_key: Optional[str] = None,
    sambanova_api_key: Optional[str] = None,
    serper_api_key: Optional[str] = None,
) -> RequestSettings:
    """
    リクエストごとの設定を取得。
    フロントエンドから設定が提供された場合はそれを優先使用。
    """
    base_settings = get_settings()
    
    return RequestSettings(
        llm_provider=llm_provider or base_settings.llm_provider,
        openai_api_key=openai_api_key or base_settings.openai_api_key,
        openai_model=base_settings.openai_model,
        sambanova_api_key=sambanova_api_key or base_settings.sambanova_api_key,
        sambanova_model=base_settings.sambanova_model,
        serper_api_key=serper_api_key or base_settings.serper_api_key,
    )


