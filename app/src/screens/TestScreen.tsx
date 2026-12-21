import { useNavigation, useRoute } from "@react-navigation/native";
import React, { useEffect, useRef, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { api } from "../api";
import { C } from "../theme";
import { Btn, Card, ErrorText, H1, H2, Loading, P, Screen, useToast } from "../ui";

export default function TestScreen() {
  const { params } = useRoute<any>();
  const nav = useNavigation<any>();
  const toast = useToast();
  const [test, setTest] = useState<any>(null);
  const [err, setErr] = useState<string>();
  const [i, setI] = useState(0);
  const [ans, setAns] = useState<Record<string, number | null>>({});
  const [left, setLeft] = useState<number | null>(null);
  const [res, setRes] = useState<any>(null);
  const submitted = useRef(false);

  useEffect(() => {
    api("/tests/start", { body: { kind: params.kind } }).then((t) => {
      setTest(t);
      if (t.time_limit_sec) setLeft(t.time_limit_sec);
    }).catch((e) => setErr(e.message));
  }, [params.kind]);

  const submit = async () => {
    if (submitted.current) return;
    submitted.current = true;
    try {
      const r = await api(`/tests/${test.attempt_id}/submit`, { body: { answers: ans } });
      setRes(r);
      if (r.points) toast(`+${r.points} points`);
    } catch (e) { setErr((e as Error).message); submitted.current = false; }
  };

  useEffect(() => {
    if (left === null || res) return;
    if (left <= 0) { submit(); return; }
    const t = setTimeout(() => setLeft(left - 1), 1000);
    return () => clearTimeout(t);
  }, [left, res]);

  if (err) return <Screen><ErrorText msg={err} /><Btn title="Back" onPress={() => nav.goBack()} /></Screen>;
  if (!test) return <Loading />;

  if (res) return (
    <Screen>
      <Card style={{ alignItems: "center", borderColor: C.gold }}>
        <Text style={{ color: C.gold2, fontSize: 18 }}>₹  ▲  %  ▲  ₹</Text>
        <Text style={{ color: C.text, fontSize: 40, fontWeight: "900" }}>{res.score}</Text>
        <P dim>{res.correct} right · {res.wrong} wrong (−0.25 each) · {res.skipped} skipped</P>
        <P style={{ textAlign: "center", marginTop: 8, color: C.gold2 }}>{res.verdict}</P>
      </Card>
      <H2>Review</H2>
      {res.results.map((r: any, k: number) => (
        <Card key={r.id} style={{ borderColor: r.correct ? C.green : r.correct === false ? C.coral : C.line }}>
          <P>{k + 1}. {r.stem}</P>
          {r.options.map((o: string, j: number) => (
            <P key={j} style={{ color: j === r.answer_index ? C.green : j === r.chosen ? C.coral : C.dim }}>
              {"ABCDE"[j]}) {o}
            </P>
          ))}
          <P dim>{r.explanation}</P>
          <Pressable onPress={() => nav.push("Note", { id: r.note_id })}><Text style={{ color: C.gold2 }}>Open note →</Text></Pressable>
        </Card>
      ))}
      <Btn title="Done" onPress={() => nav.goBack()} />
    </Screen>
  );

  const q = test.questions[i];
  const mm = left !== null ? `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}` : null;
  return (
    <Screen>
      <View style={{ flexDirection: "row", justifyContent: "space-between", marginBottom: 8 }}>
        <Text style={{ color: C.dim }}>Q {i + 1} / {test.questions.length}</Text>
        {mm && <Text style={{ color: left! < 60 ? C.coral : C.gold2, fontWeight: "800" }}>⏱ {mm}</Text>}
      </View>
      <Card style={{ borderColor: C.gold }}>
        <Text style={{ color: C.dim, fontSize: 12, marginBottom: 4 }}>{q.note_title}</Text>
        <P>{q.stem}</P>
      </Card>
      {q.options.map((o: string, j: number) => {
        const picked = ans[q.id] === j;
        return (
          <Pressable key={j} onPress={() => setAns({ ...ans, [q.id]: picked ? null : j })}>
            <Card style={{ backgroundColor: picked ? C.gold : C.panel }}>
              <Text style={{ color: picked ? C.ink : C.text, fontSize: 15 }}>{"ABCDE"[j]}) {o}</Text>
            </Card>
          </Pressable>
        );
      })}
      <P dim style={{ fontSize: 12 }}>Tap again to clear. Unanswered = no negative mark.</P>
      <View style={{ flexDirection: "row", gap: 8 }}>
        <View style={{ flex: 1 }}><Btn kind="ghost" title="◀ Prev" onPress={() => setI(Math.max(0, i - 1))} disabled={i === 0} /></View>
        {i < test.questions.length - 1
          ? <View style={{ flex: 1 }}><Btn title="Next ▶" onPress={() => setI(i + 1)} /></View>
          : <View style={{ flex: 1 }}><Btn title="Submit" onPress={submit} /></View>}
      </View>
    </Screen>
  );
}
