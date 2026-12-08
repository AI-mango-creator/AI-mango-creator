import {expect,it} from 'vitest';
import {productPrice,productStyle,type Product} from './tryonApi';
const item:Product={id:'pdd-1',title:'【Gap】女装羽绒服',category:'tops',source_label:'拼多多',offer:{url:'https://p.pinduoduo.com/test',group_price_fen:31000,coupon_price_fen:null,verified_on:'2026-12-05',menswear:false}};
it('does not present a stale snapshot as a current price after refresh fails',()=>{
 expect(productPrice({...item,price_status:'live'})).toBe('拼团 ¥310');
 expect(productPrice({...item,price_status:'unavailable'})).toBe('价格暂不可用');
 expect(productStyle(item)).toBe('美式休闲');
});
