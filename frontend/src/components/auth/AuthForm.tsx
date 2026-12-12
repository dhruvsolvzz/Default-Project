import { useState, useNavigate } from "react";
import { register, login } from "../../api/service";

interface AuthFormProps {
  onAuthComplete: (user: any, token: string) => void;
}

export function AuthForm({ onAuthComplete }: AuthFormProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState<"register" | "login">("login");
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      if (mode === "register") {
        const resp = await register({ email, password });
        onAuthComplete(resp.user, ""); // register doesn't return token
      } else {
        const resp = await login({ email, password });
        onAuthComplete(resp.user, resp.access_token);
      }
      navigate("/workspace");
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="auth-form">
      <h2>{mode === "register" ? "Register" : "Login"}</h2>
      {error && <p className="error">{error}</p>}
      <form onSubmit={handleSubmit}>
        <input
          placeholder="Email"
          value={email}
          onChange={e => setEmail(e.target.value)}
          required
        />
        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          required
        />
        <button type="submit">{mode === "register" ? "Create Account" : "Login"}</button>
        <button
          type="button"
          onClick={() => setMode(m => (m === "register" ? "login" : "register"))}
          style={{ marginLeft: "1rem" }}
        >
          {mode === "register" ? "Have an account? Login" : "Create account"}
        </button>
      </form>
    </div>
  );
}