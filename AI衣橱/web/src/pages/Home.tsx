import { useEffect, useState } from 'react';
import { loadWardrobe } from '../lib/api';
import { getProfile } from '../lib/profileApi';
import type { Page } from '../components/BottomNav';
import AppIcon, { weatherIcon } from '../components/AppIcon';
import type { IconName } from '../components/AppIcon';
import ExperiencePhoto from '../components/ExperiencePhoto';
import ProductDetail from './ProductDetail';
import {products,categoryNames,productPrice,productStyle} from '../lib/tryonApi';
import type {Product} from '../lib/tryonApi';
import type { WeatherState } from '../lib/weatherApi';
import { currentWeather, forecastIsFresh } from '../lib/weatherApi';
const homeCategories = {
  all: '全部',
  ...categoryNames,
  hats: '帽子',
  necklaces: '项链',
  earrings: '耳环',
  contacts: '美瞳',
  bags: '包',
  menswear: '男装',
  outfits: '搭配',
};

const shortcuts: { title: string; icon: IconName; page: Page; upload?: boolean }[] = [
  { title: '我的衣橱', icon: 'wardrobe', page: 'wardrobe' }, { title: '我的档案', icon: 'person', page: 'profile' },
  { title: '天气穿搭', icon: 'sun', page: 'weather' }, { title: 'AI搭配', icon: 'spark', page: 'outfits' },
];
export default function Home({ weather, onNavigate, onLocate, locating, locationError }: {
  weather: WeatherState; onNavigate: (p: Page, upload?: boolean) => void;
  onLocate?: () => void; locating?: boolean; locationError?: string;
}) {
  const [items, setItems] = useState<Product[]>([]); const [state, setState] = useState<'loading' | 'ok' | 'error'>('loading');
  const [wardrobeCount,setWardrobeCount]=useState<number|null>(null);const [selected,setSelected]=useState<string|null>(()=>history.state?.experienceProduct??null);
  useEffect(()=>{const pop=(e:PopStateEvent)=>{setSelected(e.state?.experienceProduct??null);window.scrollTo(0,0);};window.addEventListener('popstate',pop);return()=>window.removeEventListener('popstate',pop);},[]);
  function openProduct(id:string){history.pushState({experienceProduct:id},'');setSelected(id);window.scrollTo(0,0);}
  const [error, setError] = useState(''); const [revision, setRevision] = useState(0); const [summary, setSummary] = useState('完善我的资料'); const [group, setGroup] = useState('all');
  useEffect(() => { const c = new AbortController(); setState('loading');
    void loadWardrobe(c.signal, x => setWardrobeCount(x.length), () => setWardrobeCount(null));
    void products(c.signal).then(x=>{if(!c.signal.aborted){setItems(x);setState('ok');}}).catch(e=>{if(!c.signal.aborted){setError(e.message);setState('error');}});
    void getProfile(c.signal).then(p => { if (!c.signal.aborted) setSummary([p.height_cm ? p.height_cm + 'cm' : '', p.weight_kg ? p.weight_kg + 'kg' : ''].filter(Boolean).join(' · ') || '完善我的资料'); }).catch(() => {});
    return () => c.abort();
  }, [revision]);
  useEffect(()=>{if(typeof window==='undefined')return;const c=new AbortController();let pending=false;async function update(){if(document.hidden||pending)return;pending=true;try{const next=await products(c.signal);if(!c.signal.aborted)setItems(next);}catch{if(!c.signal.aborted)setItems(old=>old.map(p=>p.offer?{...p,price_status:'unavailable'}:p));}finally{pending=false;}}const timer=setInterval(()=>void update(),60000);window.addEventListener('focus',update);return()=>{c.abort();clearInterval(timer);window.removeEventListener('focus',update);};},[]);
  const day = weather.forecast?.days[0];
  const current = weather.forecast && currentWeather(weather.forecast);
  const previous = weather.forecast && (weather.status === 'error' || Boolean(locationError) || !forecastIsFresh(weather.forecast));
  const canLocate = !weather.city && onLocate;
  const range = day && `${Math.round(day.temp_min_c)}/${Math.round(day.temp_max_c)}°C`;
  const visible = group === 'all' ? items : items.filter(x => group === 'menswear' ? x.offer?.menswear : x.category === group);
  if(selected)return <ProductDetail key={selected} productId={selected} onBack={()=>{if(history.state?.experienceProduct)history.back();else setSelected(null);}}/>;
  return <main className="home-page">
    <section className="home-top">
      <div className="home-intro"><span className="eyebrow">YOUR DAILY WARDROBE</span><span className="small-date">{new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'short' }).format(new Date())}</span></div>
      <div className="home-summary"><button className="avatar-link" onClick={() => onNavigate('profile')}><span className="avatar-circle"><AppIcon name="person" /></span><span className="avatar-label">我的档案</span></button>
        <button className="closet-summary" onClick={() => onNavigate('wardrobe')}><strong>我的衣橱<span>（{wardrobeCount??'—'}件）</span></strong><small>{summary}</small></button>
        <div className="weather-mini-wrap">
          <button className="weather-mini" onClick={canLocate || (() => onNavigate('weather'))} disabled={Boolean(canLocate && locating)}>
            <AppIcon name={day ? weatherIcon(current?.weather_code ?? day.weather_code) : 'sun'} />
            <strong>{current ? `${Math.round(current.temp_c)}°C` : range ?? (locating ? '定位中…' : weather.status === 'loading' ? '查询中…' : canLocate ? '定位天气' : weather.city?.name ?? '选择城市')}</strong>
            {day ? <>
              <small>{weather.city?.name} · {current?.weather_text ?? day.weather_text}</small>
              <small>{previous ? '上次天气' : current ? range : '今日预报'}</small>
            </> : weather.status === 'error' && <small>天气暂不可用，点此重试</small>}
          </button>
          {canLocate && <button className="weather-mini-link" onClick={() => onNavigate('weather')}>手选城市</button>}
        </div>
      </div>
      {locationError && <p className="error-text home-weather-feedback" role="status">{locationError}</p>}
      {previous && weather.forecast && <p className="muted home-weather-feedback" role="status">
        上次更新于 {new Date(weather.forecast.fetched_at).toLocaleString('zh-CN')}
        <button className="text-link" onClick={() => onNavigate('weather')}>查看并重试</button>
      </p>}
      <div className="shortcut-grid">{shortcuts.map(x => <button key={x.title} onClick={() => onNavigate(x.page, x.upload)}><AppIcon name={x.icon} /><span>{x.title}</span></button>)}</div>
    </section>
    <section className="home-body">
      <button type="button" className="ai-hero" onClick={() => onNavigate('wardrobe')}>
        <span>
          <small>ONLY FROM YOUR CLOSET</small>
          <strong><em>AI</em>帮我搭</strong>
          <span className="hero-caption">把选择交给 AI，把今天留给自己</span>
          <span className="hero-pill">开启今日搭配 <AppIcon name="arrow" /></span>
        </span>
        <span className="hero-art" aria-hidden="true"><span className="hero-knit" /></span>
      </button>
      <div className="section-heading"><h1>服饰试穿体验</h1></div>
      <nav aria-label="首页服饰分类" className="category-tabs">
        {Object.entries(homeCategories).map(([key, label]) => (
          <button key={key} aria-pressed={group === key} onClick={() => setGroup(key)}>{label}</button>
        ))}
      </nav>
      {state==='loading'&&<section role="status" className="home-feed"><div className="skeleton tall"/><div className="skeleton tall offset"/><p>正在读取体验服饰…</p></section>}
      {state==='error'&&<section className="panel" role="alert"><h2>体验服饰暂时无法加载</h2><p>{error}</p><button className="soft-button" onClick={()=>setRevision(x=>x+1)}>重新加载</button></section>}
      {state==='ok'&&visible.length===0&&<section className="empty-card"><AppIcon name="wardrobe"/><h2>{group === 'all' ? '体验服饰待准备' : '该分类暂无内容'}</h2><p>此处仅展示有使用权的试穿素材。素材备妥后，即可选择服饰并体验AI试穿。</p><button className="soft-button" onClick={()=>onNavigate('wardrobe')}>查看我的衣橱</button></section>}
      {state==='ok'&&visible.length>0&&<section className="experience-grid" aria-label="体验服饰">{visible.map(item=>
        <article className="experience-card" key={item.id}>
          <button className="experience-cover" aria-label={'查看服饰：'+item.title} onClick={()=>openProduct(item.id)}>
            <ExperiencePhoto id={item.id} alt={item.title}/><span className="experience-try">＋ AI试穿</span>
          </button>
          <div className="experience-copy">
            <h2><button onClick={()=>openProduct(item.id)}>{item.title}</button></h2>
            <span className="post-tag">{categoryNames[item.category]}</span><span className="post-tag product-style">{productStyle(item)}</span><small>{item.source_label}</small>
            {item.offer ? <p className="catalog-price">{productPrice(item)}</p> : <p>体验素材</p>}
          </div>
        </article>)}</section>}
    </section>
  </main>;
}
