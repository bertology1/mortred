// Screen colour in the panel, and what main.py is told.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';
import { $, act, app, resetSteam, start, steam, stop, wait } from './steam.mjs';

const onError = console.error;
let plugin = null;
let told = [];
let answer;
const kept = () => JSON.parse(localStorage.getItem('game-atlas.settings')).colour;
const field = (name) => $(`#panel input[aria-label="${name}"]`);
const begin = async (colour) => {
  if (colour) localStorage.setItem('game-atlas.settings', JSON.stringify({ colour }));
  resetSteam([app(1, 1)]);
  plugin = await start();
  await wait(5);
};
beforeEach(() => {
  localStorage.clear();
  localStorage.setItem('game-atlas.update-check', String(Date.now()));
  told = [];
  answer = async () => ({ ok: true, report: 'set_look on gamescope-0' });
  steam.backend = async (name, ...args) => { if (name !== 'colours') throw new Error('not now'); told.push(args); return answer(); };
  console.error = () => {};
});
afterEach(async () => { if (plugin) await stop(plugin); plugin = null; delete steam.backend; console.error = onError; });

test('off by default, and then nothing is told', async () => {
  await begin();
  assert.equal(field('Adjust screen colour').checked, false);
  assert.ok(!field('Saturation') && !field('Contrast'));
  assert.match($('#panel').textContent, /HDR games aren't affected/);
  await stop(plugin); plugin = null;
  assert.deepEqual(told, []);
});

test('the sliders tell each change, Reset goes to 100, off is told once', async () => {
  await begin();
  await act(() => field('Adjust screen colour').click());
  assert.deepEqual([field('Saturation').dataset.marks, field('Contrast').dataset.marks], ['50% 100% 150% 200%', '80% 100% 120%']);
  await act(() => field('Saturation').slide(180)); await wait(5);
  await act(() => field('Contrast').slide(110)); await wait(5);
  assert.deepEqual(kept(), { on: true, saturation: 180, contrast: 110 });
  await act(() => [...document.querySelectorAll('#panel button')].find((b) => b.textContent === 'Reset to 100%').click()); await wait(5);
  await act(() => field('Saturation').slide(150)); await wait(5);
  await act(() => field('Adjust screen colour').click()); await wait(5);
  assert.deepEqual(told, [[true, 100, 100], [true, 180, 100], [true, 180, 110], [true, 100, 100], [true, 150, 100], [false, 150, 100]]);
  assert.deepEqual(kept(), { on: false, saturation: 150, contrast: 100 }); // there again when it's turned on
});

test('while one is being set only the newest is next', async () => {
  await begin({ on: true, saturation: 100, contrast: 100 });
  told = [];
  let done;
  answer = () => new Promise((r) => { done = () => r({ ok: true, report: '' }); });
  for (const v of [105, 110, 115, 120]) await act(() => field('Saturation').slide(v));
  assert.deepEqual(told, [[true, 105, 100]]);
  await act(done); await wait(5);
  assert.deepEqual(told, [[true, 105, 100], [true, 120, 100]]);
  await act(done);
});

test('given again when Steam starts; damaged values are 100', async () => {
  await begin({ on: true, saturation: 150, contrast: 500 });
  assert.deepEqual(told, [[true, 150, 100]]);
});

test("says so when SteamOS doesn't take it, and tries again when our Python part is late", async () => {
  const later = globalThis.setTimeout;
  const again = [];
  globalThis.setTimeout = (f, ms, ...a) => (ms === 10_000 ? (again.push(f), 0) : later(f, ms, ...a));
  try {
    answer = async () => { throw new Error('starting'); };
    await begin({ on: true, saturation: 150, contrast: 100 });
    assert.match($('#panel').textContent, /didn't take the colours/);
    assert.ok(again.length); // the other caller of main.py waits as long
    answer = async () => ({ ok: true, report: '' });
    await act(async () => { await Promise.all(again.map((f) => f())); });
    assert.equal(told.length, 2);
    assert.doesNotMatch($('#panel').textContent, /didn't take the colours/);
  } finally { globalThis.setTimeout = later; }
});
