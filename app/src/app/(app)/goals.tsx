import { useState } from 'react';
import { View, useWindowDimensions } from 'react-native';

import { GoalRing } from '@/GoalRing';
import { addMonths, money, monthLabel, monthsBetween, readAmount, today } from '@/format';
import { useLoad, useSession } from '@/session';
import type { Account, Goal } from '@/types';
import { Button, Choices, ConfirmSheet, Empty, Field, Heading, IconButton, Loading, Panel, Problem, Screen, Sheet, Text, useAction, useStyles, useToast } from '@/ui';

type Open = { sheet: 'form'; goal?: Goal } | { sheet: 'money'; goal: Goal } | { sheet: 'remove'; goal: Goal };
const ELSEWHERE = 'elsewhere';

export default function Goals() {
  const { change } = useSession();
  const { data, error, retry } = useLoad<Goal[]>('/goals');
  const [open, setOpen] = useState<Open | null>(null);
  const close = () => setOpen(null);
  return (
    <Screen>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Heading>Savings goals</Heading>
        {data?.length ? <Button small icon="add" label="Add goal" onPress={() => setOpen({ sheet: 'form' })} /> : null}
      </View>
      <Problem text={error} onRetry={retry} />
      {!data && !error ? <Loading heights={[190, 190]} /> : null}
      {data && !data.length ? (
        <Empty icon="flag" title="What are you saving for?">
          <Text tone="muted" style={{ textAlign: 'center', maxWidth: 420 }}>
            Pick an amount and watch the ring fill in. A goal can follow a savings account, so it updates with every statement.
          </Text>
          <Button icon="add" label="Add a goal" onPress={() => setOpen({ sheet: 'form' })} />
        </Empty>
      ) : null}
      {data?.map((goal) => (
        <GoalCard key={goal.id} goal={goal} onEdit={() => setOpen({ sheet: 'form', goal })} onMoney={() => setOpen({ sheet: 'money', goal })} />
      ))}

      {open?.sheet === 'form' ? (
        <GoalForm goal={open.goal} goals={data ?? []} onClose={close} onRemove={(goal) => setOpen({ sheet: 'remove', goal })} />
      ) : null}
      {open?.sheet === 'money' ? <AddMoney goal={open.goal} onClose={close} /> : null}
      {open?.sheet === 'remove' ? (
        <ConfirmSheet
          title={`Remove ${open.goal.name}?`}
          body="This only removes the goal. Your accounts and transactions stay."
          confirm="Remove goal"
          onConfirm={() => change(`/goals/${open.goal.id}`, { method: 'DELETE' })}
          onClose={close}
        />
      ) : null}
    </Screen>
  );
}

/** What it takes to get there on time. */
function plan(goal: Goal, left: number): string | null {
  if (!goal.target_date) return null;
  const by = monthLabel(goal.target_date);
  const months = monthsBetween(today(), goal.target_date);
  if (months < 0) return `You planned to be done by ${by}. You can move the date.`;
  if (months === 0) return 'This is the month you planned to be done.';
  return `Save ${money(Math.ceil((left / months) * 100) / 100, goal.currency)} a month to get there by ${by}.`;
}

function GoalCard({ goal, onEdit, onMoney }: { goal: Goal; onEdit: () => void; onMoney: () => void }) {
  const [saved, target] = [Number(goal.saved), Number(goal.target)];
  const left = target - saved;
  const next = left > 0 ? plan(goal, left) : null;
  const tiny = useWindowDimensions().width < 360;
  return (
    <Panel style={{ gap: 14 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
        <View style={{ flex: 1 }}>
          <Heading size={20}>{goal.name}</Heading>
        </View>
        <IconButton icon="pencil" label={`Edit ${goal.name}`} onPress={onEdit} />
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: tiny ? 14 : 18 }}>
        <GoalRing saved={saved} target={target} label={goal.name} size={tiny ? 104 : 132} />
        <View style={{ flex: 1 }}>
          <Text size={15} tone="muted">
            Saved
          </Text>
          <Text size={tiny ? 21 : 26} weight="heavy" numberOfLines={1} adjustsFontSizeToFit style={{ letterSpacing: -0.5 }}>
            {money(saved, goal.currency)}
          </Text>
          <Text size={15} tone="muted" style={{ marginTop: 10 }}>
            Still to go
          </Text>
          <Text size={19} weight="heavy" tone={left > 0 ? 'purple' : 'green'}>
            {left > 0 ? money(left, goal.currency) : 'You made it'}
          </Text>
          <Text size={14} tone="muted">
            {`Goal ${money(target, goal.currency)}`}
          </Text>
        </View>
      </View>
      {next ? <Text size={15}>{next}</Text> : null}
      {goal.account_name ? (
        <Text size={14} tone="muted">
          {`Follows ${goal.account_name}. Upload its latest statement to update this.`}
        </Text>
      ) : (
        <Button look="line" icon="add" label="Add money" onPress={onMoney} />
      )}
    </Panel>
  );
}

const amountProblem = (text: string) => (text.trim() && readAmount(text) === null ? 'Type an amount like 1200 or 1,200.50' : undefined);

function GoalForm({ goal, goals, onClose, onRemove }: { goal?: Goal; goals: Goal[]; onClose: () => void; onRemove: (goal: Goal) => void }) {
  const { change } = useSession();
  const { data: accounts } = useLoad<Account[]>('/accounts');
  const [name, setName] = useState(goal?.name ?? '');
  const [target, setTarget] = useState(goal?.target ?? '');
  const [saved, setSaved] = useState(goal ? String(Math.max(Number(goal.saved), 0).toFixed(2)) : '');
  const [place, setPlace] = useState<string | null>(goal ? String(goal.account_id ?? ELSEWHERE) : null);
  const [by, setBy] = useState<string | null>(goal?.target_date ?? null);
  const { run, busy, error } = useAction();

  // One account can only fill one goal, or the same dollars would count twice.
  const taken = new Set(goals.filter((other) => other.id !== goal?.id).map((other) => other.account_id));
  const free = accounts?.filter((account) => account.kind !== 'credit_card' && !taken.has(account.id)) ?? [];
  free.sort((a, b) => Number(b.kind === 'savings') - Number(a.kind === 'savings'));
  const places = [...free.map((account) => ({ value: String(account.id), label: account.name })), { value: ELSEWHERE, label: 'Somewhere else' }];
  const where = place ?? (accounts && !free.length ? ELSEWHERE : null);
  const account = free.find((item) => String(item.id) === where);

  const [wanted, have] = [readAmount(target), readAmount(saved || '0')];
  const ready = !!name.trim() && Number(wanted) > 0 && have !== null && where !== null;
  const save = () =>
    run(async () => {
      const json = {
        name,
        target: wanted,
        saved: have,
        target_date: by,
        account_id: account?.id ?? null,
        currency: goal?.currency ?? accounts?.[0]?.currency ?? 'CAD',
        today: today(),
      };
      await change(goal ? `/goals/${goal.id}` : '/goals', { method: goal ? 'PUT' : 'POST', json });
      onClose();
    });

  return (
    <Sheet title={goal ? 'Edit goal' : 'Add a goal'} onClose={onClose}>
      <Field label="What are you saving for?" value={name} onChangeText={setName} placeholder="A trip, a laptop, a rainy day" maxLength={100} />
      <Field label="How much do you need?" value={target} onChangeText={setTarget} placeholder="2,000" inputMode="decimal" maxLength={16} hint={amountProblem(target)} />
      <View style={{ gap: 10 }}>
        <Text weight="medium">Where do you keep this money?</Text>
        <Choices label="Where the money is" options={places} value={where} onChange={setPlace} />
      </View>
      <Field
        label={account ? `How much is in ${account.name} today?` : 'How much do you have so far?'}
        value={saved}
        onChangeText={setSaved}
        placeholder="0"
        inputMode="decimal"
        maxLength={16}
        hint={
          amountProblem(saved) ??
          (account ? 'After today, your statements keep this up to date. Nothing gets counted twice.' : undefined)
        }
      />
      <MonthPick value={by} onChange={setBy} />
      <Problem text={error} />
      <Button label={goal ? 'Save changes' : 'Save goal'} busy={busy} disabled={!ready} onPress={save} />
      {goal ? <Button look="plain" label="Remove this goal" onPress={() => onRemove(goal)} /> : null}
    </Sheet>
  );
}

function MonthPick({ value, onChange }: { value: string | null; onChange: (value: string | null) => void }) {
  const first = addMonths(today(), 1);
  return (
    <View style={{ gap: 10 }}>
      <Text weight="medium">When do you want it by?</Text>
      <Choices
        label="When you want it by"
        options={[
          { value: 'none', label: 'No rush' },
          { value: 'month', label: 'Pick a month' },
        ]}
        value={value ? 'month' : 'none'}
        onChange={(next) => onChange(next === 'none' ? null : (value ?? addMonths(today(), 6)))}
      />
      {value ? (
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
          <IconButton icon="chevron-back" label="Earlier" disabled={value <= first} onPress={() => onChange(addMonths(value, -1))} />
          <Text weight="heavy" size={18} accessibilityLiveRegion="polite" style={{ minWidth: 160, textAlign: 'center' }}>
            {monthLabel(value)}
          </Text>
          <IconButton icon="chevron-forward" label="Later" disabled={monthsBetween(first, value) >= 360} onPress={() => onChange(addMonths(value, 1))} />
        </View>
      ) : null}
    </View>
  );
}

function AddMoney({ goal, onClose }: { goal: Goal; onClose: () => void }) {
  const styles = useStyles();
  const { change } = useSession();
  const toast = useToast();
  const [text, setText] = useState('');
  const { run, busy, error } = useAction();
  const amount = readAmount(text);
  const send = (sign: '' | '-') =>
    run(async () => {
      const path = `/goals/${goal.id}/money`;
      await change(path, { method: 'POST', json: { amount: sign + amount } });
      toast({
        message: `${money(amount!, goal.currency)} ${sign ? 'taken out of' : 'added to'} ${goal.name}.`,
        undo: () => change(path, { method: 'POST', json: { amount: (sign ? '' : '-') + amount } }),
      });
      onClose();
    });
  return (
    <Sheet title={goal.name} onClose={onClose}>
      <Field label="How much?" value={text} onChangeText={setText} placeholder="50" inputMode="decimal" autoFocus maxLength={16} hint={amountProblem(text)} />
      <Problem text={error} />
      <View style={styles.wrap}>
        <Button label="Add it" busy={busy} disabled={!Number(amount)} onPress={() => send('')} />
        <Button look="line" label="Take it out" disabled={busy || !Number(amount)} onPress={() => send('-')} />
      </View>
    </Sheet>
  );
}
