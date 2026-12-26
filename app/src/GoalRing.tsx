import Ionicons from '@expo/vector-icons/Ionicons';
import { useId } from 'react';
import { View } from 'react-native';
import Svg, { ClipPath, Defs, G, Path } from 'react-native-svg';

import { loop } from '@/Engraving';
import { useDisplay } from '@/display';
import { Text } from '@/ui';

const LOOPS = Array.from({ length: 6 }, (_, i) => loop((i * Math.PI) / 3, 158, 34));

/** A slice of the circle, clockwise from the top. */
function slice(share: number): string {
  if (share >= 1) return 'M0 0H400V400H0Z';
  const angle = share * 2 * Math.PI;
  const x = 200 + 300 * Math.sin(angle);
  const y = 200 - 300 * Math.cos(angle);
  return `M200 200V-100A300 300 0 ${share > 0.5 ? 1 : 0} 1 ${x} ${y}Z`;
}

/** The engraving from the note, inked in as far as you've saved. */
export function GoalRing({ saved, target, label, size = 132 }: { saved: number; target: number; label: string; size?: number }) {
  const { color } = useDisplay();
  const id = `slice${useId().replace(/\W/g, '')}`;
  const share = Math.min(Math.max(saved / target, 0), 1);
  const done = share >= 1;
  const percent = done ? 100 : Math.floor(share * 100); // 99.6% isn't there yet
  const ink = done ? color.green : color.purple;
  const small = size < 90;
  const lines = (stroke: string, width: number) =>
    LOOPS.map((path, i) => <Path key={i} d={path} fill="none" stroke={stroke} strokeWidth={width} />);
  return (
    <View
      accessible
      role="progressbar"
      accessibilityLabel={`${label}, ${percent}% saved`}
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
      style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}
    >
      <Svg width={size} height={size} viewBox="0 0 400 400" style={{ position: 'absolute' }}>
        <Defs>
          <ClipPath id={id}>
            <Path d={slice(share)} />
          </ClipPath>
        </Defs>
        {lines(color.bar, small ? 6 : 3)}
        {share > 0 ? <G clipPath={`url(#${id})`}>{lines(ink, small ? 13 : 8)}</G> : null}
      </Svg>
      {done ? (
        <Ionicons aria-hidden name="checkmark" size={size * 0.3} color={ink} />
      ) : (
        <Text weight="heavy" allowFontScaling={false} style={{ fontSize: size * (small ? 0.22 : 0.2), lineHeight: size * 0.28 }}>
          {percent}%
        </Text>
      )}
    </View>
  );
}
