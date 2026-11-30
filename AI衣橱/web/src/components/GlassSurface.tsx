import type {ButtonHTMLAttributes,HTMLAttributes} from 'react';

type Material='regular'|'clear';
type SurfaceProps=HTMLAttributes<HTMLElement>&{
  as?:'div'|'nav'|'header'|'footer'|'h1';
  material?:Material;
};
export function GlassSurface({as:Tag='div',material='regular',className='',...props}:SurfaceProps){
  return <Tag {...props} className={`glass-surface glass-${material} ${className}`.trim()}/>;
}
export function GlassButton({material='regular',shape='circle',className='',type='button',...props}:ButtonHTMLAttributes<HTMLButtonElement>&{material?:Material;shape?:'circle'|'capsule'}){
  return <button {...props} type={type} className={`glass-surface glass-${material} glass-button glass-${shape} ${className}`.trim()}/>;
}
/** Read at interaction time so changing the system preference takes effect immediately. */
export function motionScrollBehavior():ScrollBehavior{
  return typeof window==='undefined'||typeof window.matchMedia!=='function'||window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';
}
