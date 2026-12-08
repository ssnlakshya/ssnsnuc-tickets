import { SafeAreaView, StyleSheet, Text, View } from "react-native";

export default function ExploreScreen() {
  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.hero}>
        <Text style={styles.eyebrow}>MANAGED BY SSN LAKSHYA</Text>
        <Text style={styles.title}>SSN SNUC Tickets</Text>
        <Text style={styles.subtitle}>
          Discover campus fests, Instincts passes, technical workshops, and cultural nights.
        </Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B", padding: 16 },
  hero: {
    marginTop: 12,
    padding: 20,
    borderRadius: 22,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
  },
  eyebrow: { color: "#818CF8", fontSize: 11, fontWeight: "700", letterSpacing: 1.2 },
  title: { color: "#FAFAFA", fontSize: 28, fontWeight: "900", marginTop: 6 },
  subtitle: { color: "#A1A1AA", fontSize: 14, marginTop: 8, lineHeight: 20 },
});
