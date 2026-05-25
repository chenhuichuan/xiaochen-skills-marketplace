# WeChat Official Account Formatting Reference

## Field Limits (CRITICAL)
| Field | Limit | Unit |
|-------|-------|------|
| title | 64 | bytes (Chinese ~21 chars) |
| digest | 120 | bytes (Chinese ~40 chars) |
| author | 8 | bytes |
| content | ~20000 | chars |

## Color Palette
- Primary emphasis: `#d32f2f` (red)
- Dark card bg: `linear-gradient(135deg, #1a1a2e, #16213e)`
- Red card bg: `linear-gradient(135deg, #b71c1c, #d32f2f)`
- Light blockquote bg: `#fafafa`
- Blue blockquote bg: `#f5f8fc`
- Blue blockquote border: `#1976d2`
- Body text: `#2a2a2a`

## Common Patterns

### Opening hero section
```html
<section style='padding:10px 0;'>
  <p style='text-align:center;font-size:22px;font-weight:bold;color:#1a1a1a;line-height:1.8;letter-spacing:2px;'>
    Line 1<br/>Line 2<br/>Line 3
  </p>
</section>
<section style='width:40px;height:3px;background:#d32f2f;margin:20px auto;'></section>
```

### Data highlight card
```html
<section style='background:linear-gradient(135deg,#1a1a2e,#16213e);border-radius:8px;padding:20px 18px;margin:20px 0;'>
  <p style='color:#fff;font-size:15px;text-align:center;margin:0 0 12px;'>LABEL</p>
  <p style='color:#ff5252;font-size:36px;font-weight:bold;text-align:center;margin:0;'>NUMBER<span style='font-size:18px;'> unit</span></p>
  <p style='color:#b0bec5;font-size:14px;text-align:center;margin:10px 0 0;line-height:1.8;'>detail line 1<br/>detail line 2</p>
</section>
```

### Red highlight card (for achievements/records)
```html
<section style='background:linear-gradient(135deg,#b71c1c,#d32f2f);border-radius:8px;padding:22px 18px;margin:20px 0;text-align:center;'>
  <p style='color:rgba(255,255,255,0.8);font-size:14px;margin:0 0 8px;'>LABEL</p>
  <p style='color:#fff;font-size:48px;font-weight:bold;margin:0;font-family:Georgia,serif;'>NUMBER</p>
  <p style='color:rgba(255,255,255,0.75);font-size:14px;margin:8px 0 0;line-height:1.6;'>detail</p>
</section>
```

### Side-by-side comparison cards
```html
<section style='display:flex;justify-content:space-between;margin:20px 0;'>
  <section style='width:48%;background:#f5f5f5;border-radius:6px;padding:14px 10px;text-align:center;'>
    <p style='color:#999;font-size:12px;margin:0 0 4px;'>LABEL</p>
    <p style='color:#d32f2f;font-size:24px;font-weight:bold;margin:0;'>VALUE</p>
  </section>
  <section style='width:48%;background:#f5f5f5;border-radius:6px;padding:14px 10px;text-align:center;'>
    <p style='color:#999;font-size:12px;margin:0 0 4px;'>LABEL</p>
    <p style='color:#333;font-size:18px;font-weight:bold;margin:0;'>VALUE</p>
  </section>
</section>
```

### Blockquote (key quote)
```html
<blockquote style='border-left:4px solid #d32f2f;padding:15px 18px;margin:20px 0;background:#fafafa;'>
  <p style='font-size:17px;color:#333;line-height:2;margin:0;'><strong>"QUOTE"</strong><br/>attribution</p>
</blockquote>
```

### Section header
```html
<section style='margin:35px 0 20px;'>
  <p style='font-size:19px;font-weight:bold;color:#1a1a1a;text-align:center;letter-spacing:1px;'>▼ SECTION TITLE</p>
</section>
```

### Divider
```html
<section style='width:100%;height:1px;background:#eee;margin:30px 0;'></section>
```

### Ending punch card (dark background)
```html
<section style='background:#1a1a2e;border-radius:8px;padding:20px;margin:25px 0;text-align:center;'>
  <p style='color:rgba(255,255,255,0.7);font-size:15px;margin:0;line-height:2;'>line 1<br/><strong style='color:#ff5252;font-size:18px;'>line 2 bold</strong></p>
</section>
```

### Footer disclaimer
```html
<p style='text-align:center;color:#bbb;font-size:13px;margin-top:30px;'>本文仅代表作者观点，不构成投资建议</p>
```

## DO NOT
- Use `<style>` blocks (WeChat strips them)
- Use emoji (unless user requests)
- Use external CSS or JS
- Use `requests.post(url, json=data)` — must use `ensure_ascii=False`
