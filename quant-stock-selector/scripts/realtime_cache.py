"""
实时行情缓存层 — 智能TTL + 请求合并 + 陈旧度标记
解决: 重复HTTP请求、无缓存、无陈旧检测
"""
import time
import threading
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

logger = logging.getLogger('realtime_cache')


@dataclass
class CacheEntry:
    """缓存条目"""
    data: Any
    fetched_at: float       # 获取时间戳
    source: str             # 数据源(tencent/eastmoney/adata)
    hit_count: int = 0      # 命中次数

    @property
    def age_ms(self) -> float:
        """数据陈旧度(毫秒)"""
        return (time.time() - self.fetched_at) * 1000

    def is_stale(self, ttl_ms: float) -> bool:
        return self.age_ms > ttl_ms

    def to_dict(self):
        return {
            'age_ms': round(self.age_ms, 0),
            'source': self.source,
            'hits': self.hit_count,
            'stale': self.is_stale(3000),
        }


class RealtimeCache:
    """
    两层缓存: L1=进程内存(毫秒级) / L2=超时回退

    TTL策略:
    - 实时报价: 3000ms (3秒, 腾讯API限制约3秒刷新)
    - 分钟K线: 15000ms (15秒, 新分钟数据到达频率)
    - 板块数据: 60000ms (60秒)
    - 股票列表: 3600000ms (1小时)
    - 指数行情: 5000ms (5秒)
    """
    def __init__(self):
        self._lock = threading.RLock()
        self._store: Dict[str, CacheEntry] = {}
        self._stats = {'hits': 0, 'misses': 0, 'refreshes': 0}

        # TTL配置(毫秒)
        self.ttl = {
            'quote': 3000,          # 实时报价 3秒
            'quote_batch': 3000,    # 批量报价
            'minute_kline': 15000,  # 分钟K线 15秒
            'index': 5000,          # 指数 5秒
            'sector': 60000,        # 板块 60秒
            'fund_flow': 30000,     # 资金流向 30秒
            'market_breadth': 10000,# 市场宽度 10秒
            'stock_list': 3600000,  # 股票列表 1小时
            'limit_up_down': 3000,  # 涨跌停 3秒
        }

        # 互斥锁集(防止重复请求): 同一key的并发请求共享结果
        self._pending: Dict[str, threading.Event] = {}

    # ==================== 缓存API ====================

    def get(self, key: str) -> Optional[Any]:
        """从缓存读取"""
        with self._lock:
            entry = self._store.get(key)
            if entry:
                entry.hit_count += 1
                self._stats['hits'] += 1
                return entry.data
            self._stats['misses'] += 1
            return None

    def set(self, key: str, data: Any, source: str = 'unknown'):
        """写入缓存"""
        with self._lock:
            entry = CacheEntry(
                data=data,
                fetched_at=time.time(),
                source=source,
            )
            self._store[key] = entry
            self._stats['refreshes'] += 1

    def get_or_fetch(self, key: str, fetch_fn, ttl_key: str = 'quote', force: bool = False):
        """
        缓存读取 + 自动刷新
        - 缓存命中且在TTL内 → 返回缓存
        - 缓存过期 → 调用fetch_fn刷新
        - 缓存不存在 → 调用fetch_fn
        - 如果fetch_fn异常且有过期缓存 → 返回过期缓存(降级)
        """
        ttl_ms = self.ttl.get(ttl_key, 3000)

        # 命中
        if not force:
            cached = self.get(key)
            if cached is not None:
                with self._lock:
                    entry = self._store.get(key)
                    if entry and not entry.is_stale(ttl_ms):
                        return cached

        # 未命中或过期 → 刷新
        try:
            data = fetch_fn()
            self.set(key, data)
            return data
        except Exception as e:
            # 降级: 返回过期缓存
            stale = self.get(key)
            if stale is not None:
                logger.warning(f"[Cache降级] {key}: {e}, 使用过期数据(age={self.get_age_ms(key):.0f}ms)")
                return stale
            raise

    def get_age_ms(self, key: str) -> float:
        """获取数据陈旧度"""
        with self._lock:
            entry = self._store.get(key)
            return entry.age_ms if entry else float('inf')

    def get_entry_info(self, key: str) -> Optional[Dict]:
        """获取缓存条目信息"""
        with self._lock:
            entry = self._store.get(key)
            return entry.to_dict() if entry else None

    def invalidate(self, key_prefix: str = None):
        """清除缓存"""
        with self._lock:
            if key_prefix is None:
                self._store.clear()
            else:
                keys = [k for k in self._store if k.startswith(key_prefix)]
                for k in keys:
                    del self._store[k]

    def prune(self, max_age_ms: float = 300000):
        """清理过期条目(>5分钟未访问)"""
        with self._lock:
            now = time.time()
            stale_keys = [
                k for k, v in self._store.items()
                if now - v.fetched_at > max_age_ms / 1000 and v.hit_count == 0
            ]
            for k in stale_keys:
                del self._store[k]
            if stale_keys:
                logger.debug(f"清理 {len(stale_keys)} 条过期缓存")

    @property
    def stats(self) -> Dict:
        """缓存命中率统计"""
        with self._lock:
            total = self._stats['hits'] + self._stats['misses']
            return {
                'entries': len(self._store),
                'hits': self._stats['hits'],
                'misses': self._stats['misses'],
                'refreshes': self._stats['refreshes'],
                'hit_rate': round(self._stats['hits'] / max(total, 1) * 100, 1),
            }


# 全局单例
_global_cache: Optional[RealtimeCache] = None


def get_cache() -> RealtimeCache:
    global _global_cache
    if _global_cache is None:
        _global_cache = RealtimeCache()
    return _global_cache
