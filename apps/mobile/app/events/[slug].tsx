import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { Image, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, View } from "react-native";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventDetail } from "@ssnsnuc/shared-types";
import { mobileApi } from "@/lib/api";

export default function MobileEventDetailScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const router = useRouter();

  const { data: event, isLoading } = useQuery<EventDetail>({
    queryKey: ["mobile-event", slug],
    queryFn: () => mobileApi.get<EventDetail>(`/api/v1/events/${slug}`),
  });

  if (isLoading || !event) {
    return (
      <SafeAreaView style={styles.container}>
        <Text style={styles.loading}>Loading event...</Text>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={{ paddingBottom: 100 }}>
        {event.poster_url ? <Image source={{ uri: event.poster_url }} style={styles.banner} /> : null}
        <View style={styles.body}>
          <Pressable onPress={() => router.back()}>
            <Text style={styles.back}>← Back</Text>
          </Pressable>
          <Text style={styles.org}>{event.organization_name}</Text>
          <Text style={styles.title}>{event.title}</Text>
          <Text style={styles.meta}>
            {new Date(event.start_at).toLocaleString("en-IN")} · {event.venue_name || "Campus"}
          </Text>
          <Text style={styles.desc}>{event.description || event.short_description}</Text>

          <Text style={styles.sectionTitle}>Tickets &amp; Passes</Text>
          {event.ticket_types.map((tt) => (
            <View key={tt.id} style={styles.tier}>
              <View>
                <Text style={styles.tierName}>{tt.name}</Text>
                <Text style={styles.meta}>{tt.available_count} remaining</Text>
              </View>
              <Text style={styles.price}>{formatPaiseToInr(tt.price_paise)}</Text>
            </View>
          ))}
        </View>
      </ScrollView>

      <View style={styles.stickyBar}>
        <View>
          <Text style={styles.meta}>Starts from</Text>
          <Text style={styles.stickyPrice}>{event.is_free ? "FREE" : formatPaiseToInr(event.min_price_paise)}</Text>
        </View>
        <Pressable style={styles.cta}>
          <Text style={styles.ctaText}>{event.is_free ? "Register for Free" : "Book Tickets"}</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B" },
  loading: { color: "#A1A1AA", padding: 24 },
  banner: { width: "100%", height: 220 },
  body: { padding: 16 },
  back: { color: "#818CF8", fontWeight: "700", marginBottom: 10 },
  org: { color: "#818CF8", fontSize: 12, fontWeight: "700", textTransform: "uppercase" },
  title: { color: "#FAFAFA", fontSize: 24, fontWeight: "900", marginTop: 4 },
  meta: { color: "#A1A1AA", fontSize: 12, marginTop: 6 },
  desc: { color: "#D4D4D8", fontSize: 14, lineHeight: 21, marginTop: 14 },
  sectionTitle: { color: "#FAFAFA", fontSize: 18, fontWeight: "800", marginTop: 22, marginBottom: 10 },
  tier: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    padding: 14,
    borderRadius: 14,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
    marginBottom: 8,
  },
  tierName: { color: "#FAFAFA", fontWeight: "700", fontSize: 14 },
  price: { color: "#10B981", fontWeight: "800", fontSize: 14 },
  stickyBar: {
    position: "absolute",
    bottom: 0,
    left: 0,
    right: 0,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    padding: 16,
    backgroundColor: "#121217",
    borderTopWidth: 1,
    borderTopColor: "#27272F",
  },
  stickyPrice: { color: "#FAFAFA", fontSize: 18, fontWeight: "900" },
  cta: { backgroundColor: "#6366F1", paddingHorizontal: 22, paddingVertical: 12, borderRadius: 999 },
  ctaText: { color: "#FFF", fontWeight: "800", fontSize: 14 },
});
