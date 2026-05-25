# A-Share Trading Rules Reference

## T+1 Settlement
- Stocks bought today CANNOT be sold today
- Only shares held from previous trading days are sellable
- Implementation: check today's buy trades, subtract from sellable quantity

## Price Limits
| Board | Code Prefix | Limit |
|-------|-------------|-------|
| Main Board (SH) | 60xxxx | ±10% |
| Main Board (SZ) | 00xxxx | ±10% |
| ChiNext (创业板) | 30xxxx | ±20% |
| STAR Market (科创板) | 688xxx | ±20% |
| Beijing Exchange (北交所) | 8xxxxx | ±30% |
| ST Stocks | *ST/ST | ±5% |

## Trading Hours
- Morning: 09:30 - 11:30
- Afternoon: 13:00 - 15:00
- Lunch break: 11:30 - 13:00 (NO trading)
- Call auction (集合竞价): 09:15-09:25, 14:57-15:00

## Trading Units
- 1 lot (手) = 100 shares
- Orders must be in multiples of 100 shares
- Minimum order: 100 shares (1 lot)

## Transaction Costs
| Cost | Rate | Notes |
|------|------|-------|
| Commission | 0.025% (万2.5) | Min ¥5 per trade |
| Stamp Duty | 0.05% (万5) | Sell only (since Aug 2023) |
| Transfer Fee | 0.001% | Both buy and sell |

## Circuit Breakers
- Index circuit breakers at ±7% and ±13% (rarely triggered)
- Individual stock circuit breaker = price limit

## Short Selling Restrictions
- Retail investors cannot short sell A-shares
- Only qualified institutional investors via securities lending

## Margin Trading (融资融券)
- Available for designated stocks only (typically 900+ stocks)
- Margin ratio: typically 1:1 (up to 100% leverage)
- Interest rate: ~8.35% annually
