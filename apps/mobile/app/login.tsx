import { useState } from "react";
import { useRouter } from "expo-router";
import { Pressable, SafeAreaView, StyleSheet, Text, TextInput, View } from "react-native";
import type { TokenPairResponse } from "@ssnsnuc/shared-types";
import { ApiClientError } from "@ssnsnuc/api-client";
import { mobileApi } from "@/lib/api";
import { useAuthStore } from "@/store/authStore";

export default function MobileLoginScreen() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleLogin = async () => {
    setError(null);
    setLoading(true);
    try {
      const resp = await mobileApi.post<TokenPairResponse>("/api/v1/auth/login", {
        email,
        password,
        device_info: "expo-mobile",
      });
      await setSession(resp.access_token, resp.refresh_token, resp.user);
      router.replace("/(tabs)");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.title}>Student Sign In</Text>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        <TextInput
          style={styles.input}
          placeholder="you@ssn.edu.in"
          placeholderTextColor="#71717A"
          autoCapitalize="none"
          keyboardType="email-address"
          value={email}
          onChangeText={setEmail}
        />
        <TextInput
          style={styles.input}
          placeholder="Password"
          placeholderTextColor="#71717A"
          secureTextEntry
          value={password}
          onChangeText={setPassword}
        />
        <Pressable style={styles.btn} onPress={() => void handleLogin()} disabled={loading}>
          <Text style={styles.btnText}>{loading ? "Signing in..." : "Sign In"}</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#09090B", justifyContent: "center", padding: 16 },
  card: { padding: 24, borderRadius: 24, backgroundColor: "#121217", borderWidth: 1, borderColor: "#27272F" },
  title: { color: "#FAFAFA", fontSize: 22, fontWeight: "800", marginBottom: 16 },
  error: { color: "#F87171", marginBottom: 12, fontSize: 13 },
  input: {
    backgroundColor: "#09090B",
    borderWidth: 1,
    borderColor: "#27272F",
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    color: "#FAFAFA",
    marginBottom: 12,
  },
  btn: { backgroundColor: "#6366F1", borderRadius: 999, paddingVertical: 14, alignItems: "center", marginTop: 4 },
  btnText: { color: "#FFF", fontWeight: "700" },
});
