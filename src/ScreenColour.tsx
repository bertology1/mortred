import { ButtonItem, PanelSection, PanelSectionRow, SliderField, ToggleField } from '@decky/ui';
import { colourFailed } from './colour';
import { useLive, useSettings } from './parts';
import { CONTRAST, SATURATION, settings, type ScreenColour as Colour } from './settings';

const words = { fontSize: 13, lineHeight: 1.4 };
const change = (to: Partial<Colour>) => settings.set({ colour: { ...settings.get().colour, ...to } });

/** `marks`: evenly spread, from the lowest to the highest. */
function Slider({ name, value, marks, onChange }: { name: string; value: number; marks: number[]; onChange(v: number): void }) {
  return (
    <PanelSectionRow>
      <SliderField label={name} value={value} min={marks[0]} max={marks[marks.length - 1]} step={5} showValue valueSuffix="%"
        notchCount={marks.length} notchTicksVisible notchLabels={marks.map((m, i) => ({ notchIndex: i, label: `${m}%`, value: m }))} onChange={onChange} />
    </PanelSectionRow>
  );
}

/** Of the whole screen, over a running game too. */
export function ScreenColour() {
  const { colour: { on, saturation, contrast } } = useSettings();
  const failed = useLive(colourFailed);
  if (!SliderField) return null; // this version of Steam has none
  return (
    <PanelSection title="Screen colour">
      <PanelSectionRow>
        <ToggleField label="Adjust screen colour" checked={on} onChange={(now: boolean) => change({ on: now })} />
      </PanelSectionRow>
      {on && (
        <>
          <Slider name="Saturation" value={saturation} marks={[SATURATION.min, 100, 150, SATURATION.max]} onChange={(v) => change({ saturation: v })} />
          <Slider name="Contrast" value={contrast} marks={[CONTRAST.min, 100, CONTRAST.max]} onChange={(v) => change({ contrast: v })} />
          <PanelSectionRow>
            <ButtonItem layout="below" onClick={() => change({ saturation: 100, contrast: 100 })}>Reset to 100%</ButtonItem>
          </PanelSectionRow>
        </>
      )}
      {failed && <PanelSectionRow><div role="status" style={words}>{on ? "SteamOS didn't take the colours. Game Atlas keeps trying." : "SteamOS didn't bring back the normal colours. Restart the device to get them back."}</div></PanelSectionRow>}
      <PanelSectionRow><div className="ga-words" style={words}>Changes the whole screen, games included, on top of Steam's own display colours. HDR games aren't affected. Steam's colour filter, in Accessibility, may replace it.</div></PanelSectionRow>
    </PanelSection>
  );
}
