import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Animated, Pressable, ScrollView, StyleSheet, Text, TextInput, TextInputProps, View, ViewStyle } from "react-native";
import { C } from "./theme";

export function Screen({ children, scroll = true }: { children: React.ReactNode; scroll?: boolean }) {
  const inner = <View style={s.inner}>{children}</View>;
  return <View style={s.screen}>{scroll ? <ScrollView contentContainerStyle={{ paddingBottom: 40 }}>{inner}</ScrollView> : inner}</View>;
}

export const Card = ({ children, style }: { children: React.ReactNode; style?: ViewStyle }) => (
  <View style={[s.card, style]}>{children}</View>
);

export const H1 = ({ children }: { children: React.ReactNode }) => <Text style={s.h1}>{children}</Text>;
export const H2 = ({ children }: { children: React.ReactNode }) => <Text style={s.h2}>{children}</Text>;
export const P = ({ children, dim, style }: { children: React.ReactNode; dim?: boolean; style?: any }) => (
  <Text style={[s.p, dim && { color: C.dim }, style]}>{children}</Text>
);

export function Btn({ title, onPress, kind = "gold", disabled, busy }: { title: string; onPress: () => void; kind?: "gold" | "ghost" | "danger"; disabled?: boolean; busy?: boolean }) {
  const bg = kind === "gold" ? C.gold : kind === "danger" ? C.coral : "transparent";
  return (
    <Pressable accessibilityRole="button" disabled={disabled || busy} onPress={onPress}
      style={({ pressed }) => [s.btn, { backgroundColor: bg, opacity: disabled ? 0.5 : pressed ? 0.8 : 1 }, kind === "ghost" && s.ghost]}>
      {busy ? <ActivityIndicator color={C.ink} /> : <Text style={[s.btnText, kind === "ghost" && { color: C.gold2 }]}>{title}</Text>}
    </Pressable>
  );
}

export const Input = (p: TextInputProps) => <TextInput placeholderTextColor={C.dim} {...p} style={[s.input, p.style]} />;

export const Chip = ({ label, active, onPress }: { label: string; active?: boolean; onPress?: () => void }) => (
  <Pressable onPress={onPress} style={[s.chip, active && { backgroundColor: C.gold, borderColor: C.gold }]}>
    <Text style={{ color: active ? C.ink : C.text, fontSize: 13, fontWeight: "600" }}>{label}</Text>
  </Pressable>
);

export const Loading = () => <View style={{ padding: 40 }}><ActivityIndicator color={C.gold} /></View>;
export const ErrorText = ({ msg }: { msg?: string }) => (msg ? <Text style={{ color: C.coral, marginVertical: 8 }}>{msg}</Text> : null);

/** Ticker strip that scrolls your stats like stock prices. */
export function Ticker({ items }: { items: string[] }) {
  const x = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    const a = Animated.loop(Animated.timing(x, { toValue: -600, duration: 18000, useNativeDriver: true }));
    a.start();
    return () => a.stop();
  }, [x]);
  const text = items.join("     ◆     ");
  return (
    <View style={s.ticker}>
      <Animated.Text numberOfLines={1} style={[s.tickerText, { transform: [{ translateX: x }] }]}>
        {text + "     ◆     " + text + "     ◆     " + text}
      </Animated.Text>
    </View>
  );
}

/** Candlestick "knowledge index": daily points as candles, built from cumulative totals. */
export function Candles({ days }: { days: { date: string; points: number }[] }) {
  let total = 0;
  const candles = days.map((d) => {
    const open = total;
    total += d.points;
    return { open, close: total, high: total + Math.min(3, d.points), low: Math.max(0, open - (d.points ? 1 : 0)), d };
  });
  const max = Math.max(5, ...candles.map((c) => c.high));
  const H = 110;
  const y = (v: number) => H - (v / max) * H;
  return (
    <View style={{ flexDirection: "row", alignItems: "flex-start", height: H + 18, gap: 4 }}>
      {candles.map((c, i) => {
        const up = c.close > c.open;
        const col = up ? C.green : C.dim;
        const top = y(Math.max(c.open, c.close));
        const bodyH = Math.max(2, Math.abs(y(c.open) - y(c.close)));
        return (
          <View key={i} style={{ flex: 1, height: H + 18, alignItems: "center" }}>
            <View style={{ position: "absolute", top: y(c.high), height: Math.max(1, y(c.low) - y(c.high)), width: 1.5, backgroundColor: col }} />
            <View style={{ position: "absolute", top, height: bodyH, width: "70%", backgroundColor: col, borderRadius: 2 }} />
            <Text style={{ position: "absolute", top: H + 4, fontSize: 9, color: C.dim }}>{c.d.date.slice(8)}</Text>
          </View>
        );
      })}
    </View>
  );
}

// ---------- gold pop-up praise ----------
const ToastCtx = createContext<(msg: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [msg, setMsg] = useState<string | null>(null);
  const op = useRef(new Animated.Value(0)).current;
  const show = (m: string) => {
    setMsg(m);
    Animated.sequence([
      Animated.timing(op, { toValue: 1, duration: 200, useNativeDriver: true }),
      Animated.delay(1800),
      Animated.timing(op, { toValue: 0, duration: 300, useNativeDriver: true }),
    ]).start(() => setMsg(null));
  };
  return (
    <ToastCtx.Provider value={show}>
      {children}
      {msg && (
        <Animated.View pointerEvents="none" style={[s.toast, { opacity: op }]}>
          <Text style={{ color: C.ink, fontWeight: "800" }}>₹ {msg}</Text>
        </Animated.View>
      )}
    </ToastCtx.Provider>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg },
  inner: { padding: 16, maxWidth: 760, width: "100%", alignSelf: "center" },
  card: { backgroundColor: C.panel, borderRadius: 14, padding: 14, marginBottom: 12, borderWidth: 1, borderColor: C.line },
  h1: { color: C.text, fontSize: 24, fontWeight: "800", marginBottom: 10 },
  h2: { color: C.gold2, fontSize: 16, fontWeight: "700", marginBottom: 6 },
  p: { color: C.text, fontSize: 15, lineHeight: 22 },
  btn: { paddingVertical: 12, paddingHorizontal: 16, borderRadius: 10, alignItems: "center", marginVertical: 5 },
  ghost: { borderWidth: 1, borderColor: C.gold },
  btnText: { color: C.ink, fontWeight: "800", fontSize: 15 },
  input: { backgroundColor: C.panel2, color: C.text, borderRadius: 10, padding: 12, marginVertical: 5, borderWidth: 1, borderColor: C.line, fontSize: 15 },
  chip: { borderWidth: 1, borderColor: C.line, borderRadius: 20, paddingVertical: 6, paddingHorizontal: 12, marginRight: 6, marginBottom: 6 },
  ticker: { backgroundColor: "#051a1a", borderBottomWidth: 1, borderColor: C.gold, overflow: "hidden", paddingVertical: 6 },
  tickerText: { color: C.gold2, fontFamily: "monospace", fontSize: 13, width: 2400 },
  toast: { position: "absolute", top: 60, alignSelf: "center", backgroundColor: C.gold2, paddingVertical: 10, paddingHorizontal: 18, borderRadius: 30 },
});
