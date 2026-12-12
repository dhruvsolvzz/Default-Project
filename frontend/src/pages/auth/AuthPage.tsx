import { useState } from "react";
import { AuthForm } from "../../components/auth/AuthForm";
import { useNavigate } from "react-router-dom";

export function AuthPage() {
  const [user, setUser] = useState<any>(null);
  const [token, setToken] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleAuthComplete = (user: any, tok: string | null) => {
    setUser(user);
    setToken(tok);
    if (tok) navigate("/workspace");
  };

  return (
    <div className="page auth-page">
      <h1>Knowledge Studio</h1>
      <AuthForm onAuthComplete={handleAuthComplete} />
      {user && (
        <p>
          Welcome, {user.email}!{" "}
          <button
            onClick={() => {
              setUser(null);
              setToken(null);
              navigate("/auth");
            }}
          >
            Logout
          </button>
        </p>
      )}
    </div>
  );
}