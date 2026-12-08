import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { grantedLocationPermission, locatePosition } from './geolocation';

let success: PositionCallback;
let reject: PositionErrorCallback;
const getCurrentPosition = vi.fn((onPosition: PositionCallback, onError: PositionErrorCallback, _options: PositionOptions) => {
  success = onPosition;
  reject = onError;
});

beforeEach(() => {
  getCurrentPosition.mockClear();
  vi.stubGlobal('isSecureContext', true);
  vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('定位采用低精度、十秒限时、五分钟位置缓存，只返回两位小数', async () => {
  const pending = locatePosition();
  expect(getCurrentPosition.mock.calls[0]).toHaveLength(3);
  expect(getCurrentPosition.mock.lastCall?.[2]).toEqual({
    enableHighAccuracy: false, timeout: 10000, maximumAge: 300000,
  });
  success({ coords: { latitude: 22.548492, longitude: -114.12348 } } as GeolocationPosition);
  await expect(pending).resolves.toEqual({ kind: 'location', name: '当前位置', latitude: 22.55, longitude: -114.12 });
});

it.each<[number, string]>([[1, '定位权限'], [2, '当前位置'], [3, '定位超时']])('定位失败 %i 提供中文手选提示', async (code, message) => {
  const pending = locatePosition();
  reject({ code } as GeolocationPositionError);
  await expect(pending).rejects.toThrow(message);
});

it('浏览器未回调时也会超时', async () => {
  vi.useFakeTimers();
  const pending = expect(locatePosition()).rejects.toThrow('定位超时');
  await vi.advanceTimersByTimeAsync(10000);
  await pending;
});

it('取消后忽略迟到的定位', async () => {
  const controller = new AbortController();
  const pending = locatePosition(controller.signal);
  controller.abort();
  success({ coords: { latitude: 0, longitude: 0 } } as GeolocationPosition);
  await expect(pending).rejects.toMatchObject({ name: 'AbortError' });
});

it('安全上下文和已有授权都需检查，权限未知时不自动定位', async () => {
  expect(await grantedLocationPermission()).toBe(false);
  vi.stubGlobal('navigator', { geolocation: { getCurrentPosition }, permissions: { query: async () => ({ state: 'granted' }) } });
  expect(await grantedLocationPermission()).toBe(true);
  vi.stubGlobal('isSecureContext', false);
  expect(await grantedLocationPermission()).toBe(false);
  await expect(locatePosition()).rejects.toThrow('HTTPS');
  expect(getCurrentPosition).not.toHaveBeenCalled();
});

it('没有定位 API 时提供手选城市提示', async () => {
  vi.stubGlobal('navigator', {});
  await expect(locatePosition()).rejects.toThrow('手动选择城市');
});
