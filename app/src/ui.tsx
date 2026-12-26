import Ionicons from '@expo/vector-icons/Ionicons';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { ComponentProps, PropsWithChildren, ReactNode } from 'react';
import {
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text as NativeText,
  TextInput,
  View,
  useWindowDimensions,
} from 'react-native';
import type { StyleProp, ViewStyle } from 'react-native';

import { useDisplay } from '@/display';
import { WIDE, font } from '@/theme';
import type { IconName, Palette } from '@/theme';

// ---------- words ----------

type TextProps = ComponentProps<typeof NativeText> & {
  size?: number;
  weight?: keyof typeof font;
  tone?: keyof Palette;
};

export function Text({ size: base = 16, weight = 'regular', tone = 'ink', style, ...rest }: TextProps) {
  const { color, scale } = useDisplay();
  // Headlines are big enough already, so only reading sizes grow.
  const size = base > 24 ? base : base * scale;
  return (
    <NativeText
      style={[
        {
          fontFamily: font[weight],
          fontSize: size,
          lineHeight: Math.round(size * (size > 24 ? 1.12 : 1.4)),
          color: color[tone],
          fontVariant: ['tabular-nums'],
        },
        style,
      ]}
      {...rest}
    />
  );
}

export function Heading({ children, size = 30, tone }: PropsWithChildren<{ size?: number; tone?: TextProps['tone'] }>) {
  return (
    <Text accessibilityRole="header" weight="heavy" size={size} tone={tone} style={{ letterSpacing: -size / 50 }}>
      {children}
    </Text>
  );
}

// ---------- layout ----------

export function Screen({ children, width = 720 }: PropsWithChildren<{ width?: number }>) {
  const { color } = useDisplay();
  const wide = useWindowDimensions().width >= WIDE;
  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: color.page }}
      contentContainerStyle={{
        paddingHorizontal: wide ? 40 : 16,
        paddingTop: wide ? 36 : 16,
        paddingBottom: 96,
        alignItems: 'center',
      }}
      keyboardShouldPersistTaps="handled"
    >
      <View style={{ width: '100%', maxWidth: width, gap: wide ? 24 : 18 }}>{children}</View>
    </ScrollView>
  );
}

export function Panel({ title, action, children, style }: PropsWithChildren<{ title?: string; action?: ReactNode; style?: StyleProp<ViewStyle> }>) {
  const styles = useStyles();
  return (
    <View style={[styles.panel, style]}>
      {title ? (
        <View style={styles.panelTop}>
          <Heading size={19}>{title}</Heading>
          {action}
        </View>
      ) : null}
      {children}
    </View>
  );
}

/** A coloured square with an icon, so rows can be scanned without reading. */
export function Tile({ icon, ink, tint, size = 40 }: { icon: IconName; ink: string; tint: string; size?: number }) {
  return (
    <View
      aria-hidden
      style={{ width: size, height: size, borderRadius: size * 0.28, backgroundColor: tint, alignItems: 'center', justifyContent: 'center' }}
    >
      <Ionicons aria-hidden name={icon} size={size * 0.5} color={ink} />
    </View>
  );
}

export function CategoryTile({ category, size }: { category: string; size?: number }) {
  const { look } = useDisplay();
  return <Tile {...look(category)} size={size} />;
}

// ---------- controls ----------

type ButtonProps = {
  label: string;
  onPress: () => void;
  look?: 'solid' | 'line' | 'plain' | 'danger';
  icon?: IconName;
  busy?: boolean;
  disabled?: boolean;
  small?: boolean;
  style?: StyleProp<ViewStyle>;
};

export function Button({ label, onPress, look = 'solid', icon, busy, disabled, small, style }: ButtonProps) {
  const { color } = useDisplay();
  const styles = useStyles();
  const off = busy || disabled;
  // Greyed out means "not yet", so it can't be mistaken for a faded button.
  const greyed = !!disabled && !busy && look !== 'plain';
  const words = greyed ? color.muted : { solid: color.white, line: color.ink, plain: color.purple, danger: color.white }[look];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off, busy: !!busy }}
      disabled={off}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        small && { minHeight: 40, paddingHorizontal: 14 },
        look === 'solid' && { backgroundColor: color.fill },
        look === 'danger' && { backgroundColor: color.redFill },
        look === 'line' && { borderColor: color.line, backgroundColor: color.paper },
        look === 'plain' && { paddingHorizontal: 6 },
        greyed && { backgroundColor: color.ghost, borderColor: 'transparent' },
        off && !greyed && { opacity: 0.6 },
        pressed && { opacity: 0.75 },
        style,
      ]}
    >
      {icon ? <Ionicons aria-hidden name={icon} size={18} color={words} /> : null}
      <Text weight="medium" size={small ? 15 : 16} style={{ color: words }}>
        {busy ? 'One moment' : label}
      </Text>
    </Pressable>
  );
}

export function IconButton({ icon, label, onPress, disabled, tone = 'ink' }: { icon: IconName; label: string; onPress: () => void; disabled?: boolean; tone?: keyof Palette }) {
  const { color } = useDisplay();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [styles.iconButton, disabled && { opacity: 0.35 }, pressed && { backgroundColor: color.tint }]}
    >
      <Ionicons aria-hidden name={icon} size={20} color={color[tone]} />
    </Pressable>
  );
}

/** A big tappable answer: icon, title, and a line explaining it. */
export function Option({ icon, title, note, onPress, disabled, strong }: { icon: IconName; title: string; note?: string; onPress: () => void; disabled?: boolean; strong?: boolean }) {
  const { color } = useDisplay();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.option,
        strong && { borderColor: color.purple, backgroundColor: color.soft },
        pressed && { backgroundColor: color.tint },
        disabled && { opacity: 0.5 },
      ]}
    >
      <Tile icon={icon} ink={strong ? color.white : color.purple} tint={strong ? color.fill : color.tint} size={42} />
      <View style={{ flex: 1 }}>
        <Text weight="medium">{title}</Text>
        {note ? (
          <Text size={14} tone="muted">
            {note}
          </Text>
        ) : null}
      </View>
      <Ionicons aria-hidden name="chevron-forward" size={18} color={color.muted} />
    </Pressable>
  );
}

export function Field({ label, hint, icon, ...input }: ComponentProps<typeof TextInput> & { label: string; hint?: string; icon?: IconName }) {
  const { color } = useDisplay();
  const styles = useStyles();
  return (
    <View style={{ gap: 6 }}>
      {icon ? null : <Text weight="medium">{label}</Text>}
      <View style={styles.inputBox}>
        {icon ? <Ionicons aria-hidden name={icon} size={20} color={color.muted} style={{ marginLeft: 14 }} /> : null}
        <TextInput accessibilityLabel={label} placeholderTextColor={color.muted} style={styles.input} {...input} />
      </View>
      {hint ? (
        <Text size={14} tone="muted">
          {hint}
        </Text>
      ) : null}
    </View>
  );
}

export function Choices<T extends string>({
  label,
  options,
  value,
  onChange,
  scroll,
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T | null;
  onChange: (value: T) => void;
  scroll?: boolean;
}) {
  const { color } = useDisplay();
  const styles = useStyles();
  const chips = options.map((option) => {
    const on = option.value === value;
    return (
      <Pressable
        key={option.value}
        accessibilityRole="radio"
        accessibilityState={{ checked: on }}
        aria-checked={on}
        onPress={() => onChange(option.value)}
        style={[styles.chip, on && { backgroundColor: color.ink, borderColor: color.ink }]}
      >
        <Text size={15} weight="medium" tone={on ? 'paper' : 'ink'}>
          {option.label}
        </Text>
      </Pressable>
    );
  });
  if (!scroll)
    return (
      <View accessibilityRole="radiogroup" accessibilityLabel={label} style={styles.wrap}>
        {chips}
      </View>
    );
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      accessibilityRole="radiogroup"
      accessibilityLabel={label}
      style={{ flexGrow: 0 }}
      contentContainerStyle={{ gap: 8 }}
    >
      {chips}
    </ScrollView>
  );
}

export function Toggle({ label, note, value, onChange }: { label: string; note?: string; value: boolean; onChange: (on: boolean) => void }) {
  const { color } = useDisplay();
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <View style={{ flex: 1, gap: 2 }}>
        <Text size={15} weight={note ? 'medium' : 'regular'}>
          {label}
        </Text>
        {note ? (
          <Text size={14} tone="muted">
            {note}
          </Text>
        ) : null}
      </View>
      <Switch
        accessibilityLabel={label}
        value={value}
        onValueChange={onChange}
        trackColor={{ true: color.fill, false: color.control }}
        thumbColor={color.white}
        {...{ activeThumbColor: color.white }}
      />
    </View>
  );
}

// ---------- messages ----------

export function Problem({ text, onRetry }: { text: string | null; onRetry?: () => void }) {
  const { color } = useDisplay();
  const styles = useStyles();
  if (!text) return null;
  return (
    <View accessibilityRole="alert" style={styles.problem}>
      <Ionicons aria-hidden name="alert-circle" size={20} color={color.red} style={{ marginTop: 1 }} />
      <View style={{ flex: 1, gap: 4, alignItems: 'flex-start' }}>
        <Text size={15}>{text}</Text>
        {onRetry ? <Button small look="plain" label="Try again" onPress={onRetry} /> : null}
      </View>
    </View>
  );
}

/** Grey shapes in the place of what is about to load. */
export function Loading({ heights = [220, 120, 260] }: { heights?: number[] }) {
  const { color } = useDisplay();
  return (
    <View accessibilityLabel="Loading" style={{ gap: 18 }}>
      {heights.map((height, i) => (
        <View key={i} style={{ height, borderRadius: 16, backgroundColor: color.ghost }} />
      ))}
    </View>
  );
}

export function Empty({ icon, title, children }: PropsWithChildren<{ icon: IconName; title: string }>) {
  const { color } = useDisplay();
  return (
    <Panel style={{ alignItems: 'center', paddingVertical: 44, gap: 14 }}>
      <Tile icon={icon} ink={color.purple} tint={color.tint} size={64} />
      <Text size={21} weight="heavy" style={{ textAlign: 'center' }}>
        {title}
      </Text>
      {children}
    </Panel>
  );
}

// ---------- sheet ----------

export function Sheet({ title, onClose, children }: PropsWithChildren<{ title: string; onClose: () => void }>) {
  const styles = useStyles();
  const wide = useWindowDimensions().width >= WIDE;
  return (
    <Modal transparent visible animationType="fade" onRequestClose={onClose}>
      <View style={{ flex: 1, justifyContent: wide ? 'center' : 'flex-end', alignItems: 'center' }}>
        <Pressable
          accessibilityLabel="Close"
          onPress={onClose}
          style={{ position: 'absolute', top: 0, bottom: 0, left: 0, right: 0, backgroundColor: 'rgba(10,6,18,0.6)' }}
        />
        <View
          accessibilityViewIsModal
          style={[styles.sheet, wide ? { borderRadius: 20 } : { borderTopLeftRadius: 22, borderTopRightRadius: 22 }]}
        >
          <View style={[styles.panelTop, { padding: 20, paddingBottom: 8 }]}>
            <Heading size={20}>{title}</Heading>
            <IconButton icon="close" label="Close" onPress={onClose} />
          </View>
          <ScrollView contentContainerStyle={{ padding: 20, paddingTop: 8, paddingBottom: 36, gap: 20 }} keyboardShouldPersistTaps="handled">
            {children}
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

/** Asks once more before something that can't be undone. */
export function ConfirmSheet({ title, body, confirm, onConfirm, onClose }: { title: string; body: string; confirm: string; onConfirm: () => Promise<unknown>; onClose: () => void }) {
  const styles = useStyles();
  const { run, busy, error } = useAction();
  return (
    <Sheet title={title} onClose={onClose}>
      <Text tone="muted">{body}</Text>
      <Problem text={error} />
      <View style={styles.wrap}>
        <Button
          look="danger"
          label={confirm}
          busy={busy}
          onPress={() =>
            run(async () => {
              await onConfirm();
              onClose();
            })
          }
        />
        <Button look="line" label="Cancel" onPress={onClose} />
      </View>
    </Sheet>
  );
}

// ---------- toast ----------

type Toast = { message: string; undo?: () => Promise<unknown> };
const ToastContext = createContext<(toast: Toast) => void>(() => {});
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: PropsWithChildren) {
  const styles = useStyles();
  const wide = useWindowDimensions().width >= WIDE;
  const [toast, setToast] = useState<Toast | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const show = useCallback((next: Toast) => {
    if (timer.current) clearTimeout(timer.current);
    setToast(next);
    timer.current = setTimeout(() => setToast(null), next.undo ? 9000 : 4000);
  }, []);
  useEffect(() => () => void (timer.current && clearTimeout(timer.current)), []);

  async function undo() {
    const work = toast?.undo;
    setToast(null);
    try {
      await work?.();
    } catch (problem) {
      show({ message: problem instanceof Error ? problem.message : "Couldn't undo that. Try again." });
    }
  }

  return (
    <ToastContext.Provider value={useMemo(() => show, [show])}>
      {children}
      {toast ? (
        <View pointerEvents="box-none" style={[styles.toastPlace, { bottom: wide ? 28 : 84 }]}>
          <View accessibilityRole="alert" accessibilityLiveRegion="polite" style={styles.toast}>
            <Text size={15} tone="paper" style={{ flexShrink: 1 }}>
              {toast.message}
            </Text>
            {toast.undo ? (
              <Pressable accessibilityRole="button" onPress={undo} style={{ padding: 8 }}>
                <Text size={15} weight="heavy" tone="action">
                  Undo
                </Text>
              </Pressable>
            ) : null}
          </View>
        </View>
      ) : null}
    </ToastContext.Provider>
  );
}

/** Runs something, and keeps track of whether it is busy or failed. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function run(work: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'Something went wrong. Try again.');
    } finally {
      setBusy(false);
    }
  }
  return { run, busy, error };
}

const makeStyles = (color: Palette) => StyleSheet.create({
  panel: { backgroundColor: color.paper, borderRadius: 16, borderWidth: 1, borderColor: color.line, padding: 18 },
  panelTop: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12, marginBottom: 6 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' },
  button: {
    minHeight: 48,
    paddingHorizontal: 18,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: 'transparent',
  },
  iconButton: { width: 42, height: 42, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    padding: 14,
    borderRadius: 14,
    borderWidth: 1.5,
    borderColor: color.line,
    backgroundColor: color.paper,
  },
  chip: {
    minHeight: 40,
    paddingHorizontal: 16,
    justifyContent: 'center',
    borderRadius: 20,
    borderWidth: 1,
    borderColor: color.line,
    backgroundColor: color.paper,
  },
  inputBox: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: color.control,
    borderRadius: 12,
    backgroundColor: color.paper,
  },
  input: { flex: 1, minWidth: 0, minHeight: 48, paddingHorizontal: 14, borderRadius: 12, fontFamily: font.regular, fontSize: 16, color: color.ink },
  problem: { flexDirection: 'row', gap: 10, backgroundColor: color.blush, borderRadius: 12, padding: 14 },
  sheet: { width: '100%', maxWidth: 520, maxHeight: '90%', backgroundColor: color.paper, overflow: 'hidden' },
  toastPlace: { position: 'absolute', left: 16, right: 16, alignItems: 'center' },
  toast: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    maxWidth: 520,
    backgroundColor: color.ink,
    borderRadius: 14,
    paddingVertical: 10,
    paddingHorizontal: 18,
    minHeight: 52,
  },
});

const made = new Map<Palette, ReturnType<typeof makeStyles>>();

/** The shared styles in the current colours, built once per palette. */
export function useStyles() {
  const { color } = useDisplay();
  let styles = made.get(color);
  if (!styles) made.set(color, (styles = makeStyles(color)));
  return styles;
}
