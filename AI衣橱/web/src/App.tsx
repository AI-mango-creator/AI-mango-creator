import { useEffect, useState } from 'react';
import My from './pages/My';
import {visitCheckin} from './lib/personalApi';
import Wardrobe from './pages/Wardrobe';
import Outfits from './pages/Outfits';
import Profile from './pages/Profile';
import Home from './pages/Home';
import Weather from './pages/Weather';
import Community from './pages/Community';
import BottomNav from './components/BottomNav';
import type { Page } from './components/BottomNav';
import { forecastTemperature } from './lib/weatherApi';
import {useLocalWeather} from './lib/useLocalWeather';
import type {Identity} from './lib/deviceId';
import type { WeatherSelection } from './lib/weatherApi';
export default function App({account,onLogin,onLogout}:{account?:Identity;onLogin?:()=>void;onLogout?:()=>void}={}) {
  useEffect(()=>{void visitCheckin();const focus=()=>{if(!document.hidden)void visitCheckin();};window.addEventListener('focus',focus);document.addEventListener('visibilitychange',focus);return()=>{window.removeEventListener('focus',focus);document.removeEventListener('visibilitychange',focus);};},[]);
  const [, clockTick] = useState(0);
  useEffect(() => { const timer = window.setInterval(() => clockTick(x => x + 1), 30000); return () => clearInterval(timer); }, []);
  const [page, setPage] = useState<Page>('home');
  const {weather,selectPlace,selectDate,refresh,locate,locationStatus,locationError}=useLocalWeather();
  const [selection, setSelection] = useState<WeatherSelection | null>(null);
  const [uploadEntry, setUploadEntry] = useState(false);
  function navigate(next: Page, upload = false, keepWeather = false) { void visitCheckin(); if (next === 'outfits' && !keepWeather) setSelection(null); setUploadEntry(upload); setPage(next); window.scrollTo(0, 0); }
  // 天气仅预填参数；用户点击生成后才调用模型。
  function useWeather() { if (!weather.forecast || !weather.city) return;
    try { setSelection({ temperature: forecastTemperature(weather.forecast, weather.date), city: weather.city.name, date: weather.date }); navigate('outfits', false, true); }
    catch { void refresh(); }
  }
  const bottomNav = <BottomNav page={page} onNavigate={navigate} />;
  return <div className="app-frame" data-weather-temperature={selection?.temperature} data-upload-entry={uploadEntry}>
    {page==='my'&&account&&<section className="account-entry"><span>{account.state==='authenticated'?account.phone_masked:'游客衣橱'}</span><button className="soft-button" onClick={account.state==='authenticated'?onLogout:onLogin}>{account.state==='authenticated'?'退出登录':'登录 / 绑定手机'}</button></section>}
    {(page === 'wardrobe' || page === 'outfits') && <nav className="closet-subnav" aria-label="衣橱与搭配"><button aria-pressed={page==='wardrobe'} onClick={()=>navigate('wardrobe')}>我的衣橱</button><button aria-pressed={page==='outfits'} onClick={()=>navigate('outfits')}>AI搭配</button></nav>}
    {page === 'my' ? <My onArchive={()=>navigate('profile')} /> : page === 'community' ? <Community /> : page === 'home' ? <Home weather={weather} onNavigate={navigate} onLocate={()=>void locate()} locating={locationStatus==='locating'} locationError={locationError}/> : page === 'weather' ? <Weather state={weather} onCity={place=>void selectPlace(place)} onDate={selectDate} onRefresh={()=>void refresh()} onLocate={()=>void locate()} locating={locationStatus==='locating'} locationError={locationError} onUse={useWeather} onManual={() => { setSelection(null); navigate('outfits'); }} onBack={() => navigate('home')} /> : page === 'wardrobe' ? <Wardrobe initialUpload={uploadEntry} onAI={() => navigate('outfits')} bottomNav={bottomNav} /> : page === 'outfits' ? <Outfits initialWeather={selection} onBack={() => navigate('wardrobe')} /> : <Profile onBack={() => navigate('my')} />}
    {page !== 'wardrobe' && bottomNav}
  </div>;
}
