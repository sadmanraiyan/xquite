import { useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { useDisplay } from '@/display';
import { categoryLabel, dayLabel, money, niceName, shortDay } from '@/format';
import { useQuestions } from '@/questions';
import { useLoad, useSession } from '@/session';
import type { IconName } from '@/theme';
import type { ReviewItem, Rule, Txn } from '@/types';
import { Button, ConfirmSheet, Empty, Heading, IconButton, Loading, Option, Panel, Problem, Screen, Text, Toggle, useAction, useToast } from '@/ui';

const ACCOUNT_ICONS: { word: string; icon: IconName }[] = [
  { word: 'card', icon: 'card' },
  { word: 'visa', icon: 'card' },
  { word: 'saving', icon: 'leaf' },
];
const accountIcon = (name: string): IconName =>
  ACCOUNT_ICONS.find((item) => name.toLowerCase().includes(item.word))?.icon ?? 'wallet';

export default function Review() {
  const router = useRouter();
  const { questions, error, retry } = useQuestions();
  const [skipped, setSkipped] = useState(0);
  const groups = questions ?? [];
  const spot = groups.length ? skipped % groups.length : 0;
  const current = groups[spot];

  return (
    <Screen width={600}>
      <View style={{ gap: 6 }}>
        <Heading>Review</Heading>
        {current ? (
          <Text tone="muted">
            {groups.length === 1 ? 'Last one.' : `${groups.length} questions left.`} Until you answer, these stay out of your totals.
          </Text>
        ) : null}
      </View>
      <Problem text={error} onRetry={retry} />
      {!questions && !error ? <Loading heights={[420]} /> : null}
      {questions && !current ? (
        <Empty icon="checkmark" title="All done. Every dollar is counted once.">
          <Text tone="muted" style={{ textAlign: 'center' }}>
            New questions show up here when you add statements.
          </Text>
          <Button label="See your overview" onPress={() => router.navigate('/overview')} />
        </Empty>
      ) : null}
      {current ? <Question key={current[0].transaction.id} items={current} /> : null}
      {groups.length > 1 ? <Button look="plain" label="Skip for now" onPress={() => setSkipped(spot + 1)} /> : null}
      <SavedAnswers />
    </Screen>
  );
}

const ruleText = (rule: Rule) =>
  [
    rule.treat_as && (rule.treat_as === 'moved' ? 'Left out of your totals' : 'Counted, never asked about'),
    rule.category && `Filed under ${categoryLabel(rule.category).toLowerCase()}`,
  ]
    .filter(Boolean)
    .join('. ');

/** Every answer that is being reused, so none of them work in secret. */
function SavedAnswers() {
  const { color } = useDisplay();
  const { change } = useSession();
  const { data } = useLoad<Rule[]>('/rules');
  const [removing, setRemoving] = useState<Rule | null>(null);
  if (!data?.length) return null;
  return (
    <Panel title="Answers you saved">
      <Text size={15} tone="muted" style={{ marginBottom: 6 }}>
        Used for every transaction with exactly this name.
      </Text>
      {data.map((rule, i) => (
        <View
          key={rule.id}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8, borderTopWidth: i ? 1 : 0, borderColor: color.line }}
        >
          <View style={{ flex: 1 }}>
            <Text weight="medium">{niceName(rule.merchant)}</Text>
            <Text size={14} tone="muted">
              {ruleText(rule)}
            </Text>
          </View>
          <IconButton icon="close" label={`Remove saved answer for ${niceName(rule.merchant)}`} onPress={() => setRemoving(rule)} />
        </View>
      ))}
      {removing ? (
        <ConfirmSheet
          title="Stop reusing this answer?"
          body={`We’ll work out ${niceName(removing.merchant)} again, and ask if we’re not sure. The ones you answered yourself keep their answer.`}
          confirm="Stop reusing it"
          onConfirm={() => change(`/rules/${removing.id}`, { method: 'DELETE' })}
          onClose={() => setRemoving(null)}
        />
      ) : null}
    </Panel>
  );
}

function Question({ items }: { items: ReviewItem[] }) {
  const { color } = useDisplay();
  const { change } = useSession();
  const toast = useToast();
  const [{ transaction: txn, candidates, remember }] = items;
  const [all, setAll] = useState(remember);
  const { run, busy, error } = useAction();
  const out = Number(txn.amount) < 0;
  const name = niceName(txn.name);
  const many = items.length > 1;
  const sameAmount = items.every((item) => item.transaction.amount === txn.amount);

  const answer = (treat_as: 'counted' | 'moved', message: string) =>
    run(async () => {
      const path = `/transactions/${txn.id}/answer`;
      await change(path, { method: 'PUT', json: { treat_as, apply_to_similar: all } });
      toast({ message, undo: () => change(path, { method: 'PUT', json: { treat_as: null } }) });
    });
  const pair = (other: Txn) =>
    run(async () => {
      const json = { outflow_id: txn.id, inflow_id: other.id };
      await change('/transfers/confirm', { method: 'POST', json });
      toast({
        message: `Matched with ${other.account_name}.`,
        undo: () => change('/transfers/undo', { method: 'POST', json }),
      });
    });

  return (
    <Panel style={{ padding: 22, gap: 20 }}>
      <View style={{ alignItems: 'center', gap: 4, paddingVertical: 10 }}>
        <Text weight="medium" tone="muted">
          {name}
        </Text>
        <Text size={46} weight="heavy" style={{ letterSpacing: -1.5 }}>
          {out ? '' : '+'}
          {money(txn.amount, txn.currency)}
        </Text>
        <Text tone="muted" style={{ textAlign: 'center' }}>
          {many
            ? `${items.length} times${sameAmount ? '' : ', amounts vary'}, latest ${shortDay(txn.posted_on)}`
            : `${dayLabel(txn.posted_on)}, ${out ? 'from' : 'into'} ${txn.account_name}`}
        </Text>
      </View>

      {many ? (
        <View style={{ backgroundColor: color.page, borderRadius: 12, paddingHorizontal: 14, paddingVertical: 8 }}>
          {items.slice(0, 6).map(({ transaction: one }) => (
            <View key={one.id} style={{ flexDirection: 'row', gap: 10, paddingVertical: 5 }}>
              <Text size={15} style={{ width: 62 }}>
                {shortDay(one.posted_on)}
              </Text>
              <Text size={15} tone="muted" numberOfLines={1} style={{ flex: 1 }}>
                {one.account_name}
              </Text>
              <Text size={15} weight="medium">
                {money(one.amount, one.currency)}
              </Text>
            </View>
          ))}
          {items.length > 6 ? (
            <Text size={14} tone="muted" style={{ paddingVertical: 5 }}>
              {`and ${items.length - 6} more`}
            </Text>
          ) : null}
        </View>
      ) : null}

      <Heading size={21}>{out ? 'Where did this money go?' : 'Where did this money come from?'}</Heading>
      <View style={{ gap: 10 }}>
        {candidates.map((other) => (
          <Option
            key={other.id}
            strong
            icon={accountIcon(other.account_name)}
            title={`Into my ${other.account_name}`}
            note={`${niceName(other.name)}, ${shortDay(other.posted_on)}, same amount`}
            disabled={busy}
            onPress={() => pair(other)}
          />
        ))}
        <Option
          icon={out ? 'bag-handle' : 'arrow-down'}
          title={out ? 'I spent it' : 'It’s new money'}
          note={out ? 'Paid a person, shop or bill' : 'Pay, a gift, or someone paying me back'}
          disabled={busy}
          onPress={() => answer('counted', `${name} counted as ${out ? 'spending' : 'income'}.`)}
        />
        <Option
          icon="swap-horizontal"
          title={`${candidates.length ? 'Another' : 'An'} account of mine`}
          note="One I haven’t added here"
          disabled={busy}
          onPress={() => answer('moved', `${name} left out of your totals.`)}
        />
      </View>
      {candidates.length ? null : (
        <View style={{ borderTopWidth: 1, borderColor: color.line, paddingTop: 16 }}>
          <Toggle
            label={many ? `Same answer for all ${items.length}, and new ones` : 'Same answer for new ones'}
            note={
              all
                ? `Only for the exact name “${name}”. You can remove this below, or change any one of them in Transactions.`
                : many
                  ? `Only answers the one from ${shortDay(txn.posted_on)}. We’ll ask about the rest.`
                  : 'Only answers this one. We’ll ask again next time.'
            }
            value={all}
            onChange={setAll}
          />
        </View>
      )}
      <Problem text={error} />
    </Panel>
  );
}
