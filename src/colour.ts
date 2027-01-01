import { call } from '@decky/api';
import { settings } from './settings';
import { Live } from './steam';

/** Whether the screen took the colours asked for last. */
export const colourFailed = new Live(false);
let report = 'not used';
export const colourReport = (): string => report;

/** Hands the player's colours to main.py, one at a time: while a slider moves, only the newest is next. Returns how to stop. */
export function followColour(): () => void {
  let told = ''; // nothing while it was never on: other tools may have changed the colours
  let busy = false;
  let over = false;
  let timer: ReturnType<typeof setTimeout>;
  const tell = async () => {
    const { on, saturation, contrast } = settings.get().colour;
    const now = on ? `${saturation}/${contrast}` : '';
    if (busy || over || now === told) return;
    clearTimeout(timer);
    busy = true;
    let wait = 0;
    try {
      const r = await call<[boolean, number, number], { ok: boolean; report: string }>('colours', on, saturation, contrast);
      told = now;
      report = String(r?.report);
      colourFailed.set(!r?.ok);
    } catch (e: any) { // it may still be starting
      report = `failed: ${e?.message ?? e}`;
      colourFailed.set(true);
      wait = 10_000;
    }
    busy = false;
    if (over) return;
    if (wait) timer = setTimeout(tell, wait); else void tell();
  };
  void Promise.resolve().then(tell);
  const unfollow = settings.subscribe(() => void tell());
  return () => { over = true; clearTimeout(timer); unfollow(); };
}
