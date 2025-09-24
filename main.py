import argparse
import json
import sys
from bot import BasicBot, BinanceHTTPError
from utils import setup_logging, load_config_from_env, validate_symbol, validate_side, positive_float

def build_parser():
    p = argparse.ArgumentParser(description="Binance Testnet Trading Bot (Futures-style)")
    p.add_argument("type", choices=["market", "limit", "stop"], help="Order type")
    p.add_argument("side", help="BUY or SELL")
    p.add_argument("symbol", help="e.g., BTCUSDT")
    p.add_argument("--qty", required=True, type=float, help="Quantity (contract size)")
    p.add_argument("--price", type=float, help="Limit price (for limit/stop)")
    p.add_argument("--stop-price", type=float, help="Stop trigger price (for stop)")
    p.add_argument("--tif", default="GTC", choices=["GTC", "IOC", "FOK", "GTX"], help="Time in force (limit/stop only)")
    p.add_argument("--reduce-only", action="store_true", help="Reduce-only flag")

    # Infra/config
    p.add_argument("--leverage", type=int, help="Set leverage before order (optional; futures only)")
    p.add_argument("--is-isolated", action="store_true", help="Use isolated margin (optional; futures only)")
    p.add_argument("--base-url", default=None, help="Override base URL (default https://testnet.binance.vision)")
    p.add_argument("--api-prefix", default=None, help="Override API prefix (default /fapi/v1; use /api/v3 for Spot-only)")

    # TWAP
    p.add_argument("--twap-slices", type=int, default=0, help="Split market order into N slices")
    p.add_argument("--twap-interval", type=int, default=0, help="Seconds between slices")

    p.add_argument("-v", "--verbose", action="store_true", help="Verbose logging")
    return p

def main(argv=None):
    argv = argv or sys.argv[1:]
    args = build_parser().parse_args(argv)

    setup_logging(verbose=args.verbose)

    symbol = validate_symbol(args.symbol)
    side = validate_side(args.side)
    qty = positive_float("qty", args.qty)

    if args.type in {"limit", "stop"}:
        if args.price is None:
            raise SystemExit("--price is required for limit/stop orders.")
        _ = positive_float("price", args.price)
    if args.type == "stop":
        if args.stop_price is None:
            raise SystemExit("--stop-price is required for stop orders.")
        _ = positive_float("stop-price", args.stop_price)

    try:
        cfg = load_config_from_env()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2

    base_url = args.base_url or cfg.base_url
    api_prefix = args.api_prefix or cfg.api_prefix
    bot = BasicBot(cfg.api_key, cfg.api_secret, base_url=base_url, api_prefix=api_prefix)

    lev = args.leverage if args.leverage else cfg.leverage
    iso = args.is_isolated if args.is_isolated else cfg.is_isolated
    if lev or (iso is not None):
        try:
            bot.set_leverage_and_margin(symbol, lev, iso)
        except BinanceHTTPError as e:
            print(json.dumps({"error": {"code": e.code, "msg": e.msg}}), file=sys.stderr)

    try:
        if args.type == "market":
            if args.twap_slices and args.twap_slices > 1:
                result = bot.twap_market(symbol, side, qty, args.twap_slices, args.twap_interval)
            else:
                result = bot.place_market(symbol, side, qty, reduce_only=args.reduce_only)
        elif args.type == "limit":
            result = bot.place_limit(symbol, side, qty, args.price, tif=args.tif, reduce_only=args.reduce_only)
        elif args.type == "stop":
            result = bot.place_stop_limit(symbol, side, qty, args.stop_price, args.price, tif=args.tif, reduce_only=args.reduce_only)
        else:
            raise SystemExit("Unsupported order type.")
    except BinanceHTTPError as e:
        print(json.dumps({"error": {"code": e.code, "msg": e.msg}}))
        return 1

    print(json.dumps(result, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
