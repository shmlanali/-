from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    binance_api_key: str = ""
    binance_api_secret: str = ""
    bot_enabled: bool = False
    symbol: str = "BTCUSDT"
    interval_seconds: int = 60
    fast_ma: int = 9
    slow_ma: int = 21
    daily_loss_limit_pct: float = 1.0
    risk_per_trade_pct: float = 0.25
    max_exposure_pct: float = 10.0
    max_trade_notional_usdt: float = 25.0

    @property
    def credentials_ready(self):
        return bool(self.binance_api_key and self.binance_api_secret)

settings = Settings()
