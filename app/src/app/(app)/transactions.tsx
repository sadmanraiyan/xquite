import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { TxnDetails } from '@/TxnDetails';
import { TxnRow } from '@/TxnRow';
import { categoryLabel, dayLabel, money, monthLabel } from '@/format';
import { useLoad } from '@/session';
import type { Flow, Txn, TxnPage } from '@/types';
import { Button, Choices, Empty, Field, Heading, Loading, Panel, Problem, Screen, Text, useStyles } from '@/ui';

const PAGE = 50;
const MOST = 200; // the API's limit for one request
const FILTERS: { value: Flow | 'all'; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'spending', label: 'Spent' },
  { value: 'income', label: 'Income' },
  { value: 'moved', label: 'Moved' },
  { value: 'refund', label: 'Refunds' },
  { value: 'pending', label: 'Waiting' },
];

export default function Transactions() {
  const params = useLocalSearchParams<{ flow?: Flow; month?: string; category?: string }>();
  // A new link from the overview starts the list fresh.
  return <List key={`${params.flow}${params.month}${params.category}`} {...params} />;
}

function List({ flow: startFlow, month, category }: { flow?: Flow; month?: string; category?: string }) {
  const styles = useStyles();
  const router = useRouter();
  const [flow, setFlow] = useState<Flow | 'all'>(startFlow ?? 'all');
  const [typed, setTyped] = useState('');
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const [size, setSize] = useState(PAGE);
  const [open, setOpen] = useState<Txn | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(typed);
      setOffset(0);
      setSize(PAGE);
    }, 300);
    return () => clearTimeout(timer);
  }, [typed]);

  const query = [`limit=${size}`, `offset=${offset}`];
  if (flow !== 'all') query.push(`flow=${flow}`);
  if (month) query.push(`month=${month}`);
  if (category) query.push(`category=${category}`);
  if (search.trim()) query.push(`search=${encodeURIComponent(search.trim())}`);
  const { data, error, retry } = useLoad<TxnPage>(`/transactions?${query.join('&')}`);

  const days: { day: string; items: Txn[] }[] = [];
  for (const txn of data?.items ?? []) {
    const last = days.at(-1);
    if (last?.day === txn.posted_on) last.items.push(txn);
    else days.push({ day: txn.posted_on, items: [txn] });
  }
  const seen = offset + (data?.items.length ?? 0);
  const more = () => (size < MOST ? setSize(size + PAGE) : setOffset(offset + MOST));

  const daySpent = (items: Txn[]) =>
    items.reduce((sum, txn) => (txn.flow === 'spending' || txn.flow === 'refund' ? sum - Number(txn.amount) : sum), 0);

  return (
    <Screen>
      <Heading>Transactions</Heading>
      <Field icon="search" label="Search" value={typed} onChangeText={setTyped} autoCorrect={false} placeholder="Search coffee, rent, transit" />
      <Choices
        scroll
        label="Show"
        options={FILTERS}
        value={flow}
        onChange={(next) => {
          setFlow(next);
          setOffset(0);
          setSize(PAGE);
        }}
      />
      {month || category ? (
        <View style={[styles.wrap, { justifyContent: 'space-between' }]}>
          <Text tone="muted">
            Showing {[category && categoryLabel(category), month && monthLabel(month)].filter(Boolean).join(' in ')}
          </Text>
          <Button small look="plain" label="Show everything" onPress={() => router.replace('/transactions')} />
        </View>
      ) : null}
      <Problem text={error} onRetry={retry} />
      {!data && !error ? <Loading heights={[180, 180, 180]} /> : null}
      {data && !data.items.length ? (
        <Empty icon="search" title="Nothing matches">
          <Text tone="muted" style={{ textAlign: 'center' }}>
            Try a different search or filter, or add a statement in Accounts.
          </Text>
        </Empty>
      ) : null}
      {days.map(({ day, items }) => (
        <View key={day} style={{ gap: 8 }}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: 4 }}>
            <Text size={15} weight="medium" tone="muted">
              {dayLabel(day)}
            </Text>
            {/* Adding two currencies would be meaningless, so skip mixed days. */}
            {daySpent(items) > 0 && new Set(items.map((txn) => txn.currency)).size === 1 ? (
              <Text size={15} tone="muted">
                {money(daySpent(items), items[0].currency)} spent
              </Text>
            ) : null}
          </View>
          <Panel style={{ paddingVertical: 4 }}>
            {items.map((txn, i) => (
              <TxnRow key={txn.id} txn={txn} last={i === items.length - 1} onPress={() => setOpen(txn)} />
            ))}
          </Panel>
        </View>
      ))}
      {data && data.total > 0 ? (
        <View style={[styles.wrap, { justifyContent: 'center' }]}>
          <Text tone="muted">
            {offset ? `${offset + 1} to ${seen}` : seen} of {data.total}
          </Text>
          {offset ? <Button small look="line" label="Newer" onPress={() => setOffset(offset - MOST)} /> : null}
          {seen < data.total ? <Button small look="line" label="Show more" onPress={more} /> : null}
        </View>
      ) : null}
      {open ? <TxnDetails txn={open} onClose={() => setOpen(null)} /> : null}
    </Screen>
  );
}
