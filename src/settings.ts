import { ACCENTS, type Accent } from './accent';
import type { Store } from './health';
import { readTabs, type Tabs } from './tabs';

export type Layout = 'shelf' | 'footlights' | 'wall' | 'stage';
/** In the order the panel steps through them. */
export const LAYOUTS: [Layout, string][] = [
  ['shelf', 'Top Shelf'], ['footlights', 'Footlights'], ['wall', 'Wall of Fame'], ['stage', 'Stage Left'],
];
export type TileSize = 'large' | 'medium' | 'small';
export const TILE_SIZES: [TileSize, string][] = [['large', 'Large'], ['medium', 'Medium'], ['small', 'Small']];
export type Font = 'bitcount' | 'inter';
/** A game marked Not for me in For You, with its tags, so games like it count less. */
export interface NotForMe { appid: number; tags: number[] }

/** A game kept off Home and For You, and the library folder it's in, to tell an uninstall from an SD card that's out. */
export interface OffHome { appid: number; folder?: string }

/** The whole screen's, in percent; 100 is as it comes. */
export interface ScreenColour { on: boolean; saturation: number; contrast: number }
export const SATURATION = { min: 50, max: 200 };
export const CONTRAST = { min: 80, max: 120 };
const percent = (v: any, { min, max }: { min: number; max: number }): number => (Number.isInteger(v) && v >= min && v <= max ? v : 100);

/** What the player chose in Quick Access. Kept in Steam's own storage, so an update of the plugin keeps it. */
export interface Settings {
  motion: boolean;
  font: Font;
  /** Text size in percent. */
  text: number;
  layout: Layout;
  /** Square tiles in Stage Left. */
  square: boolean;
  /** Home's and the Library's tiles, on the device's own screen. */
  tiles: TileSize;
  /** On an external display, which is larger. */
  tilesOut: TileSize;
  beta: boolean;
  accent: Accent;
  /** The sidebar's. */
  tabs: Tabs;
  hidden: NotForMe[];
  offHome: OffHome[];
  colour: ScreenColour;
}

export const TEXT_SIZES = [100, 125, 150];
const DEFAULTS: Settings = { motion: true, font: 'bitcount', text: 100, layout: 'shelf', square: false, tiles: 'large', tilesOut: 'medium', beta: false, accent: 'violet', tabs: readTabs(null), hidden: [], offHome: [], colour: { on: false, saturation: 100, contrast: 100 } };
const after = <T,>(list: T[], now: T): T => list[(list.indexOf(now) + 1) % list.length];

export class SettingsStore {
  private now: Settings;
  private listeners = new Set<() => void>();

  constructor(private store: Store) { this.now = SettingsStore.parse(store.read()); }

  static parse(text: string | null): Settings {
    let s: any = {};
    try { s = JSON.parse(text ?? '{}') ?? {}; } catch { /* damaged: defaults */ }
    const flag = (k: 'motion' | 'beta' | 'square') => (typeof s[k] === 'boolean' ? s[k] : DEFAULTS[k]);
    return {
      motion: flag('motion'), beta: flag('beta'), square: flag('square'),
      // 0.2 had a "Pixel font" switch for titles: off meant the plain font.
      font: s.font === 'inter' || (s.font === undefined && s.pixel === false) ? 'inter' : DEFAULTS.font,
      text: TEXT_SIZES.includes(s.text) ? s.text : DEFAULTS.text,
      layout: LAYOUTS.some(([id]) => id === s.layout) ? s.layout : DEFAULTS.layout,
      tiles: TILE_SIZES.some(([id]) => id === s.tiles) ? s.tiles : DEFAULTS.tiles,
      tilesOut: TILE_SIZES.some(([id]) => id === s.tilesOut) ? s.tilesOut : DEFAULTS.tilesOut,
      accent: ACCENTS.some((a) => a.id === s.accent) ? s.accent : DEFAULTS.accent,
      tabs: readTabs(s.tabs),
      colour: { on: s.colour?.on === true, saturation: percent(s.colour?.saturation, SATURATION), contrast: percent(s.colour?.contrast, CONTRAST) },
      hidden: (Array.isArray(s.hidden) ? s.hidden : []).filter((h: any) => Number.isInteger(h?.appid) && Array.isArray(h.tags)),
      offHome: (Array.isArray(s.offHome) ? s.offHome : []).filter((h: any) => Number.isInteger(h?.appid))
        .map((h: any) => ({ appid: h.appid, ...(typeof h.folder === 'string' && { folder: h.folder }) })),
    };
  }

  get = (): Settings => this.now;

  set(change: Partial<Settings>): void {
    this.now = { ...this.now, ...change };
    try { this.store.write(JSON.stringify(this.now)); } catch { /* right for this session */ }
    this.listeners.forEach((l) => l());
  }

  nextTextSize(): void { this.set({ text: after(TEXT_SIZES, this.now.text) }); }
  nextLayout(): void { this.set({ layout: after(LAYOUTS.map(([id]) => id), this.now.layout) }); }

  /** The size on that screen; the device's own when the system doesn't tell which one is in use. */
  static tiles = (s: Settings, external: boolean | null): TileSize => (external ? s.tilesOut : s.tiles);
  nextTiles(external: boolean | null): void { this.set({ [external ? 'tilesOut' : 'tiles']: after(TILE_SIZES.map(([id]) => id), SettingsStore.tiles(this.now, external)) }); }

  subscribe = (l: () => void): (() => void) => { this.listeners.add(l); return () => { this.listeners.delete(l); }; };
}

const kept = (key: string): Store => ({ read: () => localStorage.getItem(key), write: (t) => localStorage.setItem(key, t) });
export const storage = kept;
export const settings = new SettingsStore(kept('game-atlas.settings'));
