import { useDisplay } from '@/display';
import type { Mode } from '@/display';
import { Button, Choices, IconButton, Panel, Text, Toggle } from '@/ui';

const MODES: { value: Mode; label: string }[] = [
  { value: 'auto', label: 'Match my device' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
];

export function DisplaySettings() {
  const { mode, clear, save } = useDisplay();
  return (
    <Panel title="Display and accessibility" style={{ gap: 14 }}>
      <Choices label="Light or dark" options={MODES} value={mode} onChange={(next) => save({ mode: next })} />
      <Toggle label="Easier to read" value={clear} onChange={(on) => save({ clear: on })} />
      <Text size={14} tone="muted">
        Bigger text, stronger contrast and clearer edges. Works in light and dark.
      </Text>
    </Panel>
  );
}

/** One tap between light and dark. */
export function DarkSwitch({ tone }: { tone?: 'ink' | 'white' }) {
  const { isDark, save } = useDisplay();
  return (
    <IconButton
      tone={tone}
      icon={isDark ? 'sunny' : 'moon'}
      label={isDark ? 'Use light mode' : 'Use dark mode'}
      onPress={() => save({ mode: isDark ? 'light' : 'dark' })}
    />
  );
}

/** The same switch with words, for the sidebar. */
export function DarkSwitchRow() {
  const { isDark, save } = useDisplay();
  return (
    <Button
      small
      look="plain"
      icon={isDark ? 'sunny' : 'moon'}
      label={isDark ? 'Use light mode' : 'Use dark mode'}
      onPress={() => save({ mode: isDark ? 'light' : 'dark' })}
      style={{ justifyContent: 'flex-start', paddingHorizontal: 12 }}
    />
  );
}
