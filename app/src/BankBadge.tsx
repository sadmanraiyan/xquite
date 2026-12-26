import { Image, View } from 'react-native';

import { BANKS, BANK_LOGOS } from '@/banks';
import { useDisplay } from '@/display';
import type { IconName } from '@/theme';
import type { Bank, Kind } from '@/types';
import { Text, Tile } from '@/ui';

const KIND_ICONS: Record<Kind, IconName> = { chequing: 'wallet', savings: 'leaf', credit_card: 'card' };

/** The bank's name in a small tile, or its logo if one was added in banks.ts. */
export function BankBadge({ bank, kind = 'chequing', size = 48 }: { bank: Bank | null; kind?: Kind; size?: number }) {
  const { color, look } = useDisplay();
  if (!bank || bank === 'other') return <Tile {...look('other')} icon={KIND_ICONS[kind]} size={size} />;
  const logo = BANK_LOGOS[bank];
  const { short, name } = BANKS[bank];
  const letters = size * (short.length > 4 ? 0.25 : short.length > 3 ? 0.29 : 0.34);
  return (
    <View
      aria-hidden={!logo}
      style={{ width: size, height: size, borderRadius: size * 0.28, backgroundColor: color.ink, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}
    >
      {logo ? (
        <Image source={logo} accessibilityLabel={name} resizeMode="contain" style={{ width: size, height: size }} />
      ) : (
        <Text weight="heavy" tone="paper" allowFontScaling={false} style={{ fontSize: letters, lineHeight: letters * 1.3, letterSpacing: -0.2 }}>
          {short}
        </Text>
      )}
    </View>
  );
}
