import type Ionicons from '@expo/vector-icons/Ionicons';
import type { ComponentProps } from 'react';
import { Platform } from 'react-native';

export type IconName = ComponentProps<typeof Ionicons>['name'];

// Colours come from Canadian banknotes: blue five, purple ten, green twenty,
// red fifty and brown hundred.
const light = {
  ink: '#1F1633', // main text
  muted: '#635A78', // quieter text
  line: '#E3DEEE',
  control: '#8E84A3', // edges of inputs and switches
  page: '#F6F4FA',
  paper: '#FFFFFF', // cards
  soft: '#FAF7FD',
  tint: '#EEE8F6',
  ghost: '#EBE6F3', // shapes shown while loading
  purple: '#5B2A86', // purple words and icons
  green: '#1B7045',
  red: '#B3263A',
  blush: '#FBE9EB',
  bar: '#D9C8EC',
  // Solid shapes with white on top.
  fill: '#5B2A86',
  redFill: '#B3263A',
  note: '#5B2A86',
  white: '#FFFFFF',
  lilac: '#D9C8EC', // quieter text on the note
  action: '#D9C8EC', // the undo button
};

export type Palette = typeof light;

const dark: Palette = {
  ink: '#F2EDF9',
  muted: '#B5AAC8',
  line: '#372C4A',
  control: '#7F7296',
  page: '#130E1C',
  paper: '#1E162B',
  soft: '#261C36',
  tint: '#33274A',
  ghost: '#271E37',
  purple: '#C6A2EC',
  green: '#74D3A0',
  red: '#FF95A2',
  blush: '#3D1C26',
  bar: '#4B3A66',
  fill: '#7A45AD',
  redFill: '#BC2F44',
  note: '#4C2473',
  white: '#FFFFFF',
  lilac: '#DCCBF0',
  action: '#5B2A86',
};

// "Easier to read" swaps soft greys for strong ones and darkens the backdrop.
const clearLight: Palette = { ...light, muted: '#3D3452', line: '#8E84A3', control: '#4A4060', lilac: '#F3EBFB', bar: '#B79AD6' };
const clearDark: Palette = {
  ...dark,
  ink: '#FFFFFF',
  muted: '#E0D8EC',
  line: '#7F7296',
  control: '#C2B7D3',
  page: '#000000',
  paper: '#100B18',
  lilac: '#F3EBFB',
  bar: '#6E588F',
};

export function pickPalette(isDark: boolean, clear: boolean): Palette {
  if (isDark) return clear ? clearDark : dark;
  return clear ? clearLight : light;
}

type Shade = { ink: string; tint: string };
type Look = { icon: IconName; light: Shade; dark: Shade };

const CATEGORY_LOOK: Record<string, Look> = {
  groceries: { icon: 'basket', light: { ink: '#1B7045', tint: '#E1F1E8' }, dark: { ink: '#74D3A0', tint: '#17352A' } },
  eating_out: { icon: 'restaurant', light: { ink: '#B3263A', tint: '#FBE6E9' }, dark: { ink: '#FF95A2', tint: '#42202B' } },
  housing: { icon: 'home', light: { ink: '#5B2A86', tint: '#EDE4F6' }, dark: { ink: '#C6A2EC', tint: '#38284F' } },
  bills: { icon: 'flash', light: { ink: '#1D5C9E', tint: '#E2EDF8' }, dark: { ink: '#8FC0F5', tint: '#1D3049' } },
  transport: { icon: 'bus', light: { ink: '#85571C', tint: '#F5EBDC' }, dark: { ink: '#E6B975', tint: '#3B2C1C' } },
  shopping: { icon: 'bag-handle', light: { ink: '#A02B7C', tint: '#F8E4F1' }, dark: { ink: '#F19AD3', tint: '#40203A' } },
  subscriptions: { icon: 'repeat', light: { ink: '#4340AE', tint: '#E7E7F9' }, dark: { ink: '#ABA9FA', tint: '#2A2852' } },
  fun: { icon: 'game-controller', light: { ink: '#0F6B74', tint: '#DEF0F1' }, dark: { ink: '#74D2DC', tint: '#17353C' } },
  health: { icon: 'medkit', light: { ink: '#AD4710', tint: '#FBE8DC' }, dark: { ink: '#FFAA78', tint: '#422719' } },
  education: { icon: 'school', light: { ink: '#2C6A83', tint: '#E0EEF3' }, dark: { ink: '#8CCBE4', tint: '#1C3440' } },
  cash: { icon: 'cash', light: { ink: '#4D6A1E', tint: '#EBF2DE' }, dark: { ink: '#B4D47C', tint: '#2A351C' } },
  fees: { icon: 'receipt', light: { ink: '#7A4A55', tint: '#F3E8EB' }, dark: { ink: '#E0AEBA', tint: '#3A2830' } },
  other: { icon: 'pricetag', light: { ink: '#635A78', tint: '#ECE9F2' }, dark: { ink: '#B5AAC8', tint: '#30273F' } },
};

export function lookOf(category: string, isDark: boolean): Shade & { icon: IconName } {
  const look = CATEGORY_LOOK[category] ?? CATEGORY_LOOK.other;
  return { icon: look.icon, ...(isDark ? look.dark : look.light) };
}

export const font = {
  regular: 'HankenGrotesk_400Regular',
  medium: 'HankenGrotesk_600SemiBold',
  heavy: 'HankenGrotesk_800ExtraBold',
};

export const WIDE = 900; // from here up we show a sidebar instead of bottom tabs
export const TWO_COLUMNS = 1160;
export const isWeb = Platform.OS === 'web';
