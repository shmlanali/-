import hashlib, hmac, time
from urllib.parse import urlencode
import httpx

# Fixed Testnet host. No environment override and no live-trading URL.
BASE_URL = "https://testnet.binance.vision"

class BinanceError(RuntimeError):
    pass

class BinanceSpotTestnet:
    def __init__(self, api_key="", api_secret=""):
        self.api_key = api_key
        self.secret = api_secret.encode()
        self.http = httpx.Client(base_url=BASE_URL, timeout=15)

    def request(self, method, path, params=None, signed=False):
        params = dict(params or {})
        headers = {"X-MBX-APIKEY": self.api_key} if self.api_key else {}
        if signed:
            if not self.api_key or not self.secret:
                raise BinanceError("Testnet API credentials are missing")
            params.update(timestamp=int(time.time()*1000), recvWindow=5000)
            params["signature"] = hmac.new(self.secret, urlencode(params).encode(), hashlib.sha256).hexdigest()
        r = self.http.request(method, path, params=params, headers=headers)
        if r.is_error:
            raise BinanceError(f"Testnet HTTP {r.status_code}: {r.text[:400]}")
        return r.json()

    def ping(self):
        return self.request("GET", "/api/v3/ping")

    def ticker(self, symbol):
        return float(self.request("GET", "/api/v3/ticker/price", {"symbol": symbol})["price"])

    def klines(self, symbol, limit):
        return self.request("GET", "/api/v3/klines", {"symbol": symbol, "interval": "1m", "limit": limit})

    def account(self):
        return self.request("GET", "/api/v3/account", signed=True)

    def exchange_info(self, symbol):
        return self.request("GET", "/api/v3/exchangeInfo", {"symbol": symbol})

    def order(self, symbol, side, quantity, client_id):
        if side not in ("BUY", "SELL"):
            raise BinanceError("Only Spot BUY and SELL are permitted")
        return self.request("POST", "/api/v3/order", {
            "symbol": symbol, "side": side, "type": "MARKET",
            "quantity": quantity, "newClientOrderId": client_id,
            "newOrderRespType": "FULL"
        }, signed=True)
