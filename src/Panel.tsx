import { ButtonItem, Focusable, PanelSection, PanelSectionRow, ToggleField } from '@decky/ui';
import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import pkg from '../package.json';
import { ACCENTS, accentStyle } from './accent';
import { artReport } from './art';
import { viewReport } from './Atlas';
import { askDevice, deviceReport, screenReport, useExternal } from './device';
import { homeChoiceReport, menuReport } from './gameMenu';
import { colourReport } from './colour';
import type { Health } from './health';
import { HiddenGames } from './HiddenGames';
import { logoReport } from './logo';
import { barFound, PREFERRED_CHILD, Press, useLive, useSettings, useStyle } from './parts';
import { newsReport } from './news';
import { Privacy, WhatsNew } from './Notes';
import { played, sessionsReport } from './sessions';
import { ScreenColour } from './ScreenColour';
import { SidebarTabs } from './SidebarTabs';
import { LAYOUTS, settings, SettingsStore, TILE_SIZES } from './settings';
import { shopReport, wishlistShared } from './shop';
import { downloadsReport, missingParts, nonSteamReport, panelReady, uninstallReport } from './steam';
import { swipeReport } from './swipe';
import type { Updates } from './updates';

export interface ScreenSwitch {
  health: Health;
  /** `others`: times another plugin got hold of it. */
  status: { seen: boolean; waiting: string; others?: number };
  change(on: boolean): void;
}

const small = { fontSize: 13, lineHeight: 1.4 };

/** A screen's switch, and under it why Steam's own is showing although it's on. */
function Switch({ screen: { health, status, change } }: { screen: ScreenSwitch }) {
  const active = useSyncExternalStore(health.subscribe, () => health.active);
  const reason = useSyncExternalStore(health.subscribe, () => health.reason);
  const missing = missingParts();
  const name = health.screen;
  const why = missing.length ? `This version of Steam doesn't offer ${missing.join(', ')}.` : reason || (active ? status.waiting : '');
  const note = why ? `Steam's own ${name} is showing. ${why}` : active && !status.seen ? `Open ${name} to see it.` : '';
  return (
    <>
      <PanelSectionRow>
        <ToggleField label={`Game Atlas ${name}`} description={`Off brings back Steam's ${name}`} checked={active} onChange={change} />
      </PanelSectionRow>
      {note && <PanelSectionRow><div role="status" style={small}>{note}</div></PanelSectionRow>}
    </>
  );
}

function UpdateRows({ updates }: { updates: Updates }) {
  const { beta } = useSettings();
  const s = useSyncExternalStore(updates.subscribe, updates.get);
  useEffect(() => { void updates.daily(beta); }, []);
  const text = { idle: '', checking: 'Checking…', current: 'Up to date', found: '', failed: s.note, asked: s.note }[s.step];
  return (
    <PanelSection title="Updates">
      {s.update && (
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => void updates.install()} description={s.note}>
            {`Update to ${s.update.version}${s.update.beta ? ' (Beta)' : ''}`}
          </ButtonItem>
        </PanelSectionRow>
      )}
      <PanelSectionRow>
        <ButtonItem layout="below" disabled={s.step === 'checking'} onClick={() => void updates.check(beta)} description={s.update ? undefined : text}>
          Check for updates
        </ButtonItem>
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField label="Beta updates" description="On gets early builds. Off waits for the next finished version." checked={beta}
          onChange={(on: boolean) => { settings.set({ beta: on }); void updates.check(on); }} />
      </PanelSectionRow>
    </PanelSection>
  );
}

/** One for each screen, so the other one's can be set too. Only one if the system doesn't tell which is in use. */
function TileSizes() {
  const now = useSettings();
  const external = useExternal();
  const row = (name: string, out: boolean) => (
    <PanelSectionRow key={name}>
      <ButtonItem layout="below" label={<div className="ga-of"><span>{name}</span>{out === external && <span>In use</span>}</div>} onClick={() => settings.nextTiles(out)}>
        {TILE_SIZES.find(([id]) => id === SettingsStore.tiles(now, out))![1]}
      </ButtonItem>
    </PanelSectionRow>
  );
  return external === null ? row('Tile size', false) : <>{row('Tile size, handheld', false)}{row('Tile size, external display', true)}</>;
}

function AccentRow() {
  const { accent } = useSettings();
  if (!Focusable) return null; // this version of Steam has none; the panel then says our screens are off
  return (
    <PanelSectionRow>
      <div className="ga-accent">
        <div>Accent colour<span>{ACCENTS.find((a) => a.id === accent)!.name}</span></div>
        <Focusable className="ga-swatches" flow-children="row" navEntryPreferPosition={PREFERRED_CHILD}>
          {ACCENTS.map(({ id, name, value, on }) => (
            <Press key={id} className={id === accent ? 'ga-swatch ga-picked' : 'ga-swatch'} name={id === accent ? `${name}, chosen` : name} label={name} colour={value}
              preferred={id === accent} onPress={() => settings.set({ accent: id })}>
              {id === accent && <svg viewBox="0 0 24 24" fill="none" stroke={on} strokeWidth="3" aria-hidden="true"><path d="M4 12.5l5 5 11-11" /></svg>}
            </Press>
          ))}
        </Focusable>
      </div>
    </PanelSectionRow>
  );
}

/** The Game Atlas panel in Quick Access. */
export function Panel({ screens, forYou, updates }: { screens: ScreenSwitch[]; forYou: Health; updates: Updates }) {
  useLive(played); // for the diagnostics
  const [, asked] = useState(0);
  useEffect(() => { void askDevice().then(() => asked(1)); }, []);
  const shared = useLive(wishlistShared);
  const lost = useSyncExternalStore(forYou.subscribe, () => forYou.reason);
  useSyncExternalStore(updates.subscribe, updates.get); // for the diagnostics
  useExternal(); // for the diagnostics
  const { motion, font, text, layout, square, hidden, accent } = useSettings();
  const styled = useRef<HTMLDivElement>(null);
  useStyle(styled);
  const version = `Game Atlas ${pkg.version}${(pkg as { beta?: boolean }).beta ? ' · Beta' : ''}`;
  // For us, not for the player: in Steam's console, when something changes.
  const logged = useRef('');
  useEffect(() => {
    const line = `bottom bar ${barFound()}; changed by other plugins: ${screens.map((s) => `${s.health.screen} ${s.status.others ?? 0}`).join(', ')}; update check: ${updates.report}; game menu: ${menuReport}; hide from Home: ${homeChoiceReport()}; non-Steam: ${nonSteamReport()}; news: ${newsReport()}; last session: ${sessionsReport()}; power: ${deviceReport()}; swipe: ${swipeReport()}; views: ${viewReport()}; store: ${shopReport()}; kept: ${artReport()}; downloads: ${downloadsReport()}; uninstall: ${uninstallReport}; logo: ${logoReport()}; screen: ${screenReport()}; colours: ${colourReport()}`;
    if (line !== logged.current) console.info('[Game Atlas]', logged.current = line);
  });
  if (!panelReady()) return <div style={{ padding: 16 }}>{version}<br />Steam's own screens are showing: this version of Steam draws panels in another way.</div>;
  return (
    <div ref={styled} className={font === 'bitcount' ? 'ga-panel ga-bitcount' : 'ga-panel'} style={accentStyle(accent)}>
      <PanelSection>
        {screens.map((s) => <Switch key={s.health.screen} screen={s} />)}
        {lost && <PanelSectionRow><div role="status" style={small}>For You is off until Steam restarts. {lost}</div></PanelSectionRow>}
        <PanelSectionRow>
          <ButtonItem layout="below" label="Home layout" onClick={() => settings.nextLayout()}>{LAYOUTS.find(([id]) => id === layout)![1]}</ButtonItem>
        </PanelSectionRow>
        <TileSizes />
        {layout === 'stage' && (
          <PanelSectionRow>
            <ToggleField label="Square artwork" description="For Stage Left. Tall posters are cut to fit" checked={square} onChange={(on: boolean) => settings.set({ square: on })} />
          </PanelSectionRow>
        )}
        <SidebarTabs />
        <HiddenGames />
        {shared === false && !lost && (
          <PanelSectionRow><div style={small}>For You can show what's on sale from your wishlist, but Steam shares none for your account. If yours isn't empty, set your Steam profile › Edit Profile › Privacy Settings › Game details to Public.</div></PanelSectionRow>
        )}
        {hidden.length > 0 && (
          <PanelSectionRow>
            <ButtonItem layout="below" label="Hidden suggestions" description="Shows all of them again" onClick={() => settings.set({ hidden: [] })}>{`${hidden.length} hidden`}</ButtonItem>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <ToggleField label="Backdrop motion" description="Off on battery" checked={motion} onChange={(on: boolean) => settings.set({ motion: on })} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" label="Text font" onClick={() => settings.set({ font: font === 'inter' ? 'bitcount' : 'inter' })}>{font === 'inter' ? 'Inter' : 'Bitcount'}</ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" label="Text size" onClick={() => settings.nextTextSize()}>{`${text}%`}</ButtonItem>
        </PanelSectionRow>
        <AccentRow />
      </PanelSection>
      <ScreenColour />
      <UpdateRows updates={updates} />
      <PanelSection title="About">
        <WhatsNew />
        <Privacy />
        <PanelSectionRow><div style={{ ...small, opacity: 0.7 }}>{version}</div></PanelSectionRow>
      </PanelSection>
    </div>
  );
}
