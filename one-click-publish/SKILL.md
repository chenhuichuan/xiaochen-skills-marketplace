---
name: one-click-publish
description: One-click publish hot articles to WeChat official account (公众号). Full pipeline: search today's hottest topics → write natural Chinese article → format with WeChat inline CSS → generate cover image → push to draft box. Use when user asks to publish to 公众号, write hot articles, 发文, 发公众号, 写热文, 推文, or 发文章. ALWAYS use this skill when the user wants to publish content to WeChat official account, even if they say "publish to 公众号" without mentioning other details.
---

# One-Click Publish to WeChat Official Account

Full automated pipeline: hot topic discovery → article writing → WeChat formatting → cover image generation → draft box publishing.

## Prerequisites

Verify the following before starting:
- `C:\Users\Administrator\auto-content-factory\` exists
- Python with PIL (`pip install pillow`) available
- WeChat app credentials work (test with a quick token call)

## Pipeline Steps

### Step 1: Find Today's Hottest Topic

Search across multiple platforms in parallel:

```
WebSearch: "2026年X月X日 今日热搜 百度热搜 微博热搜"
WebSearch: "today hottest news trending 2026年X月 百度 微博"
WebSearch: "今日头条 热门文章 十万加 爆文 2026年X月"
```

Pick the topic with:
- Cross-platform dominance (appears on 3+ platforms)
- Estimated total views >10M
- Relevance to Chinese audience
- Recent (within 48 hours)

Report the chosen topic to the user before proceeding.

### Step 2: Deep Research

Search for specific details, data points, and key quotes:

```
WebSearch: "<topic keywords> 细节 数据 价格 配置"
WebSearch: "<topic keywords> 核心要点 关键数字"
```

Extract: concrete numbers, direct quotes, timeline, key players, surprising facts.

### Step 3: Write Article

Write in natural, punchy Chinese style. Follow these rules:

- **Opening**: Hook with a bold statement or surprising number
- **Body**: 3-4 sections, each anchored by a concrete data point
- **Quotes**: Use direct quotes from key figures
- **Ending**: Strong takeaway, one punchy sentence
- **Tone**: Direct, no fluff, no AI-style filler words
- **Length**: 1200-1800 Chinese characters

Avoid: exaggerated symbolism, propaganda language, vague attributions, excessive connecting phrases, AI vocabulary, negative parallelism.

### Step 4: Format for WeChat

Write the article JSON at `C:\Users\Administrator\auto-content-factory\outputs\today_article.json`.

**Title rules:**
- ≤64 bytes (Chinese ≈ 21 chars max, 1 Chinese = 3 bytes in UTF-8)
- Punchy, data-driven, provocative but not clickbait
- Test with: `python -c "t='你的标题'; print(f'chars={len(t)} bytes={len(t.encode(\"utf-8\"))}')"`

**Digest rules:**
- ≤120 bytes (Chinese ≈ 40 chars max)

**WeChat formatting rules (CRITICAL):**
- ONLY inline styles — WeChat strips `<style>` blocks
- Use `<section>` for structural blocks
- Data highlights: dark gradient card backgrounds with large white numbers
- Blockquotes: `border-left: 4px solid #d32f2f` for key quotes
- Emphasis color: `#d32f2f` (red) for numbers and key phrases
- Section dividers: small centered lines or spacing `<section>` blocks
- Never use emoji unless explicitly asked

**Format template saved in:** `references/wechat-formats.md`

### Step 5: Generate Cover Image

Run: `python scripts/make_cover.py`

The script generates a 900×383 cover image at `C:\Users\Administrator\auto-content-factory\cover.png` with:
- Dark gradient background (deep blue → tech blue)
- Large white title text
- Red accent for key numbers
- Data highlights at bottom
- Date watermark

If title or data changes, edit the script's `line1`, `line2`, keywords variables, then rerun.

### Step 6: Push to WeChat Draft Box

Run: `python scripts/publish_draft.py`

This script:
1. Gets WeChat access_token
2. Uploads cover image as permanent material
3. Reads `outputs/today_article.json`
4. Posts to draft/add API with `ensure_ascii=False` (UTF-8, NOT \uXXXX)

**IMPORTANT:** Never use `requests.post(url, json=data)` for WeChat API. Always serialize manually:
```python
json_str = json.dumps(data, ensure_ascii=False)
requests.post(url, data=json_str.encode('utf-8'),
              headers={'Content-Type': 'application/json; charset=utf-8'})
```

### Step 7: Open Backend for Review

Open `https://mp.weixin.qq.com` and tell user to check draft → preview → publish.

## Error Recovery

| Error | Code | Fix |
|-------|------|-----|
| invalid appsecret | 40125 | Ask user for new secret, update script |
| title size out of limit | 45003 | Shorten title (≤64 bytes) |
| description size out of limit | 45004 | Shorten digest (≤120 bytes) |
| author size out of limit | 45110 | Remove or shorten author (≤8 bytes) |
| Garbled text (乱码) | — | Use `ensure_ascii=False` + UTF-8 bytes |
