import { useFocusEffect } from "@react-navigation/native";
import React, { useCallback, useState } from "react";
import { Text, View } from "react-native";
import { api } from "../api";
import { C } from "../theme";
import { Card, Chip, H1, Loading, P, Screen } from "../ui";

const PERIODS = [["today", "Today"], ["week", "Week"], ["month", "Month"], ["all", "All time"]] as const;

export default function RanksScreen() {
  const [period, setPeriod] = useState<string>("week");
  const [data, setData] = useState<any>(null);
  useFocusEffect(useCallback(() => { setData(null); api(`/leaderboard?period=${period}`).then(setData).catch(() => {}); }, [period]));
  const max = Math.max(1, ...(data?.rows ?? []).map((r: any) => r.points));
  return (
    <Screen>
      <H1>Leaderboard</H1>
      <View style={{ flexDirection: "row", flexWrap: "wrap" }}>
        {PERIODS.map(([k, l]) => <Chip key={k} label={l} active={period === k} onPress={() => setPeriod(k)} />)}
      </View>
      <P dim style={{ fontSize: 12, marginBottom: 8 }}>2 pts per right answer · 1 per new note read · 5 per topic mastered</P>
      {!data ? <Loading /> : data.rows.map((r: any) => (
        <Card key={r.username} style={r.me ? { borderColor: C.gold } : undefined}>
          <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
            <Text style={{ color: C.text, fontWeight: "800" }}>
              {r.rank <= 3 ? ["🥇", "🥈", "🥉"][r.rank - 1] : `#${r.rank}`}  {r.username}{r.me ? " (you)" : ""}
            </Text>
            <Text style={{ color: C.gold2, fontWeight: "800" }}>{r.points} pts</Text>
          </View>
          <View style={{ height: 8, backgroundColor: C.panel2, borderRadius: 4, marginVertical: 8 }}>
            <View style={{ width: `${(100 * r.points) / max}%`, height: 8, backgroundColor: r.me ? C.gold : C.green, borderRadius: 4 }} />
          </View>
          <P dim style={{ fontSize: 12 }}>{r.answered} answered · {r.accuracy}% accuracy · {r.notes_read} notes · {r.mastered} mastered</P>
        </Card>
      ))}
    </Screen>
  );
}
