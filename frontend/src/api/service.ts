/**
 * API service for Knowledge Studio frontend.
 * All endpoints communicate with the FastAPI backend.
 * 
 * NOTE: In production, use proper auth token management.
 * The backend uses JWT via OAuth2PasswordBearer at /auth/login.
 */

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export interface User {
  id: string;
  email: string;
}

export interface AuthCredentials {
  email: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RegisterResponse {
  user_id: string;
  email: string;
}

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
}

export interface WorkspaceMember {
  user_id: string;
  email: string;
  role: "owner" | "admin" | "editor" | "viewer";
}

export interface Source {
  id: string;
  type: "pdf" | "url" | "text";
  status: "processing" | "completed" | "failed";
  created_at: string;
  metadata?: Record<string, any>;
}

export interface SourceListItem {
  source_id: string;
  type: string;
  status: string;
  created_at: string | null;
  metadata: Record<string, any>;
}

export interface SourceListResponse {
  total: number;
  sources: SourceListItem[];
}

export interface IngestionJob {
  source_id: string;
  kind: "pdf" | "url" | "text";
  status: "processing" | "completed" | "failed";
  payload?: string;
  result?: string;
}

export interface Preferences {
  theme: "light" | "dark";
  font_size: number;
  line_height: number;
  auto_scroll: boolean;
}

export interface ProgressInfo {
  source_id: string;
  last_chunk_index: number;
  last_read_time: string | null;
  completion_percent: number;
}

export interface SummaryResponse {
  source_id: string;
  summary: string;
  method: "extractive" | "abstractive";
  chunks_used: number;
}

export interface AskResponse {
  source_id: string;
  question: string;
  answer: string;
  method: "extractive" | "abstractive";
  chunks_used: number;
  score: number;
}

// Auth endpoints
export async function register(credentials: AuthCredentials): Promise<RegisterResponse> {
  const res = await fetch(`${BASE_URL}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(credentials),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Registration failed");
  }
  return res.json();
}

export async function login(credentials: AuthCredentials): Promise<LoginResponse> {
  const res = await fetch(`${BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(credentials),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Login failed");
  }
  return res.json();
}

// Workspace endpoints
export async function listWorkspaces(token: string): Promise<Workspace[]> {
  const res = await fetch(`${BASE_URL}/api/v1/workspaces/`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to list workspaces");
  return res.json();
}

export async function createWorkspace(name: string, description?: string, token?: string): Promise<Workspace> {
  const res = await fetch(`${BASE_URL}/api/v1/workspaces/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ name, description }),
  });
  if (!res.ok) throw new Error("Failed to create workspace");
  return res.json();
}

// Source endpoints
export async function createSource(
  sourceType: "pdf" | "url" | "text",
  file?: File,
  url?: string,
  content?: string,
  token?: string
): Promise<Source> {
  const formData = new FormData();
  if (file) formData.append("file", file);
  if (url) formData.append("url", url);
  if (content) formData.append("content", content);
  formData.append("source_type", sourceType);

  const res = await fetch(`${BASE_URL}/api/v1/sources/`, {
    method: "POST",
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to create source");
  }
  return res.json();
}

export async function listSources(workspaceId: string, token: string): Promise<SourceListResponse> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/?workspace_id=${workspaceId}`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to list sources");
  return res.json();
}

export async function deleteSource(sourceId: string, token: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/${sourceId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to delete source");
}

// Source status
export async function getSourceStatus(sourceId: string, token: string): Promise<Source> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/${sourceId}/status`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to get source status");
  return res.json();
}

// Preferences endpoints
export async function getPreferences(token: string): Promise<Preferences> {
  const res = await fetch(`${BASE_URL}/api/v1/preferences`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to get preferences");
  return res.json();
}

export async function updatePreferences(prefs: Partial<Preferences>, token: string): Promise<Preferences> {
  const res = await fetch(`${BASE_URL}/api/v1/preferences`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(prefs),
  });
  if (!res.ok) throw new Error("Failed to update preferences");
  return res.json();
}

// Reading progress endpoints
export async function getSourceProgress(sourceId: string, token: string): Promise<ProgressInfo> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/${sourceId}/progress`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to get source progress");
  return res.json();
}

export async function updateSourceProgress(
  sourceId: string,
  lastChunkIndex: number,
  completionPercent: number,
  token: string
): Promise<ProgressInfo> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/${sourceId}/progress`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ last_chunk_index: lastChunkIndex, completion_percent: completionPercent }),
  });
  if (!res.ok) throw new Error("Failed to update source progress");
  return res.json();
}

// Summary and QA endpoints
export async function generateSummary(sourceId: string, token: string): Promise<SummaryResponse> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/${sourceId}/summary`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to generate summary");
  return res.json();
}

export async function askQuestion(sourceId: string, question: string, token: string): Promise<AskResponse> {
  const res = await fetch(`${BASE_URL}/api/v1/sources/${sourceId}/ask`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) throw new Error("Failed to ask question");
  return res.json();
}