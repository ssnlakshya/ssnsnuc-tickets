import { SafeAreaView, StyleSheet, Text, View } from "react-native";

export default function SearchScreen() {
  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.box}>
        <Text style={styles.title}>Search Events</Text>
        <Text style={styles.sub}>Server-side discovery and filters connect in Phase 2.</Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B", padding: 16 },
  box: { marginTop: 12, padding: 16 },
  title: { color: "#FAFAFA", fontSize: 24, fontWeight: "800" },
  sub: { color: "#A1A1AA", marginTop: 6 },
});
