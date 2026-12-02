"""
BOOB Player - IPTV Provider Login (Xtream Codes API)

Many IPTV providers hand out a server address, user name and password instead of an M3U
link. This reads the live channel list through the provider's player_api.php.

Credentials are not saved here. They are part of every channel's stream address (that is
how the protocol works), and error messages never include them.
"""

import json
import urllib.error
import urllib.request
from typing import List
from urllib.parse import quote, urlencode, urlsplit

from core.iptv_manager import IPTVChannel

MAX_REPLY_BYTES = 64 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BOOBCinema/1.0"


class XtreamError(Exception):
    """A failure with a message that is safe to show on screen."""


def normalize_server(server: str) -> str:
    """'host:80/' or a pasted API/playlist address -> 'http://host:80'."""
    server = (server or "").strip()
    if "://" not in server:
        server = "http://" + server
    parts = urlsplit(server)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or "@" in parts.netloc:
        raise XtreamError("Enter the server as http://host:port")
    path = parts.path
    for page in ("/player_api.php", "/get.php"):
        if path.lower().endswith(page):
            path = path[: -len(page)]
    return f"{parts.scheme.lower()}://{parts.netloc}{path.rstrip('/')}"


def _get_json(server: str, query: dict, timeout: float):
    request = urllib.request.Request(
        f"{server}/player_api.php?{urlencode(query)}", headers={"User-Agent": USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_REPLY_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise XtreamError(f"The server refused the request (HTTP {e.code})") from None
    except Exception as e:
        reason = getattr(e, "reason", None) or type(e).__name__
        raise XtreamError(f"Could not reach the server: {reason}") from None
    if len(data) > MAX_REPLY_BYTES:
        raise XtreamError("The server's reply is too large")
    try:
        return json.loads(data.decode("utf-8", errors="replace"))
    except ValueError:
        raise XtreamError("The server did not answer like an Xtream Codes provider") from None


def fetch_live_channels(server: str, username: str, password: str, timeout: float = 30.0) -> List[IPTVChannel]:
    """Sign in and return the live channels. Raises XtreamError. Blocks: call off the UI thread."""
    server = normalize_server(server)
    if not username or not password:
        raise XtreamError("Enter both the user name and the password")
    login = {"username": username, "password": password}

    reply = _get_json(server, login, timeout)
    account = reply.get("user_info") if isinstance(reply, dict) else None
    if not isinstance(account, dict) or str(account.get("auth", 0)) != "1":
        raise XtreamError("Login rejected: check the user name and password")
    status = str(account.get("status") or "Active")
    if status.lower() != "active":
        raise XtreamError(f"The account is not active (status: {status[:40]})")

    categories = _get_json(server, dict(login, action="get_live_categories"), timeout)
    names = {}
    for entry in categories if isinstance(categories, list) else []:
        if isinstance(entry, dict):
            names[str(entry.get("category_id"))] = str(entry.get("category_name") or "")

    streams = _get_json(server, dict(login, action="get_live_streams"), timeout)
    if not isinstance(streams, list):
        raise XtreamError("The server did not return a channel list")
    base = f"{server}/live/{quote(username, safe='')}/{quote(password, safe='')}"
    channels = []
    for entry in streams:
        if not isinstance(entry, dict):
            continue
        stream_id = str(entry.get("stream_id") or "")
        if not stream_id.isdigit():
            continue
        channels.append(IPTVChannel(
            name=str(entry.get("name") or f"Channel {stream_id}"),
            url=f"{base}/{stream_id}.ts",
            group=names.get(str(entry.get("category_id"))) or "General",
            logo=str(entry.get("stream_icon") or ""),
            tvg_id=str(entry.get("epg_channel_id") or ""),
            resolution="",  # the provider does not say
        ))
    return channels
