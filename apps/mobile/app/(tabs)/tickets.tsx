import { SafeAreaView, StyleSheet, Text, View } from "react-native";

export default function TicketsScreen() {
  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.box}>
        <Text style={styles.title}>My Tickets</Text>
        <Text style={styles.sub}>Digital QR passes and UPI verification status connect in Phase 3 & 4.</Text>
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
