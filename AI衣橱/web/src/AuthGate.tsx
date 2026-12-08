import {useCallback,useEffect,useRef,useState} from 'react';
import {logout,readSession} from './lib/authApi';
import {getIdentity,saveGuestId,setIdentity} from './lib/deviceId';
import type {Identity} from './lib/deviceId';
import Login from './pages/Login';
import AppContent from './App';
import './auth.css';

export default function AuthGate(){
 const [session,setSession]=useState<Identity|null>(null),[login,setLogin]=useState(false),[error,setError]=useState(''),[checking,setChecking]=useState(false);
 const request=useRef<AbortController|null>(null),mounted=useRef(true);
 const accept=useCallback((next:Identity,announce=false)=>{
  if(!mounted.current)return;
  const changed=getIdentity()?.identity_version!==next.identity_version;
  if(announce){request.current?.abort();setChecking(false);}
  if(next.state==='guest')saveGuestId(next.owner_id);
  setIdentity(next);setSession(next);setError('');setLogin(previous=>next.state==='pending'?true:changed?false:previous);
  if(changed){history.replaceState({},'');if(announce)localStorage.setItem('wardrobe.auth_event',crypto.randomUUID());}
 },[]);
 const refresh=useCallback(async()=>{request.current?.abort();const c=new AbortController();request.current=c;setChecking(true);try{const next=await readSession(c.signal);if(!c.signal.aborted)accept(next);}catch(e){if(!c.signal.aborted){setIdentity(null);setSession(null);setError(e instanceof Error?e.message:'无法恢复登录，请重试。');}}finally{if(!c.signal.aborted)setChecking(false);}},[accept]);
 useEffect(()=>{mounted.current=true;void refresh();const focus=()=>{if(!document.hidden)void refresh();};const storage=(e:StorageEvent)=>{if(e.key==='wardrobe.auth_event')void refresh();};window.addEventListener('focus',focus);window.addEventListener('storage',storage);window.addEventListener('wardrobe-auth-stale',focus);return()=>{mounted.current=false;request.current?.abort();window.removeEventListener('focus',focus);window.removeEventListener('storage',storage);window.removeEventListener('wardrobe-auth-stale',focus);};},[refresh]);
 async function exit(){if(checking)return;setChecking(true);setError('');try{accept(await logout(),true);}catch(e){setError(e instanceof Error?e.message:'暂时无法退出，请重试。');}finally{setChecking(false);}}
 if(!session)return <main className="shell"><section className="panel" role={error?'alert':'status'}><h1>{error?'登录状态暂不可用':'正在打开衣橱…'}</h1>{error?<><p>{error}</p><button className="gradient-button" onClick={()=>void refresh()}>重试</button><button className="soft-button" disabled={checking} onClick={()=>void exit()}>重新登录或以游客继续</button></>:<p>正在恢复你的资料空间。</p>}</section></main>;
 if(login||session.state==='pending')return <Login key={session.identity_version} session={session} onDone={next=>accept(next,true)} onBack={()=>session.state==='pending'?void exit():setLogin(false)}/>;
 return <div aria-busy={checking} className={checking?'auth-checking':''}>{error&&<p className="personal-error" role="alert">{error}</p>}<AppContent key={session.identity_version} account={session} onLogin={()=>setLogin(true)} onLogout={()=>void exit()}/>{checking&&<div className="auth-checking-cover" aria-label="正在核对登录状态"/>}</div>;
}
