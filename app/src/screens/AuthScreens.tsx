import React, { useState } from "react";
import { Linking, Pressable, Text, View } from "react-native";
import { api, ApiError, API_URL, saveTokens } from "../api";
import { useAuth } from "../auth";
import { C } from "../theme";
import { Btn, Card, ErrorText, H1, Input, P, Screen } from "../ui";

export function AuthScreen() {
  const { login, signup } = useAuth();
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [email, setEmail] = useState("");
  const [agree, setAgree] = useState(false);
  const [err, setErr] = useState<string>();
  const [busy, setBusy] = useState(false);

  const go = async () => {
    setErr(undefined);
    if (mode === "signup" && !agree) return setErr("Please accept the Terms and Privacy Policy.");
    setBusy(true);
    try {
      if (mode === "login") await login(u.trim(), p);
      else await signup(u.trim(), p, email.trim() || null);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Can't reach the server. Check your internet.");
    } finally { setBusy(false); }
  };

  return (
    <Screen>
      <View style={{ alignItems: "center", marginTop: 40, marginBottom: 20 }}>
        <Text style={{ fontSize: 56, color: C.gold2 }}>₹</Text>
        <H1>RBI Revise</H1>
        <P dim>Current affairs → notes → tests → revision, till exam day.</P>
      </View>
      <Card>
        <Input placeholder="Username" autoCapitalize="none" value={u} onChangeText={setU} />
        <Input placeholder="Password" secureTextEntry value={p} onChangeText={setP} />
        {mode === "signup" && (
          <>
            <Input placeholder="Email (optional)" autoCapitalize="none" keyboardType="email-address" value={email} onChangeText={setEmail} />
            <P dim style={{ fontSize: 13 }}>8+ characters, with letters and numbers.</P>
            <Pressable onPress={() => setAgree(!agree)} style={{ flexDirection: "row", alignItems: "center", marginVertical: 8 }}>
              <Text style={{ color: C.gold2, fontSize: 18, marginRight: 8 }}>{agree ? "☑" : "☐"}</Text>
              <Text style={{ color: C.text, flex: 1 }}>
                I agree to the <Text style={{ color: C.gold2 }} onPress={() => Linking.openURL(`${API_URL}/legal/terms`)}>Terms</Text> and{" "}
                <Text style={{ color: C.gold2 }} onPress={() => Linking.openURL(`${API_URL}/legal/privacy`)}>Privacy Policy</Text>
              </Text>
            </Pressable>
          </>
        )}
        <ErrorText msg={err} />
        <Btn title={mode === "login" ? "Log in" : "Create account"} onPress={go} busy={busy} disabled={!u || !p} />
        <Btn kind="ghost" title={mode === "login" ? "New here? Create an account" : "Have an account? Log in"}
          onPress={() => { setMode(mode === "login" ? "signup" : "login"); setErr(undefined); }} />
      </Card>
      <P dim style={{ textAlign: "center", fontSize: 12 }}>Forgot your password? Ask the app admin to reset it.</P>
    </Screen>
  );
}

export function ChangePasswordScreen({ forced }: { forced?: boolean }) {
  const { reload, logout } = useAuth();
  const [cur, setCur] = useState("");
  const [n1, setN1] = useState("");
  const [n2, setN2] = useState("");
  const [err, setErr] = useState<string>();
  const [ok, setOk] = useState(false);
  const go = async () => {
    setErr(undefined);
    if (n1 !== n2) return setErr("New passwords don't match.");
    try {
      await saveTokens(await api("/auth/change-password", { body: { current_password: cur, new_password: n1 } }));
      setOk(true);
      await reload();
    } catch (e) { setErr((e as Error).message); }
  };
  return (
    <Screen>
      <H1>{forced ? "Set your new password" : "Change password"}</H1>
      {forced && <P dim>The admin reset your password. Choose a new one to continue.</P>}
      <Card>
        <Input placeholder={forced ? "Temporary password" : "Current password"} secureTextEntry value={cur} onChangeText={setCur} />
        <Input placeholder="New password" secureTextEntry value={n1} onChangeText={setN1} />
        <Input placeholder="Repeat new password" secureTextEntry value={n2} onChangeText={setN2} />
        <ErrorText msg={err} />
        {ok && <P style={{ color: C.green }}>Password changed. Other devices were logged out.</P>}
        <Btn title="Save" onPress={go} disabled={!cur || !n1} />
        {forced && <Btn kind="ghost" title="Log out" onPress={logout} />}
      </Card>
    </Screen>
  );
}
