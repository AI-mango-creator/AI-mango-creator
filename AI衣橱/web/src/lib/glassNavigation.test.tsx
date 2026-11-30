import {afterEach,describe,expect,it,vi} from 'vitest';
import {Children,isValidElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import BottomNav from '../components/BottomNav';
import {GlassButton,GlassSurface,motionScrollBehavior} from '../components/GlassSurface';

afterEach(()=>vi.unstubAllGlobals());
describe('玻璃导航保留操作语义',()=>{
  it('默认按钮不会在表单中意外提交，禁用与朗读标签仍存在',()=>{
    const html=renderToStaticMarkup(<GlassButton disabled aria-label="返回">返回</GlassButton>);
    expect(html).toContain('type="button"');
    expect(html).toContain('disabled=""');
    expect(html).toContain('aria-label="返回"');
    expect(renderToStaticMarkup(<GlassButton type="submit">保存</GlassButton>)).toContain('type="submit"');
  });
  it('玻璃容器保留导航地标及子内容，材质不会引入隐藏语义',()=>{
    const html=renderToStaticMarkup(<GlassSurface as="nav" aria-label="详情操作"><button>返回</button></GlassSurface>);
    expect(html).toMatch(/^<nav[^>]*aria-label="详情操作"/);
    expect(html).toContain('<button>返回</button>');
    expect(html).not.toContain('aria-hidden');
  });
  it.each([['outfits','衣橱'],['profile','我的']] as const)('子页%s仍标记%s为当前入口',(page,label)=>{
    const html=renderToStaticMarkup(<BottomNav page={page} onNavigate={()=>{}}/>);
    const buttons=html.match(/<button\b[^>]*>[\s\S]*?<\/button>/g)??[];
    expect(buttons).toHaveLength(4);
    const selected=buttons.filter(b=>b.includes('aria-current="page"'));
    expect(selected).toHaveLength(1);
    expect(selected[0]).toContain(`<span>${label}</span>`);
  });
  it('四个既有入口的点击目标没有因材质包装而改变',()=>{
    const targets:string[]=[];
    const tree=BottomNav({page:'home',onNavigate:p=>targets.push(p)});
    Children.forEach(tree.props.children,node=>{
      if(isValidElement<{onClick:()=>void}>(node))node.props.onClick();
    });
    expect(targets).toEqual(['home','wardrobe','community','my']);
  });
});
describe('按当前系统偏好决定滚动动效',()=>{
  it('减少动态效果时禁止平滑滚动，并在偏好变化后重新读取',()=>{
    let reduced=true;
    vi.stubGlobal('window',{matchMedia:(query:string)=>({matches:query==='(prefers-reduced-motion: reduce)'&&reduced})});
    expect(motionScrollBehavior()).toBe('auto');
    reduced=false;
    expect(motionScrollBehavior()).toBe('smooth');
  });
  it('SSR和不支持媒体查询的环境安全回退即时滚动',()=>{
    vi.stubGlobal('window',undefined);
    expect(motionScrollBehavior()).toBe('auto');
    vi.stubGlobal('window',{});
    expect(motionScrollBehavior()).toBe('auto');
  });
});
