import { roundWeatherCoordinates, validWeatherCoordinates } from './weatherApi';
import type { LocalWeatherPlace } from './weatherApi';

const timeoutMs = 10_000;
const positionOptions: PositionOptions = { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 5 * 60_000 };
const unavailable = '无法获取当前位置，请重试或手动选择城市。';
const timeout = '定位超时，请重试或手动选择城市。';

export async function grantedLocationPermission(): Promise<boolean> {
  if (!globalThis.isSecureContext || !globalThis.navigator?.geolocation) return false;
  try {
    const permission = await navigator.permissions?.query({ name: 'geolocation' });
    return permission?.state === 'granted';
  } catch {
    return false;
  }
}

export function locatePosition(signal?: AbortSignal): Promise<LocalWeatherPlace> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(signal.reason);
    if (!globalThis.isSecureContext) return reject(new Error('定位需要 HTTPS，请手动选择城市。'));
    if (!globalThis.navigator?.geolocation) return reject(new Error('当前浏览器不支持定位，请手动选择城市。'));

    const timer = setTimeout(() => {
      cleanup();
      reject(new Error(timeout));
    }, timeoutMs);
    function cleanup() {
      clearTimeout(timer);
      signal?.removeEventListener('abort', cancel);
    }
    function cancel() {
      cleanup();
      reject(signal?.reason);
    }
    signal?.addEventListener('abort', cancel, { once: true });
    // Geolocation has no cancellation API. Late callbacks cannot change the settled promise.
    try {
      navigator.geolocation.getCurrentPosition(({ coords }) => {
        cleanup();
        if (!validWeatherCoordinates(coords)) return reject(new Error(unavailable));
        resolve({ kind: 'location', name: '当前位置', ...roundWeatherCoordinates(coords) });
      }, failure => {
        cleanup();
        const message = failure.code === 1 ? '未获得定位权限，请在浏览器设置中允许定位，或手动选择城市。'
          : failure.code === 3 ? timeout : unavailable;
        reject(new Error(message));
      }, positionOptions);
    } catch {
      cleanup();
      reject(new Error(unavailable));
    }
  });
}
