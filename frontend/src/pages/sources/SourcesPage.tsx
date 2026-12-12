import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { useDispatch, useSelector } from "react-redux";
import { selectToken } from "../../store/selectors";
import { listSources, createSource, getSourceStatus, deleteSource } from "../../api/service";
import { selectCurrentUser } from "../../store";

export function SourcesPage() {
  const workspaceId = useParams<{ workspaceId: string }>().workspaceId;
  const [token, setToken] = useState<string | null>(null);
  const [sources, setSources] = useState<Array<{
    id: string;
    type: string;
    status: string;
    created_at: string;
    metadata: Record<string, any>;
  }>>([]);
  const [status, setStatus] = useState<Record<string, { status: string; created_at: string }>>({});
  const dispatch = useDispatch();
  const user = useSelector(selectCurrentUser);

  useEffect(() => {
    const storedToken = localStorage.getItem("token");
    if (storedToken) setToken(storedToken);
  }, []);

  useEffect(() => {
    if (token && workspaceId) {
      listSources(workspaceId, token).then(setSources).catch(console.error);
    }
  }, [token, workspaceId]);

  useEffect(() => {
    // Refresh status for all sources
    if (sources.length > 0 && token) {
      sources.forEach(s => {
        getSourceStatus(s.id, token).then(sst => {
          setStatus(prev => ({
            ...prev,
            [s.id]: { status: sst.status, created_at: sst.created_at || prev[s.id]?.created_at }
          }));
        });
      });
    }
  }, [sources, token]);

  const handleCreateSource = async (e: React.FormEvent, sourceType: "pdf" | "url" | "text", file?: File, url?: string, content?: string) => {
    e.preventDefault();
    try {
      const src = await createSource(sourceType, file, url, content, token);
      setSources(prev => [src, ...prev]);
      // Refresh status
      if (token) {
        getSourceStatus(src.id, token).then(sst => {
          setStatus(prev => ({
            ...prev,
            [src.id]: { status: sst.status, created_at: sst.created_at }
          }));
        });
      }
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <div className="sources-page">
      <h2>Sources ({sources.length})</h2>
      
      {/* Create source form */}
      <div style={{ marginBottom: "1.5rem", background: "#f8f9fa", padding: "1rem", borderRadius: "4px" }}>
        <h3>Add New Source</h3>
        <form onSubmit={(e) => handleCreateSource(e, "text", undefined, undefined, "Sample text content")}>
          <select>
            <option value="text">Text content</option>
            <option value="url">URL</option>
            <option value="pdf">PDF file</option>
          </select>
          <button type="submit">Create</button>
        </form>
      </div>

      {sources.map((s) => (
        <div key={s.id} style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid #e2e8f0", borderRadius: "4px" }}>
          <div style={{ fontWeight: 500 }}>{s.type}: {s.status}</div>
          <div style={{ fontSize: "0.8rem", color: "#64748b" }}>{new Date(s.created_at).toLocaleDateString()}</div>
          <button
            style={{ marginRight: "0.5rem" }}
            onClick={() => {
              if (token) {
                getSourceStatus(s.id, token).then(sst => {
                  setStatus(prev => ({
                    ...prev,
                    [s.id]: { status: sst.status, created_at: sst.created_at }
                  }));
                });
              }
            }}
          >
            Status
          </button>
          <button
            style={{ marginLeft: "0.5rem" }}
            onClick={() => {
              if (token && confirm(`Delete source ${s.id}?`)) {
                deleteSource(s.id, token).then(() => {
                  setSources(prev => prev.filter(x => x.id !== s.id));
                  deleteStatus(s.id);
                });
              }
            }}
          >
            Delete
          </button>
        </div>
      ))}
    </div>
  );
}