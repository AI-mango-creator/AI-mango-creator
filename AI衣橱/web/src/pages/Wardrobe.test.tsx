import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import BottomNav from '../components/BottomNav';
import Wardrobe from './Wardrobe';

it('衣橱操作与页面导航在同一底栏，操作在上，两栏各出现一次', () => {
  const nav = <BottomNav page="wardrobe" onNavigate={() => {}} />;
  const html = renderToStaticMarkup(<Wardrobe bottomNav={nav} />);
  const footer = html.match(/<footer\b[^>]*>(.*?)<\/footer>/s)?.[1] ?? '';
  expect(footer).toMatch(/aria-label="衣橱操作".*导入衣橱.*AI搭配.*aria-label="页面切换"/s);
  expect(html.match(/aria-label="衣橱操作"/g)).toHaveLength(1);
  expect(html.match(/aria-label="页面切换"/g)).toHaveLength(1);
});
