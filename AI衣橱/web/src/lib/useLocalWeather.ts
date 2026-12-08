import { useEffect, useState, useSyncExternalStore } from 'react';
import { grantedLocationPermission, locatePosition } from './geolocation';
import { getWeather } from './weatherApi';
import type { WeatherPlace, WeatherState } from './weatherApi';
import './weather.css';

const refreshInterval = 15 * 60_000;
type Snapshot = { weather: WeatherState; locationStatus: 'idle' | 'locating' | 'error'; locationError: string };
const empty: Snapshot = {
  weather: { city: null, forecast: null, status: 'empty', error: '', date: '' },
  locationStatus: 'idle',
  locationError: '',
};

export function createLocalWeather() {
  let state = empty;
  let forecastRequest: AbortController | undefined;
  let locationRequest: AbortController | undefined;
  const listeners = new Set<() => void>();

  function update(change: Partial<Snapshot>) {
    state = { ...state, ...change };
    listeners.forEach(listener => listener());
  }

  function selectedPlace() {
    return state.weather.requestedPlace ?? state.weather.city;
  }

  async function load(place: WeatherPlace) {
    forecastRequest?.abort();
    const request = new AbortController();
    forecastRequest = request;
    update({ weather: {
      ...state.weather,
      city: state.weather.forecast ? state.weather.city : place,
      requestedPlace: place, status: 'loading', error: '',
    } });
    try {
      const forecast = await getWeather(place, request.signal);
      if (request.signal.aborted) return;
      const previous = state.weather.city;
      const samePlace = previous && ('id' in place
        ? 'id' in previous && previous.id === place.id
        : 'kind' in previous && previous.latitude === place.latitude && previous.longitude === place.longitude);
      const previousDate = state.weather.date;
      const date = samePlace && forecast.days.some(day => day.date === previousDate) ? previousDate : forecast.days[0].date;
      update({ weather: { city: place, forecast, status: 'ok', error: '', date } });
    } catch (error) {
      if (!request.signal.aborted) {
        update({ weather: { ...state.weather, status: 'error',
          error: error instanceof Error ? error.message : '天气暂不可用，请重试。' } });
      }
    } finally {
      if (forecastRequest === request) forecastRequest = undefined;
    }
  }

  function cancelLocation() {
    locationRequest?.abort();
    locationRequest = undefined;
  }

  async function selectPlace(place: WeatherPlace) {
    cancelLocation();
    update({ locationStatus: 'idle', locationError: '' });
    await load(place);
  }

  function selectDate(date: string) {
    if (state.weather.forecast?.days.some(day => day.date === date)) {
      update({ weather: { ...state.weather, date } });
    }
  }

  async function refresh() {
    const place = selectedPlace();
    if (place) await load(place);
  }

  async function locate(automatically = false) {
    cancelLocation();
    const request = new AbortController();
    locationRequest = request;
    try {
      if (automatically && (!await grantedLocationPermission() || request.signal.aborted || document.hidden)) return;
      update({ locationStatus: 'locating', locationError: '' });
      const place = await locatePosition(request.signal);
      if (request.signal.aborted) return;
      update({ locationStatus: 'idle' });
      if (automatically && document.hidden) return;
      await load(place);
    } catch (error) {
      if (!request.signal.aborted) {
        update({ locationStatus: 'error',
          locationError: error instanceof Error ? error.message : '定位失败，请手动选择城市。' });
      }
    } finally {
      if (locationRequest === request) locationRequest = undefined;
    }
  }

  function start() {
    let lastRefresh = -Infinity;
    function foreground() {
      if (document.hidden || locationRequest || forecastRequest || Date.now() - lastRefresh < 1000) return;
      lastRefresh = Date.now();
      const place = selectedPlace();
      if (place && 'id' in place) void refresh();
      else void locate(true);
    }
    const timer = setInterval(foreground, refreshInterval);
    window.addEventListener('focus', foreground);
    document.addEventListener('visibilitychange', foreground);
    foreground();
    return () => {
      cancelLocation();
      forecastRequest?.abort();
      forecastRequest = undefined;
      clearInterval(timer);
      window.removeEventListener('focus', foreground);
      document.removeEventListener('visibilitychange', foreground);
    };
  }

  return {
    snapshot: () => state,
    subscribe: (listener: () => void) => {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    start, selectPlace, selectDate, refresh, locate: () => locate(),
  };
}

export function useLocalWeather() {
  const [local] = useState(createLocalWeather);
  const state = useSyncExternalStore(local.subscribe, local.snapshot, local.snapshot);
  useEffect(local.start, [local]);
  return { ...state, selectPlace: local.selectPlace, selectDate: local.selectDate, refresh: local.refresh, locate: local.locate };
}
