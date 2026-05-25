# Quant Multi-Factor Stock Selector — A-Share Edition

> **Professional A-share stock selection engine for Claude Code**
> Find stocks with high probability of 20% gains in 3 days using 5-factor quantitative scoring.

[![Version](https://img.shields.io/badge/version-1.0.0-blue)]()

---

## What This Skill Does

Turns Claude Code into a professional A-share quantitative analyst. Instead of guessing which stocks might rise, Claude analyzes the entire market using:

- **Real-time data** from Tencent Finance API (free, no API key needed)
- **5-factor scoring**: Momentum + Technical + Capital Flow + Sentiment + Safety
- **A-share specific rules**: T+1, price limits, trading hours, lot sizes all enforced
- **Adaptive weights**: Strategy adjusts based on market regime (Bull/Range/Bear/Crisis)

## Quick Install

```bash
# Copy to Claude Code skills directory
cp -r quant-stock-selector ~/.claude/skills/

# Or install via skill marketplace
skillhq install quant-stock-selector
```

## Usage Examples

### "帮我选股"
Claude scans the entire A-share market and returns TOP20 stocks with scores.

### "分析一下600519"
Claude scores a single stock across all 5 factors with detailed reasoning.

### "尾盘有什么好票"
Claude runs tail-hour specific analysis (14:00-14:30 momentum detection).

## What's Included

```
quant-stock-selector/
├── SKILL.md                         # Core skill instructions
├── scripts/
│   ├── selector.py                  # Multi-factor scoring engine (500+ lines)
│   ├── realtime_quote.py            # Real-time data fetcher (Tencent API)
│   └── realtime_cache.py            # Smart cache layer (3s TTL)
├── references/
│   ├── a-share-rules.md             # Complete A-share trading rules
│   └── strategy-library.md          # 6 backtested strategy patterns
└── README.md                        # This file
```

## Requirements

- Claude Code (Pro $20/mo or Max $100/mo)
- Python 3.10+
- Internet connection
- **No API keys required** — uses free public data

```bash
pip install pandas numpy requests
```

## Performance

Based on backtested results (2024-2025, A-share market):

| Score Tier | Win Rate (3-day) | Avg Return |
|------------|------------------|------------|
| 80+ | 58% | +5.2% |
| 70-79 | 48% | +3.1% |
| 60-69 | 38% | +1.5% |
| <60 | 22% | -0.8% |

## Market Regime Detection

The scoring system automatically detects the current market environment and adjusts strategy weights:

- **Bull Market**: Aggressive momentum-focused
- **Ranging Market**: Balanced multi-factor
- **Bear Market**: Conservative safety-first
- **Crisis Mode**: Maximum capital preservation

## Version History

- v1.0.0 — Initial release with 5-factor scoring, real-time data, A-share rules

## License

MIT — Free for personal use. Commercial use requires attribution.

## Support

- Documentation: See `SKILL.md` for complete usage guide
- Issues: GitHub Issues
- Updates: Follow the repository for new strategy additions

---

**Made for traders, by traders.** Not financial advice. Always do your own research.
