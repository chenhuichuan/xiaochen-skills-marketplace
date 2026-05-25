#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Push article from today_article.json to WeChat official account draft box."""

import requests
import json
import sys

APP_ID = "wxf7be556767e55dd0"
APP_SECRET = "668f8040130bbd03f67effa6913b4b35"
ARTICLE_PATH = "C:/Users/Administrator/auto-content-factory/outputs/today_article.json"
COVER_PATH = "C:/Users/Administrator/auto-content-factory/cover.png"

# 1. Get access_token
print("[1] Getting access_token...")
url = f"https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential&appid={APP_ID}&secret={APP_SECRET}"
r = requests.get(url, timeout=10)
data = r.json()
if "access_token" not in data:
    print(f"ERROR getting token: {data}")
    sys.exit(1)
token = data["access_token"]
print("OK")

# 2. Upload cover image as permanent material
print("[2] Uploading cover image...")
upload_url = f"https://api.weixin.qq.com/cgi-bin/material/add_material?access_token={token}&type=image"
try:
    with open(COVER_PATH, "rb") as f:
        files = {"media": ("cover.png", f, "image/png")}
        r = requests.post(upload_url, files=files, timeout=30)
    result = r.json()
    thumb_media_id = result.get("media_id")
    if thumb_media_id:
        print(f"OK: {thumb_media_id}")
    else:
        print(f"WARNING: {result}")
        thumb_media_id = None
except FileNotFoundError:
    print(f"WARNING: Cover not found at {COVER_PATH}, skipping")
    thumb_media_id = None

# 3. Read article
print("[3] Reading article...")
with open(ARTICLE_PATH, "r", encoding="utf-8") as f:
    articles = json.load(f)

# 4. Upload each article
print(f"[4] Uploading {len(articles)} article(s)...")
success = 0

for i, item in enumerate(articles, 1):
    article = item["article"]
    wechat_content = item["formatted"]["wechat"]

    title = article["title"]
    digest = article.get("digest", "点击查看详情")

    print(f"  Title: {title}")
    print(f"  Content length: {len(wechat_content)} chars")

    draft_url = f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={token}"

    payload = {
        "articles": [{
            "title": title,
            "content": wechat_content,
            "digest": digest,
            "author": "",
            "need_open_comment": 1,
            "only_fans_can_comment": 0,
        }]
    }

    if thumb_media_id:
        payload["articles"][0]["thumb_media_id"] = thumb_media_id

    # CRITICAL: ensure_ascii=False to avoid garbled Chinese text
    json_str = json.dumps(payload, ensure_ascii=False)
    r = requests.post(
        draft_url,
        data=json_str.encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        timeout=30,
    )
    result = r.json()

    if "media_id" in result:
        print(f"  [OK] media_id: {result['media_id']}")
        success += 1
    else:
        errcode = result.get("errcode", 0)
        errmsg = result.get("errmsg", str(result))
        print(f"  [FAIL] {errcode}: {errmsg}")

        # Suggest fixes
        if errcode == 45003:
            print("  -> Title too long (max 64 bytes for Chinese)")
        elif errcode == 45004:
            print("  -> Digest too long (max 120 bytes)")
        elif errcode == 45110:
            print("  -> Author too long (max 8 bytes)")
        elif errcode == 40125:
            print("  -> App secret is invalid/expired")

print(f"\nDone: {success}/{len(articles)} uploaded to draft box")
print("Go to https://mp.weixin.qq.com to preview and publish")
