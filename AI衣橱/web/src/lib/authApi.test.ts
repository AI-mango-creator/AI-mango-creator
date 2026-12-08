import {afterEach,expect,it} from 'vitest';
import {readSession,sendSms} from './authApi';
import {setIdentity} from './deviceId';
const session={state:'guest' as const,owner_id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',identity_version:'revision',csrf:'csrf',phone_masked:null,sms_available:true};
afterEach(()=>setIdentity(null));
it('bootstrap uses visitor id and receives no browser-visible session token',async()=>{
 Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{getItem:()=>session.owner_id,setItem(){}}});
 const result=await readSession(undefined,async(url,init)=>{expect(url).toBe('/api/auth/session');expect(new Headers(init?.headers).get('X-Device-ID')).toBe(session.owner_id);return Response.json(session);});
 expect(result).toEqual(session);
 await expect(readSession(undefined,async()=>Response.json({...session,state:'admin'}))).rejects.toThrow('格式');
});
it('send keeps phone in JSON body and uses context csrf',async()=>{
 setIdentity(session);
 const result=await sendSms('13800138000',async(url,init)=>{expect(url).toBe('/api/auth/sms/send');expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('csrf');expect(JSON.parse(String(init?.body)).phone).toBe('13800138000');return Response.json({challenge_id:'challenge',retry_after:60});});
 expect(result.retry_after).toBe(60);
});
