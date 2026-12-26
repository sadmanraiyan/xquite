import Ionicons from '@expo/vector-icons/Ionicons';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { TransferMatch } from '@/TransferMatch';
import { TxnTile, explain } from '@/TxnRow';
import { useDisplay } from '@/display';
import { categoryLabel, dayLabel, money, niceName, shortDay } from '@/format';
import { useLoad, useSession } from '@/session';
import type { Match, Txn } from '@/types';
import { Button, Loading, Option, Problem, Sheet, Text, Toggle, useAction, useToast } from '@/ui';

export function TxnDetails({ txn, onClose }: { txn: Txn; onClose: () => void }) {
  const { color, look } = useDisplay();
  const { change } = useSession();
  const toast = useToast();
  const { data: categories } = useLoad<string[]>('/categories');
  const [category, setCategory] = useState(txn.category);
  const [similar, setSimilar] = useState(false);
  const { run, busy, error } = useAction();
  const spending = txn.flow === 'spending' || txn.flow === 'refund';
  const out = Number(txn.amount) < 0;
  const name = niceName(txn.name);
  const pair = out ? { outflow_id: txn.id, inflow_id: txn.pair_id } : { outflow_id: txn.pair_id, inflow_id: txn.id };

  const save = (message: string, work: () => Promise<unknown>, undo?: () => Promise<unknown>) =>
    run(async () => {
      await work();
      onClose();
      toast({ message, undo });
    });
  const setAnswer = (treat_as: Txn['treat_as']) =>
    change(`/transactions/${txn.id}/answer`, { method: 'PUT', json: { treat_as } });
  const answer = (treat_as: Txn['treat_as'], message: string) =>
    save(message, () => setAnswer(treat_as), () => setAnswer(txn.treat_as));

  return (
    <Sheet title="Transaction" onClose={onClose}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16 }}>
        <TxnTile txn={txn} size={56} />
        <View style={{ flex: 1 }}>
          <Text size={19} weight="medium">
            {name}
          </Text>
          <Text tone="muted">{dayLabel(txn.posted_on)}</Text>
        </View>
        <Text size={24} weight="heavy">
          {money(txn.amount, txn.currency)}
        </Text>
      </View>

      {txn.pair_id ? (
        <WhyMatched id={txn.id} />
      ) : (
        <Text tone="muted">
          {explain(txn)}, {txn.account_name}
        </Text>
      )}

      {spending && categories ? (
        <View style={{ gap: 14 }}>
          <View accessibilityRole="radiogroup" accessibilityLabel="Category" style={{ flexDirection: 'row', flexWrap: 'wrap', margin: -4 }}>
            {categories.map((value) => {
              const on = value === category;
              const shade = look(value);
              return (
                <View key={value} style={{ width: '33.33%', padding: 4 }}>
                  <Pressable
                    accessibilityRole="radio"
                    accessibilityState={{ checked: on }}
                    aria-checked={on}
                    onPress={() => setCategory(value)}
                    style={{
                      alignItems: 'center',
                      gap: 5,
                      paddingVertical: 11,
                      borderRadius: 12,
                      borderWidth: 1.5,
                      borderColor: on ? shade.ink : 'transparent',
                      backgroundColor: on ? shade.tint : color.page,
                    }}
                  >
                    <Ionicons aria-hidden name={shade.icon} size={21} color={shade.ink} />
                    <Text size={14} weight={on ? 'medium' : 'regular'} numberOfLines={1}>
                      {categoryLabel(value)}
                    </Text>
                  </Pressable>
                </View>
              );
            })}
          </View>
          <Toggle label={`Do this for every ${niceName(txn.merchant)}`} value={similar} onChange={setSimilar} />
          <Button
            label="Save category"
            busy={busy}
            disabled={category === txn.category && !similar}
            onPress={() =>
              save(`${name} is now ${categoryLabel(category).toLowerCase()}.`, () =>
                change(`/transactions/${txn.id}/category`, { method: 'PATCH', json: { category, apply_to_similar: similar } }),
              )
            }
          />
        </View>
      ) : null}

      <View style={{ gap: 10 }}>
        {txn.pair_id ? (
          <Option
            icon="git-compare-outline"
            title="This isn’t a transfer"
            note="Split them up and ask me about each one"
            disabled={busy}
            onPress={() =>
              save(
                'Transfer split up.',
                () => change('/transfers/undo', { method: 'POST', json: pair }),
                () => change('/transfers/confirm', { method: 'POST', json: pair }),
              )
            }
          />
        ) : null}
        {!txn.pair_id && txn.flow !== 'moved' ? (
          <Option
            icon="swap-horizontal"
            title="I only moved this money"
            note="Leave it out of my totals"
            disabled={busy}
            onPress={() => answer('moved', `${name} left out of your totals.`)}
          />
        ) : null}
        {!txn.pair_id && (txn.flow === 'moved' || txn.flow === 'pending') ? (
          <Option
            icon={out ? 'bag-handle-outline' : 'arrow-down'}
            title={out ? 'I spent this' : 'This is new money'}
            note={out ? 'Count it as spending' : 'Count it as income'}
            disabled={busy}
            onPress={() => answer('counted', `${name} counted as ${out ? 'spending' : 'income'}.`)}
          />
        ) : null}
        {txn.treat_as ? (
          <Button look="plain" label="Clear my answer" busy={busy} onPress={() => answer(null, 'Answer cleared.')} />
        ) : null}
      </View>
      <Problem text={error} />
    </Sheet>
  );
}

/** The evidence for a match, in words. */
function WhyMatched({ id }: { id: number }) {
  const { color } = useDisplay();
  const { data, error } = useLoad<Match>(`/transactions/${id}/match`);
  if (!data) return error ? <Problem text={error} /> : <Loading heights={[190]} />;
  const { outflow: out, inflow: into, days_apart: days, reason } = data;
  const side = (txn: Txn) => ({
    account: txn.account_name,
    name: niceName(txn.name),
    amount: `${Number(txn.amount) > 0 ? '+' : ''}${money(txn.amount, txn.currency)}`,
  });
  const why = {
    you: 'You told us these are the same money',
    wording: 'Both names read like a transfer or payment',
    route: 'It’s the same as a transfer you confirmed before',
  }[reason];
  const facts = [
    `The amounts are equal: ${money(into.amount, into.currency)} out and in`,
    days === 0
      ? `Both are on ${shortDay(out.posted_on)}`
      : `${shortDay(out.posted_on)} and ${shortDay(into.posted_on)} are ${days === 1 ? '1 day' : `${days} days`} apart`,
    'Both accounts are yours',
    why,
  ];
  return (
    <View style={{ gap: 16 }}>
      <TransferMatch from={side(out)} to={side(into)} />
      <View style={{ backgroundColor: color.page, borderRadius: 14, padding: 16, gap: 8 }}>
        <Text weight="medium">Why these match</Text>
        {facts.map((fact) => (
          <View key={fact} style={{ flexDirection: 'row', gap: 10 }}>
            <Ionicons aria-hidden name="checkmark" size={18} color={color.green} style={{ marginTop: 2 }} />
            <Text size={15} style={{ flex: 1 }}>
              {fact}
            </Text>
          </View>
        ))}
      </View>
    </View>
  );
}
