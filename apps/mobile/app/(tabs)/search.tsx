import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { FlatList, Pressable, SafeAreaView, StyleSheet, Text, TextInput, View } from "react-native";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary, PaginatedResponse } from "@ssnsnuc/shared-types";
import { mobileApi } from "@/lib/api";

export default function SearchScreen() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [freeOnly, setFreeOnly] = useState(false);

  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (freeOnly) params.set("is_free", "true");

  const { data, isLoading } = useQuery<PaginatedResponse<EventSummary>>({
    queryKey: ["mobile-search", query, freeOnly],
    queryFn: () => mobileApi.get<PaginatedResponse<EventSummary>>(`/api/v1/events?${params.toString()}`),
  });

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Search Events</Text>
        <TextInput
          style={styles.input}
          value={query}
          onChangeText={setQuery}
          placeholder="Search clubs, workshops, fests..."
          placeholderTextColor="#71717A"
        />
        <View style={styles.chips}>
          <Pressable
            style={[styles.chip, !freeOnly && styles.chipActive]}
            onPress={() => setFreeOnly(false)}
          >
            <Text style={styles.chipText}>All Events</Text>
          </Pressable>
          <Pressable
            style={[styles.chip, freeOnly && styles.chipActive]}
            onPress={() => setFreeOnly(true)}
          >
            <Text style={styles.chipText}>Free Only</Text>
          </Pressable>
        </View>
      </View>

      {isLoading ? (
        <Text style={styles.sub}>Searching...</Text>
      ) : (
        <FlatList
          contentContainerStyle={{ padding: 16 }}
          data={data?.items || []}
          keyExtractor={(item) => item.id}
          ListEmptyComponent={<Text style={styles.sub}>No events match your filter.</Text>}
          renderItem={({ item }) => (
            <Pressable style={styles.row} onPress={() => router.push(`/events/${item.slug}`)}>
              <View style={{ flex: 1 }}>
                <Text style={styles.org}>{item.organization_name}</Text>
                <Text style={styles.rowTitle}>{item.title}</Text>
                <Text style={styles.sub}>{item.venue_name || "Campus"}</Text>
              </View>
              <Text style={styles.price}>{item.is_free ? "FREE" : formatPaiseToInr(item.min_price_paise)}</Text>
            </Pressable>
          )}
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B" },
  header: { padding: 16, paddingBottom: 8 },
  title: { color: "#FAFAFA", fontSize: 24, fontWeight: "800", marginBottom: 12 },
  input: {
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 11,
    color: "#FAFAFA",
  },
  chips: { flexDirection: "row", gap: 8, marginTop: 10 },
  chip: {
    paddingHorizontal: 14,
    paddingVertical: 7,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: "#27272F",
    backgroundColor: "#121217",
  },
  chipActive: { borderColor: "#6366F1", backgroundColor: "rgba(99,102,241,0.2)" },
  chipText: { color: "#FAFAFA", fontSize: 12, fontWeight: "700" },
  sub: { color: "#A1A1AA", paddingHorizontal: 16, marginTop: 8, fontSize: 12 },
  row: {
    flexDirection: "row",
    alignItems: "center",
    padding: 14,
    borderRadius: 16,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
    marginBottom: 10,
  },
  org: { color: "#818CF8", fontSize: 11, fontWeight: "700" },
  rowTitle: { color: "#FAFAFA", fontSize: 15, fontWeight: "700", marginTop: 2 },
  price: { color: "#10B981", fontWeight: "800", fontSize: 12 },
});
