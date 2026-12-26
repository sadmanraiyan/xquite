import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View, useWindowDimensions } from 'react-native';

import { DarkSwitch } from '@/DisplaySettings';
import { Engraving } from '@/Engraving';
import { GoalRing } from '@/GoalRing';
import { TransferMatch } from '@/TransferMatch';
import { TxnDetails } from '@/TxnDetails';
import { TxnRow } from '@/TxnRow';
import { useDisplay } from '@/display';
import { categoryLabel, money, monthLabel, niceName, shortDay, shortMonth } from '@/format';
import { useQuestions } from '@/questions';
import { useLoad } from '@/session';
import { TWO_COLUMNS, WIDE } from '@/theme';
import type { Flow, Goal, Recurring, Summary, Txn, TxnPage } from '@/types';
import { Button, CategoryTile, Choices, Empty, Heading, IconButton, Loading, Panel, Problem, Screen, Text } from '@/ui';

export default function Overview() {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const split = width >= TWO_COLUMNS;
  const phone = width < WIDE; // wider screens have it in the sidebar
  const [month, setMonth] = useState<string | null>(null);
  const [currency, setCurrency] = useState<string | null>(null);
  const query = [month && `month=${month}`, currency && `currency=${currency}`].filter(Boolean).join('&');
  const { data, error, retry } = useLoad<Summary>(`/summary${query ? `?${query}` : ''}`);

  if (!data) return <Screen>{error ? <Problem text={error} onRetry={retry} /> : <Loading />}</Screen>;
  if (!data.month)
    return (
      <Screen>
        <Heading>Overview</Heading>
        <Empty icon="document-text" title="Add a statement to see what you really spent">
          <Text tone="muted" style={{ textAlign: 'center', maxWidth: 420 }}>
            Start with a chequing account and the credit card you pay from it. That’s where double counting happens.
          </Text>
          <Button icon="add" label="Add an account" onPress={() => router.navigate('/accounts')} />
        </Empty>
      </Screen>
    );

  const spot = data.months.indexOf(data.month); // newest first
  const main = (
    <>
      <Note data={data} month={data.month} />
      <Matched month={data.month} currency={data.currency} />
      <Categories data={data} month={data.month} />
    </>
  );
  const side = (
    <>
      <Questions />
      <Goals />
      <Trend data={data} month={data.month} onPick={setMonth} />
      <Repeats currency={data.currency} />
      <Recent month={data.month} />
    </>
  );
  return (
    <Screen width={split ? 1180 : 720}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Heading>{monthLabel(data.month)}</Heading>
        <View style={{ flexDirection: 'row', gap: 4 }}>
          {phone ? <DarkSwitch /> : null}
          <IconButton icon="chevron-back" label="Earlier month" disabled={spot >= data.months.length - 1} onPress={() => setMonth(data.months[spot + 1])} />
          <IconButton icon="chevron-forward" label="Later month" disabled={spot <= 0} onPress={() => setMonth(data.months[spot - 1])} />
        </View>
      </View>
      {data.currencies.length > 1 ? (
        <Choices
          label="Currency"
          options={data.currencies.map((value) => ({ value, label: value }))}
          value={data.currency}
          onChange={(next) => {
            setCurrency(next);
            setMonth(null);
          }}
        />
      ) : null}
      <Problem text={error} onRetry={retry} />
      {split ? (
        <View style={{ flexDirection: 'row', gap: 24, alignItems: 'flex-start' }}>
          <View style={{ flex: 1.35, gap: 24 }}>{main}</View>
          <View style={{ flex: 1, gap: 24 }}>{side}</View>
        </View>
      ) : (
        <>
          <Note data={data} month={data.month} />
          <Matched month={data.month} currency={data.currency} />
          <Questions />
          <Goals />
          <Categories data={data} month={data.month} />
          <Trend data={data} month={data.month} onPick={setMonth} />
          <Repeats currency={data.currency} />
          <Recent month={data.month} />
        </>
      )}
    </Screen>
  );
}

function compareText(data: Summary): string | null {
  if (!data.comparison) return null;
  const { month, spent, through_day } = data.comparison;
  const gap = Number(data.spent) - Number(spent);
  const when = through_day ? `${shortMonth(month)} 1 to ${through_day}` : monthLabel(month, false);
  if (Math.abs(gap) < 0.005) return `Same as ${when}`;
  return `${money(Math.abs(gap), data.currency)} ${gap > 0 ? 'more' : 'less'} than ${when}`;
}

/** The month as a banknote: the answer first, then the sum behind it. */
function Note({ data, month }: { data: Summary; month: string }) {
  const { color } = useDisplay();
  const compared = compareText(data);
  return (
    <View style={{ backgroundColor: color.note, borderRadius: 22, padding: 22, overflow: 'hidden' }}>
      <Engraving size={380} right={-110} top={-120} />
      <Text tone="lilac" weight="medium">
        What you really spent
      </Text>
      <Text size={56} weight="heavy" tone="white" style={{ letterSpacing: -1 }} adjustsFontSizeToFit numberOfLines={1}>
        {money(data.spent, data.currency)}
      </Text>
      {compared ? (
        <Text size={15} tone="lilac">
          {compared}
        </Text>
      ) : null}
      <View style={{ borderTopWidth: 1, borderColor: 'rgba(255,255,255,0.28)', marginTop: 18, paddingTop: 10 }}>
        <SumRow label="Left your accounts" amount={data.all_out} currency={data.currency} />
        <SumRow label="Only moved between them" amount={data.moved} currency={data.currency} flow="moved" month={month} />
        <SumRow label="Moved to accounts not added here" amount={data.elsewhere} currency={data.currency} flow="moved" month={month} />
        <SumRow label="Refunds" amount={data.refunds} currency={data.currency} flow="refund" month={month} />
        <SumRow label="Waiting for your answer" amount={data.waiting} currency={data.currency} flow="pending" month={month} />
      </View>
      <View style={{ height: 5, borderTopWidth: 1.5, borderBottomWidth: 1.5, borderColor: color.lilac, marginTop: 8 }} />
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 12 }}>
        <Text tone="lilac">Income</Text>
        <Text tone="white" weight="medium">
          {money(data.income, data.currency)}
        </Text>
      </View>
    </View>
  );
}

function SumRow({ label, amount, currency, flow, month }: { label: string; amount: string; currency: string; flow?: Flow; month?: string }) {
  const { color } = useDisplay();
  const router = useRouter();
  if (flow && Number(amount) === 0) return null;
  const open = () =>
    flow === 'pending' ? router.navigate('/review') : router.navigate({ pathname: '/transactions', params: { flow, month } });
  return (
    <Pressable
      accessibilityRole={flow ? 'link' : undefined}
      disabled={!flow}
      onPress={open}
      style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 6, paddingVertical: 6, opacity: pressed ? 0.6 : 1 })}
    >
      <Text tone="lilac" style={{ flexShrink: 1 }}>
        {label}
      </Text>
      {flow ? <Ionicons aria-hidden name="chevron-forward" size={14} color={color.lilac} /> : null}
      <Text tone="white" weight="medium" numberOfLines={1} style={{ marginLeft: 'auto', flexShrink: 0 }}>
        {money(flow ? -Number(amount) : amount, currency)}
      </Text>
    </Pressable>
  );
}

/** The month's best example of money that moved but wasn't spent. */
function Matched({ month, currency }: { month: string; currency: string }) {
  const router = useRouter();
  const { data } = useLoad<TxnPage>(`/transactions?flow=moved&month=${month}&limit=200`);
  const rows = data?.items.filter((txn) => txn.currency === currency) ?? [];
  const pairs = rows.flatMap((out) => {
    const into = Number(out.amount) < 0 ? rows.find((txn) => txn.id === out.pair_id) : undefined;
    return into ? [{ out, into }] : [];
  });
  if (!pairs.length) return null;
  // Paying off a card is where double counting hurts most, so show that first.
  const rank = ({ out, into }: (typeof pairs)[number]) =>
    (into.account_kind === 'credit_card' ? 1e9 : 0) + Math.abs(Number(out.amount));
  const [{ out, into }] = pairs.sort((a, b) => rank(b) - rank(a));
  const side = (txn: Txn) => ({
    account: txn.account_name,
    name: niceName(txn.name),
    amount: `${Number(txn.amount) > 0 ? '+' : ''}${money(txn.amount, currency)}`,
  });
  return (
    <Panel
      title="Every dollar counted once"
      action={
        <Button
          small
          look="plain"
          label={pairs.length > 1 ? `See all ${pairs.length}` : 'See it'}
          onPress={() => router.navigate({ pathname: '/transactions', params: { flow: 'moved', month } })}
        />
      }
      style={{ gap: 12 }}
    >
      <TransferMatch from={side(out)} to={side(into)} />
      <Text size={15} tone="muted">
        {into.account_kind === 'credit_card'
          ? 'What you bought on the card already counts as spending, so paying it off doesn’t count again.'
          : 'This money is still yours, so it isn’t spending.'}
      </Text>
    </Panel>
  );
}

function Questions() {
  const { color } = useDisplay();
  const router = useRouter();
  const count = useQuestions().questions?.length ?? 0;
  if (!count) return null;
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.navigate('/review')}
      style={({ pressed }) => ({
        flexDirection: 'row',
        alignItems: 'center',
        gap: 14,
        padding: 16,
        borderRadius: 16,
        backgroundColor: color.blush,
        opacity: pressed ? 0.7 : 1,
      })}
    >
      <View aria-hidden style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: color.redFill, alignItems: 'center', justifyContent: 'center' }}>
        <Text weight="heavy" tone="white">
          {count}
        </Text>
      </View>
      <View style={{ flex: 1 }}>
        <Text weight="medium">{count === 1 ? 'One question for you' : `${count} questions for you`}</Text>
        <Text size={14} tone="muted">
          Answer to finish your totals
        </Text>
      </View>
      <Ionicons aria-hidden name="chevron-forward" size={18} color={color.red} />
    </Pressable>
  );
}

function Goals() {
  const router = useRouter();
  const { data } = useLoad<Goal[]>('/goals');
  if (!data?.length) return null;
  const open = () => router.navigate('/goals');
  return (
    <Panel title="Savings goals" action={<Button small look="plain" label={data.length > 3 ? `See all ${data.length}` : 'Open'} onPress={open} />}>
      {data.slice(0, 3).map((goal) => {
        const left = Number(goal.target) - Number(goal.saved);
        return (
          <Pressable
            key={goal.id}
            accessibilityRole="link"
            onPress={open}
            style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: 8, opacity: pressed ? 0.6 : 1 })}
          >
            <GoalRing saved={Number(goal.saved)} target={Number(goal.target)} label={goal.name} size={64} />
            <View style={{ flex: 1 }}>
              <Text weight="medium">{goal.name}</Text>
              <Text size={14} tone="muted">
                {`${money(goal.saved, goal.currency)} of ${money(goal.target, goal.currency)}`}
              </Text>
            </View>
            <View style={{ alignItems: 'flex-end' }}>
              <Text weight="heavy" tone={left > 0 ? 'ink' : 'green'}>
                {left > 0 ? money(left, goal.currency) : 'Done'}
              </Text>
              {left > 0 ? (
                <Text size={14} tone="muted">
                  to go
                </Text>
              ) : null}
            </View>
          </Pressable>
        );
      })}
    </Panel>
  );
}

function Categories({ data, month }: { data: Summary; month: string }) {
  const { color, look } = useDisplay();
  const router = useRouter();
  const rows = data.categories.filter((row) => Number(row.amount) !== 0);
  if (!rows.length) return null;
  const spent = rows.filter((row) => Number(row.amount) > 0);
  const total = spent.reduce((sum, row) => sum + Number(row.amount), 0);
  return (
    <Panel title="Where it went">
      <View aria-hidden style={{ flexDirection: 'row', height: 14, gap: 2, borderRadius: 7, overflow: 'hidden', marginVertical: 10 }}>
        {spent.map((row) => (
          <View key={row.category} style={{ flex: Number(row.amount) / total, minWidth: 3, backgroundColor: look(row.category).ink }} />
        ))}
      </View>
      {rows.map((row, i) => {
        const share = Math.round((Number(row.amount) / total) * 100);
        return (
          <Pressable
            key={row.category}
            accessibilityRole="link"
            accessibilityLabel={`${categoryLabel(row.category)}, ${money(row.amount, data.currency)}`}
            onPress={() => router.navigate({ pathname: '/transactions', params: { category: row.category, month } })}
            style={({ pressed }) => ({
              flexDirection: 'row',
              alignItems: 'center',
              gap: 14,
              paddingVertical: 10,
              borderBottomWidth: i < rows.length - 1 ? 1 : 0,
              borderColor: color.line,
              opacity: pressed ? 0.6 : 1,
            })}
          >
            <CategoryTile category={row.category} />
            <Text weight="medium" style={{ flex: 1 }}>
              {categoryLabel(row.category)}
            </Text>
            {share > 0 ? (
              <Text size={14} tone="muted">
                {share}%
              </Text>
            ) : null}
            <Text weight="heavy" style={{ minWidth: 84, textAlign: 'right' }}>
              {money(row.amount, data.currency)}
            </Text>
          </Pressable>
        );
      })}
    </Panel>
  );
}

function Trend({ data, month, onPick }: { data: Summary; month: string; onPick: (month: string) => void }) {
  const { color } = useDisplay();
  if (data.trend.length < 2) return null;
  const most = Math.max(...data.trend.map((item) => Number(item.spent)), 1);
  return (
    <Panel title="Month by month">
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 10, marginTop: 8 }}>
        {data.trend.map((item) => {
          const on = item.month === month;
          return (
            <Pressable
              key={item.month}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              accessibilityLabel={`${monthLabel(item.month)}, ${money(item.spent, data.currency)}`}
              onPress={() => onPick(item.month)}
              style={({ pressed }) => ({ flex: 1, alignItems: 'center', gap: 6, opacity: pressed ? 0.6 : 1 })}
            >
              <Text size={13} weight="medium" tone={on ? 'purple' : 'muted'} numberOfLines={1}>
                ${Math.round(Number(item.spent)).toLocaleString('en-CA')}
              </Text>
              <View
                style={{
                  width: '100%',
                  maxWidth: 56,
                  height: Math.max(6, (Number(item.spent) / most) * 110),
                  borderRadius: 8,
                  backgroundColor: on ? color.purple : color.bar,
                }}
              />
              <Text size={14} weight={on ? 'heavy' : 'regular'} tone={on ? 'ink' : 'muted'}>
                {shortMonth(item.month)}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </Panel>
  );
}

function Repeats({ currency }: { currency: string }) {
  const { color } = useDisplay();
  const { data } = useLoad<Recurring[]>('/recurring');
  const items = data?.filter((item) => item.currency === currency) ?? [];
  if (!items.length) return null;
  const monthly = items.reduce((sum, item) => sum + Number(item.amount) / (item.rhythm === 'yearly' ? 12 : 1), 0);
  return (
    <Panel
      title="Charges that repeat"
      action={
        <Text size={15} tone="muted">
          {money(monthly, currency)} a month
        </Text>
      }
    >
      {items.map((item, i) => {
        const up = item.previous_amount !== null && Number(item.amount) > Number(item.previous_amount);
        return (
          <View
            key={item.merchant}
            style={{ flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: 10, borderBottomWidth: i < items.length - 1 ? 1 : 0, borderColor: color.line }}
          >
            <View style={{ flex: 1 }}>
              <Text weight="medium">{niceName(item.merchant)}</Text>
              <Text size={14} tone={up ? 'red' : 'muted'}>
                {up ? `Went up from ${money(item.previous_amount!, currency)}` : `Next around ${shortDay(item.next_expected)}`}
              </Text>
            </View>
            <Text weight="heavy">
              {money(item.amount, currency)}
              {item.rhythm === 'yearly' ? (
                <Text size={14} tone="muted">
                  {' '}
                  a year
                </Text>
              ) : null}
            </Text>
          </View>
        );
      })}
    </Panel>
  );
}

function Recent({ month }: { month: string }) {
  const router = useRouter();
  const [open, setOpen] = useState<Txn | null>(null);
  const { data } = useLoad<TxnPage>(`/transactions?month=${month}&limit=5`);
  if (!data?.items.length) return null;
  return (
    <Panel
      title="Latest"
      action={<Button small look="plain" label="See all" onPress={() => router.navigate({ pathname: '/transactions', params: { month } })} />}
    >
      {data.items.map((txn, i) => (
        <TxnRow key={txn.id} txn={txn} last={i === data.items.length - 1} onPress={() => setOpen(txn)} />
      ))}
      {open ? <TxnDetails txn={open} onClose={() => setOpen(null)} /> : null}
    </Panel>
  );
}
