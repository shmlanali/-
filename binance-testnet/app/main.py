import asyncio
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from .config import settings
from .binance_client import BinanceSpotTestnet, BinanceError
from .risk import RiskGuard
from .strategy import crossover

api = BinanceSpotTestnet(settings.binance_api_key, settings.binance_api_secret)
guard = RiskGuard(settings.daily_loss_limit_pct, settings.risk_per_trade_pct,
                  settings.max_exposure_pct, settings.max_trade_notional_usdt)
state = {"running": False, "last_signal": None, "last_order": None, "last_error": None}
task = None

def quantity_step(symbol):
    info = api.exchange_info(symbol)
    filters = info["symbols"][0]["filters"]
    lot = next((f for f in filters if f["filterType"] == "LOT_SIZE"), None)
    return float(lot["stepSize"]) if lot else 0.0

def rounded_quantity(qty, step):
    if step <= 0: return 0.0
    return int(qty / step) * step

async def trading_loop():
    while state["running"]:
        try:
            if not settings.bot_enabled:
                state["running"] = False
                state["last_error"] = "BOT_ENABLED=false; stopped safely"
                break
            candles = api.klines(settings.symbol, max(settings.slow_ma + 2, 100))
            closes = [float(c[4]) for c in candles[:-1]]  # exclude unfinished candle
            signal = crossover(closes, settings.fast_ma, settings.slow_ma)
            state["last_signal"] = signal
            if signal:
                account = api.account()
                balances = {b["asset"]: float(b["free"]) + float(b["locked"]) for b in account["balances"]}
                price = api.ticker(settings.symbol)
                base = settings.symbol.removesuffix("USDT")
                usdt = balances.get("USDT", 0.0)
                base_qty = balances.get(base, 0.0)
                exposure = base_qty * price
                # Mark this quote/base pair to market; converting USDT into the base
                # asset must not be mistaken for a trading loss.
                equity = usdt + exposure
                step = quantity_step(settings.symbol)
                if signal == "BUY":
                    notional = min(settings.max_trade_notional_usdt, usdt, equity * settings.risk_per_trade_pct / 100)
                    ok, reason = guard.check(equity, notional, exposure)
                    qty = rounded_quantity(notional / price, step) if ok else 0.0
                    if ok and qty > 0:
                        order = api.order(settings.symbol, "BUY", f"{qty:.12f}".rstrip("0").rstrip("."), "shm" + uuid.uuid4().hex[:24])
                        state["last_order"] = {"side": "BUY", "order": order}
                    else:
                        state["last_order"] = {"side": "BUY", "blocked": reason if not ok else "Quantity below exchange step"}
                elif signal == "SELL" and base_qty > 0:
                    qty = rounded_quantity(base_qty, step)
                    if qty > 0:
                        order = api.order(settings.symbol, "SELL", f"{qty:.12f}".rstrip("0").rstrip("."), "shm" + uuid.uuid4().hex[:24])
                        state["last_order"] = {"side": "SELL", "order": order}
        except Exception as exc:
            state["last_error"] = str(exc)[:400]
        await asyncio.sleep(max(15, settings.interval_seconds))

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    state["running"] = False
    if task: task.cancel()

app = FastAPI(title="SHAMLAN Binance Spot Testnet", version="0.1.0", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok", "exchange": "Binance Spot Testnet", "credentials_ready": settings.credentials_ready}

@app.get("/config")
def config():
    return {
        "exchange": "Binance Spot Testnet", "symbol": settings.symbol,
        "trading_enabled": settings.bot_enabled,
        "risk_limits": {
            "daily_loss_stop_pct": settings.daily_loss_limit_pct,
            "per_entry_budget_pct": settings.risk_per_trade_pct,
            "max_exposure_pct": settings.max_exposure_pct,
            "max_order_usdt": settings.max_trade_notional_usdt
        }
    }

@app.get("/account")
def account():
    try: return api.account()
    except BinanceError as exc: raise HTTPException(400, str(exc))

@app.get("/bot/status")
def status():
    return state

@app.post("/bot/start")
async def start():
    global task
    if not settings.bot_enabled:
        raise HTTPException(403, "Trading is disabled. Set BOT_ENABLED=true in Codespaces Secrets/environment only after testing.")
    if not settings.credentials_ready:
        raise HTTPException(400, "Add Binance Spot Testnet API key and secret as Codespaces Secrets.")
    if state["running"]: return {"status": "already_running"}
    try:
        api.ping()
        api.account()
    except BinanceError as exc:
        raise HTTPException(400, str(exc))
    state["running"], state["last_error"] = True, None
    task = asyncio.create_task(trading_loop())
    return {"status": "started", "exchange": "Binance Spot Testnet"}

@app.post("/bot/stop")
async def stop():
    state["running"] = False
    return {"status": "stopping"}
