import { SafeAreaView, StyleSheet, Text, View } from "react-native";

export default function SavedScreen() {
  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.box}>
        <Text style={styles.title}>Saved Events</Text>
        <Text style={styles.sub}>Bookmarked events appear here.</Text>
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
