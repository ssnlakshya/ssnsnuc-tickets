import { useRouter } from "expo-router";
import { Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";
import { useAuthStore } from "@/store/authStore";

export default function ProfileScreen() {
  const router = useRouter();
  const { user, logout } = useAuthStore();

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.card}>
        {user ? (
          <>
            <Text style={styles.title}>{user.profile?.full_name || user.email}</Text>
            <Text style={styles.sub}>{user.email}</Text>
            <Text style={styles.badge}>{user.profile?.institution || "SSN"}</Text>
            <Pressable style={styles.logoutBtn} onPress={() => void logout()}>
              <Text style={styles.logoutText}>Sign Out</Text>
            </Pressable>
          </>
        ) : (
          <>
            <Text style={styles.title}>Sign in to SSN SNUC Tickets</Text>
            <Text style={styles.sub}>Access your digital QR tickets and campus bookings.</Text>
            <Pressable style={styles.primaryBtn} onPress={() => router.push("/login")}>
              <Text style={styles.primaryText}>Sign In</Text>
            </Pressable>
          </>
        )}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B", padding: 16 },
  card: {
    marginTop: 16,
    padding: 20,
    borderRadius: 20,
    backgroundColor: "#121217",
    borderWidth: 1,
    borderColor: "#27272F",
  },
  title: { color: "#FAFAFA", fontSize: 20, fontWeight: "800" },
  sub: { color: "#A1A1AA", marginTop: 6, fontSize: 14 },
  badge: { color: "#818CF8", marginTop: 10, fontWeight: "700", fontSize: 12 },
  primaryBtn: {
    marginTop: 16,
    backgroundColor: "#6366F1",
    borderRadius: 999,
    paddingVertical: 12,
    alignItems: "center",
  },
  primaryText: { color: "#FFF", fontWeight: "700" },
  logoutBtn: {
    marginTop: 18,
    borderColor: "#EF4444",
    borderWidth: 1,
    borderRadius: 999,
    paddingVertical: 10,
    alignItems: "center",
  },
  logoutText: { color: "#EF4444", fontWeight: "700" },
});
