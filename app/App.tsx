import { DarkTheme, NavigationContainer } from "@react-navigation/native";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import Constants from "expo-constants";
import { StatusBar } from "expo-status-bar";
import React, { useEffect } from "react";
import { Platform, Text } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { api } from "./src/api";
import { AuthProvider, useAuth } from "./src/auth";
import { AuthScreen, ChangePasswordScreen } from "./src/screens/AuthScreens";
import { AddScreen, AdminScreen, ProfileScreen } from "./src/screens/MoreScreens";
import { NoteScreen, NotesScreen } from "./src/screens/NotesScreens";
import RanksScreen from "./src/screens/RanksScreen";
import TestScreen from "./src/screens/TestScreen";
import TodayScreen from "./src/screens/TodayScreen";
import { C } from "./src/theme";
import { Loading, ToastProvider } from "./src/ui";

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
});

async function registerPush() {
  if (Platform.OS === "web" || !Device.isDevice) return;
  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync("revision", { name: "Revision reminders", importance: Notifications.AndroidImportance.DEFAULT });
  }
  const { status } = await Notifications.requestPermissionsAsync();
  if (status !== "granted") return;
  const projectId = Constants.expoConfig?.extra?.eas?.projectId;
  const { data } = await Notifications.getExpoPushTokenAsync(projectId ? { projectId } : undefined);
  await api("/me/push-token", { body: { token: data } });
}

const icon = (g: string) => ({ color }: { color: string }) => <Text style={{ color, fontSize: 18 }}>{g}</Text>;

function Tabs() {
  return (
    <Tab.Navigator screenOptions={{
      headerStyle: { backgroundColor: C.bg }, headerTintColor: C.gold2, headerTitleStyle: { fontWeight: "800" },
      tabBarStyle: { backgroundColor: "#051a1a", borderTopColor: C.gold }, tabBarActiveTintColor: C.gold2, tabBarInactiveTintColor: C.dim,
    }}>
      <Tab.Screen name="Today" component={TodayScreen} options={{ tabBarIcon: icon("🏛"), title: "₹ RBI Revise", tabBarLabel: "Today" }} />
      <Tab.Screen name="Notes" component={NotesScreen} options={{ tabBarIcon: icon("📒") }} />
      <Tab.Screen name="Add" component={AddScreen} options={{ tabBarIcon: icon("＋") }} />
      <Tab.Screen name="Ranks" component={RanksScreen} options={{ tabBarIcon: icon("📈") }} />
      <Tab.Screen name="Me" component={ProfileScreen} options={{ tabBarIcon: icon("👤") }} />
    </Tab.Navigator>
  );
}

function Root() {
  const { me, ready } = useAuth();
  useEffect(() => { if (me && !me.must_change_password) registerPush().catch(() => {}); }, [me?.id]);
  if (!ready) return <Loading />;
  const stackOpts = { headerStyle: { backgroundColor: C.bg }, headerTintColor: C.gold2, contentStyle: { backgroundColor: C.bg } };
  return (
    <Stack.Navigator screenOptions={stackOpts}>
      {!me ? (
        <Stack.Screen name="Auth" component={AuthScreen} options={{ headerShown: false }} />
      ) : me.must_change_password ? (
        <Stack.Screen name="Forced" options={{ title: "New password" }}>{() => <ChangePasswordScreen forced />}</Stack.Screen>
      ) : (
        <>
          <Stack.Screen name="Tabs" component={Tabs} options={{ headerShown: false }} />
          <Stack.Screen name="Note" component={NoteScreen} options={{ title: "Note" }} />
          <Stack.Screen name="Test" component={TestScreen} options={{ title: "Test" }} />
          <Stack.Screen name="Admin" component={AdminScreen} options={{ title: "Members" }} />
          <Stack.Screen name="ChangePassword" options={{ title: "Password" }}>{() => <ChangePasswordScreen />}</Stack.Screen>
        </>
      )}
    </Stack.Navigator>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <ToastProvider>
          <NavigationContainer theme={{ ...DarkTheme, colors: { ...DarkTheme.colors, background: C.bg, card: C.bg, primary: C.gold2, text: C.text } }}>
            <StatusBar style="light" />
            <Root />
          </NavigationContainer>
        </ToastProvider>
      </AuthProvider>
    </SafeAreaProvider>
  );
}
