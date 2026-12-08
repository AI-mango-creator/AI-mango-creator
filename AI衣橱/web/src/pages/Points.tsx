import {useEffect,useRef,useState} from 'react';
import AppIcon from '../components/AppIcon';
import {PersonalHeader,PersonalEmpty} from '../components/PersonalContent';
import {checkIn,getPoints} from '../lib/personalApi';
import type {PointsPage} from '../lib/personalApi';
import {displayTime} from '../lib/personalView';

type Receipt=Awaited<ReturnType<typeof checkIn>>;
export default function Points({onBack}:{onBack:()=>void}){
 const [data,setData]=useState<PointsPage|null>(null),[error,setError]=useState('');
 const [activity,setActivity]=useState<'claim'|'more'|null>(null),[revision,setRevision]=useState(0);
 const [receipt,setReceipt]=useState<Receipt|null>(null);
 const pending=useRef(false),request=useRef<AbortController|null>(null);
 const busy=activity!==null;
 useEffect(()=>{
  const c=new AbortController();request.current=c;setError('');
  void getPoints(null,c.signal).then(x=>{if(!c.signal.aborted)setData(x);})
   .catch(e=>{if(!c.signal.aborted)setError(e.message);});
  return()=>{c.abort();request.current?.abort();};
 },[revision]);
 async function visit(){
  if(pending.current)return;
  pending.current=true;setActivity('claim');setError('');
  request.current?.abort();const c=new AbortController();request.current=c;
  try{
   const result=await checkIn();
   if(c.signal.aborted)return;
   setReceipt(result);
   // The server balance is authoritative even if refreshing the ledger fails.
   setData(old=>({...old,balance:result.balance,items:old?.items??[],next_cursor:old?.next_cursor??null}));
   const page=await getPoints(null,c.signal);
   if(!c.signal.aborted)setData(page);
  }catch(e){if(!c.signal.aborted)setError(e instanceof Error?e.message:'领取未完成，请重试。');}
  finally{pending.current=false;if(!c.signal.aborted)setActivity(null);}
 }
 async function more(){
  if(!data?.next_cursor||pending.current)return;
  pending.current=true;setActivity('more');
  const c=new AbortController();request.current?.abort();request.current=c;
  try{
   const page=await getPoints(data.next_cursor,c.signal);
   if(!c.signal.aborted){setData({...page,items:[...data.items,...page.items]});setError('');}
  }catch(e){if(!c.signal.aborted)setError(e instanceof Error?e.message:'加载失败。');}
  finally{pending.current=false;if(!c.signal.aborted)setActivity(null);}
 }
 const receivedTen=receipt&&(receipt.awarded||data?.items.some(row=>row.day===receipt.day&&row.delta===10));
 const result=activity==='claim'?'正在自动领取10积分…':receipt?(receivedTen?'今日已自动领取10积分':'今日登录积分已领取，不再重复发放'):'';
 return <main className="points-page">
  <PersonalHeader title="积分明细" onBack={onBack}/>
  <section className="points-guide">
   <span className="points-guide-icon"><AppIcon name="points"/></span>
   <div><h2>每日登录</h2><p>自动领取<em>10</em>积分</p><small>北京时间每日一次</small>
    {result&&<p role="status" aria-live="polite">{result}</p>}
   </div>
   <button disabled={busy} onClick={()=>void visit()}>{activity==='claim'?'领取中…':'每日登录'}</button>
  </section>
  {error&&<section className="personal-error" role="alert">{error}<button disabled={busy} onClick={()=>setRevision(x=>x+1)}>重新加载</button></section>}
  {!data&&!error&&<section role="status" className="panel skeleton">正在读取积分…</section>}
  {data&&<section className="points-ledger">
   <div className="points-balance"><span><AppIcon name="points"/></span><div><p>当前积分余额</p><strong>{data.balance}</strong></div></div>
   {data.items.length===0?<PersonalEmpty title="暂无积分记录" text="每天首次访问可领取10积分；清空后当天不补领。"/>:data.items.map(row=><article className="point-entry" key={row.id}><div><h3>每日登录</h3><time>{displayTime(row.created_at)}</time></div><strong><AppIcon name="points"/>+{row.delta}</strong></article>)}
   {data.next_cursor?<button className="soft-button" disabled={busy} onClick={()=>void more()}>更多记录</button>:<p className="personal-end">没有更多了</p>}
  </section>}
  <p className="personal-disclosure">积分不能充值、兑换或抵扣AI调用，原有使用额度保持不变。</p>
 </main>;
}
