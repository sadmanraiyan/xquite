import Ionicons from '@expo/vector-icons/Ionicons';
import { View } from 'react-native';

import { useDisplay } from '@/display';
import { Text } from '@/ui';

export type Side = { account: string; name: string; amount: string };

/** Two halves of one transfer, joined, and what they do to your spending. */
export function TransferMatch({ from, to }: { from: Side; to: Side }) {
  const { color } = useDisplay();
  return (
    <View style={{ gap: 14 }}>
      <View style={{ flexDirection: 'row', alignItems: 'stretch' }}>
        <Half side={from} />
        <View style={{ width: 36, marginHorizontal: -12, zIndex: 1, justifyContent: 'center' }}>
          <View
            aria-hidden
            style={{
              width: 36,
              height: 36,
              borderRadius: 18,
              borderWidth: 3,
              borderColor: color.paper,
              backgroundColor: color.fill,
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Ionicons aria-hidden name="link" size={17} color={color.white} />
          </View>
        </View>
        <Half side={to} second />
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', columnGap: 12, rowGap: 4 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <Ionicons aria-hidden name="checkmark-circle" size={20} color={color.green} />
          <Text size={15} weight="medium" tone="green">
            Matched transfer
          </Text>
        </View>
        <Text size={15} tone="muted">
          Impact on spending{' '}
          <Text size={18} weight="heavy">
            $0
          </Text>
        </Text>
      </View>
    </View>
  );
}

function Half({ side, second }: { side: Side; second?: boolean }) {
  const { color } = useDisplay();
  return (
    <View style={{ flex: 1, backgroundColor: color.page, borderRadius: 12, padding: 12, paddingLeft: second ? 20 : 12, paddingRight: second ? 12 : 20, gap: 2 }}>
      <Text size={14} tone="muted" numberOfLines={2}>
        {side.account}
      </Text>
      <Text size={15} weight="medium" numberOfLines={2} style={{ flexGrow: 1 }}>
        {side.name}
      </Text>
      <Text size={19} weight="heavy">
        {side.amount}
      </Text>
    </View>
  );
}
