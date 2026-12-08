import {deviceHeaders,getGuestId,getIdentity} from './deviceId';
import type {Identity} from './deviceId';

export type Migration={wardrobe:number;profiles:number;tryons:number;outfits:number;ootds:number};
export class AuthError extends Error{constructor(message:string,public status=0){super(message);}}
const object=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==='object';
function identity(x:unknown):Identity{
 if(!object(x)||!['guest','pending','authenticated'].includes(String(x.state))||typeof x.owner_id!=='string'||!/^[0-9a-f-]{36}$/.test(x.owner_id)||typeof x.identity_version!=='string'||!x.identity_version||typeof x.csrf!=='string'||!x.csrf||!(x.phone_masked===null||typeof x.phone_masked==='string')||typeof x.sms_available!=='boolean')throw new AuthError('登录响应格式有误，请重试。');
 return x as Identity;
}
async function request(path:string,body:unknown=undefined,signal?:AbortSignal,fetcher:typeof fetch=fetch,reset=false){
 const bootstrap=path==='/session';
 const headers=bootstrap?new Headers({'X-Device-ID':getGuestId()}):deviceHeaders();
 if(body!==undefined)headers.set('content-type','application/json');
 if(reset)headers.set('X-Auth-Reset','1');
 let response:Response;
 try{response=await fetcher('/api/auth'+path,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),signal:signal?AbortSignal.any([signal,AbortSignal.timeout(15000)]):AbortSignal.timeout(15000),cache:'no-store'});}
 catch(error){if(signal?.aborted)throw error;throw new AuthError('登录连接中断，请稍后重试。获取验证码可能已提交，请勿连续发送。');}
 let result:unknown;try{result=await response.json();}catch{throw new AuthError('登录响应格式有误，请重试。');}
 if(!response.ok)throw new AuthError(object(result)&&typeof result.detail==='string'?result.detail:'登录暂不可用，请稍后重试。',response.status);
 return result;
}
export async function readSession(signal?:AbortSignal,f:typeof fetch=fetch){return identity(await request('/session',undefined,signal,f));}
export async function sendSms(phone:string,f:typeof fetch=fetch){
 const result=await request('/sms/send',{phone},undefined,f);
 if(!object(result)||typeof result.challenge_id!=='string'||typeof result.retry_after!=='number'||result.retry_after<1||result.retry_after>600)throw new AuthError('验证码响应格式有误，请稍后重试。');
 return result as {challenge_id:string;retry_after:number};
}
export async function verifySms(phone:string,code:string,challenge_id:string){return identity(await request('/sms/verify',{phone,code,challenge_id}));}
export async function migrationPreview(signal?:AbortSignal):Promise<Migration>{
 const value=await request('/migration-preview',undefined,signal);
 if(!object(value)||!['wardrobe','profiles','tryons','outfits','ootds'].every(k=>typeof value[k]==='number'&&Number.isInteger(value[k])&&Number(value[k])>=0))throw new AuthError('资料统计格式有误，请重试。');
 return value as Migration;
}
export async function finishLogin(claim:boolean){return identity(await request(claim?'/claim-guest':'/skip-migration',{}));}
export async function logout(){return identity(await request('/logout',{},undefined,fetch,!getIdentity()));}
