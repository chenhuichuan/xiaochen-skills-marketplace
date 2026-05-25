"""
A股实时行情获取模块
数据源：腾讯财经（主）+ 东方财富（备）+ 新浪（备2）
支持：实时报价、涨跌排行、指数行情、板块行情
"""

import json
import re
import time
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class RealtimeQuoteFetcher:
    """A股实时行情获取器"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://finance.qq.com/',
        })

    # ==================== 代码格式转换 ====================

    @staticmethod
    def to_tencent_code(code: str) -> str:
        """转换为腾讯格式: 600519 -> sh600519"""
        code = code.strip().upper()
        if '.' in code:
            num, prefix = code.split('.')
        elif code.startswith('SZ') or code.startswith('SH') or code.startswith('BJ'):
            return code.lower()
        else:
            num = code
            if num.startswith('6') or num.startswith('9'):
                prefix = 'SH'
            elif num.startswith('0') or num.startswith('3'):
                prefix = 'SZ'
            elif num.startswith('8') or num.startswith('4'):
                prefix = 'BJ'
            else:
                prefix = 'SZ'
        return f"{prefix.lower()}{num}"

    @staticmethod
    def normalize_code(raw_code: str) -> str:
        """统一为 000001.SZ 格式"""
        code = raw_code.strip().upper()
        if '.' in code and len(code.split('.')[0]) == 6:
            return code
        if code.startswith('SZ') or code.startswith('SH') or code.startswith('BJ'):
            prefix, num = code[:2], code[2:]
            return f"{num}.{prefix}"
        num = code
        if num.startswith('6') or num.startswith('9'):
            return f"{num}.SH"
        elif num.startswith('0') or num.startswith('3'):
            return f"{num}.SZ"
        elif num.startswith('8') or num.startswith('4'):
            return f"{num}.BJ"
        return code

    # ==================== 腾讯财经API ====================

    def _parse_tencent_quote(self, raw: str) -> Optional[Dict[str, Any]]:
        """解析腾讯行情数据"""
        try:
            match = re.search(r'"([^"]*)"', raw)
            if not match:
                return None
            fields = match.group(1).split('~')
            if len(fields) < 48:
                return None

            name = fields[1]
            code = fields[2]
            price = float(fields[3]) if fields[3] else 0
            pre_close = float(fields[4]) if fields[4] else 0
            open_price = float(fields[5]) if fields[5] else 0
            volume = int(float(fields[6])) if fields[6] else 0  # 手
            outer_vol = int(float(fields[7])) if fields[7] else 0
            inner_vol = int(float(fields[8])) if fields[8] else 0
            high = float(fields[33]) if fields[33] else 0
            low = float(fields[34]) if fields[34] else 0
            pct_chg = float(fields[32]) if fields[32] else 0
            change = float(fields[31]) if fields[31] else 0
            amount = float(fields[37]) if fields[37] else 0  # 万
            turnover = float(fields[38]) if fields[38] else 0  # 换手率%
            pe = float(fields[39]) if fields[39] else 0
            total_mv = float(fields[45]) if fields[45] else 0  # 总市值(万)
            circ_mv = float(fields[44]) if fields[44] else 0  # 流通市值(万)
            amplitude = float(fields[43]) if fields[43] else 0  # 振幅%
            pb = float(fields[46]) if fields[46] else 0

            # 确定市场前缀
            market_prefix = raw.split('_')[1].split('=')[0][:2].upper()  # sh/sz
            ts_code = f"{code}.{market_prefix}"

            return {
                'ts_code': ts_code,
                'symbol': code,
                'name': name,
                'price': price,
                'open': open_price,
                'high': high,
                'low': low,
                'pre_close': pre_close,
                'change': change,
                'pct_chg': pct_chg,
                'volume': volume,  # 手
                'amount': amount * 10000,  # 转为元
                'turnover': turnover,
                'pe': pe,
                'pb': pb,
                'total_mv': total_mv * 10000,  # 转为元
                'circ_mv': circ_mv * 10000,
                'amplitude': amplitude,
                'source': 'tencent',
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }
        except Exception as e:
            logger.warning(f"解析腾讯行情数据失败: {e}")
            return None

    def get_quote_tencent(self, code: str) -> Optional[Dict[str, Any]]:
        """获取单只股票实时行情（腾讯财经）"""
        try:
            tencent_code = self.to_tencent_code(code)
            url = f"https://qt.gtimg.cn/q={tencent_code}"
            resp = self.session.get(url, timeout=5)
            resp.encoding = 'gbk'
            return self._parse_tencent_quote(resp.text)
        except Exception as e:
            logger.warning(f"腾讯获取 {code} 行情失败: {e}")
            return None

    def get_batch_quotes_tencent(self, codes: List[str]) -> List[Dict[str, Any]]:
        """批量获取多只股票行情（腾讯财经，最多50只/次）"""
        results = []
        # 分批请求，每批50只
        for i in range(0, len(codes), 50):
            batch = codes[i:i+50]
            tencent_codes = [self.to_tencent_code(c) for c in batch]
            url = f"https://qt.gtimg.cn/q={','.join(tencent_codes)}"
            try:
                resp = self.session.get(url, timeout=10)
                resp.encoding = 'gbk'
                lines = resp.text.strip().split(';')
                for line in lines:
                    line = line.strip()
                    if not line or '=' not in line:
                        continue
                    quote = self._parse_tencent_quote(line)
                    if quote:
                        results.append(quote)
            except Exception as e:
                logger.error(f"腾讯批量获取行情失败: {e}")
        return results

    # ==================== 东方财富排行API ====================

    def get_rank_sina(self, sort: str = 'changepercent', asc: int = 0,
                       count: int = 50, node: str = 'hs_a') -> List[Dict[str, Any]]:
        """
        新浪财经排行接口
        
        sort: changepercent=涨跌幅, amount=成交额, turnoverratio=换手率, trade=最新价
        asc: 0=降序, 1=升序
        node: hs_a=沪深A股, sh_a=沪A, sz_a=深A, cyb=创业板
        """
        try:
            url = 'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData'
            params = {
                'page': 1,
                'num': count,
                'sort': sort,
                'asc': asc,
                'node': node,
                'symbol': '',
                '_s_r_a': 'auto',
            }
            resp = self.session.get(url, params=params, timeout=10)
            data = resp.json()

            results = []
            for item in data:
                symbol = item.get('symbol', '')  # sh600519
                code_num = item.get('code', '')
                prefix = 'SH' if symbol.startswith('sh') else 'SZ'

                results.append({
                    'ts_code': f"{code_num}.{prefix}",
                    'symbol': code_num,
                    'name': item.get('name', ''),
                    'price': float(item.get('trade', 0)),
                    'pct_chg': float(item.get('changepercent', 0)),
                    'change': float(item.get('pricechange', 0)),
                    'open': float(item.get('open', 0)),
                    'high': float(item.get('high', 0)),
                    'low': float(item.get('low', 0)),
                    'pre_close': float(item.get('settlement', 0)),
                    'volume': int(float(item.get('volume', 0))),  # 股
                    'amount': float(item.get('amount', 0)),  # 元
                    'turnover': float(item.get('turnoverratio', 0)),
                    'pe': float(item.get('per', 0)) if item.get('per') else 0,
                    'pb': float(item.get('pb', 0)) if item.get('pb') else 0,
                    'total_mv': float(item.get('mktcap', 0)) * 10000 if item.get('mktcap') else 0,  # 万->元
                    'circ_mv': float(item.get('nmc', 0)) * 10000 if item.get('nmc') else 0,
                    'source': 'sina',
                })
            return results
        except Exception as e:
            logger.error(f"新浪排行获取失败: {e}")
            return []

    # ==================== 统一接口 ====================

    def get_realtime_quote(self, code: str) -> Optional[Dict[str, Any]]:
        """获取单只股票实时行情"""
        quote = self.get_quote_tencent(code)
        if quote and quote.get('price', 0) > 0:
            return quote
        logger.warning(f"获取 {code} 行情失败")
        return None

    def get_realtime_quotes(self, codes: List[str]) -> List[Dict[str, Any]]:
        """批量获取多只股票实时行情"""
        return self.get_batch_quotes_tencent(codes)

    def get_top_gainers(self, count: int = 20) -> List[Dict[str, Any]]:
        """获取涨幅排行榜"""
        return self.get_rank_sina('changepercent', 0, count)

    def get_top_losers(self, count: int = 20) -> List[Dict[str, Any]]:
        """获取跌幅排行榜"""
        return self.get_rank_sina('changepercent', 1, count)

    def get_top_volume(self, count: int = 20) -> List[Dict[str, Any]]:
        """获取成交额排行榜"""
        return self.get_rank_sina('amount', 0, count)

    def get_top_turnover(self, count: int = 20) -> List[Dict[str, Any]]:
        """获取换手率排行榜"""
        return self.get_rank_sina('turnoverratio', 0, count)

    # ==================== 指数行情 ====================

    def get_index_quote(self, index_code: str = '000001') -> Optional[Dict[str, Any]]:
        """
        获取指数实时行情（腾讯财经）
        000001=上证指数, 399001=深证成指, 399006=创业板指
        """
        index_map = {
            '000001': 'sh000001',
            '399001': 'sz399001',
            '399006': 'sz399006',
        }
        tencent_code = index_map.get(index_code, f'sh{index_code}')

        try:
            url = f"https://qt.gtimg.cn/q={tencent_code}"
            resp = self.session.get(url, timeout=5)
            resp.encoding = 'gbk'

            match = re.search(r'"([^"]*)"', resp.text)
            if not match:
                return None
            fields = match.group(1).split('~')
            if len(fields) < 40:
                return None

            price = float(fields[3]) if fields[3] else 0
            pre_close = float(fields[4]) if fields[4] else 0

            return {
                'code': index_code,
                'name': fields[1],
                'price': price,
                'open': float(fields[5]) if fields[5] else 0,
                'high': float(fields[33]) if fields[33] else 0,
                'low': float(fields[34]) if fields[34] else 0,
                'pre_close': pre_close,
                'change': float(fields[31]) if fields[31] else 0,
                'pct_chg': float(fields[32]) if fields[32] else 0,
                'volume': int(float(fields[6])) if fields[6] else 0,
                'amount': float(fields[37]) * 10000 if fields[37] else 0,
                'source': 'tencent',
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }
        except Exception as e:
            logger.error(f"获取指数 {index_code} 行情失败: {e}")
            return None

    def get_market_overview(self) -> Dict[str, Any]:
        """获取市场概览（三大指数）"""
        sh = self.get_index_quote('000001')
        sz = self.get_index_quote('399001')
        cy = self.get_index_quote('399006')

        return {
            'shanghai': sh,
            'shenzhen': sz,
            'chinext': cy,
            'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }

    # ==================== 全市场股票列表 ====================

    def _fetch_market_node(self, node: str, exclude_st: bool, max_pages: int) -> Dict[str, Dict]:
        """拉取单个新浪市场板块的所有股票"""
        stocks = {}
        consecutive_fails = 0
        for page in range(1, max_pages + 1):
            if consecutive_fails >= 5:
                logger.warning(f"{node} 连续{consecutive_fails}次失败，停止获取")
                break
            try:
                url = 'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData'
                params = {
                    'page': page,
                    'num': 100,
                    'sort': 'symbol',
                    'asc': 1,
                    'node': node,
                    'symbol': '',
                    '_s_r_a': 'auto',
                }
                resp = self.session.get(url, params=params, timeout=15)
                data = resp.json()

                if not data or not isinstance(data, list) or len(data) == 0:
                    break

                for item in data:
                    symbol = item.get('symbol', '')
                    code_num = item.get('code', '')
                    name = item.get('name', '')
                    industry = item.get('industry', '')

                    if exclude_st and ('ST' in name.upper() or '*ST' in name.upper()):
                        continue

                    if code_num not in stocks:
                        prefix = 'SH' if symbol.startswith('sh') else 'SZ' if symbol.startswith('sz') else 'BJ'
                        stocks[code_num] = {
                            'code': f"{code_num}.{prefix}",
                            'symbol': code_num,
                            'name': name,
                            'prefix': prefix.lower(),
                            'tencent_code': f"{prefix.lower()}{code_num}",
                            'industry': industry,
                        }

                if len(data) < 100:
                    break

            except Exception as e:
                consecutive_fails += 1
                logger.warning(f"获取 {node} 第{page}页失败: {e}")
                time.sleep(2)  # 失败后等久一点
                continue

            consecutive_fails = 0  # 成功时重置
            time.sleep(0.35)  # 页间延迟，防止被限流

        return stocks

    # ==================== 腾讯K线数据 ====================

    def get_kline_tencent(self, code: str, period: str = 'day', count: int = 320) -> Optional[Dict]:
        """
        获取K线数据（腾讯财经API，免费无需token）

        Args:
            code: 股票代码（任意格式：600519 / sz002766 / 002766.SZ）
            period: 周期 day/week/month
            count: K线数量（默认320条，约1年）

        Returns:
            {'code': '002766.SZ', 'name': '索菱股份', 'period': 'day',
             'klines': [{date, open, close, high, low, volume, amount}, ...]}
        """
        tc = self.to_tencent_code(code)
        try:
            # 腾讯K线API: param=mkt+code,period,,,count,
            url = f'https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={tc},{period},,,{count},'
            resp = self.session.get(url, timeout=10)
            data = resp.json()

            if data.get('code') != 0:
                logger.warning(f"K线API返回错误 {tc}: {data.get('msg')}")
                return None

            stock_data = data.get('data', {}).get(tc, {})
            if not stock_data:
                return None

            # 获取名称
            name = ''
            qt = stock_data.get('qt', {})
            if isinstance(qt, dict):
                name_arr = qt.get(tc, [])
                name = name_arr[1] if isinstance(name_arr, list) and len(name_arr) > 1 else ''
            elif isinstance(qt, list) and len(qt) > 1:
                name = qt[1]

            # 获取K线
            kline_list = stock_data.get(period, [])

            if not kline_list:
                return None

            klines = []
            for row in kline_list:
                if not isinstance(row, list) or len(row) < 6:
                    continue
                try:
                    klines.append({
                        'date': str(row[0]),
                        'open': float(str(row[1])) if row[1] else 0.0,
                        'close': float(str(row[2])) if row[2] else 0.0,
                        'high': float(str(row[3])) if row[3] else 0.0,
                        'low': float(str(row[4])) if row[4] else 0.0,
                        'volume': int(float(str(row[5]))) if row[5] else 0,
                        'amount': float(str(row[6])) if len(row) > 6 and row[6] else 0.0,
                    })
                except (ValueError, TypeError):
                    continue

            # 解析代码格式
            num_code = code.split('.')[0] if '.' in str(code) else code.replace('sz','').replace('sh','').replace('bj','')
            prefix = tc[:2].upper()

            return {
                'code': f'{num_code}.{prefix}',
                'name': name,
                'period': period,
                'count': len(klines),
                'klines': klines
            }
        except Exception as e:
            logger.error(f"获取K线数据失败 {tc}: {e}")
            return None

    def get_all_a_stocks(self, exclude_st: bool = True, max_pages: int = 60) -> List[Dict[str, Any]]:
        """
        获取全市场A股股票列表（新浪财经API，按4个市场板块分别获取）

        新浪市场节点:
          - sh_a: 沪市主板 (600xxx, 601xxx, 603xxx, 605xxx)
          - kcb:  科创板 (688xxx)
          - sz_a: 深市主板 (000xxx, 001xxx, 002xxx, 003xxx)
          - cyb:  创业板 (300xxx, 301xxx)

        Args:
            exclude_st: 是否排除ST股
            max_pages: 每个板块最大页数（每页~100只）

        Returns:
            股票列表，不含实时价格（需通过 get_batch_quotes_tencent 注入）
        """
        logger.info("开始获取全市场A股列表（4板块：沪主板+科创板+深主板+创业板）...")
        all_stocks = {}

        # 按市场板块分别获取，确保覆盖所有代码段
        market_nodes = {
            'sh_a': '沪市主板',
            'kcb': '科创板',
            'sz_a': '深市主板',
            'cyb': '创业板',
        }

        for node, label in market_nodes.items():
            node_stocks = self._fetch_market_node(node, exclude_st, max_pages)
            before = len(all_stocks)
            for k, v in node_stocks.items():
                if k not in all_stocks:
                    all_stocks[k] = v
            new = len(all_stocks) - before
            logger.info(f"  {label}({node}): {len(node_stocks)}只, 新增{new}只")

        stocks_list = list(all_stocks.values())
        logger.info(f"全市场A股列表获取完成: 共 {len(stocks_list)} 只（排除ST后）")
        return stocks_list


    def search_stock(self, keyword: str) -> List[Dict[str, Any]]:
        """通过关键词搜索股票（先本地缓存，再东方财富搜索）"""
        # 优先精确匹配代码
        if keyword.isdigit():
            try:
                quote = self.get_realtime_quote(keyword)
                if quote and quote.get('price', 0) > 0:
                    return [quote]
            except Exception:
                pass

        # 尝试通过腾讯API获取（代码模式）
        try:
            for prefix in ['sz', 'sh', 'bj']:
                code = f"{prefix}{keyword}"
                quote = self.get_realtime_quote(code)
                if quote and quote.get('price', 0) > 0:
                    return [quote]
        except Exception:
            pass

        # 关键词在名称中匹配（通过东方财富API）
        try:
            url = "https://searchapi.eastmoney.com/bussiness/Web/GetCMSSearchResult"
            params = {
                "type": "8196",
                "pageindex": 1,
                "pagesize": 10,
                "keyword": keyword,
                "name": "zixun",
            }
            resp = self.session.get(url, params=params, timeout=5)
            data = resp.json()
            results = []
            if data.get('Data'):
                for item in data['Data'][:5]:
                    code = item.get('Code', '')
                    name = item.get('Name', '')
                    quote = self.get_realtime_quote(code)
                    if quote:
                        results.append(quote)
                    elif name:
                        results.append({'ts_code': code, 'symbol': code.split('.')[0] if '.' in code else code, 'name': name, 'price': 0, 'pct_chg': 0})
            return results
        except Exception:
            return []


# 全局单例
_fetcher = None

def get_fetcher() -> RealtimeQuoteFetcher:
    global _fetcher
    if _fetcher is None:
        _fetcher = RealtimeQuoteFetcher()
    return _fetcher


# 便捷函数（兼容 trading.py 的旧接口）— 带缓存
def get_rt_price(code: str) -> float:
    """获取实时价格（3秒缓存）"""
    from realtime_cache import get_cache
    cache = get_cache()
    key = f"price:{code}"

    def _fetch():
        fetcher = get_fetcher()
        quote = fetcher.get_realtime_quote(code)
        return quote['price'] if quote else 0.0

    return cache.get_or_fetch(key, _fetch, 'quote')


def get_rt_info(code: str) -> Optional[Dict[str, Any]]:
    """获取实时行情信息（3秒缓存）"""
    from realtime_cache import get_cache
    cache = get_cache()
    key = f"info:{code}"

    def _fetch():
        fetcher = get_fetcher()
        return fetcher.get_realtime_quote(code)

    return cache.get_or_fetch(key, _fetch, 'quote')


def get_batch_quotes(codes: List[str]) -> List[Dict[str, Any]]:
    """批量获取实时行情（3秒缓存，合并请求）"""
    from realtime_cache import get_cache
    cache = get_cache()
    # 用排序后的codes作为key
    key = f"batch:{','.join(sorted(codes))}"

    def _fetch():
        fetcher = get_fetcher()
        return fetcher.get_realtime_quotes(codes)

    return cache.get_or_fetch(key, _fetch, 'quote_batch')


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    fetcher = RealtimeQuoteFetcher()

    print("=" * 60)
    print("A股实时行情模块测试")
    print("=" * 60)

    # 1. 市场概览
    print("\n【市场概览】")
    overview = fetcher.get_market_overview()
    for key, data in overview.items():
        if isinstance(data, dict) and 'name' in data:
            print(f"  {data['name']}: {data['price']:.2f} ({data['pct_chg']:+.2f}%)")

    # 2. 单只股票
    print("\n【个股行情】")
    for code in ['600519', '000001', '300750', '002766']:
        quote = fetcher.get_realtime_quote(code)
        if quote:
            amt = quote.get('amount', 0) / 1e8
            print(f"  {quote['ts_code']} {quote['name']}: {quote['price']:.2f} ({quote['pct_chg']:+.2f}%) 成交额:{amt:.1f}亿 换手:{quote.get('turnover', 0):.1f}%")

    # 3. 涨幅排行
    print("\n【涨幅TOP5】")
    gainers = fetcher.get_top_gainers(5)
    for i, s in enumerate(gainers[:5], 1):
        print(f"  {i}. {s['ts_code']} {s['name']}: {s['pct_chg']:+.2f}% 价格:{s['price']:.2f}")
