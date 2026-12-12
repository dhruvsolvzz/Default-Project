export function HomePage() {
  return (
    <div className="home-page">
      <h1>Welcome to Knowledge Studio</h1>
      <p>
        A multi-tenant AI knowledge workspace. Use the navigation above to:
      </p>
      <ul>
        <li>Register or login (Auth)</li>
        <li>Create and manage workspaces</li>
        <li>Upload and ingest sources (PDF, URL, text)</li>
        <li>View source status and summaries</li>
        <li>Set preferences (theme, font size, etc.)</li>
      </ul>
    </div>
  );
}