import { useFocusEffect, useNavigation } from "@react-navigation/native";
import * as DocumentPicker from "expo-document-picker";
import React, { useCallback, useState } from "react";
import { Alert, Linking, Platform, Pressable, Text, View } from "react-native";
import { api, API_URL } from "../api";
import { useAuth } from "../auth";
import { C } from "../theme";
import { Btn, Card, Chip, ErrorText, H1, H2, Input, P, Screen } from "../ui";

const confirm = (title: string, msg: string): Promise<boolean> =>
  Platform.OS === "web"
    ? Promise.resolve(globalThis.confirm?.(`${title}\n\n${msg}`) ?? false)
    : new Promise((res) => Alert.alert(title, msg, [{ text: "Cancel", onPress: () => res(false), style: "cancel" }, { text: "OK", onPress: () => res(true) }]));

const notify = (title: string, msg: string) =>
  Platform.OS === "web" ? globalThis.alert?.(`${title}\n\n${msg}`) : Alert.alert(title, msg);

export function AddScreen() {
  const { me } = useAuth();
  const [sources, setSources] = useState<any[]>([]);
  const [share, setShare] = useState(false);
  const [err, setErr] = useState<string>();
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { api("/sources").then(setSources).catch(() => {}); }, []);
  useFocusEffect(load);

  const pick = async () => {
    setErr(undefined);
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (r.canceled) return;
    const f = r.assets[0];
    const form = new FormData();
    if (Platform.OS === "web" && f.file) form.append("file", f.file);
    else form.append("file", { uri: f.uri, name: f.name, type: "application/pdf" } as any);
    form.append("share", String(share));
    setBusy(true);
    try { await api("/sources/pdf", { form }); load(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <Screen>
      <H1>Add current affairs</H1>
      <Card>
        <P>Upload a daily, RBI, PIB or monthly PDF. The app splits it into exam topics with notes and questions, links updates to earlier news, and skips repeats.</P>
        <P dim style={{ fontSize: 13, marginTop: 6 }}>Only upload files you have the right to use. Your uploads stay private to you.</P>
        {me?.role === "admin" && (
          <Pressable onPress={() => setShare(!share)} style={{ marginTop: 8 }}>
            <Text style={{ color: C.text }}>{share ? "☑" : "☐"} Share notes with all members (only for content you may share)</Text>
          </Pressable>
        )}
        <ErrorText msg={err} />
        <Btn title="📄  Choose PDF" onPress={pick} busy={busy} />
        {me?.role === "admin" && <Btn kind="ghost" title="📰  Fetch today's news now" onPress={() => api("/admin/news/run", { body: {} }).then((r) => notify("News", r.message))} />}
      </Card>
      <H2>Your uploads</H2>
      {sources.map((s) => (
        <Card key={s.id}>
          <Text style={{ color: C.text, fontWeight: "700" }}>{s.title}</Text>
          <P dim>{s.date.slice(0, 10)} · {s.status === "processing" ? "⏳ processing…" : s.status === "done" ? `✓ ${s.topics_added} new topics` : `✗ ${s.error || "failed"}`}{s.shared ? " · shared" : ""}</P>
        </Card>
      ))}
      {sources.some((s) => s.status === "processing") && <Btn kind="ghost" title="Refresh" onPress={load} />}
    </Screen>
  );
}

const EXAMS = ["RBI Grade B", "RBI Grade A", "SEBI Grade A", "NABARD Grade A", "IRDAI AM", "PFRDA Grade A"];

export function ProfileScreen() {
  const { me, reload, logout } = useAuth();
  const nav = useNavigation<any>();
  const [date, setDate] = useState(me?.exam_date ?? "");
  const [exams, setExams] = useState<string[]>(me?.exams ?? []);
  const [pw, setPw] = useState("");
  const [msg, setMsg] = useState<string>();

  const save = async () => {
    setMsg(undefined);
    if (date && !/^\d{4}-\d{2}-\d{2}$/.test(date)) return setMsg("Date format: YYYY-MM-DD");
    try { await api("/me", { method: "PATCH", body: { exam_date: date || null, exams } }); await reload(); setMsg("Saved."); } catch (e) { setMsg((e as Error).message); }
  };
  const del = async () => {
    if (!(await confirm("Delete account?", "This permanently deletes your account and all your data."))) return;
    try { await api("/me", { method: "DELETE", body: { password: pw } }); await logout(); } catch (e) { setMsg((e as Error).message); }
  };

  return (
    <Screen>
      <H1>{me?.username}{me?.role === "admin" ? "  · Owner" : ""}</H1>
      <Card>
        <H2>Exam date</H2>
        <Input placeholder="YYYY-MM-DD" value={date} onChangeText={setDate} />
        <P dim style={{ fontSize: 13 }}>Revision gaps shrink as the exam gets closer.</P>
        <H2>Exams</H2>
        <View style={{ flexDirection: "row", flexWrap: "wrap" }}>
          {EXAMS.map((e) => <Chip key={e} label={e} active={exams.includes(e)} onPress={() => setExams(exams.includes(e) ? exams.filter((x) => x !== e) : [...exams, e])} />)}
        </View>
        <Btn title="Save" onPress={save} />
        {msg && <P dim>{msg}</P>}
      </Card>
      {me?.role === "admin" && <Btn title="👑  Members & admin" onPress={() => nav.navigate("Admin")} />}
      <Btn kind="ghost" title="Change password" onPress={() => nav.navigate("ChangePassword")} />
      <Btn kind="ghost" title="Privacy policy" onPress={() => Linking.openURL(`${API_URL}/legal/privacy`)} />
      <Btn kind="ghost" title="Log out" onPress={logout} />
      <Card style={{ borderColor: C.coral, marginTop: 20 }}>
        <H2>Delete account</H2>
        <Input placeholder="Your password" secureTextEntry value={pw} onChangeText={setPw} />
        <Btn kind="danger" title="Delete my account and data" onPress={del} disabled={!pw} />
      </Card>
    </Screen>
  );
}

export function AdminScreen() {
  const [users, setUsers] = useState<any[]>([]);
  const [msg, setMsg] = useState<string>();
  const load = useCallback(() => { api("/admin/users").then(setUsers).catch((e) => setMsg(e.message)); }, []);
  useFocusEffect(load);

  const act = async (u: any, action: string) => {
    if (["reset-progress", "reset-password", "make-admin"].includes(action) && !(await confirm(action, `Do this for ${u.username}?`))) return;
    try {
      const r = await api(`/admin/users/${u.id}/${action}`, { body: {} });
      if (r.temporary_password) notify("Temporary password", `Send this privately to ${u.username}:\n\n${r.temporary_password}\n\nThey must change it when they log in. It won't be shown again.`);
      load();
    } catch (e) { setMsg((e as Error).message); }
  };
  const remove = async (u: any) => {
    if (!(await confirm("Delete member?", `Permanently delete ${u.username} and all their data?`))) return;
    await api(`/admin/users/${u.id}`, { method: "DELETE" }).catch((e) => setMsg(e.message));
    load();
  };

  return (
    <Screen>
      <H1>Members</H1>
      <P dim style={{ marginBottom: 8 }}>Passwords are never visible, to anyone. Use “Reset password” to give someone a one-time temporary password.</P>
      {msg && <ErrorText msg={msg} />}
      {users.map((u) => (
        <Card key={u.id}>
          <Text style={{ color: C.text, fontWeight: "800" }}>{u.username} {u.role === "admin" ? "👑" : ""}{u.locked ? " · paused" : ""}{u.hidden ? " · hidden" : ""}</Text>
          <P dim style={{ fontSize: 12 }}>Joined {u.joined} · last active {u.last_active?.slice(0, 10) ?? "never"} · {u.points} pts · {u.tests} tests · {u.notes_read} notes</P>
          <View style={{ flexDirection: "row", flexWrap: "wrap", marginTop: 6 }}>
            <Chip label={u.locked ? "Unpause" : "Pause"} onPress={() => act(u, u.locked ? "unlock" : "lock")} />
            <Chip label={u.hidden ? "Show on board" : "Hide from board"} onPress={() => act(u, u.hidden ? "unhide" : "hide")} />
            <Chip label="Reset password" onPress={() => act(u, "reset-password")} />
            <Chip label="Reset progress" onPress={() => act(u, "reset-progress")} />
            {u.role !== "admin" && <Chip label="Make admin" onPress={() => act(u, "make-admin")} />}
            {u.role !== "admin" && <Chip label="Delete" onPress={() => remove(u)} />}
          </View>
        </Card>
      ))}
    </Screen>
  );
}
