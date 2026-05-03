import argparse
import json
from urllib.parse import parse_qs, urlparse

from dotenv import load_dotenv

from services.oauth_service import (
    build_authorize_url,
    exchange_code_for_token,
    get_oauth_status,
    list_oauth_platforms,
    refresh_access_token,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="OAuth helper for weibo/xhs.")
    parser.add_argument("--platform", required=True, choices=list_oauth_platforms())
    parser.add_argument("--callback-url", default="", help="Full callback URL that contains code=...")
    parser.add_argument("--code", default="", help="Authorization code.")
    parser.add_argument("--state", default="", help="Optional state for authorize URL.")
    parser.add_argument("--refresh", action="store_true", help="Refresh access token.")
    parser.add_argument("--status", action="store_true", help="Show OAuth status.")
    return parser.parse_args()


def extract_code_from_callback(callback_url: str) -> tuple[str, str]:
    parsed = urlparse(callback_url.strip())
    query = parse_qs(parsed.query)
    code = query.get("code", [""])[0].strip()
    state = query.get("state", [""])[0].strip()
    return code, state


def main() -> None:
    load_dotenv()
    args = parse_args()

    if args.status:
        print(json.dumps(get_oauth_status(args.platform), ensure_ascii=False, indent=2))
        return

    if args.refresh:
        print(json.dumps(refresh_access_token(args.platform), ensure_ascii=False, indent=2))
        return

    code = args.code.strip()
    if not code and args.callback_url.strip():
        code, callback_state = extract_code_from_callback(args.callback_url)
        if callback_state:
            print(f"callback_state={callback_state}")

    if not code:
        auth = build_authorize_url(args.platform, state=args.state.strip() or None)
        print(json.dumps(auth, ensure_ascii=False, indent=2))
        if auth.get("ok"):
            print("\nOpen this URL in your browser, authorize, then run again with --callback-url or --code")
        return

    result = exchange_code_for_token(args.platform, code)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
