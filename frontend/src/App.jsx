import React from "react";
import { useCallback, useEffect, useState } from 'react';

const API_BASE = 'http://127.0.0.1:8000';
const pretty = (value) => value == null ? '—' : value;

export default function App() {
  const [overview, setOverview] = useState(null);
  const [services, setServices] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [selected, setSelected] = useState(null);
  const [apiStatus, setApiStatus] = useState('Connecting');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    try {
      const [healthRes, overviewRes, servicesRes, incidentsRes] = await Promise.all([
        fetch(`${API_BASE}/api/health`), fetch(`${API_BASE}/api/overview`),
        fetch(`${API_BASE}/api/services`), fetch(`${API_BASE}/api/incidents`),
      ]);
      if (![healthRes, overviewRes, servicesRes, incidentsRes].every(r => r.ok)) throw new Error('One or more API requests failed');
      const [health, overviewData, serviceData, incidentData] = await Promise.all([
        healthRes.json(), overviewRes.json(), servicesRes.json(), incidentsRes.json(),
      ]);
      setApiStatus(`Connected · ${health.status}`);
      setOverview(overviewData); setServices(serviceData); setIncidents(incidentData); setError('');
      if (selected) {
        const detailRes = await fetch(`${API_BASE}/api/incidents/${selected}`);
        if (detailRes.ok) setSelectedDetail(await detailRes.json());
      }
    } catch (err) { setApiStatus('Backend unavailable'); setError('Start the FastAPI backend and refresh this page.'); }
  }, [selected]);

  const [selectedDetail, setSelectedDetail] = useState(null);
  useEffect(() => { loadData(); }, [loadData]);

  async function runScenario(scenario) {
    setBusy(true); setNotice(''); setError('');
    try {
      const response = await fetch(`${API_BASE}/api/simulation/trigger`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scenario }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Simulation failed');
      setNotice(data.detection.detected ? `Incident detected: ${data.detection.probable_root_cause}` : data.detection.message);
      await loadData();
      if (data.detection.incident_id) {
        const detail = await fetch(`${API_BASE}/api/incidents/${data.detection.incident_id}`);
        if (detail.ok) { setSelected(data.detection.incident_id); setSelectedDetail(await detail.json()); }
      }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function resetScenario() {
    setBusy(true); setSelected(null); setSelectedDetail(null);
    try {
      const response = await fetch(`${API_BASE}/api/simulation/reset`, { method: 'POST' });
      if (!response.ok) throw new Error('Reset failed');
      setNotice('Simulation reset. All services are back to baseline telemetry.');
      await loadData();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function openIncident(id) {
    const response = await fetch(`${API_BASE}/api/incidents/${id}`);
    if (response.ok) { setSelected(id); setSelectedDetail(await response.json()); }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-mark">CB</div>
        <div><p className="eyebrow">OPERATIONS CONTROL CENTER</p><h1>CHA-BAGAN <span>OPS AI</span></h1></div>
        <div className="connection"><i />{apiStatus}</div>
      </header>
      <section className="intro">
        <p className="eyebrow">MILESTONE 2 · INCIDENT INTELLIGENCE ENGINE</p>
        <h2>Service operations overview</h2>
        <p>Simulate service telemetry, detect failures and inspect evidence based incident attribution.</p>
      </section>
      {notice && <div className="notice">{notice}</div>}
      {error && <div className="alert">{error}</div>}
      <section className="metric-grid">
        <article className="metric-card"><span>Monitored services</span><strong>{pretty(overview?.service_count)}</strong><small>Fictional local environment</small></article>
        <article className="metric-card"><span>Active incidents</span><strong>{pretty(overview?.active_incidents)}</strong><small className="warning-text">Requires investigation</small></article>
        <article className="metric-card"><span>Healthy services</span><strong>{pretty(overview?.healthy_services)}</strong><small>Latest telemetry snapshot</small></article>
      </section>
      <section className="panel action-panel">
        <div><p className="eyebrow">CONTROLLED SCENARIO</p><h3>Run an incident simulation</h3><p className="muted">Inject synthetic ledger connection pool saturation and check whether the rules detect the downstream payment failures.</p></div>
        <div className="actions">
          <button className="primary-button" disabled={busy} onClick={() => runScenario('ledger_pool_saturation')}>{busy ? 'Running…' : 'Inject ledger incident'}</button>
          <button className="secondary-button" disabled={busy} onClick={resetScenario}>Reset to baseline</button>
        </div>
      </section>
      <section className="panel">
        <div className="panel-heading"><div><p className="eyebrow">SERVICE INVENTORY</p><h3>Eight monitored services</h3></div><span className="subtle-label">Synthetic telemetry</span></div>
        <div className="table-wrap"><table><thead><tr><th>Service</th><th>Status</th><th>Latency</th><th>Error rate</th><th>Connections</th></tr></thead><tbody>
          {services.map(s => <tr key={s.service_id}><td><strong>{s.display_name}</strong><small className="cell-sub">{s.service_id}</small></td><td><span className={`service-status ${s.telemetry?.status || 'unknown'}`}>{s.telemetry?.status || 'unknown'}</span></td><td>{s.telemetry?.latency_ms ?? '—'} ms</td><td>{s.telemetry?.error_rate ?? '—'}%</td><td>{s.telemetry ? `${s.telemetry.active_connections}/${s.telemetry.max_connections}` : '—'}</td></tr>)}
        </tbody></table></div>
      </section>
      <section className="panel">
        <div className="panel-heading"><div><p className="eyebrow">DETECTION RESULTS</p><h3>Incidents</h3></div><span className="subtle-label">Persisted in SQLite</span></div>
        {incidents.length ? incidents.map(i => <button className="incident-row" key={i.incident_id} onClick={() => openIncident(i.incident_id)}><span><strong>{i.title}</strong><small>{i.incident_id} · {i.affected_service}</small></span><span className="status-pill">{i.severity} · {i.status}</span></button>) : <p className="muted empty-state">No incidents detected. Run the ledger incident simulation to test detection.</p>}
      </section>
      {selectedDetail && <section className="panel"><div className="panel-heading"><div><p className="eyebrow">INCIDENT INVESTIGATION</p><h3>{selectedDetail.incident.title}</h3></div><span className="status-pill">{selectedDetail.incident.severity}</span></div><p className="root-cause"><strong>Probable root cause:</strong> {selectedDetail.incident.probable_root_cause}</p><p className="muted">{selectedDetail.incident.summary}</p><h4>Supporting evidence</h4>{selectedDetail.evidence.map(e => <div className="evidence-item" key={e.evidence_id}><strong>{e.service_id} · {e.evidence_type}</strong><p>{e.observation}</p><small>Measured: {e.measured_value} · Threshold: {e.threshold_value}</small></div>)}</section>}
      <footer>CHA-BAGAN OPS AI <span>Milestone 2 · Synthetic telemetry and rule based detection</span></footer>
    </main>
  );
}
