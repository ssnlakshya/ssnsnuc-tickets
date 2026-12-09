import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { FlatList, Image, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, View } from "react-native";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary, ExploreResponse } from "@ssnsnuc/shared-types";
import { mobileApi } from "@/lib/api";

function MobileEventCard({ event, onPress }: { event: EventSummary; onPress: () => void }) {
  return (
    <Pressable style={styles.card} onPress={onPress}>
      {event.poster_url ? <Image source={{ uri: event.poster_url }} style={styles.poster} /> : <View style={styles.posterPlaceholder} />}
      <View style={styles.cardBody}>
        <Text style={styles.org}>{event.organization_name}</Text>
        <Text style={styles.cardTitle} numberOfLines={2}>
          {event.title}
        </Text>
        <View style={styles.cardFooter}>
          <Text style={styles.meta} numberOfLines={1}>
            {event.venue_name || "Campus"}
          </Text>
          <Text style={styles.price}>{event.is_free ? "FREE" : formatPaiseToInr(event.min_price_paise)}</Text>
        </View>
      </View>
    </Pressable>
  );
}

export default function ExploreScreen() {
  const router = useRouter();
  const { data, isLoading } = useQuery<ExploreResponse>({
    queryKey: ["mobile-explore"],
    queryFn: () => mobileApi.get<ExploreResponse>("/api/v1/events/explore"),
  });

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={styles.hero}>
          <Text style={styles.eyebrow}>MANAGED BY SSN LAKSHYA</Text>
          <Text style={styles.title}>SSN SNUC Tickets</Text>
          <Text style={styles.subtitle}>Discover campus fests, Instincts passes, technical workshops, and cultural nights.</Text>
        </View>

        {isLoading ? (
          <Text style={styles.loading}>Loading campus events...</Text>
        ) : null}

        {data?.featured?.length ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Featured Events</Text>
            <FlatList
              horizontal
              showsHorizontalScrollIndicator={false}
              data={data.featured}
              keyExtractor={(item) => item.id}
              renderItem={({ item }) => (
                <MobileEventCard event={item} onPress={() => router.push(`/events/${item.slug}`)} />
              )}
            />
          </View>
        ) : null}

        {data?.free_events?.length ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Free Registrations</Text>
            <FlatList
              horizontal
              showsHorizontalScrollIndicator={false}
              data={data.free_events}
              keyExtractor={(item) => item.id}
              renderItem={({ item }) => (
                <MobileEventCard event={item} onPress={() => router.push(`/events/${item.slug}`)} />
              )}
            />
          </View>
        ) : null}

        {data?.upcoming?.length ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Upcoming on Campus</Text>
            {data.upcoming.map((ev) => (
              <Pressable key={ev.id} style={styles.listRow} onPress={() => router.push(`/events/${ev.slug}`)}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.org}>{ev.organization_name}</Text>
                  <Text style={styles.rowTitle}>{ev.title}</Text>
                  <Text style={styles.meta}>{ev.venue_name || "Campus Venue"}</Text>
                </View>
                <Text style={styles.price}>{ev.is_free ? "FREE" : formatPaiseToInr(ev.min_price_paise)}</Text>
              </Pressable>
            ))}
          </View>
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B" },
  scroll: { padding: 16, paddingBottom: 36 },
  hero: {
    padding: 20,
    borderRadius: 22,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
  },
  eyebrow: { color: "#818CF8", fontSize: 11, fontWeight: "700", letterSpacing: 1.2 },
  title: { color: "#FAFAFA", fontSize: 28, fontWeight: "900", marginTop: 6 },
  subtitle: { color: "#A1A1AA", fontSize: 14, marginTop: 8, lineHeight: 20 },
  loading: { color: "#A1A1AA", marginTop: 16, fontSize: 13 },
  section: { marginTop: 22 },
  sectionTitle: { color: "#FAFAFA", fontSize: 19, fontWeight: "800", marginBottom: 12 },
  card: {
    width: 240,
    marginRight: 14,
    borderRadius: 18,
    overflow: "hidden",
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
  },
  poster: { width: "100%", height: 135 },
  posterPlaceholder: { width: "100%", height: 135, backgroundColor: "#18181F" },
  cardBody: { padding: 12 },
  org: { color: "#818CF8", fontSize: 11, fontWeight: "700", textTransform: "uppercase" },
  cardTitle: { color: "#FAFAFA", fontSize: 15, fontWeight: "800", marginTop: 4 },
  cardFooter: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginTop: 10 },
  meta: { color: "#A1A1AA", fontSize: 12, flex: 1, marginRight: 8 },
  price: { color: "#10B981", fontSize: 12, fontWeight: "800" },
  listRow: {
    flexDirection: "row",
    alignItems: "center",
    padding: 14,
    borderRadius: 16,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
    marginBottom: 10,
  },
  rowTitle: { color: "#FAFAFA", fontSize: 15, fontWeight: "700", marginVertical: 2 },
});
