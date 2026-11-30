import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {products,createTryon,watchTryonPhoto,getTryon} from './tryonApi';
const owner='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
const job={id:'T1',product_id:'p1',status:'starting',message:'试穿准备中',has_result:false,latency_ms:0,version:'fashn.tryon-v1.6'};
beforeEach(()=>vi.stubGlobal('localStorage',{getItem:()=>owner,setItem(){}}));afterEach(()=>vi.unstubAllGlobals());
it('目录通过后端带设备头，空态合法',async()=>{expect(await products(undefined,async(url,init)=>{expect(url).toBe('/api/experience/products');expect(new Headers(init?.headers).get('X-Device-ID')).toBe(owner);return Response.json([]);})).toEqual([]);});
it('失败保留File，原票据重试不换新请求',async()=>{const file=new File(['photo'],'p.jpg',{type:'image/jpeg'});const tickets:FormDataEntryValue[]=[];const fetcher=vi.fn(async(_:RequestInfo|URL,init?:RequestInit)=>{const form=init?.body as FormData;tickets.push(form.get('ticket')!);expect((form.get('photo') as File).name).toBe(file.name);return tickets.length===1?Response.json({detail:'稍后重试'},{status:503}):Response.json(job);});await expect(createTryon('p1','opaque-ticket',file,true,undefined,fetcher)).rejects.toThrow('稍后');expect(await createTryon('p1','opaque-ticket',file,true,undefined,fetcher)).toEqual(job);expect(tickets).toEqual(['opaque-ticket','opaque-ticket']);expect(file.name).toBe('p.jpg');});
it('未同意处理或设备变化不提交',async()=>{const f=new File(['x'],'x.jpg',{type:'image/jpeg'});const no=vi.fn();await expect(createTryon('p1','t',f,false,undefined,no)).rejects.toThrow();await expect(createTryon('p1','t',f,true,undefined,no,'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb')).rejects.toThrow('设备');expect(no).not.toHaveBeenCalled();});
it('拒绝缺字段及假成功结果',async()=>{await expect(getTryon('T1',undefined,async()=>Response.json({...job,status:'completed',has_result:false}))).rejects.toThrow();});
it('照片卸载释放，晚回包不创建URL',async()=>{const make=vi.spyOn(URL,'createObjectURL');const revoke=vi.spyOn(URL,'revokeObjectURL');const states:string[]=[];const p=watchTryonPhoto('product','p1',x=>states.push(x.status),async()=>new Response(new Blob(['jpeg'],{type:'image/jpeg'})));await vi.waitFor(()=>expect(states).toContain('ready'));p.dispose();expect(revoke).toHaveBeenCalled();let resolve!:(r:Response)=>void;const late=watchTryonPhoto('result','T1',()=>{},()=>new Promise(r=>resolve=r));late.dispose();const n=make.mock.calls.length;resolve(new Response(new Blob(['x'],{type:'image/jpeg'})));await new Promise(r=>setTimeout(r,0));expect(make.mock.calls.length).toBe(n);make.mockRestore();revoke.mockRestore();});

it('新试穿尝试丢回包后复用同一票，只有新建尝试才换票',async()=>{
 const {TryonAttempt}=await import('./tryonApi');const file=new File(['photo'],'person.jpg',{type:'image/jpeg'});let issued=0;const sent:string[]=[];
 const fetcher=vi.fn(async(url:RequestInfo|URL,init?:RequestInit)=>{if(String(url).includes('/ticket'))return Response.json({ticket:'ticket-'+(++issued),request_id:'request-'+issued,expires_at:Date.now()/1000+900});sent.push(String((init?.body as FormData).get('ticket')));if(sent.length===1)throw Error('response lost');return Response.json(job);});
 const attempt=new TryonAttempt('p1',owner);await expect(attempt.submit(file,true,undefined,fetcher)).rejects.toThrow();await attempt.submit(file,true,undefined,fetcher);expect(issued).toBe(1);expect(sent).toEqual(['ticket-1','ticket-1']);await new TryonAttempt('p1',owner).submit(file,true,undefined,fetcher);expect(issued).toBe(2);
});

it('供应商配置不返回密钥，提交绑定当前确认版本',async()=>{
 const {tryonConfiguration}=await import('./tryonApi');
 const config={enabled:true,version:'aliyun.wan2.7-image.tryon-v1',provider:'阿里云万相',remaining:2,message:'照片发送阿里云处理'};
 expect(await tryonConfiguration(undefined,async()=>Response.json(config))).toEqual(config);
 const file=new File(['photo'],'person.jpg',{type:'image/jpeg'});
 await createTryon('p1','t',file,true,undefined,async(_,init)=>{expect((init?.body as FormData).get('consent_version')).toBe(config.version);return Response.json(job);},owner,config.version);
});
