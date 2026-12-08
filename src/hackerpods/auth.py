import base64
import json
import os
import secrets
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
HOST = "127.0.0.1"
PORT = 8888
REDIRECT_URI = f"http://{HOST}:{PORT}/callback"
SCOPES = "playlist-modify-private playlist-read-private user-read-playback-position"


def authorize_url(client_id: str, state: str) -> str:
    query = urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "state": state,
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


def wait_for_code(state: str) -> str:
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            params = parse_qs(urlparse(self.path).query)
            result["code"] = params.get("code", [""])[0]
            result["state"] = params.get("state", [""])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab.")

        def log_message(self, *args):
            pass

    server = HTTPServer((HOST, PORT), Handler)
    server.handle_request()
    server.server_close()
    if result["state"] != state or not result["code"]:
        raise SystemExit("authorization failed")
    return result["code"]


def exchange_code(client_id: str, client_secret: str, code: str) -> dict:
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    body = urlencode({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI}).encode()
    request = urllib.request.Request(
        TOKEN_URL,
        data=body,
        headers={"Authorization": f"Basic {credentials}", "Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def main() -> None:
    client_id = os.environ["SPOTIFY_CLIENT_ID"]
    client_secret = os.environ["SPOTIFY_CLIENT_SECRET"]
    state = secrets.token_urlsafe(16)
    webbrowser.open(authorize_url(client_id, state))
    code = wait_for_code(state)
    tokens = exchange_code(client_id, client_secret, code)
    print("Store this as the SPOTIFY_REFRESH_TOKEN GitHub secret:")
    print(tokens["refresh_token"])


if __name__ == "__main__":
    main()
