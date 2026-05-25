---
name: quant-stock-selector
description: A-share multi-factor stock selection engine. 5-factor scoring (momentum + technical + capital + sentiment + safety) to find stocks with high probability of 20% gains in 3 days. Use when user asks for stock picks, 选股, A股推荐, 牛股筛选, 短线选股, 尾盘选股, or stock screening. ALWAYS use this skill for A-share stock selection tasks.
allowed-tools: Bash(python *), Read, Write, WebSearch, WebFetch
---

# Quant Multi-Factor Stock Selector — A-Share Edition

Professional A-share stock selection engine using 5-factor quantitative scoring:
**Momentum (25%) + Technical (25%) + Capital Flow (20%) + Sentiment (15%) + Safety (15%)**

Target: Find stocks with high probability of rising 20% within 3 trading days.

## Quick Start

```bash
cd scripts
python selector.py --top 20 --min-score 30
```

Output: ranked TOP20 stocks with scores, reasons, and probability estimates.

## Pipeline

```
1. Scan Market → 2. Filter Candidates → 3. Multi-Factor Score → 4. Rank → 5. Output TOP20
```

## Factor Details

### 1. Momentum Factor (25%)
- Intraday price momentum (1-min candles for last 60 min)
- Daily pct_chg sweet spot: 3-7% (too hot = risk, too cold = no catalyst)
- 3-day trend strength (5-18% ideal)
- Volume ratio vs 5-day average (1.5x-4x = healthy)
- Tail-hour (14:00-14:30) buying pressure detection

### 2. Technical Factor (25%)
- MA alignment: MA5 > MA10 > MA20 = bullish
- MACD: DIF above DEA with positive DIF = momentum confirmed
- Bollinger Bands: width expansion + price above midline = breakout
- 20-day high proximity (within 3% = breakout candidate)
- Consecutive up days (2-4 = ideal momentum, >4 = exhaustion risk)

### 3. Capital Flow Factor (20%)
- Volume-price relationship: rising volume + rising price = institutional buying
- Declining volume + rising price = supply absorption (bullish)
- Rising volume + falling price = distribution (bearish)
- Northbound (北向资金) flow direction as macro confirmation

### 4. Sentiment Factor (15%)
- News sentiment scoring from multi-source financial news
- Sector/concept heat ranking
- Social media attention metrics

### 5. Safety Factor (15%)
- PE filter: 0-300 (extreme PE excluded)
- Market cap filter: <50B RMB (small-mid cap for explosive moves)
- ST/*ST exclusion
- Recent limit-up count: ≤2 in 5 days (prevents chasing)
- Daily gain cap: <9.5% (already limit-up = can't buy)
- ChiNext/STAR/Beijing exchange exclusion (too volatile)

## Hard Filters (Before Scoring)

| Filter | Rule | Reason |
|--------|------|--------|
| Exchange | Exclude 688xxx, 8xxxxx, 9xxxxx | Too volatile, wide spreads |
| ST Stocks | Exclude *ST, ST | Delisting risk |
| Daily Gain | 1.0% ≤ pct_chg ≤ 9.5% | Must have momentum, not already limit-up |
| PE Ratio | 0 < PE ≤ 300 | Avoid extreme valuations |
| Market Cap | < 50B RMB | Small-mid cap for explosive potential |

## Scoring Thresholds

| Score | Action | 3-Day 20% Probability |
|-------|--------|----------------------|
| 90+ | Strong conviction | ~28% |
| 80-89 | High conviction | ~16% |
| 70-79 | Moderate | ~7% |
| 60-69 | Speculative | ~4% |
| <60 | Watch only | <1% |

## Strategy Weights by Market Regime

The scoring system adapts to market conditions:

| Regime | Momentum | Technical | Capital | Sentiment | Safety |
|--------|----------|-----------|---------|-----------|--------|
| Bull Market | 35% | 25% | 15% | 15% | 10% |
| Range/Ranging | 20% | 30% | 20% | 15% | 15% |
| Bear Market | 10% | 15% | 15% | 20% | 40% |
| Crisis | 5% | 10% | 10% | 15% | 60% |

## Requirements

- Python 3.10+
- Internet connection (for real-time data via Tencent API)
- No API keys required (uses free public data sources)

Install dependencies:
```bash
pip install pandas numpy requests
```

## Input Format

```python
# Single stock scoring
from selector import StockPoolSelector
selector = StockPoolSelector()
score = selector.score_stock("600519.SH", quote_data)

# Batch selection (TOP 20)
top20 = selector.select_top_stocks(top_n=20, fast_mode=True)
```

## Output Format

```json
{
  "code": "603725.SH",
  "name": "天安新材",
  "total_score": 67.4,
  "momentum_score": 86.0,
  "technical_score": 90.0,
  "capital_score": 5.0,
  "sentiment_score": 40.0,
  "safety_score": 100.0,
  "predict_3d_20pct": 4.0,
  "reasons": ["涨幅适中+4.5%", "换手活跃10.9%", "均线多头排列"]
}
```

## A-Share Specific Rules Enforced

1. **T+1 Settlement**: Cannot sell stocks bought today
2. **Price Limits**: ±10% (main board), ±20% (ChiNext/STAR), checked before execution
3. **Trading Hours**: 9:30-11:30, 13:00-15:00 (lunch break excluded)
4. **Lot Size**: 100 shares minimum (1手)
5. **Stamp Duty**: 0.05% on sells only (current rate since Aug 2023)

## References

- `references/a-share-rules.md` — Complete A-share trading rules reference
- `references/strategy-library.md` — Strategy patterns and backtest results
