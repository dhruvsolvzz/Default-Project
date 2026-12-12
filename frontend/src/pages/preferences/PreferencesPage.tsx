import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { selectToken, selectPreferences } from "../../store/selectors";
import { getPreferences, updatePreferences } from "../../api/service";

export function PreferencesPage() {
  const [token, setToken] = useState<string | null>(null);
  const [preferences, setPreferences] = useState<{
    theme: "light" | "dark";
    font_size: number;
    line_height: number;
    auto_scroll: boolean;
  }>({ theme: "light", font_size: 16, line_height: 1.5, auto_scroll: false });
  const dispatch = useDispatch();

  useEffect(() => {
    const storedToken = localStorage.getItem("token");
    if (storedToken) setToken(storedToken);
  }, []);

  useEffect(() => {
    if (token) {
      getPreferences(token).then(p => setPreferences(p)).catch(console.error);
    }
  }, [token]);

  const handleUpdate = async (updates: Partial<typeof preferences>) => {
    if (!token) return;
    try {
      const updated = await updatePreferences(updates, token);
      setPreferences(updated);
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <div className="preferences-page">
      <h2>Preferences</h2>
      
      <div style={{ marginBottom: "1rem" }}>
        <label>
          <span>Theme</span>
          <select
            value={preferences.theme}
            onChange={e =>
              setPreferences(prev => ({ ...prev, theme: e.target.value as "light" | "dark" }))
            }
          >
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </select>
        </label>
        <label>
          <span>Font size</span>
          <input
            type="number"
            value={preferences.font_size}
            onChange={e =>
              setPreferences(prev => ({ ...prev, font_size: Number(e.target.value || 16) }))
            }
            min="10"
            max="30"
          />
        </label>
        <label>
          <span>Line height</span>
          <input
            type="number"
            value={preferences.line_height}
            onChange={e =>
              setPreferences(prev => ({ ...prev, line_height: Number(e.target.value || 1.5) }))
            }
            min="1.0"
            max="2.5"
            step="0.1"
          />
        </label>
      </div>

      <div>
        <label>
          <span>Auto scroll</span>
          <input
            type="checkbox"
            checked={preferences.auto_scroll}
            onChange={e =>
              setPreferences(prev => ({ ...prev, auto_scroll: e.target.checked }))
            }
          />
        </label>
      </div>

      <button
        onClick={async () => {
          if (!token) return;
          try {
            const updated = await updatePreferences(
              {
                theme: preferences.theme,
                font_size: preferences.font_size,
                line_height: preferences.line_height,
                auto_scroll: preferences.auto_scroll,
              },
              token
            );
            setPreferences(updated);
          } catch (e: any) {
            alert(e.message);
          }
        }}
      >
        Save Preferences
      </button>
    </div>
  );
}