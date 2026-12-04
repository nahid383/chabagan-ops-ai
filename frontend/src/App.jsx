import React from 'react';
import { useEffect, useState } from 'react';

const API_BASE = 'http://127.0.0.1:8000';

export default function App() {
  const [apiStatus, setApiStatus] = useState('Checking backend...');
  const [incident, setIncident] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    async function loadBackend() {
      try {
        const healthResponse = await fetch(`${API_BASE}/api/health`);
        if (!healthResponse.ok) throw new Error('Health check failed');
        const health = await healthResponse.json();
        setApiStatus(`Connected • ${health.status}`);

        const incidentResponse = await fetch(`${API_BASE}/api/demo/incident`);
        if (!incidentResponse.ok) throw new Error('Incident request failed');
        setIncident(await incidentResponse.json());
      } catch (err) {
        setApiStatus('Backend unavailable');
        setError('Start the FastAPI backend, then refresh this page.');
      }
    }
    loadBackend();
  }, []);

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-mark">CB</div>
        <div>
          <p className="eyebrow">OPERATIONS CONTROL CENTER</p>
          <h1>CHA-BAGAN <span>OPS AI</span></h1>
        </div>
        <div className="connection"><i />{apiStatus}</div>
      </header>

      <section className="intro">
        <p className="eyebrow">SERVICE RELIABILITY INTELLIGENCE</p>
        <h2>Incident overview</h2>
        <p>Observe system health, investigate incidents and verify recovery.</p>
      </section>

      <section className="metric-grid" aria-label="Service overview">
        <article className="metric-card"><span>Monitored services</span><strong>8</strong><small>Demo environment</small></article>
        <article className="metric-card"><span>Active incidents</span><strong>1</strong><small className="warning-text">Investigation required</small></article>
        <article className="metric-card"><span>AI integration</span><strong>Pending</strong><small>Rule engine comes first</small></article>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div><p className="eyebrow">DEMO DATA</p><h3>Latest incident</h3></div>
          <span className="status-pill">Investigating</span>
        </div>
        {incident ? (
          <div className="incident-content">
            <div className="incident-id">{incident.incident_id} · {incident.severity}</div>
            <h2>{incident.title}</h2>
            <p>{incident.summary}</p>
            <div className="incident-footer"><span>Affected service</span><strong>{incident.affected_service}</strong></div>
          </div>
        ) : <p className="muted">{error || 'Loading incident...'}</p>}
      </section>

      <footer>CHA-BAGAN OPS AI <span>Milestone 1 · Foundation build</span></footer>
    </main>
  );
}
