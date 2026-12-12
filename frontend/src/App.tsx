import { BrowserRouter as Router, Route, Routes, Link, useNavigate } from "react-router-dom";
import "./style.css";
import { ThemeProvider } from "styled-components";
import { lightTheme, darkTheme } from "./style";
import { AuthPage } from "./pages/auth/AuthPage";
import { SourcesPage } from "./pages/sources/SourcesPage";
import { PreferencesPage } from "./pages/preferences/PreferencesPage";
import { WorkspacesList } from "./components/workspace/WorkspacesList";

function App() {
  const navigate = useNavigate();

  // Simple auth check - if no token, redirect to auth
  const token = localStorage.getItem("token");

  if (!token && navigate.pathname !== "/auth") {
    navigate("/auth");
    return null;
  }

  return (
    <ThemeProvider theme={lightTheme}>
      <Router>
        <div className="app">
          <nav>
            <ul>
              <li><Link to="/">Home</Link></li>
              <li><Link to="/auth">Auth</Link></li>
              <li><Link to="/workspace">Workspaces</Link></li>
              <li><Link to="/sources">Sources</Link></li>
              <li><Link to="/preferences">Preferences</Link></li>
            </ul>
          </nav>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/workspace" element={<WorkspacesList />} />
            <Route path="/sources" element={<SourcesPage />} />
            <Route path="/preferences" element={<PreferencesPage />} />
          </Routes>
        </div>
      </Router>
    </ThemeProvider>
  );
}

export default App;