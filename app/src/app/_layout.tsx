import {
  HankenGrotesk_400Regular,
  HankenGrotesk_600SemiBold,
  HankenGrotesk_800ExtraBold,
  useFonts,
} from '@expo-google-fonts/hanken-grotesk';
import { Slot } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { DisplayProvider, useDisplay } from '@/display';
import { SessionProvider } from '@/session';

export default function RootLayout() {
  const [loaded, failed] = useFonts({
    HankenGrotesk_400Regular,
    HankenGrotesk_600SemiBold,
    HankenGrotesk_800ExtraBold,
  });
  if (!loaded && !failed) return null;
  return (
    <SafeAreaProvider>
      <DisplayProvider>
        <SessionProvider>
          <Bar />
          <Slot />
        </SessionProvider>
      </DisplayProvider>
    </SafeAreaProvider>
  );
}

function Bar() {
  return <StatusBar style={useDisplay().isDark ? 'light' : 'dark'} />;
}
