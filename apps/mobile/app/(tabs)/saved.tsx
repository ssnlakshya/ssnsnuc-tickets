import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { FlatList, Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";
import type { EventSummary } from "@ssnsnuc/shared-types";
import { mobileApi } from "@/lib/api";
import { useAuthStore } from "@/store/authStore";

export default function SavedScreen() {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const { data } = useQuery<EventSummary[]>({
    queryKey: ["mobile-saved"],
    queryFn: () => mobileApi.get<EventSummary[]>("/api/v1/events/saved"),
    enabled: Boolean(user),
  });

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Saved Events</Text>
      </View>
      {!user ? (
        <View style={styles.empty}>
          <Text style={styles.sub}>Sign in to view your saved campus events.</Text>
          <Pressable style={styles.btn} onPress={() => router.push("/login")}>
            <Text style={styles.btnText}>Sign In</Text>
          </Pressable>
        </View>
      ) : (
        <FlatList
          contentContainerStyle={{ padding: 16 }}
          data={data || []}
          keyExtractor={(item) => item.id}
          ListEmptyComponent={<Text style={styles.sub}>No saved events yet.</Text>}
          renderItem={({ item }) => (
            <Pressable style={styles.row} onPress={() => router.push(`/events/${item.slug}`)}>
              <Text style={styles.org}>{item.organization_name}</Text>
              <Text style={styles.rowTitle}>{item.title}</Text>
            </Pressable>
          )}
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B" },
  header: { padding: 16 },
  title: { color: "#FAFAFA", fontSize: 24, fontWeight: "800" },
  empty: { padding: 20, alignItems: "center" },
  sub: { color: "#A1A1AA", textAlign: "center" },
  btn: { marginTop: 14, backgroundColor: "#6366F1", paddingHorizontal: 22, paddingVertical: 10, borderRadius: 999 },
  btnText: { color: "#FFF", fontWeight: "700" },
  row: {
    padding: 14,
    borderRadius: 16,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
    marginBottom: 10,
  },
  org: { color: "#818CF8", fontSize: 11, fontWeight: "700" },
  rowTitle: { color: "#FAFAFA", fontSize: 15, fontWeight: "700", marginTop: 4 },
});
