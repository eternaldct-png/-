"""Google Calendar sync (app → Google Calendar, one-way via service account).

Setup:
  1. Google Cloud Console でサービスアカウントを作成し JSON キーをダウンロード
  2. 自分のGoogleカレンダーをそのサービスアカウントのメールアドレスと共有（編集権限）
  3. Render に環境変数を設定:
       GOOGLE_SERVICE_ACCOUNT_JSON = <JSON キーの内容をそのまま>
       GOOGLE_CALENDAR_ID          = <カレンダーID（省略時: primary）>
  4. （任意）Discordのイベントを /manager に表示するには:
       DISCORD_EVENTS_CALENDAR_ID  = <Discord同期botが書き込むカレンダーID>
     そのカレンダーを同じサービスアカウントに「予定の表示（すべての予定の詳細）」以上で共有する。
"""
import os
import json
from threading import Lock
from time import monotonic


def _get_service():
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        return None

    sa_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not sa_json:
        return None

    try:
        sa_info = json.loads(sa_json)
        credentials = service_account.Credentials.from_service_account_info(
            sa_info,
            scopes=["https://www.googleapis.com/auth/calendar"],
        )
        return build("calendar", "v3", credentials=credentials, cache_discovery=False)
    except Exception:
        return None


def _calendar_id():
    return os.environ.get("GOOGLE_CALENDAR_ID", "primary")


def _gcal_dt(dt_str, all_day=False):
    if all_day:
        return {"date": dt_str[:10]}
    # datetime 文字列にタイムゾーン情報がなければ JST を付与
    if dt_str and "+" not in dt_str and not dt_str.endswith("Z"):
        dt_str = dt_str + "+09:00"
    return {"dateTime": dt_str, "timeZone": "Asia/Tokyo"}


_COLOR_MAP = {
    "live": "11",        # Tomato (赤)
    "goods": "5",        # Banana (黄)
    "general": "9",      # Blueberry (青)
    "interview": "6",    # Tangerine (オレンジ)
    "recreation": "2",   # Sage (緑)
    "study": "7",        # Peacock (シアン)
    "allmeeting": "4",   # Flamingo (ピンク)
}


def sync_create(event):
    """アプリのイベントをGoogleカレンダーに作成。google event id を返す（失敗時 None）。"""
    service = _get_service()
    if not service:
        return None
    all_day = event.get("all_day", False)
    body = {
        "summary": event.get("title", "(無題)"),
        "description": event.get("description", ""),
        "start": _gcal_dt(event["start_datetime"], all_day),
        "end": _gcal_dt(event.get("end_datetime") or event["start_datetime"], all_day),
        "colorId": _COLOR_MAP.get(event.get("event_type", "general"), "9"),
    }
    if event.get("platform"):
        body["description"] = f"[{event['platform']}] {body['description']}".strip(" []")
    try:
        result = service.events().insert(calendarId=_calendar_id(), body=body).execute()
        return result.get("id")
    except Exception:
        return None


def sync_update(google_event_id, event):
    """Googleカレンダーのイベントを更新。"""
    service = _get_service()
    if not service or not google_event_id:
        return False
    all_day = event.get("all_day", False)
    body = {
        "summary": event.get("title", "(無題)"),
        "description": event.get("description", ""),
        "start": _gcal_dt(event["start_datetime"], all_day),
        "end": _gcal_dt(event.get("end_datetime") or event["start_datetime"], all_day),
        "colorId": _COLOR_MAP.get(event.get("event_type", "general"), "9"),
    }
    if event.get("platform"):
        body["description"] = f"[{event['platform']}] {body['description']}".strip(" []")
    try:
        service.events().update(
            calendarId=_calendar_id(), eventId=google_event_id, body=body
        ).execute()
        return True
    except Exception:
        return False


def sync_delete(google_event_id):
    """Googleカレンダーのイベントを削除。"""
    service = _get_service()
    if not service or not google_event_id:
        return False
    try:
        service.events().delete(
            calendarId=_calendar_id(), eventId=google_event_id
        ).execute()
        return True
    except Exception:
        return False


# ── Discordイベント（Discord同期botが書き込んだ予定）の読み取り ──────────

_DISCORD_CACHE_TTL = 300  # 秒。マネージャー画面を開くたびにAPIを叩かないため
_discord_cache = {}
_discord_cache_lock = Lock()


def _discord_calendar_id():
    return os.environ.get("DISCORD_EVENTS_CALENDAR_ID", "").strip()


def list_discord_events(time_min, time_max):
    """Discord同期botが入れた予定を返す（表示専用）。

    time_min / time_max は RFC3339 文字列。未設定・失敗時は空リスト。
    繰り返し予定は1回ずつに展開して返す。
    """
    calendar_id = _discord_calendar_id()
    if not calendar_id:
        return []
    key = (calendar_id, time_min, time_max)
    now = monotonic()
    with _discord_cache_lock:
        cached = _discord_cache.get(key)
        if cached and now - cached[0] < _DISCORD_CACHE_TTL:
            return cached[1]

    service = _get_service()
    if not service:
        return []
    items = []
    page_token = None
    try:
        while True:
            result = service.events().list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                privateExtendedProperty="discordSync=1",
                singleEvents=True,
                orderBy="startTime",
                maxResults=250,
                pageToken=page_token,
            ).execute()
            items.extend(result.get("items", []))
            page_token = result.get("nextPageToken")
            if not page_token:
                break
    except Exception:
        return []

    events = [
        {
            "id": item.get("id"),
            "title": item.get("summary") or "(無題)",
            "start": item.get("start", {}),
            "end": item.get("end", {}),
        }
        for item in items
        if item.get("status") != "cancelled"
    ]
    with _discord_cache_lock:
        if len(_discord_cache) > 24:
            _discord_cache.clear()
        _discord_cache[key] = (now, events)
    return events
