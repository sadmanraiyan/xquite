import { Pressable, View } from 'react-native';

import { useDisplay } from '@/display';
import { categoryLabel, money, niceName } from '@/format';
import type { Txn } from '@/types';
import { CategoryTile, Text, Tile } from '@/ui';

export function explain(txn: Txn): string {
  const out = Number(txn.amount) < 0;
  if (txn.pair_account) return out ? `Moved to ${txn.pair_account}` : `Moved from ${txn.pair_account}`;
  if (txn.flow === 'moved') return 'Moved between your accounts';
  if (txn.flow === 'pending') return 'Waiting for your answer';
  if (txn.flow === 'income') return 'Income';
  if (txn.flow === 'refund') return `Refund, ${categoryLabel(txn.category).toLowerCase()}`;
  return categoryLabel(txn.category);
}

export function TxnTile({ txn, size }: { txn: Txn; size?: number }) {
  const { color, look } = useDisplay();
  if (txn.flow === 'moved') return <Tile {...look('other')} icon="swap-horizontal" size={size} />;
  if (txn.flow === 'pending') return <Tile icon="help" ink={color.red} tint={color.blush} size={size} />;
  if (txn.flow === 'income') return <Tile {...look('groceries')} icon="arrow-down" size={size} />;
  return <CategoryTile category={txn.category} size={size} />;
}

export function TxnRow({ txn, onPress, last }: { txn: Txn; onPress: () => void; last?: boolean }) {
  const { color } = useDisplay();
  const moved = txn.flow === 'moved';
  const plus = Number(txn.amount) > 0;
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={({ pressed }) => ({
        flexDirection: 'row',
        alignItems: 'center',
        gap: 14,
        paddingVertical: 12,
        borderBottomWidth: last ? 0 : 1,
        borderColor: color.line,
        opacity: pressed ? 0.6 : 1,
      })}
    >
      <TxnTile txn={txn} />
      <View style={{ flex: 1 }}>
        <Text weight="medium" tone={moved ? 'muted' : 'ink'} numberOfLines={1}>
          {niceName(txn.name)}
        </Text>
        <Text size={14} tone={txn.flow === 'pending' ? 'red' : 'muted'} numberOfLines={1}>
          {explain(txn)}
        </Text>
      </View>
      <View style={{ alignItems: 'flex-end', maxWidth: '42%' }}>
        <Text
          weight="heavy"
          tone={moved ? 'muted' : plus && txn.flow !== 'pending' ? 'green' : 'ink'}
          style={moved && { textDecorationLine: 'line-through' }}
        >
          {plus ? '+' : ''}
          {money(txn.amount, txn.currency)}
        </Text>
        <Text size={14} tone="muted" numberOfLines={1}>
          {txn.account_name}
        </Text>
      </View>
    </Pressable>
  );
}
