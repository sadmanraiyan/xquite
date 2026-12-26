import { Image, View } from 'react-native';

import { Text } from '@/ui';

const MARK = require('../assets/logo.png');

/** Two glossy capsules crossing to make the X. */
export function Logo({ tone = 'ink', size = 38 }: { tone?: 'ink' | 'white'; size?: number }) {
  return (
    <View accessible accessibilityRole="image" accessibilityLabel="XquitE" style={{ flexDirection: 'row', alignItems: 'center', gap: size * 0.3 }}>
      <Image source={MARK} style={{ width: size, height: size }} />
      <Text weight="heavy" size={size * 0.6} tone={tone} style={{ letterSpacing: -0.5 }}>
        XquitE
      </Text>
    </View>
  );
}
