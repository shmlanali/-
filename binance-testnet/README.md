# SHAMLAN Binance Spot Testnet

This isolated service lives under `binance-testnet/` on branch `binance-testnet`; it does not overwrite the existing SHAMLAN AI files.

## Safety
- Fixed Binance Spot Testnet endpoint only: https://testnet.binance.vision
- Spot only. No margin, futures, leverage, withdrawals, or transfers.
- Trading disabled by default. Keep BOT_ENABLED=false during initial connection checks.
- Initial guardrails: 1% daily loss stop, 0.25% per-entry budget, 10% exposure cap, 25 USDT hard order cap.
- Never commit API credentials. Add BINANCE_API_KEY and BINANCE_API_SECRET as Codespaces Secrets.

## Codespaces
Create a Codespace on this branch. In its terminal:
```bash
cd binance-testnet
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
```
Forward port 8080. Verify GET /health, then GET /account with Testnet credentials. BOT_ENABLED remains false until you deliberately enable it in the Codespace environment and restart.

## Endpoints
GET /health, GET /config, GET /account, GET /bot/status, POST /bot/start, POST /bot/stop.

The sample SMA crossover is experimental, not a profitability claim. Binance Spot Testnet has a separate order book and prices from live markets. Keep this private; do not expose the API publicly without authentication.
