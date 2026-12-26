import Ionicons from '@expo/vector-icons/Ionicons';
import { Redirect, Slot, usePathname, useRouter } from 'expo-router';
import { Pressable, View, useWindowDimensions } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { DarkSwitchRow } from '@/DisplaySettings';
import { Logo } from '@/Logo';
import { useDisplay } from '@/display';
import { useQuestions } from '@/questions';
import { useSession } from '@/session';
import { WIDE } from '@/theme';
import { Text, ToastProvider } from '@/ui';

const TABS = [
  { href: '/overview', label: 'Overview', icon: 'pie-chart' },
  { href: '/transactions', label: 'Transactions', icon: 'list' },
  { href: '/goals', label: 'Goals', icon: 'flag' },
  { href: '/review', label: 'Review', icon: 'help-buoy' },
  { href: '/accounts', label: 'Accounts', icon: 'wallet' },
] as const;

export default function AppLayout() {
  const { token, ready } = useSession();
  if (!ready) return null;
  if (!token) return <Redirect href="/" />;
  return <Shell />;
}

function Shell() {
  const { color } = useDisplay();
  const wide = useWindowDimensions().width >= WIDE;
  const waiting = useQuestions().questions?.length ?? 0;
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: color.paper, flexDirection: wide ? 'row' : 'column' }}>
      {wide ? <Nav wide waiting={waiting} /> : null}
      <View style={{ flex: 1 }}>
        <ToastProvider>
          <Slot />
        </ToastProvider>
      </View>
      {wide ? null : <Nav waiting={waiting} />}
    </SafeAreaView>
  );
}

function Nav({ wide, waiting }: { wide?: boolean; waiting: number }) {
  const { color } = useDisplay();
  const tiny = useWindowDimensions().width < 360;
  const path = usePathname();
  const router = useRouter();
  return (
    <View
      accessibilityRole="tablist"
      style={
        wide
          ? { width: 236, padding: 18, paddingTop: 30, gap: 4, borderRightWidth: 1, borderColor: color.line }
          : { flexDirection: 'row', borderTopWidth: 1, borderColor: color.line, paddingTop: 6, paddingBottom: 4 }
      }
    >
      {wide ? (
        <View style={{ paddingHorizontal: 10, paddingBottom: 24 }}>
          <Logo />
        </View>
      ) : null}
      {TABS.map((tab) => {
        const on = path.startsWith(tab.href);
        const count = tab.href === '/review' ? waiting : 0;
        return (
          <Pressable
            key={tab.href}
            accessibilityRole="tab"
            accessibilityLabel={count ? `${tab.label}, ${count} waiting` : tab.label}
            accessibilityState={{ selected: on }}
            aria-selected={on}
            onPress={() => router.navigate(tab.href)}
            style={({ pressed }) => [
              { alignItems: 'center' },
              wide
                ? { flexDirection: 'row', gap: 12, padding: 12, borderRadius: 12, backgroundColor: on || pressed ? color.tint : undefined }
                : { flexGrow: 1, gap: 2 }, // longer words get more room
            ]}
          >
            <View style={!wide && { paddingHorizontal: 16, paddingVertical: 4, borderRadius: 16, backgroundColor: on ? color.tint : undefined }}>
              <Ionicons aria-hidden name={on ? tab.icon : `${tab.icon}-outline`} size={21} color={on ? color.purple : color.muted} />
            </View>
            <Text size={wide ? 16 : tiny ? 10.5 : 12} weight="medium" tone={on ? 'purple' : 'muted'} style={wide && { flex: 1 }}>
              {tab.label}
            </Text>
            {count ? (
              <View
                style={[
                  { backgroundColor: color.redFill, borderRadius: 10, minWidth: 20, paddingHorizontal: 6, alignItems: 'center' },
                  !wide && { position: 'absolute', top: -2, left: '55%' },
                ]}
              >
                <Text size={12} weight="medium" tone="white" style={{ lineHeight: 20 }}>
                  {count}
                </Text>
              </View>
            ) : null}
          </Pressable>
        );
      })}
      {wide ? (
        <View style={{ marginTop: 'auto' }}>
          <DarkSwitchRow />
        </View>
      ) : null}
    </View>
  );
}
