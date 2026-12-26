import { Redirect } from 'expo-router';
import { useEffect, useState } from 'react';
import { Linking, ScrollView, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Engraving } from '@/Engraving';
import { DarkSwitch } from '@/DisplaySettings';
import { Logo } from '@/Logo';
import { TransferMatch } from '@/TransferMatch';
import { request } from '@/api';
import { useDisplay } from '@/display';
import { useSession } from '@/session';
import { WIDE } from '@/theme';
import { Button, Field, Heading, Problem, Text, useAction } from '@/ui';

const CODE = 'https://github.com/sadmanraiyan/xquite';

export default function Welcome() {
  const { color } = useDisplay();
  const { token, ready } = useSession();
  const insets = useSafeAreaInsets();
  const wide = useWindowDimensions().width >= WIDE;
  if (!ready) return null;
  if (token) return <Redirect href="/overview" />;
  return (
    <ScrollView
      style={{ backgroundColor: wide ? color.paper : color.note }}
      contentContainerStyle={{ flexGrow: 1, flexDirection: wide ? 'row' : 'column' }}
      keyboardShouldPersistTaps="handled"
    >
      <View
        style={{
          flex: wide ? 1.25 : undefined,
          backgroundColor: color.note,
          overflow: 'hidden',
          padding: wide ? 64 : 24,
          paddingTop: wide ? 64 : insets.top + 24,
          paddingBottom: wide ? 64 : 32,
          justifyContent: wide ? 'space-between' : undefined,
          gap: wide ? 40 : 28,
        }}
      >
        <Engraving size={wide ? 760 : 420} right={wide ? -240 : -170} top={wide ? -160 : -130} />
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <Logo tone="white" size={wide ? 46 : 40} />
          {wide ? null : <DarkSwitch tone="white" />}
        </View>
        <View style={{ gap: wide ? 40 : 24, maxWidth: 560 }}>
          <Heading size={wide ? 58 : 36} tone="white">
            Your finances, finally in sync.
          </Heading>
          <Text size={wide ? 22 : 18} weight="medium" tone="white">
            Every dollar counted once.
          </Text>
          <Example />
        </View>
        {wide ? <View /> : null}
      </View>
      <View
        style={{
          flex: 1,
          backgroundColor: color.paper,
          alignItems: 'center',
          justifyContent: wide ? 'center' : 'flex-start',
          padding: 24,
          paddingTop: 28,
          paddingBottom: insets.bottom + 32,
          borderTopLeftRadius: wide ? 0 : 24,
          borderTopRightRadius: wide ? 0 : 24,
        }}
      >
        <Entry />
        {wide ? (
          <View style={{ position: 'absolute', top: 24, right: 24 }}>
            <DarkSwitch />
          </View>
        ) : null}
      </View>
    </ScrollView>
  );
}

/** The one thing to remember about the app. */
function Example() {
  const { color } = useDisplay();
  return (
    <View style={{ maxWidth: 460, gap: 14 }}>
      <View style={{ backgroundColor: color.paper, borderRadius: 18, padding: 16 }}>
        <TransferMatch
          from={{ account: 'Chequing', name: 'Card payment', amount: '\u2212$500' }}
          to={{ account: 'Credit card', name: 'Payment received', amount: '+$500' }}
        />
      </View>
      <Text size={15} tone="lilac">
        What you bought on the card is spending. Paying it off isn’t spending again.
      </Text>
    </View>
  );
}

function Entry() {
  const { color } = useDisplay();
  const { signIn } = useSession();
  const [creating, setCreating] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const demo = useAction();
  const form = useAction();
  // null until the server says which kind of copy this is.
  const [publicDemo, setPublicDemo] = useState<boolean | null>(null);
  useEffect(() => {
    request<{ public_demo: boolean }>('/config', null)
      .then((config) => setPublicDemo(config.public_demo))
      .catch(() => setPublicDemo(false));
  }, []);

  const ready = /^\S+@\S+\.\S+$/.test(email.trim()) && password.length >= (creating ? 10 : 1);
  const submit = () =>
    form.run(async () => {
      const name = email.trim();
      if (creating) await request('/auth/signup', null, { method: 'POST', json: { email: name, password } });
      const reply = await request<{ access_token: string }>('/auth/login', null, {
        method: 'POST',
        form: new URLSearchParams({ username: name, password }),
      });
      await signIn(reply.access_token);
    });
  const tryDemo = () =>
    demo.run(async () => {
      const reply = await request<{ access_token: string }>('/auth/demo', null, { method: 'POST' });
      await signIn(reply.access_token);
    });

  const start = (
    <>
      <Button icon="play" label="Try the demo" busy={demo.busy} onPress={tryDemo} />
      <Text size={14} tone="muted" style={{ textAlign: 'center' }}>
        Four months of made up statements. No sign up needed.
      </Text>
      <Problem text={demo.error} />
    </>
  );
  if (publicDemo !== false)
    return (
      <View style={{ gap: 18, width: '100%', maxWidth: 400 }}>
        {start}
        {publicDemo ? (
          <>
            <View style={{ height: 1, backgroundColor: color.line, marginVertical: 6 }} />
            <Text size={15} style={{ textAlign: 'center' }}>
              This is a public demo, so please don’t upload real bank statements.
            </Text>
            <Button look="line" icon="logo-github" label="See the code" onPress={() => Linking.openURL(CODE)} />
          </>
        ) : null}
      </View>
    );

  return (
    <View style={{ gap: 18, width: '100%', maxWidth: 400 }}>
      {start}
      <View style={{ height: 1, backgroundColor: color.line, marginVertical: 6 }} />
      <Heading size={22}>{creating ? 'Create your account' : 'Log in'}</Heading>
      <Field
        label="Email"
        value={email}
        onChangeText={setEmail}
        autoCapitalize="none"
        autoComplete="email"
        keyboardType="email-address"
      />
      <Field
        label="Password"
        value={password}
        onChangeText={setPassword}
        secureTextEntry
        autoCapitalize="none"
        autoComplete={creating ? 'new-password' : 'current-password'}
        hint={creating ? 'At least 10 characters' : undefined}
        onSubmitEditing={() => ready && !form.busy && submit()}
      />
      <Problem text={form.error} />
      <Button
        label={creating ? 'Create account' : 'Log in'}
        busy={form.busy}
        disabled={!ready}
        onPress={submit}
      />
      <Button
        look="plain"
        label={creating ? 'I already have an account' : 'Create an account instead'}
        onPress={() => setCreating(!creating)}
      />
    </View>
  );
}
