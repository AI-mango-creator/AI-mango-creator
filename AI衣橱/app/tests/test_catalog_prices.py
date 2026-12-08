import json

from app.services import catalog_prices as prices


def test_refresh_changes_price_and_preserves_link(monkeypatch):
    monkeypatch.setattr(prices, '_config', lambda: {'client_id':'id','client_secret':'secret','pid':'pid','goods_signs':{'pdd-1':'sign'}})
    monkeypatch.setattr(prices, '_query', lambda config, product_id: 32000)
    prices._cache.clear()
    item={'id':'pdd-1','offer':json.dumps({'url':'https://p.pinduoduo.com/test','group_price_fen':30000,'verified_on':'2026-12-05','menswear':True})}
    result=prices.refresh([item])[0]
    assert result['offer']['group_price_fen']==32000
    assert result['offer']['url']=='https://p.pinduoduo.com/test'
    assert result['price_status']=='live'
    monkeypatch.setattr(prices, '_query', lambda *args: (_ for _ in ()).throw(ValueError()))
    assert prices.refresh([item])[0]['price_status']=='live'  # bounded cache
    prices._cache.clear()
    assert prices.refresh([item])[0]['price_status']=='unavailable'


def test_missing_configuration_never_marks_snapshot_live(monkeypatch):
    monkeypatch.setattr(prices, '_config', dict)
    assert prices.refresh([{'id':'pdd-1','offer':{'group_price_fen':1}}])[0]['price_status']=='unavailable'
    assert prices.refresh([{'id':'sample','offer':None}])[0].get('price_status') is None
