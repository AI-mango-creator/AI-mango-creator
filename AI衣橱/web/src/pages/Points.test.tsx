import {act,create} from 'react-test-renderer';
import type {ReactTestInstance,ReactTestRenderer} from 'react-test-renderer';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import Points from './Points';
import {setIdentity} from '../lib/deviceId';

let view:ReactTestRenderer;
let balance:number;
let claimed:boolean;
let showEntry:boolean;
let failClaim:boolean;
let failLedger:boolean;
let send:(options?:RequestInit)=>Promise<Response>;
const entry={id:'E-today',day:'2026-12-08',delta:10,reason:'daily_visit',created_at:'2026-12-08T01:00:00Z'};
const text=(node:ReactTestInstance|string):string=>typeof node==='string'?node:node.children.map(text).join('');
const login=()=>view.root.findByProps({className:'points-guide'}).findByType('button');
async function mount(){await act(async()=>{view=create(<Points onBack={()=>{}}/>);});}
async function claim(){await act(async()=>{login().props.onClick();});}

beforeEach(()=>{
 balance=0;claimed=false;showEntry=true;failClaim=false;failLedger=false;
 setIdentity(null);
 vi.stubGlobal('localStorage',{getItem:()=> '11111111-1111-4111-8111-111111111111',setItem(){}});
 send=async options=>{
  expect(options?.method).toBe('POST');
  expect(options?.body).toBeUndefined();
  if(failClaim)return Response.json({detail:'暂时无法领取，请重试。'},{status:503});
  const awarded=!claimed;claimed=true;if(awarded)balance+=10;
  return Response.json({awarded,day:entry.day,balance});
 };
 vi.stubGlobal('fetch',async(url:string,options?:RequestInit)=>{
  if(url.endsWith('/check-in'))return send(options);
  if(failLedger)return Response.json({detail:'积分明细暂不可用。'},{status:503});
  return Response.json({balance,items:claimed&&showEntry?[entry]:[],next_cursor:null});
 });
});
afterEach(()=>{act(()=>view?.unmount());setIdentity(null);vi.unstubAllGlobals();});

it('点击每日登录后自动领取，展示真实到账10积分及一条明细',async()=>{
 await mount();await claim();
 expect(text(view.root)).toContain('今日已自动领取10积分');
 expect(text(view.root.findByProps({className:'points-balance'}))).toContain('10');
 expect(view.root.findAllByProps({className:'point-entry'})).toHaveLength(1);
});

it('App已自动签到时点击每日登录仍显示已领取，重复点击余额保持10',async()=>{
 claimed=true;balance=10;
 await mount();await claim();await claim();
 expect(text(view.root)).toContain('今日已自动领取10积分');
 expect(text(view.root.findByProps({className:'points-balance'}))).toContain('10');
 expect(view.root.findAllByProps({className:'point-entry'})).toHaveLength(1);
});

it('领取失败保留原余额并可再次点击成功，不显示虚假到账',async()=>{
 failClaim=true;await mount();await claim();
 expect(view.root.findByProps({role:'alert'}).children.map(text).join('')).toContain('暂时无法领取');
 expect(text(view.root)).not.toContain('今日已自动领取10积分');
 expect(text(view.root.findByProps({className:'points-balance'}))).toContain('0');
 failClaim=false;await claim();
 expect(text(view.root)).toContain('今日已自动领取10积分');
});

it('快速连续点击只发出一次领取请求，处理中显示自动领取状态',async()=>{
 let finish!:(r:Response)=>void;
 const call=vi.fn(()=>new Promise<Response>(resolve=>{finish=resolve;}));send=call;
 await mount();const action=login().props.onClick;
 act(()=>{action();action();});
 expect(call).toHaveBeenCalledTimes(1);
 expect(text(view.root)).toContain('正在自动领取10积分');
 await act(async()=>{balance=10;claimed=true;finish(Response.json({awarded:true,day:entry.day,balance}));});
 expect(text(view.root)).toContain('今日已自动领取10积分');
});

it('领取成功后明细查询失败仍显示已到账及服务端余额',async()=>{
 await mount();failLedger=true;await claim();
 expect(text(view.root)).toContain('今日已自动领取10积分');
 expect(text(view.root.findByProps({className:'points-balance'}))).toContain('10');
 expect(view.root.findByProps({role:'alert'})).toBeTruthy();
});

it('服务端拒绝重复发放且当前空间无记录时，不虚构到账10积分',async()=>{
 claimed=true;showEntry=false;await mount();await claim();
 expect(text(view.root)).not.toContain('今日已自动领取10积分');
 expect(text(view.root)).toContain('今日登录积分已领取，不再重复发放');
 expect(text(view.root.findByProps({className:'points-balance'}))).toContain('0');
});
