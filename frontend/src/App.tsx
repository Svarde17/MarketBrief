import { useEffect, useState } from "react";
import { getCurrentUser, type User } from "./api/auth";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { SignupPage } from "./pages/SignupPage";

type AuthView = "login" | "signup";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<AuthView>(() =>
    window.location.pathname === "/signup" ? "signup" : "login"
  );

  useEffect(() => {
    let active = true;
    getCurrentUser()
      .then((current) => {
        if (active) setUser(current);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <div className="loading-screen">Checking session...</div>;
  }

  if (!user) {
    if (view === "signup") {
      return (
        <SignupPage
          onSuccess={(u) => setUser(u)}
          onSwitchToLogin={() => setView("login")}
        />
      );
    }
    return (
      <LoginPage
        onSuccess={(u) => setUser(u)}
        onSwitchToSignup={() => setView("signup")}
      />
    );
  }

  return <DashboardPage user={user} onLoggedOut={() => setUser(null)} />;
}

export default App;
