import { afterEach, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import Home from './Home';

afterEach(() => vi.unstubAllGlobals());

it('首页列出所有分类，并保留可操作的搭配横幅', () => {
  vi.stubGlobal('history', { state: null });
  const html = renderToStaticMarkup(<Home weather={{status:'empty', date:'', city:null, forecast:null, error:''}} onNavigate={() => {}} />);
  const categories = html.match(/<nav aria-label="首页服饰分类"[^>]*>(.*?)<\/nav>/s)?.[1] ?? '';
  expect([...categories.matchAll(/<button[^>]*>([^<]+)<\/button>/g)].map(match => match[1])).toEqual([
    '全部', '上装', '下装', '裙装', '帽子', '项链', '耳环', '美瞳', '包', '男装', '搭配',
  ]);
  expect(categories.match(/aria-pressed="true"/g)).toHaveLength(1);
  expect(html).toContain('开启今日搭配');
  expect(html).not.toContain('体验素材 · 暂无平台合作');
});

it('首页有定位入口，没有当前值时明确展示今日预报', () => {
  vi.stubGlobal('history', { state: null });
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-11-18T04:00:00Z'));
  try {
    const city = { id: 1, name: '深圳', admin1: '', country: '', latitude: 0, longitude: 0, timezone: 'UTC' };
    const day = { date: '2026-11-18', temp_min_c: 12, temp_max_c: 24, weather_text: '晴', weather_code: 0, advice: '' };
    const empty = { status: 'empty' as const, date: '', city: null, forecast: null, error: '' };
    expect(renderToStaticMarkup(<Home weather={empty} onLocate={() => {}} onNavigate={() => {}} />)).toContain('定位天气');
    const forecast = { provider: 'Open-Meteo' as const, timezone: 'UTC', fetched_at: new Date().toISOString(), days: [day] };
    const weather = { status: 'ok' as const, date: day.date, city, forecast, error: '' };
    const daily = renderToStaticMarkup(<Home weather={weather} onNavigate={() => {}} />);
    expect(daily).toContain('今日预报');
    expect(daily).toContain('12/24°C');
    const current = { temp_c: 19, valid_at: forecast.fetched_at, weather_code: 61, weather_text: '小雨' };
    const live = renderToStaticMarkup(<Home weather={{ ...weather, forecast: { ...forecast, current } }} onNavigate={() => {}} />);
    expect(live).toContain('19°C');
    expect(live).toContain('小雨');
    expect(live).toContain('12/24°C');
  } finally {
    vi.useRealTimers();
  }
});
