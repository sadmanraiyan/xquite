import Ionicons from '@expo/vector-icons/Ionicons';
import * as DocumentPicker from 'expo-document-picker';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { BankBadge } from '@/BankBadge';
import { DisplaySettings } from '@/DisplaySettings';
import { uploadForm } from '@/api';
import { useDisplay } from '@/display';
import { BANKS, BANK_ORDER, formatFor } from '@/banks';
import { KIND_NAMES, money, shortDay } from '@/format';
import { useQuestions } from '@/questions';
import { useLoad, useSession } from '@/session';
import type { Account, Bank, ImportHistory, ImportResult, Kind } from '@/types';
import { Button, Choices, ConfirmSheet, Empty, Field, Heading, IconButton, Loading, Panel, Problem, Screen, Sheet, Text, Tile, useStyles, useAction } from '@/ui';

const KINDS = (Object.keys(KIND_NAMES) as Kind[]).map((value) => ({ value, label: KIND_NAMES[value] }));
const CURRENCIES = ['CAD', 'USD'].map((value) => ({ value, label: value }));
type Open =
  | { sheet: 'add' }
  | { sheet: 'upload'; account: Account }
  | { sheet: 'removeAccount'; account: Account }
  | { sheet: 'removeUpload'; upload: ImportHistory }
  | { sheet: 'deleteMe' };

export default function Accounts() {
  const { color } = useDisplay();
  const styles = useStyles();
  const { signOut, change } = useSession();
  const { data, error, retry } = useLoad<Account[]>('/accounts');
  const { data: uploads } = useLoad<ImportHistory[]>('/imports');
  const { data: me } = useLoad<{ email: string; is_demo: boolean }>('/me');
  const [open, setOpen] = useState<Open | null>(null);
  const close = () => setOpen(null);
  const nameOf = (id: number) => data?.find((account) => account.id === id)?.name ?? 'an account';

  return (
    <Screen>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Heading>Accounts</Heading>
        {data?.length ? <Button small icon="add" label="Add account" onPress={() => setOpen({ sheet: 'add' })} /> : null}
      </View>
      <Problem text={error} onRetry={retry} />
      {!data && !error ? <Loading heights={[110, 110, 110]} /> : null}
      {data && !data.length ? (
        <Empty icon="wallet" title="Add your first account">
          <Text tone="muted" style={{ textAlign: 'center', maxWidth: 420 }}>
            Add each account you use, then upload its statement. You never share a bank password.
          </Text>
          <Button icon="add" label="Add account" onPress={() => setOpen({ sheet: 'add' })} />
        </Empty>
      ) : null}
      {data?.map((account) => (
        <Panel key={account.id} style={{ gap: 14 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14 }}>
            <BankBadge bank={account.bank} kind={account.kind} />
            <View style={{ flex: 1 }}>
              <Text size={18} weight="medium">
                {account.name}
              </Text>
              <Text size={15} tone="muted">
                {account.latest
                  ? `${KIND_NAMES[account.kind]}, ${account.transaction_count} transactions, up to ${shortDay(account.latest)}`
                  : `${KIND_NAMES[account.kind]}, nothing uploaded yet`}
              </Text>
            </View>
            <IconButton icon="trash-outline" label={`Remove ${account.name}`} onPress={() => setOpen({ sheet: 'removeAccount', account })} />
          </View>
          <Button
            look={account.latest ? 'line' : 'solid'}
            icon="cloud-upload-outline"
            label="Upload a statement"
            onPress={() => setOpen({ sheet: 'upload', account })}
          />
        </Panel>
      ))}

      {uploads?.length ? (
        <Panel title="Recent uploads">
          {uploads.slice(0, 8).map((item) => (
            <View key={item.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 6 }}>
              <Ionicons aria-hidden name="document-text-outline" size={22} color={color.muted} />
              <View style={{ flex: 1 }}>
                <Text numberOfLines={1}>{item.filename}</Text>
                <Text size={14} tone="muted">
                  {item.rows_added} added to {nameOf(item.account_id)}
                </Text>
              </View>
              <IconButton icon="close" label={`Remove upload ${item.filename}`} onPress={() => setOpen({ sheet: 'removeUpload', upload: item })} />
            </View>
          ))}
        </Panel>
      ) : null}

      <DisplaySettings />

      <Panel title="You" style={{ gap: 10 }}>
        <Text tone="muted">{me?.is_demo ? 'You’re using the demo. It’s deleted after a day.' : me?.email}</Text>
        <View style={styles.wrap}>
          <Button small look="line" icon="log-out-outline" label="Log out" onPress={signOut} />
          <Button small look="plain" label="Delete my account" onPress={() => setOpen({ sheet: 'deleteMe' })} />
        </View>
      </Panel>

      {open?.sheet === 'add' ? <AddAccount onClose={close} onAdded={(account) => setOpen({ sheet: 'upload', account })} /> : null}
      {open?.sheet === 'upload' ? <Upload account={open.account} onClose={close} /> : null}
      {open?.sheet === 'removeAccount' ? (
        <ConfirmSheet
          title={`Remove ${open.account.name}?`}
          body={`This also deletes its ${open.account.transaction_count} transactions. You can upload them again later.`}
          confirm="Remove account"
          onConfirm={() => change(`/accounts/${open.account.id}`, { method: 'DELETE' })}
          onClose={close}
        />
      ) : null}
      {open?.sheet === 'removeUpload' ? (
        <ConfirmSheet
          title="Remove this upload?"
          body={`This deletes the ${open.upload.rows_added} transactions that ${open.upload.filename} added.`}
          confirm="Remove upload"
          onConfirm={() => change(`/imports/${open.upload.id}`, { method: 'DELETE' })}
          onClose={close}
        />
      ) : null}
      {open?.sheet === 'deleteMe' ? (
        <ConfirmSheet
          title="Delete your account?"
          body="This deletes your login, accounts and every transaction. It can’t be undone."
          confirm="Delete everything"
          onConfirm={async () => {
            await change('/me', { method: 'DELETE' });
            await signOut();
          }}
          onClose={close}
        />
      ) : null}
    </Screen>
  );
}

function BankGrid({ value, onChange }: { value: Bank | null; onChange: (bank: Bank) => void }) {
  const { color } = useDisplay();
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel="Bank" style={{ flexDirection: 'row', flexWrap: 'wrap', margin: -4 }}>
      {BANK_ORDER.map((bank) => {
        const on = bank === value;
        return (
          <View key={bank} style={{ width: '33.33%', padding: 4 }}>
            <Pressable
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              aria-checked={on}
              accessibilityLabel={BANKS[bank].name}
              onPress={() => onChange(bank)}
              style={({ pressed }) => ({
                alignItems: 'center',
                gap: 8,
                paddingVertical: 12,
                borderRadius: 12,
                borderWidth: 1.5,
                borderColor: on ? color.purple : 'transparent',
                backgroundColor: on ? color.tint : color.page,
                opacity: pressed ? 0.7 : 1,
              })}
            >
              <BankBadge bank={bank} size={44} />
              <Text size={14} weight={on ? 'medium' : 'regular'}>
                {BANKS[bank].name}
              </Text>
            </Pressable>
          </View>
        );
      })}
    </View>
  );
}

function Upload({ account, onClose }: { account: Account; onClose: () => void }) {
  const { color, look } = useDisplay();
  const { change } = useSession();
  const router = useRouter();
  const [bank, setBank] = useState<Bank | null>(account.bank);
  const [choosing, setChoosing] = useState(!account.bank);
  const [result, setResult] = useState<ImportResult | null>(null);
  // Live, so it stays right after more uploads or answers.
  const waiting = useQuestions().questions?.length ?? 0;
  const { run, busy, error } = useAction();

  const pick = () =>
    run(async () => {
      if (!bank) return;
      const picked = await DocumentPicker.getDocumentAsync({
        type: ['text/csv', 'text/comma-separated-values', 'application/vnd.ms-excel', 'text/plain'],
        copyToCacheDirectory: true,
      });
      if (picked.canceled) return;
      setResult(null);
      const form = uploadForm(picked.assets[0], formatFor(bank, account.kind));
      setResult(await change<ImportResult>(`/accounts/${account.id}/imports`, { method: 'POST', form }));
    });

  if (result)
    return (
      <Sheet title="Statement added" onClose={onClose}>
        <View style={{ alignItems: 'center', gap: 10, paddingVertical: 12 }}>
          <Tile {...look('groceries')} icon="checkmark" size={64} />
          <Text size={21} weight="heavy">
            {result.rows_added} added to {account.name}
          </Text>
          {result.duplicates_skipped ? <Text tone="muted">{result.duplicates_skipped} were already here, so we skipped them.</Text> : null}
        </View>
        {result.matched ? (
          <View style={{ flexDirection: 'row', gap: 12, backgroundColor: color.page, borderRadius: 14, padding: 16 }}>
            <Ionicons aria-hidden name="checkmark-circle" size={22} color={color.green} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text weight="medium">{result.matched === 1 ? 'Found 1 transfer' : `Found ${result.matched} transfers`}</Text>
              <Text size={15} tone="muted">
                {`${money(result.matched_amount, account.currency)} only moved between your accounts, so it isn’t counted as spending.`}
              </Text>
            </View>
          </View>
        ) : null}
        {waiting ? (
          <Button
            label={waiting === 1 ? 'Answer 1 question' : `Answer ${waiting} questions`}
            onPress={() => {
              onClose();
              router.navigate('/review');
            }}
          />
        ) : null}
        <Button look="line" label="Upload another file" busy={busy} onPress={pick} />
        <Problem text={error} />
        <Button look="plain" label="Done" onPress={onClose} />
      </Sheet>
    );

  return (
    <Sheet title={`Upload to ${account.name}`} onClose={onClose}>
      <View style={{ gap: 10 }}>
        {choosing ? (
          <>
            <Text weight="medium">Which bank is the file from?</Text>
            <BankGrid value={bank} onChange={setBank} />
          </>
        ) : (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <BankBadge bank={bank} kind={account.kind} size={40} />
            <Text style={{ flex: 1 }}>{bank === 'other' ? 'A file in our simple layout' : `A file from ${BANKS[bank!].name}`}</Text>
            <Button small look="plain" label="Change" onPress={() => setChoosing(true)} />
          </View>
        )}
      </View>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Choose CSV file"
        accessibilityState={{ disabled: !bank || busy }}
        disabled={!bank || busy}
        onPress={pick}
        style={({ pressed }) => ({
          alignItems: 'center',
          gap: 8,
          padding: 28,
          borderRadius: 16,
          borderWidth: 1.5,
          borderStyle: 'dashed',
          borderColor: color.purple,
          backgroundColor: color.soft,
          opacity: !bank || busy ? 0.45 : pressed ? 0.7 : 1,
        })}
      >
        <Ionicons aria-hidden name="cloud-upload" size={34} color={color.purple} />
        <Text weight="medium" tone="purple">
          {busy ? 'Adding your statement' : 'Choose CSV file'}
        </Text>
        <Text size={14} tone="muted" style={{ textAlign: 'center' }}>
          {bank ? BANKS[bank].hint : 'Pick the bank first.'}
        </Text>
      </Pressable>
      <Problem text={error} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Ionicons aria-hidden name="lock-closed" size={16} color={color.muted} style={{ marginTop: 2 }} />
        <Text size={14} tone="muted" style={{ flex: 1 }}>
          Card numbers in the file are never saved.
        </Text>
      </View>
    </Sheet>
  );
}

function AddAccount({ onClose, onAdded }: { onClose: () => void; onAdded: (account: Account) => void }) {
  const { change } = useSession();
  const [bank, setBank] = useState<Bank | null>(null);
  const [typed, setTyped] = useState<string | null>(null);
  const [picked, setPicked] = useState<Kind>('chequing');
  const [currency, setCurrency] = useState('CAD');
  const { run, busy, error } = useAction();
  const kind = bank === 'amex' ? 'credit_card' : picked; // Amex here only means cards
  const label = bank === 'other' ? 'My' : bank ? BANKS[bank].name : '';
  const name = typed ?? (bank ? `${label} ${KIND_NAMES[kind].toLowerCase()}` : '');
  const save = () =>
    run(async () => {
      const account = await change<Account>('/accounts', { method: 'POST', json: { name, kind, currency, bank } });
      onAdded(account);
    });
  return (
    <Sheet title="Add an account" onClose={onClose}>
      <View style={{ gap: 10 }}>
        <Text weight="medium">Which bank?</Text>
        <BankGrid value={bank} onChange={setBank} />
      </View>
      {bank === 'amex' ? null : (
        <View style={{ gap: 10 }}>
          <Text weight="medium">What kind is it?</Text>
          <Choices label="Kind of account" options={KINDS} value={kind} onChange={setPicked} />
        </View>
      )}
      <Field label="Account name" value={name} onChangeText={setTyped} placeholder="Pick a bank, or type a name" maxLength={100} />
      <View style={{ gap: 10 }}>
        <Text weight="medium">Currency</Text>
        <Choices label="Currency" options={CURRENCIES} value={currency} onChange={setCurrency} />
      </View>
      <Problem text={error} />
      <Button label="Save account" busy={busy} disabled={!bank || !name.trim()} onPress={save} />
    </Sheet>
  );
}
