import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { createLocalWeather } from './useLocalWeather';

const city = { id: 1, name: '深圳', admin1: '广东', country: '中国', latitude: 22.55, longitude: 114.1, timezone: 'Asia/Shanghai' };
const daily = { provider: 'Open-Meteo', timezone: 'UTC', days: Array.from({ length: 7 }, (_, i) => ({
  date: `2026-11-${18 + i}`, weather_code: 0, weather_text: '晴', temp_min_c: 17, temp_max_c: 24, advice: '温暖',
})) };
const data = () => ({ ...daily, fetched_at: new Date().toISOString() });
const coordinates = { coords: { latitude: 40.03492, longitude: 116.118 } } as GeolocationPosition;
const browser = Object.assign(new EventTarget(), { hidden: false });
const windowEvents = new EventTarget();
let stop: (() => void) | undefined;
let permission: PermissionState;
let onPosition: PositionCallback;
let onError: PositionErrorCallback;
const gps = vi.fn((success: PositionCallback, failure: PositionErrorCallback) => {
  onPosition = success;
  onError = failure;
});
const fetcher = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-11-18T04:00:00Z'));
  browser.hidden = false;
  permission = 'prompt';
  gps.mockClear();
  fetcher.mockReset().mockImplementation(async () => Response.json(data()));
  vi.stubGlobal('isSecureContext', true);
  vi.stubGlobal('navigator', { geolocation: { getCurrentPosition: gps }, permissions: { query: async () => ({ state: permission }) } });
  vi.stubGlobal('document', browser);
  vi.stubGlobal('window', windowEvents);
  vi.stubGlobal('fetch', fetcher);
  vi.stubGlobal('localStorage', { getItem: () => 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', setItem() {} });
});

afterEach(() => {
  stop?.();
  stop = undefined;
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it('等待点击才请求权限，定位拒绝后可手选城市', async () => {
  const local = createLocalWeather();
  stop = local.start();
  await vi.advanceTimersByTimeAsync(0);
  expect(gps).not.toHaveBeenCalled();

  const locating = local.locate();
  onError({ code: 1 } as GeolocationPositionError);
  await locating;
  expect(local.snapshot().locationError).toContain('定位权限');
  expect(local.snapshot().weather.status).toBe('empty');
  await local.selectPlace(city);
  expect(local.snapshot()).toMatchObject({
    locationError: '', weather: { city, status: 'ok', date: daily.days[0].date },
  });
});

it('手选城市使迟到的定位失效且保留手选', async () => {
  const local = createLocalWeather();
  stop = local.start();
  const locating = local.locate();
  await local.selectPlace(city);
  onPosition(coordinates);
  await locating;
  expect(local.snapshot().weather.city).toEqual(city);
  expect(fetcher).toHaveBeenCalledTimes(1);
  expect(fetcher.mock.calls[0][1]?.method).not.toBe('POST');
});

it('切换城市取消旧请求，忽略已在途的旧响应', async () => {
  const local = createLocalWeather();
  let finish!: (response: Response) => void;
  fetcher.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const old = local.selectPlace(city);
  const newCity = { ...city, id: 2, name: '杭州' };
  await local.selectPlace(newCity);
  expect(fetcher.mock.calls[0][1]?.signal?.aborted).toBe(true);
  finish(Response.json(data()));
  await old;
  expect(local.snapshot().weather.city).toEqual(newCity);
});

it('已授权时自动查询，隐藏页面暂停，返回前台和十五分钟时刷新', async () => {
  permission = 'granted';
  const local = createLocalWeather();
  stop = local.start();
  await vi.advanceTimersByTimeAsync(0);
  expect(gps).toHaveBeenCalledTimes(1);
  onPosition(coordinates);
  await vi.advanceTimersByTimeAsync(0);
  expect(local.snapshot().weather.city).toMatchObject({ name: '当前位置', latitude: 40.03, longitude: 116.12 });
  expect(fetcher).toHaveBeenCalledTimes(1);

  browser.hidden = true;
  browser.dispatchEvent(new Event('visibilitychange'));
  await vi.advanceTimersByTimeAsync(30 * 60 * 1000);
  expect(gps).toHaveBeenCalledTimes(1);
  browser.hidden = false;
  browser.dispatchEvent(new Event('visibilitychange'));
  windowEvents.dispatchEvent(new Event('focus'));
  await vi.advanceTimersByTimeAsync(0);
  expect(gps).toHaveBeenCalledTimes(2);
  onPosition(coordinates);
  await vi.advanceTimersByTimeAsync(0);
  await vi.advanceTimersByTimeAsync(15 * 60 * 1000);
  expect(gps).toHaveBeenCalledTimes(3);
});

it('刷新失败保留上次预报和所选日期', async () => {
  const local = createLocalWeather();
  await local.selectPlace(city);
  const last = local.snapshot().weather.forecast;
  local.selectDate(daily.days[1].date);
  fetcher.mockRejectedValueOnce(new Error('offline'));
  await local.refresh();
  expect(local.snapshot().weather).toMatchObject({
    status: 'error', error: expect.stringContaining('重试'), forecast: last, date: daily.days[1].date,
  });
});


it('后续定时刷新保持手选城市，即使浏览器已授权定位', async () => {
  permission = 'granted';
  const local = createLocalWeather();
  stop = local.start();
  await local.selectPlace(city);
  await vi.advanceTimersByTimeAsync(15 * 60 * 1000);
  expect(gps).not.toHaveBeenCalled();
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(local.snapshot().weather.city).toEqual(city);
});

it('切换城市失败保留原预报来源和时间，重试仍查询新城市', async () => {
  const local = createLocalWeather();
  await local.selectPlace(city);
  const previous = local.snapshot().weather.forecast;
  const nextCity = { ...city, id: 2, name: '杭州', latitude: 30.27, longitude: 120.15 };
  vi.setSystemTime(new Date('2026-11-18T04:15:00Z'));

  fetcher.mockRejectedValueOnce(new Error('offline'));
  await local.selectPlace(nextCity);
  expect(local.snapshot().weather).toMatchObject({ city, forecast: previous, status: 'error' });

  await local.refresh();
  expect(fetcher.mock.calls[2][0]).toBe('/api/weather?latitude=30.27&longitude=120.15');
  expect(local.snapshot().weather).toMatchObject({ city: nextCity, forecast: data(), status: 'ok' });
});

it('新定位请求失败时旧预报依然关联原来的坐标', async () => {
  const local = createLocalWeather();
  const locateFirst = local.locate();
  onPosition(coordinates);
  await locateFirst;
  const previous = local.snapshot().weather;

  fetcher.mockRejectedValueOnce(new Error('offline'));
  const relocate = local.locate();
  onPosition({ coords: { latitude: 31.2301, longitude: 121.473 } } as GeolocationPosition);
  await relocate;
  expect(local.snapshot().weather).toMatchObject({ city: previous.city, forecast: previous.forecast, status: 'error' });

  await local.refresh();
  expect(fetcher.mock.calls[2][0]).toBe('/api/weather');
  expect(JSON.parse(String(fetcher.mock.calls[2][1]?.body))).toEqual({ latitude: 31.23, longitude: 121.47 });
  expect(local.snapshot().weather.city).toMatchObject({ latitude: 31.23, longitude: 121.47 });
});
