import { useFocusEffect, useNavigation } from "@react-navigation/native";
import React, { useCallback, useState } from "react";
import { Text, View } from "react-native";
import { api } from "../api";
import { useAuth } from "../auth";
import { C, quoteOfDay } from "../theme";
import { Btn, Candles, Card, H1, H2, P, Screen, Ticker } from "../ui";

type Progress = { due_today: number; mastered: number; notes_read: number; days_left: number | null; weakest: string[]; areas: { category: string; accuracy: number; answered: number }[] };

export default function TodayScreen() {
  const nav = useNavigation<any>();
  const { me } = useAuth();
  const [prog, setProg] = useState<Progress | null>(null);
  const [act, setAct] = useState<{ date: string; points: number }[]>([]);
  const [rank, setRank] = useState<any>(null);

  useFocusEffect(useCallback(() => {
    api<Progress>("/me/progress").then(setProg).catch(() => {});
    api("/me/activity").then(setAct).catch(() => {});
    api("/leaderboard?period=week").then((r) => setRank(r.me)).catch(() => {});
  }, []));

  const index = act.reduce((a, d) => a + d.points, 0);
  const last7 = act.slice(-7).reduce((a, d) => a + d.points, 0);
  const prev7 = act.slice(0, 7).reduce((a, d) => a + d.points, 0);
  const acc = prog?.areas.length ? Math.round(prog.areas.reduce((a, x) => a + x.accuracy * x.answered, 0) / Math.max(1, prog.areas.reduce((a, x) => a + x.answered, 0))) : 0;

  return (
    <View style={{ flex: 1, backgroundColor: C.bg }}>
      <Ticker items={[
        `KNOWLEDGE IDX ${index} ${last7 >= prev7 ? "▲" : "▼"}`,
        `ACCURACY ${acc}%`,
        `DUE TODAY ${prog?.due_today ?? 0}`,
        `MASTERED ${prog?.mastered ?? 0}`,
        prog?.days_left != null ? `EXAM IN ${prog.days_left}D` : "SET EXAM DATE",
        rank ? `WEEK RANK #${rank.rank}` : "RANK —",
      ]} />
      <Screen>
        <H1>Hi {me?.username} 👋</H1>
        <Card style={{ borderColor: C.gold }}>
          <H2>Thought of the day</H2>
          <P>“{quoteOfDay()}”</P>
        </Card>
        {prog?.days_left != null && (
          <Card style={{ alignItems: "center", backgroundColor: C.gold }}>
            <Text style={{ color: C.ink, fontSize: 32, fontWeight: "900" }}>{prog.days_left}</Text>
            <Text style={{ color: C.ink, fontWeight: "700" }}>days to the exam</Text>
          </Card>
        )}
        <Card>
          <H2>Knowledge index · 14 days</H2>
          <Candles days={act} />
        </Card>
        <Card>
          <H2>Today's desk</H2>
          <P>{prog?.due_today ?? 0} questions due for revision.</P>
          {!!prog?.weakest.length && <P dim>Weakest: {prog.weakest.join(", ")}</P>}
          <Btn title="🕯  Start today's test" onPress={() => nav.navigate("Test", { kind: "daily" })} />
          <Btn kind="ghost" title="Weekly test (40 Q)" onPress={() => nav.navigate("Test", { kind: "weekly" })} />
          <Btn kind="ghost" title="🏛  Monthly mock · 80 Q · 25 min" onPress={() => nav.navigate("Test", { kind: "monthly" })} />
        </Card>
      </Screen>
    </View>
  );
}
