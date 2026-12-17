"""Opt-in YouTube and Meta publishing plus basic reach snapshots."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v21.0")
GRAPH_ROOT = f"https://graph.facebook.com/{GRAPH_VERSION}"


def _env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Required GitHub Actions secret/environment variable is missing: {name}")
    return value


def _youtube_service() -> Any:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    client_secret = json.loads(_env("YT_CLIENT_SECRET_JSON"))
    token = json.loads(_env("YT_TOKEN_JSON"))
    if not isinstance(client_secret, dict) or not isinstance(token, dict):
        raise ValueError("YouTube JSON secrets must contain JSON objects.")
    if not token.get("refresh_token"):
        raise ValueError("YT_TOKEN_JSON must include a refresh_token for unattended publishing.")
    token.update(client_secret.get("installed", client_secret.get("web", {})))
    credentials = Credentials.from_authorized_user_info(
        token,
        scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"],
    )
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def _load_metadata(path_value: str) -> dict[str, Any]:
    path = Path(path_value)
    if not path.is_file():
        raise FileNotFoundError(f"Content metadata not found: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Content metadata must be a JSON object: {path}")
    return value


def _publish_youtube(video_path: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    from googleapiclient.http import MediaFileUpload

    service = _youtube_service()
    description = str(metadata["description"])[:4880]
    if "#Shorts" not in description:
        description = f"{description}\n\n#Shorts"
    body = {
        "snippet": {
            "title": str(metadata["title"])[:100],
            "description": description,
            "tags": [str(tag)[:100] for tag in metadata.get("tags", [])[:24]] + ["Shorts"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": os.getenv("YT_PRIVACY_STATUS", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }
    request = service.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True),
    )
    response = request.execute()
    return {"channel": "youtube", "status": "published", "video_id": response["id"]}


def _meta_request(path: str, *, params: dict[str, Any], files: dict[str, Any] | None = None) -> dict[str, Any]:
    response = requests.post(
        f"{GRAPH_ROOT}/{path.lstrip('/')}",
        params=params,
        files=files,
        timeout=(10, 180),
    )
    response.raise_for_status()
    result = response.json()
    if "error" in result:
        raise RuntimeError(f"Meta API error code {result['error'].get('code', 'unknown')}.")
    return result


def _publish_facebook(video_path: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    page_id = _env("FB_PAGE_ID")
    with video_path.open("rb") as video_file:
        result = _meta_request(
            f"{page_id}/videos",
            params={
                "access_token": _env("META_ACCESS_TOKEN"),
                "title": str(metadata["title"])[:100],
                "description": str(metadata["description"])[:5000],
            },
            files={"source": (video_path.name, video_file, "video/mp4")},
        )
    return {"channel": "facebook", "status": "published", "video_id": result.get("id")}


def _publish_facebook_reel(video_path: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    """Three-phase Facebook Reels upload using the Graph and rupload APIs."""
    token = _env("META_ACCESS_TOKEN")
    page_id = _env("FB_PAGE_ID")
    start = requests.post(
        f"{GRAPH_ROOT}/{page_id}/video_reels",
        params={
            "access_token": token,
            "upload_phase": "start",
        },
        timeout=(10, 45),
    )
    start.raise_for_status()
    video_id = start.json().get("video_id")
    upload_url = start.json().get("upload_url")
    if not video_id or not upload_url:
        raise RuntimeError("Facebook Reels did not return video_id/upload_url.")
    with video_path.open("rb") as video_file:
        upload = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(video_path.stat().st_size),
            },
            data=video_file,
            timeout=(10, 180),
        )
    upload.raise_for_status()
    finish = requests.post(
        f"{GRAPH_ROOT}/{page_id}/video_reels",
        params={
            "access_token": token,
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": f"{metadata['title']}\n\n{metadata['description']}",
        },
        timeout=(10, 45),
    )
    finish.raise_for_status()
    return {"channel": "facebook", "status": "published", "video_id": video_id}


def _publish_instagram(account: str, page_id: str, caption: str, media_url: str) -> dict[str, Any]:
    token = _env("META_ACCESS_TOKEN")
    container = _meta_request(
        f"{page_id}/media",
        params={
            "access_token": token,
            "media_type": "REELS",
            "video_url": media_url,
            "caption": caption[:2200],
        },
    )
    container_id = container.get("id")
    if not container_id:
        raise RuntimeError("Instagram media container was not returned by Meta.")
    status_url = f"{GRAPH_ROOT}/{container_id}"
    for attempt in range(10):
        response = requests.get(
            status_url, params={"fields": "status_code", "access_token": token}, timeout=(10, 30)
        )
        response.raise_for_status()
        status = response.json().get("status_code")
        if status == "FINISHED":
            break
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram media processing ended with status {status}.")
        if attempt < 9:
            time.sleep(10)
    else:
        raise TimeoutError("Instagram media processing did not finish in time.")
    published = _meta_request(
        f"{page_id}/media_publish",
        params={"creation_id": container_id, "access_token": token},
    )
    return {"channel": account, "status": "published", "media_id": published.get("id")}


def publish() -> list[dict[str, Any]]:
    if os.getenv("PUBLISH_ENABLED", "").lower() != "true":
        print("Publishing skipped: set the PUBLISH_ENABLED Actions variable to true to opt in.")
        return []

    six_variant_paths = (
        "VIDEO_PATH_YOUTUBE_FIRST",
        "VIDEO_PATH_YOUTUBE_SECOND",
        "VIDEO_PATH_INSTAGRAM_FIRST",
        "VIDEO_PATH_INSTAGRAM_SECOND",
        "VIDEO_PATH_FACEBOOK_FIRST",
        "VIDEO_PATH_FACEBOOK_SECOND",
    )
    use_six_account_matrix = all(os.getenv(name) for name in six_variant_paths)
    if use_six_account_matrix:
        videos = {
            "youtube_first": Path(os.getenv("VIDEO_PATH_YOUTUBE_FIRST", "")),
            "youtube_second": Path(os.getenv("VIDEO_PATH_YOUTUBE_SECOND", "")),
            "instagram_first": Path(os.getenv("VIDEO_PATH_INSTAGRAM_FIRST", "")),
            "instagram_second": Path(os.getenv("VIDEO_PATH_INSTAGRAM_SECOND", "")),
            "facebook_first": Path(os.getenv("VIDEO_PATH_FACEBOOK_FIRST", "")),
            "facebook_second": Path(os.getenv("VIDEO_PATH_FACEBOOK_SECOND", "")),
        }
        metadata_names = {
            key: os.getenv(f"CONTENT_METADATA_{key.upper()}", f"output/{key}/plan.json")
            for key in videos
        }
        metadata = {key: _load_metadata(path) for key, path in metadata_names.items()}
        required_secrets = ("YT_CLIENT_SECRET_JSON", "YT_TOKEN_JSON", "META_ACCESS_TOKEN", "FB_PAGE_ID")
        for name in required_secrets:
            _env(name)
    else:
        videos = {
            "main": Path(os.getenv("VIDEO_PATH_MAIN", "output/main/content.mp4")),
            "second": Path(os.getenv("VIDEO_PATH_SECOND", "output/second_niche/content.mp4")),
            "product": Path(os.getenv("VIDEO_PATH_PRODUCT", "output/product_store/content.mp4")),
        }
        metadata = {
            "main": _load_metadata(os.getenv("CONTENT_METADATA_MAIN", "output/main/plan.json")),
            "second": _load_metadata(os.getenv("CONTENT_METADATA_SECOND", "output/second_niche/plan.json")),
            "product": _load_metadata(os.getenv("CONTENT_METADATA_PRODUCT", "output/product_store/plan.json")),
        }
        required_secrets = (
            "YT_CLIENT_SECRET_JSON", "YT_TOKEN_JSON", "META_ACCESS_TOKEN", "FB_PAGE_ID",
            "IG_PAGE_1_ID", "IG_PAGE_2_ID", "IG_PRODUCT_PAGE_ID",
            "VIDEO_PUBLIC_URL_MAIN", "VIDEO_PUBLIC_URL_SECOND", "VIDEO_PUBLIC_URL_PRODUCT",
        )
        for name in required_secrets:
            _env(name)

    for video_path in videos.values():
        if not video_path.is_file():
            raise FileNotFoundError(f"Video file not found: {video_path}")

    results: list[dict[str, Any]] = []
    failures: list[str] = []
    if use_six_account_matrix:
        destinations = [
            ("youtube_first", lambda: _publish_youtube(videos["youtube_first"], metadata["youtube_first"])),
            ("youtube_second", lambda: _publish_youtube(videos["youtube_second"], metadata["youtube_second"])),
            ("facebook_first", lambda: _publish_facebook_reel(videos["facebook_first"], metadata["facebook_first"])),
            ("facebook_second", lambda: _publish_facebook_reel(videos["facebook_second"], metadata["facebook_second"])),
        ]
        instagram_page_id = os.getenv("IG_PAGE_1_ID") or os.getenv("IG_PAGE_2_ID")
        if not instagram_page_id:
            failures.append("instagram (missing IG_PAGE_1_ID or IG_PAGE_2_ID)")
        else:
            destinations.extend([
                ("instagram_first", lambda: _publish_instagram(
                    "instagram_first", instagram_page_id,
                    f"{metadata['instagram_first']['title']}\n\n{metadata['instagram_first']['description']}",
                    _env("VIDEO_PUBLIC_URL_INSTAGRAM_FIRST"),
                )),
                ("instagram_second", lambda: _publish_instagram(
                    "instagram_second", instagram_page_id,
                    f"{metadata['instagram_second']['title']}\n\n{metadata['instagram_second']['description']}",
                    _env("VIDEO_PUBLIC_URL_INSTAGRAM_SECOND"),
                )),
            ])
    else:
        destinations = [
            ("youtube", lambda: _publish_youtube(videos["main"], metadata["main"])),
            ("facebook", lambda: _publish_facebook(videos["main"], metadata["main"])),
        ]
        for account, page_id_name, variant, url_name in (
            ("instagram_main", "IG_PAGE_1_ID", "main", "VIDEO_PUBLIC_URL_MAIN"),
            ("instagram_second_niche", "IG_PAGE_2_ID", "second", "VIDEO_PUBLIC_URL_SECOND"),
            ("instagram_product_store", "IG_PRODUCT_PAGE_ID", "product", "VIDEO_PUBLIC_URL_PRODUCT"),
        ):
            page_id = _env(page_id_name)
            variant_metadata = metadata[variant]
            destinations.append(
                (account, lambda account=account, page_id=page_id, variant_metadata=variant_metadata, url_name=url_name:
                 _publish_instagram(account, page_id, f"{variant_metadata['title']}\n\n{variant_metadata['description']}", _env(url_name)))
            )
    for account, action in destinations:
        try:
            result = action()
            results.append(result)
            print(f"{account}: published.")
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            reason = f"HTTP {status}" if status else type(exc).__name__
            failures.append(f"{account} ({reason})")
            print(f"{account}: failed ({reason}).", file=sys.stderr)
    if failures:
        raise RuntimeError("One or more publishing destinations failed: " + ", ".join(failures))
    return results


def _youtube_reach() -> dict[str, Any]:
    service = _youtube_service()
    channel_response = service.channels().list(part="contentDetails", mine=True).execute()
    items = channel_response.get("items", [])
    if not items:
        return {"channel": "youtube", "status": "no_channel"}
    playlist_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    videos = service.playlistItems().list(part="contentDetails", playlistId=playlist_id, maxResults=10).execute()
    ids = [item["contentDetails"]["videoId"] for item in videos.get("items", [])]
    stats = service.videos().list(part="statistics", id=",".join(ids)).execute() if ids else {"items": []}
    return {
        "channel": "youtube",
        "recent_videos": [
            {
                "video_id": item["id"],
                "views": int(item.get("statistics", {}).get("viewCount", 0)),
                "likes": int(item.get("statistics", {}).get("likeCount", 0)),
            }
            for item in stats.get("items", [])
        ],
    }


def _meta_reach(label: str, page_id: str, metrics: str, period: str = "day") -> dict[str, Any]:
    response = requests.get(
        f"{GRAPH_ROOT}/{page_id}/insights",
        params={"metric": metrics, "period": period, "access_token": _env("META_ACCESS_TOKEN")},
        timeout=(10, 45),
    )
    response.raise_for_status()
    return {"channel": label, "insights": response.json().get("data", [])}


def watch_reach(output_path: str = "output/reach_metrics.json") -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    failures: list[str] = []
    tasks = [("youtube", _youtube_reach)]
    if os.getenv("FB_PAGE_ID"):
        tasks.append(("facebook", lambda: _meta_reach("facebook", _env("FB_PAGE_ID"), "page_impressions,page_engaged_users")))
    for label, variable in (
        ("instagram_main", "IG_PAGE_1_ID"),
        ("instagram_second_niche", "IG_PAGE_2_ID"),
        ("instagram_product_store", "IG_PRODUCT_PAGE_ID"),
    ):
        if os.getenv(variable):
            tasks.append((label, lambda label=label, variable=variable: _meta_reach(label, _env(variable), "reach,profile_views")))
    for label, action in tasks:
        try:
            results.append(action())
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            reason = f"HTTP {status}" if status else type(exc).__name__
            failures.append(f"{label} ({reason})")
            print(f"Reach snapshot failed for {label} ({reason}).", file=sys.stderr)
    result = {"timestamp": datetime.now(timezone.utc).isoformat(), "channels": results}
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError("Reach snapshots incomplete: " + ", ".join(failures))
    print(f"Reach metrics saved to {path}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("publish", "reach"))
    parser.add_argument("--output", default="output/reach_metrics.json")
    args = parser.parse_args()
    if args.action == "publish":
        publish()
    else:
        watch_reach(args.output)


if __name__ == "__main__":
    main()
