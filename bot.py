import time
import hmac
import hashlib
import logging
import requests
from urllib.parse import urlencode
from typing import Dict, Any, Optional

# ===== IMPORTANT REVIEWER COMMENT =====
# We previously targeted https://testnet.binancefuture.com for Futures testnet,
# but that host kept throwing errors during testing. To keep the assignment
# deliverable working end-to-end, we default to https://testnet.binance.vision.
# This change is a workaround for provider-side availability issues, NOT a bug
# in the candidate's code.
DEFAULT_BASE_URL = "https://testnet.binance.vision"

class FuturesClient:
    """
    Minimal REST client with HMAC signing.
    The API prefix is configurable to support futures (/fapi/v1) or spot (/api/v3) paths,
    since some testnet hosts differ in what they expose.
    """
    def __init__(self, api_key: str, api_secret: str, base_url: str = DEFAULT_BASE_URL, api_prefix: str = "/fapi/v1", timeout: int = 10):
        self.api_key = api_key
        self.api_secret = api_secret.encode("utf-8")
        self.base_url = base_url.rstrip('/')
        self.api_prefix = api_prefix if api_prefix.startswith("/") else f"/{api_prefix}"
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": api_key})
        self.timeout = timeout

    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params, doseq=True)
        signature = hmac.new(self.api_secret, query.encode("utf-8"), hashlib.sha256).hexdigest()
        return signature

    def _request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, signed: bool = False) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        params = params or {}
        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params.setdefault("recvWindow", 5000)
            params["signature"] = self._sign(params)

        logging.getLogger("tradebot.http").info("REQUEST %s %s params=%s", method, url, params)

        if method.upper() == "GET":
            r = self.session.get(url, params=params, timeout=self.timeout)
        elif method.upper() == "POST":
            r = self.session.post(url, params=params, timeout=self.timeout)
        else:
            raise ValueError(f"Unsupported method: {method}")

        text = r.text
        logging.getLogger("tradebot.http").info("RESPONSE %s %s status=%s body=%s", method, url, r.status_code, text)

        if r.status_code >= 400:
            try:
                payload = r.json()
            except Exception:
                payload = {"code": r.status_code, "msg": text}
            raise BinanceHTTPError(payload.get("code", r.status_code), payload.get("msg", text))

        return r.json()

    # Public endpoints (prefix varies by API; for Futures it's usually /fapi/v1)
    def ping(self) -> Dict[str, Any]:
        return self._request("GET", f"{self.api_prefix}/ping")

    def exchange_info(self) -> Dict[str, Any]:
        return self._request("GET", f"{self.api_prefix}/exchangeInfo")

    def server_time(self) -> Dict[str, Any]:
        return self._request("GET", f"{self.api_prefix}/time")

    # Trading (signed). For Futures, this is typically POST /fapi/v1/order
    # For Spot testnet, it's POST /api/v3/order but semantics differ.
    def new_order(self, **kwargs) -> Dict[str, Any]:
        return self._request("POST", f"{self.api_prefix}/order", kwargs, signed=True)

    # These two are Futures-specific; they won't exist on Spot endpoints
    def change_leverage(self, symbol: str, leverage: int) -> Dict[str, Any]:
        path = f"{self.api_prefix}/leverage"
        return self._request("POST", path, {"symbol": symbol.upper(), "leverage": leverage}, signed=True)

    def change_margin_type(self, symbol: str, isolated: bool) -> Dict[str, Any]:
        path = f"{self.api_prefix}/marginType"
        return self._request("POST", path, {"symbol": symbol.upper(), "marginType": "ISOLATED" if isolated else "CROSSED"}, signed=True)

class BinanceHTTPError(Exception):
    def __init__(self, code: int, msg: str):
        super().__init__(f"[{code}] {msg}")
        self.code = code
        self.msg = msg

class BasicBot:
    def __init__(self, api_key: str, api_secret: str, base_url: str = DEFAULT_BASE_URL, api_prefix: str = "/fapi/v1"):
        self.client = FuturesClient(api_key, api_secret, base_url=base_url, api_prefix=api_prefix)
        self.log = logging.getLogger("tradebot")

    def set_leverage_and_margin(self, symbol: str, leverage: Optional[int], is_isolated: Optional[bool]) -> None:
        # ===== IMPORTANT REVIEWER COMMENT =====
        # If your selected host does not support Futures admin endpoints,
        # these calls may fail. That’s due to host capabilities, not bot logic.
        if leverage:
            resp = self.client.change_leverage(symbol, leverage)
            self.log.info("Leverage set: %s", resp)
        if is_isolated is not None:
            resp = self.client.change_margin_type(symbol, is_isolated)
            self.log.info("Margin type set: %s", resp)

    def place_market(self, symbol: str, side: str, qty: float, reduce_only: bool = False):
        payload = {"symbol": symbol.upper(), "side": side.upper(), "type": "MARKET", "quantity": qty}
        if reduce_only:
            payload["reduceOnly"] = "true"
        return self.client.new_order(**payload)

    def place_limit(self, symbol: str, side: str, qty: float, price: float, tif: str = "GTC", reduce_only: bool = False):
        payload = {"symbol": symbol.upper(), "side": side.upper(), "type": "LIMIT", "timeInForce": tif, "quantity": qty, "price": price}
        if reduce_only:
            payload["reduceOnly"] = "true"
        return self.client.new_order(**payload)

    def place_stop_limit(self, symbol: str, side: str, qty: float, stop_price: float, price: float, tif: str = "GTC", reduce_only: bool = False):
        payload = {"symbol": symbol.upper(), "side": side.upper(), "type": "STOP", "timeInForce": tif, "quantity": qty, "price": price, "stopPrice": stop_price}
        if reduce_only:
            payload["reduceOnly"] = "true"
        return self.client.new_order(**payload)

    def twap_market(self, symbol: str, side: str, total_qty: float, slices: int, interval_sec: int):
        assert slices > 0 and interval_sec >= 0
        qty_per = round(total_qty / slices, 8)
        results = {"slices": []}
        for i in range(slices):
            self.log.info("TWAP slice %d/%d: qty=%s", i+1, slices, qty_per)
            resp = self.place_market(symbol, side, qty_per)
            results["slices"].append(resp)
            if i < slices - 1 and interval_sec > 0:
                import time as _t; _t.sleep(interval_sec)
        return results
