import { useEffect, useState } from "react";
import { useParams, useNavigate, useSelector, useDispatch } from "react-redux";
import { logout, selectCurrentUser } from "../../store";
import { listWorkspaces, createWorkspace } from "../../api/service";
import { selectToken } from "../../store/selectors";

export function WorkspacesList() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [token, setToken] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    // Read token from store or cookies
    const storedToken = localStorage.getItem("token");
    if (storedToken) setToken(storedToken);
  }, []);

  useEffect(() => {
    if (token) {
      listWorkspaces(token).then(setWorkspaces).catch(() => setWorkspaces([]));
    }
  }, [token]);

  const handleCreate = async (name: string, description?: string) => {
    try {
      const ws = await createWorkspace(name, description, token);
      setWorkspaces(prev => [ws, ...prev]);
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <div className="workspaces-page">
      <h2>Workspaces</h2>
      <div style={{ marginBottom: "1rem" }}>
        <input
          placeholder="Workspace name"
          ref={input => (input && (input as HTMLInputElement).focus())}
        />
        <select>
          <option value="">-- Description --</option>
          <option value="My knowledge base">My knowledge base</option>
          <option value="Project XYZ">Project XYZ</option>
        </select>
        <button onClick={() => handleCreate("New Workspace", "Description")}>
          Create
        </button>
      </div>
      <ul>
        {workspaces.map((ws) => (
          <li key={ws.id}>{ws.name}</li>
        ))}
      </ul>
    </div>
  );
}