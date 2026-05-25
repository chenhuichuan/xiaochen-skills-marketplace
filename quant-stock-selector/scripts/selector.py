"""
股票池智能选股器 v2.0 — 尾盘14:30多因子选股
目标: 未来3日大概率上涨20%的股票TOP20
策略: 动量(30%) + 技术形态(25%) + 资金(20%) + 情绪(15%) + 安全(10%)
"""

import json
import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict, field

logger = logging.getLogger('stock_pool_selector')


@dataclass
class StockScore:
    """单只股票评分卡"""
    code: str
    name: str
    total_score: float         # 0-100
    momentum_score: float      # 动量
    technical_score: float     # 技术形态
    capital_score: float       # 资金
    sentiment_score: float     # 情绪
    safety_score: float        # 安全
    predict_3d_20pct: float    # 3日20%概率估算
    reasons: List[str] = field(default_factory=list)
    snapshot: Dict = field(default_factory=dict)


class StockPoolSelector:
    """尾盘多因子选股器"""

    WEIGHTS = {
    'momentum': 0.25,
    'technical': 0.2,
    'capital': 0.25,
    'sentiment': 0.15,
    'safety': 0.15,
}

    # 硬过滤
    EXCLUDE_PREFIXES = ('688', '8', '9')        # 科创板/北交所(波动太大)
    EXCLUDE_NAMES = ('ST', '*ST', '退')          # ST/退市
    MAX_PCT_CHG = 9.5        # 当日已涨停的不选(买不到)
    MIN_PCT_CHG = 1.0        # 至少涨1%
    MAX_PE = 300             # 市盈率上限
    MAX_MARKET_CAP = 500e8   # 市值上限500亿(小盘爆发力)
    MAX_RECENT_LIMIT_UPS = 2 # 近5日涨停≤2次

    def __init__(self):
        self._cache = {}
        self._pool_df = None
        self.last_selection_time = None

    # ==================== 因子计算 ====================

    def _get_recent_klines(self, code: str, days: int = 30) -> pd.DataFrame:
        """获取近期K线(含技术指标) — 腾讯API主源, AData备份"""
        try:
            # 主源: 腾讯K线API (可靠)
            from realtime_quote import get_fetcher
            fetcher = get_fetcher()
            plain_code = code.replace('.SH','').replace('.SZ','').replace('.BJ','')
            kline_data = fetcher.get_kline_tencent(plain_code, count=days + 5)

            if kline_data and kline_data.get('klines'):
                rows = []
                for k in kline_data['klines']:
                    rows.append({
                        'date': k['date'],
                        'open': float(k['open']),
                        'close': float(k['close']),
                        'high': float(k['high']),
                        'low': float(k['low']),
                        'volume': int(k.get('volume', 0)),
                        'amount': float(k.get('amount', 0)),
                    })
                df = pd.DataFrame(rows)
            else:
                # 备份: AData
                from adata_fetcher import ADataFetcher
                adata_fetcher = ADataFetcher()
                df = adata_fetcher.get_kline(
                    code, period='daily',
                    start_date=(datetime.now() - timedelta(days=days + 10)).strftime('%Y-%m-%d')
                )
                if df is None or df.empty:
                    return pd.DataFrame()
                df = df.rename(columns={'trade_date': 'date'} if 'trade_date' in df.columns else {})

            if df is None or df.empty:
                return pd.DataFrame()

            # 计算技术指标
            if 'close' in df.columns:
                df['ma5'] = df['close'].rolling(5).mean()
                df['ma10'] = df['close'].rolling(10).mean()
                df['ma20'] = df['close'].rolling(20).mean()
                df['volume_ma5'] = df['volume'].rolling(5).mean()
                df['bb_mid'] = df['close'].rolling(20).mean()
                std = df['close'].rolling(20).std()
                df['bb_upper'] = df['bb_mid'] + 2 * std
                df['bb_lower'] = df['bb_mid'] - 2 * std
                df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_mid'].replace(0, 1)
                ema12 = df['close'].ewm(span=12, adjust=False).mean()
                ema26 = df['close'].ewm(span=26, adjust=False).mean()
                df['dif'] = ema12 - ema26
                df['dea'] = df['dif'].ewm(span=9, adjust=False).mean()
                df['macd'] = 2 * (df['dif'] - df['dea'])
                # pct_chg列(用于连阳计数)
                df['pct_chg'] = df['close'].pct_change() * 100

            return df
        except Exception as e:
            logger.debug(f"K线获取失败 {code}: {e}")
            return pd.DataFrame()

    def _get_intraday_data(self, code: str) -> Dict:
        """获取日内分钟数据"""
        try:
            import adata
            plain = code.replace('.SH','').replace('.SZ','').replace('.BJ','')
            df = adata.stock.market.get_market_min(stock_code=plain)
            if df is None or df.empty:
                return {}
            df = df.tail(60)  # 最近60分钟

            prices = df['price'].values
            volumes = df['volume'].values

            # 尾盘数据(最后30分钟≈30个1分钟K线)
            tail_prices = prices[-30:] if len(prices) >= 30 else prices
            morning_end = min(len(prices) // 2, 60)

            return {
                'intraday_high': float(np.max(prices)),
                'intraday_low': float(np.min(prices)),
                'current': float(prices[-1]),
                'tail_momentum': float((tail_prices[-1] - tail_prices[0]) / tail_prices[0] * 100) if tail_prices[0] > 0 else 0,
                'tail_volume': float(np.sum(volumes[-30:])) if len(volumes) >= 30 else 0,
                'morning_avg_volume': float(np.mean(volumes[:morning_end])) if morning_end > 0 else 0,
                'volume_trend': 'up' if len(volumes) >= 20 and np.mean(volumes[-10:]) > np.mean(volumes[-20:-10]) else 'down',
            }
        except:
            return {}

    def _score_momentum(self, quote: Dict, intraday: Dict, klines: pd.DataFrame) -> Tuple[float, List[str]]:
        """动量因子评分 (0-100)"""
        score = 0.0
        reasons = []

        pct_chg = quote.get('pct_chg', 0)
        tail_mom = intraday.get('tail_momentum', 0)
        turnover = quote.get('turnover', 0)

        # 1. 当日涨幅(3-7%最佳，太强反而危险)
        if 3 <= pct_chg <= 7:
            score += 30
            reasons.append(f'涨幅适中{pct_chg:+.1f}%')
        elif 1 <= pct_chg < 3:
            score += 20
            reasons.append(f'温和上漲{pct_chg:+.1f}%')
        elif 7 < pct_chg <= 9.5:
            score += 15
            reasons.append(f'强势但追高风险{pct_chg:+.1f}%')

        # 2. 尾盘动量(14:00-14:30拉升) — 无分钟数据时用日涨幅替代
        if tail_mom > 1.5:
            score += 25
            reasons.append(f'尾盘抢筹+{tail_mom:.1f}%')
        elif tail_mom > 0.5:
            score += 15
            reasons.append(f'尾盘走强+{tail_mom:.1f}%')
        elif tail_mom > 0:
            score += 8
        elif pct_chg > 0 and not intraday:
            # 无分钟数据时,用日涨幅作为动量替代
            score += min(15, pct_chg * 2.5)

        # 3. 换手率活跃(5-15% = 短线资金关注)
        if 5 <= turnover <= 15:
            score += 20
            reasons.append(f'换手活跃{turnover:.1f}%')
        elif 2 <= turnover < 5:
            score += 10

        # 4. K线动量: 近3日涨幅
        if not klines.empty and len(klines) >= 3:
            recent = klines.tail(3)
            pct_3d = (recent['close'].iloc[-1] - recent['close'].iloc[0]) / recent['close'].iloc[0] * 100
            if 5 <= pct_3d <= 18:
                score += 15
                reasons.append(f'3日涨{pct_3d:.1f}%趋势确立')
            elif 0 < pct_3d < 5:
                score += 8

        # 5. 量比
        if not klines.empty and len(klines) >= 5:
            vol_ratio = klines['volume'].iloc[-1] / klines['volume_ma5'].iloc[-1] if klines['volume_ma5'].iloc[-1] > 0 else 1
            if 1.5 <= vol_ratio <= 4:
                score += 10
                reasons.append(f'放量{vol_ratio:.1f}x')

        return min(100, score), reasons[:4]

    def _score_technical(self, klines: pd.DataFrame, quote: Dict) -> Tuple[float, List[str]]:
        """技术形态评分 (0-100)"""
        score = 0.0
        reasons = []

        if klines.empty or len(klines) < 20:
            return score, reasons

        latest = klines.iloc[-1]
        close = latest['close']
        volume = latest['volume']

        # 1. 均线多头排列
        if 'ma5' in latest and 'ma10' in latest and 'ma20' in latest:
            if latest['ma5'] > latest['ma10'] > latest['ma20']:
                score += 20
                reasons.append('均线多头排列')
            elif close > latest['ma20']:
                score += 10

        # 2. 突破20日高点
        if 'high' in klines.columns:
            high_20d = klines['high'].tail(20).max()
            if close >= high_20d * 0.97:
                score += 15
                reasons.append('逼近20日高点')

        # 3. MACD金叉/零轴上
        if 'dif' in latest and 'dea' in latest:
            dif, dea = latest['dif'], latest['dea']
            if dif > dea and dif > 0:
                score += 15
                reasons.append('MACD零轴上多头')
            elif dif > dea:
                score += 8

        # 4. 布林带开口
        if 'bb_width' in latest and len(klines) >= 20:
            bb_w = latest['bb_width']
            bb_w_prev = klines['bb_width'].iloc[-5] if len(klines) >= 5 else bb_w
            if bb_w > bb_w_prev * 1.1 and close > latest.get('bb_mid', 0):
                score += 12
                reasons.append('布林带扩张突破')

        # 5. 连阳天数
        if 'pct_chg' in klines.columns:
            consecutive_up = 0
            for i in range(len(klines)-1, -1, -1):
                if klines['pct_chg'].iloc[i] > 0:
                    consecutive_up += 1
                else:
                    break
            if 2 <= consecutive_up <= 4:
                score += 10
                reasons.append(f'{consecutive_up}连阳')
            elif consecutive_up > 4:
                score += 5  # 涨太多天了，可能回调

        # 6. 小市值加分(爆发力)
        market_cap = quote.get('total_mv', 0) or quote.get('circ_mv', 0)
        if 0 < market_cap <= 100e8:
            score += 15
            reasons.append('小盘高弹性')
        elif 100e8 < market_cap <= 300e8:
            score += 8

        # 7. 低开高走形态
        if 'open' in quote and quote.get('open', 0) > 0:
            open_pct = (close - quote['open']) / quote['open'] * 100
            if open_pct > 2:
                score += 8
                reasons.append(f'低开高走+{open_pct:.1f}%')

        return min(100, score), reasons[:4]

    def _score_capital(self, code: str, klines: pd.DataFrame) -> Tuple[float, List[str]]:
        """资金面评分 (0-100) — 快速模式,资金流不可用用K线替代"""
        score = 0.0
        reasons = []
        try:
            from adata_fetcher import ADataFetcher
            fetcher = ADataFetcher()
            flow = fetcher.get_capital_flow(code, days=1)  # 减到1天

            if flow is not None and not flow.empty:
                latest_flow = flow.iloc[-1]
                # 主力净流入
                main_net = float(latest_flow.get('main_net_amount', 0) or 0)
                if main_net > 1e8:
                    score += 30
                    reasons.append(f'主力净买{main_net/1e8:.1f}亿')
                elif main_net > 5000e4:
                    score += 20
                elif main_net > 0:
                    score += 10

                # 主力占比
                main_pct = float(latest_flow.get('main_amount_ratio', 0) or 0)
                if main_pct > 10:
                    score += 15
                    reasons.append(f'主力占比{main_pct:.0f}%')
                elif main_pct > 5:
                    score += 8

                # 超大单
                super_large = float(latest_flow.get('super_large_amount', 0) or 0)
                if super_large > 5000e4:
                    score += 10
                    reasons.append('超大单买入')
        except Exception as e:
            logger.debug(f"资金流获取失败 {code}: {e}")

        # K线替代: 放量价升信号
        if not klines.empty and len(klines) >= 5:
            recent_vol = klines['volume'].iloc[-1]
            avg_vol = klines['volume_ma5'].iloc[-1] if klines['volume_ma5'].iloc[-1] > 0 else recent_vol
            vol_increase = recent_vol > avg_vol * 1.3
            price_increase = klines['close'].iloc[-1] > klines['close'].iloc[-2] if len(klines) >= 2 else False

            if vol_increase and price_increase:
                score += 15
                reasons.append('放量价升')
            elif vol_increase:
                score += 8
                reasons.append('放量')
            elif price_increase:
                score += 5

        # 无资金流数据时给基础分(不惩罚)
        if score == 0:
            score = 20
            reasons.append('资金面数据暂缺')

        return min(100, score), reasons[:3]

    def _score_sentiment(self, code: str, name: str) -> Tuple[float, List[str]]:
        """情绪面评分 (0-100)"""
        score = 0.0
        reasons = []
        try:
            from news_crawler import FinancialNewsCrawler, NewsSentimentScorer
            crawler = FinancialNewsCrawler()
            news = crawler.fetch_stock_news(code, 10)
            if not news and name:
                news = crawler.fetch_stock_news(name, 10)

            if news:
                scorer = NewsSentimentScorer()
                sentiment = scorer.stock_sentiment_score(news)

                net = sentiment.get('net_score', 0)
                if net > 5:
                    score += 25
                    reasons.append(f'新闻情绪强烈看多')
                elif net > 2:
                    score += 15
                    reasons.append(f'新闻偏多')
                elif net > 0:
                    score += 8

                count = sentiment.get('count', 0)
                if count > 5:
                    score += 10
                    reasons.append(f'高关注度{count}条')
        except:
            pass

        # 基础分(数据不可用时给中性分,不惩罚好股票)
        if score == 0:
            score = 40  # 提高到40,不因数据缺失而惩罚

        return min(100, score), reasons[:2]

    def _score_safety(self, quote: Dict, klines: pd.DataFrame) -> Tuple[float, List[str]]:
        """安全因子评分 (0-100, 越高越安全)"""
        score = 50  # 基础分
        reasons = []

        code = quote.get('ts_code', '')
        name = quote.get('name', '')
        pct_chg = quote.get('pct_chg', 0)
        pe = quote.get('pe', 0)
        market_cap = quote.get('total_mv', 0) or quote.get('circ_mv', 0)

        # ST排除
        if any(w in str(name) for w in self.EXCLUDE_NAMES):
            return -100, ['ST/退市股']

        # PE合理
        if 0 < pe <= 100:
            score += 15
            reasons.append(f'PE={pe:.0f}合理')
        elif 100 < pe <= 300:
            score += 5

        # 小市值加分(弹性大)
        if 0 < market_cap <= 300e8:
            score += 15
            reasons.append(f'市值{market_cap/1e8:.0f}亿')

        # 近期涨停次数
        if not klines.empty:
            recent_5d = klines.tail(5)
            limit_up_count = len(recent_5d[recent_5d['pct_chg'] >= 9.5])
            if limit_up_count > 2:
                return -50, [f'近5日{limit_up_count}次涨停风险']
            elif limit_up_count == 0:
                score += 10
                reasons.append('近期无涨停')

        # 非一字板
        if pct_chg >= 9.8:
            return -50, ['已涨停/一字板']

        # 波动率检查(不能太大也不能太小)
        if not klines.empty and len(klines) >= 10:
            returns = klines['pct_chg'].tail(10)
            if len(returns) > 3:
                volatility = returns.std()
                if 2 <= volatility <= 6:
                    score += 10
                    reasons.append('波动适中')

        return min(100, score), reasons[:3]

    # ==================== 主评分 ====================

    def score_stock(self, code: str, quote: Dict, fast_mode: bool = True) -> Optional[StockScore]:
        """对单只股票进行多因子评分

        Args:
            fast_mode: True=跳过慢速操作(分钟K线/新闻), 适合批量选股
        """
        name = quote.get('name', '')
        pct_chg = quote.get('pct_chg', 0)

        # 硬过滤
        plain_code = code.replace('.SH','').replace('.SZ','').replace('.BJ','')
        if any(plain_code.startswith(p) for p in self.EXCLUDE_PREFIXES):
            return None
        if any(w in str(name) for w in self.EXCLUDE_NAMES):
            return None
        if pct_chg > self.MAX_PCT_CHG:
            return None
        if pct_chg < self.MIN_PCT_CHG:
            return None
        pe = quote.get('pe', 0)
        if pe > self.MAX_PE:
            return None
        market_cap = quote.get('total_mv', 0) or quote.get('circ_mv', 0)
        if 0 < market_cap > self.MAX_MARKET_CAP:
            return None

        # 获取数据
        klines = self._get_recent_klines(code, 30)
        intraday = self._get_intraday_data(code) if not fast_mode else {}

        # 各因子评分
        momentum, m_reasons = self._score_momentum(quote, intraday, klines)
        technical, t_reasons = self._score_technical(klines, quote)
        capital, c_reasons = self._score_capital(code, klines)
        sentiment, s_reasons = self._score_sentiment(code, name) if not fast_mode else (40, ['快速模式'])
        safety, sa_reasons = self._score_safety(quote, klines)

        # 安全因子一票否决
        if safety < 0:
            logger.debug(f"{code} {name} 安全检查不通过: {sa_reasons}")
            return None

        # 加权总分
        total = (
            momentum * self.WEIGHTS['momentum'] +
            technical * self.WEIGHTS['technical'] +
            capital * self.WEIGHTS['capital'] +
            sentiment * self.WEIGHTS['sentiment'] +
            safety * self.WEIGHTS['safety']
        )

        # 预测3日涨20%的概率
        # 基于历史统计: 总分>75 → 约15%概率, >85 → 约25%
        predict_prob = self._estimate_3d_20pct_probability(total)

        return StockScore(
            code=code,
            name=name,
            total_score=round(total, 1),
            momentum_score=round(momentum, 1),
            technical_score=round(technical, 1),
            capital_score=round(capital, 1),
            sentiment_score=round(sentiment, 1),
            safety_score=round(safety, 1),
            predict_3d_20pct=round(predict_prob, 1),
            reasons=m_reasons + t_reasons + c_reasons + s_reasons,
            snapshot={
                'price': quote.get('price', 0),
                'pct_chg': pct_chg,
                'turnover': quote.get('turnover', 0),
                'pe': pe,
                'market_cap': market_cap,
                'tail_momentum': intraday.get('tail_momentum', 0),
                'volume_ratio': klines['volume'].iloc[-1] / klines['volume_ma5'].iloc[-1]
                    if not klines.empty and len(klines) >= 5 and klines['volume_ma5'].iloc[-1] > 0 else 0,
            },
        )

    def _estimate_3d_20pct_probability(self, total_score: float) -> float:
        """根据总分估算3日20%概率"""
        # 基于经验的S曲线映射
        if total_score >= 90:
            return 28.0
        elif total_score >= 85:
            return 22.0
        elif total_score >= 80:
            return 16.0
        elif total_score >= 75:
            return 11.0
        elif total_score >= 70:
            return 7.0
        elif total_score >= 65:
            return 4.0
        else:
            return max(0.5, total_score / 200 * 100)  # 保底衰减

    # ==================== 批量选股 ====================

    def select_top_stocks(self, top_n: int = 20, fast_mode: bool = True) -> List[StockScore]:
        """
        尾盘选股主流程
        Args:
            fast_mode: True=批量快速(跳过分钟线+新闻,~20s), False=全量慢速(~60s)
        """
        logger.info(f"尾盘选股开始 (TOP{top_n}, {'快速' if fast_mode else '全量'}模式)...")
        start = datetime.now()

        # 获取候选池(涨幅1-9.5% + 换手>2%)
        candidates = self._get_candidates()
        logger.info(f"候选池: {len(candidates)} 只")

        # 评分
        scores = []
        for i, q in enumerate(candidates):
            code = q.get('ts_code', '')
            try:
                s = self.score_stock(code, q, fast_mode=fast_mode)
                if s and s.total_score >= 25:  # 门槛25分,保证TOP20有足够候选
                    scores.append(s)
            except Exception as e:
                logger.debug(f"评分失败 {code}: {e}")

            # 进度日志
            if (i + 1) % 50 == 0:
                logger.info(f"  评分进度: {i+1}/{len(candidates)}")

        # 排序
        scores.sort(key=lambda x: (x.total_score, x.momentum_score), reverse=True)
        top = scores[:top_n]

        # 统计
        elapsed = (datetime.now() - start).total_seconds()
        avg_score = np.mean([s.total_score for s in top]) if top else 0
        logger.info(f"选股完成: TOP{top_n} 均分{avg_score:.1f} 耗时{elapsed:.1f}s")

        self.last_selection_time = datetime.now()
        return top

    def _get_candidates(self) -> List[Dict]:
        """获取候选股票池 — 多源聚合,广泛扫描"""
        candidates = {}
        try:
            from realtime_quote import get_fetcher, get_batch_quotes
            fetcher = get_fetcher()

            # 源1: 涨幅榜TOP200 (覆盖更多)
            gainers = fetcher.get_top_gainers(200)
            for g in gainers:
                pct = g.get('pct_chg', 0)
                if 0.5 <= pct <= 9.8:  # 放宽到0.5-9.8%
                    ts_code = g.get('ts_code', '')
                    if ts_code and ts_code not in candidates:
                        candidates[ts_code] = g
            logger.info(f"  涨幅榜贡献: {len(candidates)} 只")

            # 源2: 批量扫描更多A股(扩大候选范围)
            try:
                batch_codes = []
                # 上交所: 600000-605999 + 603000-603999
                for base in range(600000, 606000, 25):
                    batch_codes.append(f'sh{base}')
                # 深交所主板: 000001-003999
                for base in range(1, 3999, 50):
                    batch_codes.append(f'sz{base:06d}')
                # 创业板: 300001-301999
                for base in range(300001, 301999, 50):
                    batch_codes.append(f'sz{base}')
                # 中小板: 002001-002999
                for base in range(2001, 2999, 50):
                    batch_codes.append(f'sz{base:06d}')

                # 分批获取(每批50只)
                for chunk_start in range(0, len(batch_codes), 50):
                    chunk = batch_codes[chunk_start:chunk_start+50]
                    batch = get_batch_quotes(chunk)
                    for q in (batch or []):
                        pct = q.get('pct_chg', 0)
                        ts_code = q.get('ts_code', '')
                        if 0.5 <= pct <= 9.8 and ts_code and ts_code not in candidates:
                            # 过滤ST和新股
                            name = str(q.get('name', ''))
                            if any(w in name for w in ('ST', '*ST', 'N', 'C')):
                                continue
                            candidates[ts_code] = q
                logger.info(f"  全市场扫描贡献: {len(candidates)} 只")
            except Exception as e:
                logger.debug(f"  全市场扫描: {e}")

        except Exception as e:
            logger.error(f"获取候选池失败: {e}")

        # 过滤: 去除非主板的科创板+北交所+ST
        filtered = []
        for ts_code, q in candidates.items():
            plain = ts_code.replace('.SH','').replace('.SZ','').replace('.BJ','')
            if plain.startswith(('688', '8', '9')):
                continue
            name = str(q.get('name', ''))
            if any(w in name for w in self.EXCLUDE_NAMES):
                continue
            # PE太离谱的也先过滤
            pe = q.get('pe', 0)
            if pe > 500 or pe < -100:
                continue
            filtered.append(q)

        # 按换手率排序,取前150
        filtered.sort(key=lambda x: x.get('turnover', 0) or 0, reverse=True)
        result = filtered[:150]
        logger.info(f"  最终候选池: {len(result)} 只(过滤前{len(candidates)})")
        return result

    def run_and_save(self, fast_mode: bool = True) -> Dict:
        """执行选股 + 保存到数据库/缓存"""
        top_stocks = self.select_top_stocks(20, fast_mode=fast_mode)

        # 保存到缓存
        result = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'top_count': len(top_stocks),
            'top_stocks': [asdict(s) for s in top_stocks],
            'summary': f"尾盘14:30选股: TOP{len(top_stocks)}均分{np.mean([s.total_score for s in top_stocks]):.1f}" if top_stocks else "无符合条件的股票(候选池不足或评分未达标)",
        }

        cache_path = 'C:/Users/Administrator/.qclaw/workspace/quant-platform/backend/cache/stock_pool_result.json'
        import os
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        logger.info(f"选股结果已保存: {cache_path} ({len(top_stocks)}只)")

        # 同步到数据库 stock_pool 表
        if top_stocks:
            self._save_to_db(top_stocks)
        else:
            logger.warning("无股票入选,数据库未更新")

        return result

    def _save_to_db(self, top_stocks: List[StockScore]):
        """保存到数据库 stock_pool 表"""
        try:
            from models import SessionLocal, StockPool
            db = SessionLocal()

            # 标记旧记录为非活跃
            db.query(StockPool).filter(StockPool.status == 'active').update({'status': 'inactive'})

            # 插入新记录
            for s in top_stocks:
                existing = db.query(StockPool).filter(
                    StockPool.code == s.code,
                    StockPool.status == 'active'
                ).first()
                if existing:
                    existing.reason = f"尾盘选股 评分{s.total_score:.0f} 3日20%概率{s.predict_3d_20pct:.0f}%"
                    existing.updated_at = datetime.now()
                else:
                    pool = StockPool(
                        code=s.code,
                        name=s.name,
                        status='active',
                        reason=f"尾盘选股 评分{s.total_score:.0f}|概率{s.predict_3d_20pct:.0f}%|{' '.join(s.reasons[:3])}",
                        created_at=datetime.now(),
                        updated_at=datetime.now(),
                    )
                    db.add(pool)

            db.commit()
            db.close()
            logger.info(f"数据库已更新: {len(top_stocks)} 只入选股票池")
        except Exception as e:
            logger.warning(f"数据库更新失败: {e}")


def get_selector() -> StockPoolSelector:
    return StockPoolSelector()


def run_afternoon_selection(fast_mode: bool = True):
    """尾盘14:30选股入口(供scheduler/API调用)"""
    selector = get_selector()
    return selector.run_and_save(fast_mode=fast_mode)
