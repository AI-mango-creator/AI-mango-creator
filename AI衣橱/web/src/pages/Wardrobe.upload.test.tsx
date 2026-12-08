import { act, create } from 'react-test-renderer';
import type { ReactTestInstance, ReactTestRenderer } from 'react-test-renderer';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import Wardrobe from './Wardrobe';
import { setIdentity } from '../lib/deviceId';

const owner = '11111111-1111-4111-8111-111111111111';
let view: ReactTestRenderer;
let picker: { click: ReturnType<typeof vi.fn>; value: string; files: File[] };
let postedDrafts: string[];
let post: (body: FormData) => Promise<Response>;
const photo = new File(['clothing photo'], 'cloth.png', { type: 'image/png' });

function text(node: ReactTestInstance | string): string {
  return typeof node === 'string' ? node : node.children.map(text).join('');
}
function button(label: string) {
  return view.root.findAllByType('button').find(node => text(node) === label)!;
}
async function mount() {
  await act(async () => {
    view = create(<Wardrobe bottomNav={<nav>页面导航</nav>} />, {
      createNodeMock: node => node.type === 'input' && node.props.type === 'file' ? picker : null,
    });
  });
}
async function selectPhoto() {
  picker.files = [photo];
  picker.value = 'C:\\fakepath\\cloth.png';
  await act(async () => {
    view.root.findByProps({ type: 'file' }).props.onChange({ target: picker, currentTarget: picker });
  });
}

beforeEach(() => {
  setIdentity(null);
  picker = { click: vi.fn(), value: '', files: [] };
  postedDrafts = [];
  post = async () => Response.json({ detail: 'AI 服务暂不可用，请稍后再试' }, { status: 503 });
  vi.stubGlobal('localStorage', { getItem: () => owner, setItem() {} });
  vi.stubGlobal('window', { scrollTo() {}, setTimeout, clearTimeout });
  vi.stubGlobal('fetch', async (_url: string, options?: RequestInit) => {
    if (options?.method !== 'POST') return Response.json([]);
    const body = options.body as FormData;
    postedDrafts.push(body.get('draft_id') as string);
    return post(body);
  });
});

afterEach(() => {
  act(() => view?.unmount());
  setIdentity(null);
  vi.unstubAllGlobals();
});

it('失败后再次点击导入或顶部添加，都会立即打开选图器并保留旧照片', async () => {
  await mount();
  await selectPhoto();
  expect(view.root.findByProps({ 'data-upload-placeholder': true })).toBeTruthy();
  act(() => button('导入衣橱').props.onClick());
  act(() => button('导入衣橱').props.onClick());
  act(() => view.root.findByProps({ 'aria-label': '添加衣物' }).props.onClick());
  expect(picker.click).toHaveBeenCalledTimes(3);
  expect(view.root.findByProps({ 'data-upload-placeholder': true })).toBeTruthy();
  expect(text(view.root)).toContain('cloth.png');
});

it('失败后清空原生选择值，用户仍可再次选择同一张照片', async () => {
  await mount();
  await selectPhoto();
  expect(picker.value).toBe('');
  expect(text(view.root)).toContain('AI 服务暂不可用');
  expect(text(view.root)).toContain('cloth.png');
  expect(button('导入衣橱').props.disabled).toBe(false);
});

it('原地重试沿用原上传编号，成功只新增一张衣物卡片', async () => {
  await mount();
  await selectPhoto();
  post = async body => Response.json({ draft_id: body.get('draft_id'), corrections: [], items: [{
    id: 'W-upload', owner_id: owner, name: null, image_path: null, category: 'top', sub: 'T恤',
    colors: ['白色'], material: null, pattern: null, warmth: 1, formality: 1, seasons: ['summer'],
    confidence: 0.9, needs_confirm: false, user_edited: false, created_at: '', sources: {},
  }] }, { status: 201 });
  await act(async () => { button('原地重试').props.onClick(); });
  expect(postedDrafts).toHaveLength(2);
  expect(postedDrafts[0]).toBe(postedDrafts[1]);
  expect(view.root.findAllByProps({ 'data-item-id': 'W-upload' })).toHaveLength(1);
  expect(view.root.findAllByProps({ 'data-upload-placeholder': true })).toHaveLength(0);
});

it('上传进行中两个选图入口均不可重复开启，失败后恢复可用', async () => {
  let finish!: (value: Response) => void;
  post = () => new Promise(resolve => { finish = resolve; });
  await mount();
  await selectPhoto();
  expect(button('导入衣橱').props.disabled).toBe(true);
  expect(view.root.findByProps({ 'aria-label': '添加衣物' }).props.disabled).toBe(true);
  await act(async () => { finish(Response.json({ detail: 'AI 服务暂不可用' }, { status: 503 })); });
  expect(button('导入衣橱').props.disabled).toBe(false);
  expect(view.root.findByProps({ 'aria-label': '添加衣物' }).props.disabled).toBe(false);
});
