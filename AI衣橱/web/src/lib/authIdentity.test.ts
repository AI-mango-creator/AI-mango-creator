import {afterEach,expect,it} from 'vitest';
import {assertIdentity,deviceHeaders,getDeviceId,getGuestId,identityVersion,setIdentity} from './deviceId';

afterEach(()=>setIdentity(null));
it('keeps stored guest separate from the authenticated canonical owner',()=>{
 const values=new Map([['wardrobe.device_id','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa']]);
 Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{getItem:(k:string)=>values.get(k)??null,setItem:(k:string,v:string)=>values.set(k,v)}});
 setIdentity({state:'authenticated',owner_id:'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',identity_version:'version-b',csrf:'csrf-b',phone_masked:'138****8000',sms_available:true});
 expect(getGuestId()).toBe('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa');
 expect(getDeviceId()).toBe('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');
 expect(deviceHeaders().get('X-CSRF-Token')).toBe('csrf-b');
 expect(identityVersion()).toBe('version-b');
 expect(()=>assertIdentity(new Response('',{headers:{'X-Identity-Version':'version-a'}}),'version-b')).toThrow('身份');
});
it('rejects a late response even after body parsing changed identity',()=>{
 setIdentity({state:'guest',owner_id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',identity_version:'a',csrf:'x',phone_masked:null,sms_available:false});
 const expected=identityVersion();
 setIdentity({state:'guest',owner_id:'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',identity_version:'b',csrf:'y',phone_masked:null,sms_available:false});
 expect(()=>assertIdentity(new Response('',{headers:{'X-Identity-Version':'a'}}),expected)).toThrow('身份');
});
