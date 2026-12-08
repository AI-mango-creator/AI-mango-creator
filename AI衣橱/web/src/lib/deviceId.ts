type DeviceStorage = Pick<Storage, "getItem" | "setItem">;
const storageKey = "wardrobe.device_id";
const uuidPattern = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;

export class DeviceIdError extends Error {}
export type Identity={state:'guest'|'pending'|'authenticated';owner_id:string;identity_version:string;csrf:string;phone_masked:string|null;sms_available:boolean};
let activeIdentity:Identity|null=null;
export function identityVersion(){return activeIdentity?.identity_version??'';}
export function getIdentity(){return activeIdentity;}
export function setIdentity(next:Identity|null){activeIdentity=next;}
export function assertIdentity(response:Response,expected=identityVersion()){
  if(!expected)return;
  if(expected!==identityVersion()||response.status===401||response.headers.get('X-Identity-Version')!==expected){
    globalThis.dispatchEvent?.(new Event('wardrobe-auth-stale'));
    throw new DeviceIdError('账号身份已变化，请重新登录或刷新页面。');
  }
}

// 原生封装时只替换这个模块的存储适配；组件和API均不直接接触localStorage。
export function getGuestId(storage?: DeviceStorage): string {
  try {
    const local = storage ?? globalThis.localStorage;
    const saved = local.getItem(storageKey);
    const id = saved && uuidPattern.test(saved) ? saved.toLowerCase() : crypto.randomUUID();
    if (saved !== id) local.setItem(storageKey, id);
    return id;
  } catch {
    throw new DeviceIdError("无法保存设备标识，请允许本地存储后重试。");
  }
}

export function getDeviceId(storage?:DeviceStorage):string{return storage?getGuestId(storage):activeIdentity?.owner_id??getGuestId();}
export function saveGuestId(id:string){if(!uuidPattern.test(id))throw new DeviceIdError('设备身份无效。');globalThis.localStorage.setItem(storageKey,id);}

export function deviceHeaders(initial?: HeadersInit, storage?: DeviceStorage): Headers {
  const headers = new Headers(initial);
  headers.set("X-Device-ID", getDeviceId(storage));
  if(!storage&&activeIdentity){headers.set('X-Identity-Version',activeIdentity.identity_version);headers.set('X-CSRF-Token',activeIdentity.csrf);}
  return headers;
}
