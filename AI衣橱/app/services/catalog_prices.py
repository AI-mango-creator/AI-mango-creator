"""Read-only PDD price queries; no credentials or request signatures in responses/logs."""
import hashlib
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, time

import httpx2
from pydantic import BaseModel, Field

from app.db import DB_PATH

_cache = {}
_lock = threading.Lock()


class Goods(BaseModel):
    goods_id: int
    min_group_price: int = Field(strict=True, gt=0)


class Detail(BaseModel):
    goods_details: list[Goods]


class Reply(BaseModel):
    goods_detail_response: Detail


def _config():
    try:
        path = Path(os.getenv('PDD_PRICING_CONFIG', DB_PATH.parent/'pdd-pricing.json'))
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _query(config, product_id):
    sign = config['goods_signs'][product_id]
    payload = {'type': 'pdd.ddk.goods.detail', 'client_id': config['client_id'],
               'pid': config['pid'], 'goods_sign': sign, 'data_type': 'JSON',
               'timestamp': str(int(time()))}
    secret = config['client_secret']
    payload['sign'] = hashlib.md5((secret+''.join(k+payload[k] for k in sorted(payload))+secret).encode()).hexdigest().upper()
    with httpx2.Client(timeout=httpx2.Timeout(3, connect=2, pool=2)) as client:
        response = client.post('https://gw-api.pinduoduo.com/api/router', data=payload)
        response.raise_for_status()
        reply = Reply.model_validate_json(response.content)
    goods = reply.goods_detail_response.goods_details
    if len(goods) != 1 or str(goods[0].goods_id) != product_id.removeprefix('pdd-'):
        raise ValueError('商品不匹配')
    return goods[0].min_group_price


def refresh(items):
    config = _config()
    def update(item):
        item = dict(item)
        if not item.get('offer'):
            return item
        offer = json.loads(item['offer']) if isinstance(item['offer'], str) else dict(item['offer'])
        key = (config.get('client_id'), config.get('pid'), item['id'])
        cached = _cache.get(key)
        if cached and cached[0] > monotonic():
            price = cached[1]
        else:
            try:
                price = _query(config, item['id'])
            except (KeyError, ValueError, TypeError, httpx2.HTTPError):
                price = None
            _cache[key] = (monotonic()+(60 if price is not None else 15), price)
        item['price_status'] = 'live' if price is not None else 'unavailable'
        if price is not None:
            offer.update(group_price_fen=price, coupon_price_fen=None)
        item['offer'] = offer
        return item
    # Serialize refresh batches to prevent duplicate upstream calls from concurrent visitors.
    with _lock, ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(update, items))
