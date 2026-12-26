import { View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

// The fine looping lines printed on banknotes, drawn from a simple formula.
const SIZE = 400;
const PETALS = 9;

/** One loop. `middle` and `swing` set how wide the band of lines is. */
export function loop(shift: number, middle = 128, swing = 58): string {
  const points: string[] = [];
  for (let step = 0; step <= 360; step += 2) {
    const angle = (step * Math.PI) / 180;
    const radius = middle + swing * Math.cos(PETALS * angle + shift);
    const x = SIZE / 2 + radius * Math.cos(angle);
    const y = SIZE / 2 + radius * Math.sin(angle);
    points.push(`${x.toFixed(1)} ${y.toFixed(1)}`);
  }
  return `M${points.join('L')}Z`;
}

const LOOPS = Array.from({ length: 12 }, (_, i) => loop((i * Math.PI) / 6));

export function Engraving({ size, right, top }: { size: number; right: number; top: number }) {
  return (
    <View aria-hidden pointerEvents="none" style={{ position: 'absolute', right, top }}>
      <Svg width={size} height={size} viewBox={`0 0 ${SIZE} ${SIZE}`}>
        {LOOPS.map((path) => (
          <Path key={path.slice(0, 24)} d={path} fill="none" stroke="#FFFFFF" strokeOpacity={0.13} strokeWidth={1} />
        ))}
      </Svg>
    </View>
  );
}
