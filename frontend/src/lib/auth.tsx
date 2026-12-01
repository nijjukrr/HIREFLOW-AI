import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, type PropsWithChildren, useContext, useState } from "react";
import { api, type User } from "./api";

type AuthContextValue = {
  user?: User;
  loading: boolean;
  authenticated: boolean;
  setToken: (token: string) => void;
  signOut: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  const queryClient = useQueryClient();
  const [token, setTokenState] = useState<string | null>(() =>
    localStorage.getItem("hireflow_token"),
  );
  const userQuery = useQuery({
    queryKey: ["me", token],
    queryFn: () => api<User>("/auth/me"),
    enabled: Boolean(token),
    retry: false,
  });

  function setToken(token: string) {
    localStorage.setItem("hireflow_token", token);
    setTokenState(token);
  }

  function signOut() {
    localStorage.removeItem("hireflow_token");
    setTokenState(null);
    queryClient.clear();
    window.location.assign("/login");
  }

  return (
    <AuthContext.Provider
      value={{
        user: userQuery.data,
        loading: userQuery.isLoading,
        authenticated: Boolean(token && userQuery.data),
        setToken,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}

