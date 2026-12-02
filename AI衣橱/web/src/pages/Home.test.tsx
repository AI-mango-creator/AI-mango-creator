import { afterEach, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import Home from './Home';

afterEach(() => vi.unstubAllGlobals());

it('首页列出所有分类，并保留可操作的搭配横幅', () => {
  vi.stubGlobal('history', { state: null });
  const html = renderToStaticMarkup(<Home weather={{status:'empty', date:'', city:null, forecast:null, error:''}} onNavigate={() => {}} />);
  const categories = html.match(/<nav aria-label="首页服饰分类"[^>]*>(.*?)<\/nav>/s)?.[1] ?? '';
  expect([...categories.matchAll(/<button[^>]*>([^<]+)<\/button>/g)].map(match => match[1])).toEqual([
    '全部', '上装', '下装', '裙装', '帽子', '项链', '耳环', '美瞳', '包', '男装', '搭配',
  ]);
  expect(categories.match(/aria-pressed="true"/g)).toHaveLength(1);
  expect(html).toContain('开启今日搭配');
  expect(html).not.toContain('体验素材 · 暂无平台合作');
});
