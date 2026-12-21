import { useFocusEffect, useNavigation, useRoute } from "@react-navigation/native";
import * as Speech from "expo-speech";
import React, { useCallback, useEffect, useState } from "react";
import { FlatList, Linking, Pressable, ScrollView, Text, View } from "react-native";
import { api } from "../api";
import { C } from "../theme";
import { Btn, Card, Chip, ErrorText, H1, H2, Input, Loading, P, Screen, useToast } from "../ui";

const CATS = ["Banking & RBI", "Regulators & Markets", "Economy & Budget", "Government Schemes", "Reports & Indices", "International", "National & Polity", "Science & Tech", "Sports & Misc"];

export function NotesScreen() {
  const nav = useNavigation<any>();
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [notes, setNotes] = useState<any[] | null>(null);
  const load = useCallback(() => {
    api(`/notes?q=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}`).then(setNotes).catch(() => setNotes([]));
  }, [q, cat]);
  useFocusEffect(load);

  return (
    <View style={{ flex: 1, backgroundColor: C.bg, padding: 16 }}>
      <Input placeholder="Search notes…" value={q} onChangeText={setQ} onSubmitEditing={load} returnKeyType="search" />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0, marginVertical: 6 }}>
        <Chip label="All" active={!cat} onPress={() => setCat("")} />
        {CATS.map((c) => <Chip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}
      </ScrollView>
      {!notes ? <Loading /> : (
        <FlatList data={notes} keyExtractor={(n) => String(n.id)}
          ListEmptyComponent={<P dim>No notes yet. Add a PDF or wait for the 5:42 AM news.</P>}
          renderItem={({ item: n }) => (
            <Pressable onPress={() => nav.navigate("Note", { id: n.id })}>
              <Card style={{ opacity: n.read ? 0.75 : 1 }}>
                <Text style={{ color: C.dim, fontSize: 12 }}>{n.date} · {n.category}{n.shared ? "" : " · private"}{n.edition ? ` · ${n.edition}` : ""}</Text>
                <Text style={{ color: C.text, fontSize: 16, fontWeight: "700", marginVertical: 4 }}>{n.read ? "" : "● "}{n.title}</Text>
                <P dim>{n.one_liner}</P>
              </Card>
            </Pressable>
          )} />
      )}
    </View>
  );
}

export function NoteScreen() {
  const { params } = useRoute<any>();
  const nav = useNavigation<any>();
  const toast = useToast();
  const [n, setN] = useState<any>(null);
  const [speaking, setSpeaking] = useState(false);
  const [answer, setAnswer] = useState("");
  const [grade, setGrade] = useState<any>(null);
  const [err, setErr] = useState<string>();

  useEffect(() => {
    api(`/notes/${params.id}`).then((d) => {
      setN(d);
      api(`/notes/${params.id}/read`, { body: {} }).then((r) => r.points && toast(r.message)).catch(() => {});
    });
    return () => { Speech.stop(); };
  }, [params.id]);

  if (!n) return <Loading />;
  const listen = () => {
    if (speaking) { Speech.stop(); setSpeaking(false); return; }
    const text = [n.title, n.summary, ...n.key_points].join(". ").replace(/₹/g, "rupees ");
    setSpeaking(true);
    Speech.speak(text, { language: "en-IN", rate: 0.95, onDone: () => setSpeaking(false), onStopped: () => setSpeaking(false), onError: () => setSpeaking(false) });
  };
  const sendAnswer = async (qid: number) => {
    setErr(undefined);
    try { setGrade(await api(`/tests/descriptive/${qid}`, { body: { answer } })); } catch (e) { setErr((e as Error).message); }
  };

  return (
    <Screen>
      <Text style={{ color: C.dim }}>{n.date} · {n.syllabus || n.category}</Text>
      <H1>{n.title}</H1>
      {n.replaced_by && <Card style={{ borderColor: C.coral }}><P>A newer edition replaced this note.</P><Btn kind="ghost" title="Open latest" onPress={() => nav.replace("Note", { id: n.replaced_by })} /></Card>}
      <Btn kind="ghost" title={speaking ? "■ Stop" : "🔊 Listen"} onPress={listen} />
      {!!n.exams?.length && <P dim>Also for: {n.exams.join(", ")}</P>}

      {n.story.earlier.filter((e: any) => e.kind === "edition").map((e: any) => (
        <Card key={e.id} style={{ borderColor: C.gold }}>
          <H2>What changed since {e.edition || "the last edition"}</H2>
          {e.changes.map((c: string, i: number) => <P key={i}>• {c}</P>)}
          <Btn kind="ghost" title="Open earlier edition" onPress={() => nav.push("Note", { id: e.id })} />
        </Card>
      ))}
      {(n.story.earlier.some((e: any) => e.kind === "follow_up") || n.story.later.length > 0) && (
        <Card>
          <H2>The story so far</H2>
          {[...n.story.earlier.filter((e: any) => e.kind === "follow_up"), ...n.story.later].sort((a: any, b: any) => a.date.localeCompare(b.date)).map((e: any) => (
            <Pressable key={e.id} onPress={() => nav.push("Note", { id: e.id })}><P>📅 {e.date} — <Text style={{ color: C.gold2 }}>{e.title}</Text></P></Pressable>
          ))}
        </Card>
      )}

      <Card><H2>In simple words</H2><P>{n.summary}</P></Card>
      <Card><H2>Key facts</H2>{n.key_points.map((k: string, i: number) => <P key={i}>• {k}</P>)}</Card>
      {!!n.why_important && <Card><H2>Why it matters</H2><P>{n.why_important}</P></Card>}
      {!!n.how_asked && <Card><H2>How it can be asked</H2><P>{n.how_asked}</P></Card>}
      {!!n.concepts && <Card><H2>Concept behind it</H2><P>{n.concepts}</P></Card>}
      {!!n.static_gk?.length && <Card><H2>Static GK link</H2>{n.static_gk.map((k: string, i: number) => <P key={i}>• {k}</P>)}</Card>}
      {n.practice.map((q: any) => (
        <Card key={q.id}>
          <H2>Phase 2 practice</H2>
          <P>{q.stem}</P>
          <Input multiline placeholder="Write your answer (100-200 words)" value={answer} onChangeText={setAnswer} style={{ minHeight: 120, textAlignVertical: "top" }} />
          <ErrorText msg={err} />
          <Btn title="Mark my answer /10" onPress={() => sendAnswer(q.id)} disabled={answer.length < 20} />
          {grade && <View><P style={{ color: C.gold2, fontWeight: "800" }}>{grade.marks}/10</P>
            {grade.good?.map((g: string, i: number) => <P key={"g" + i} style={{ color: C.green }}>✓ {g}</P>)}
            {grade.missing?.map((g: string, i: number) => <P key={"m" + i} style={{ color: C.coral }}>✗ {g}</P>)}
            <P dim>{grade.tip}</P></View>}
        </Card>
      ))}
      {!!n.source_links?.length && <Card><H2>Sources</H2>{n.source_links.map((u: string) => <Text key={u} style={{ color: C.gold2, marginVertical: 3 }} onPress={() => Linking.openURL(u)}>{u}</Text>)}</Card>}
      <P dim style={{ fontSize: 12 }}>AI-made notes can contain mistakes. Check key numbers against the sources.</P>
    </Screen>
  );
}
