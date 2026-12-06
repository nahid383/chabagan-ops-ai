import React, { useCallback, useEffect, useState } from 'react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\\/+$/, '');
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
  const [analysisBusy, setAnalysisBusy] = useState(false);
  const [remediationActions, setRemediationActions] = useState([]);
  const [remediationBusy, setRemediationBusy] = useState(false);
  const [historyHours, setHistoryHours] = useState(6);
  const [historyService, setHistoryService] = useState('ledger-service');
  const [historyData, setHistoryData] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState('');
  const [lastHistoryRefresh, setLastHistoryRefresh] = useState(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [activePage, setActivePage] = useState('dashboard');
  const [anomalyData, setAnomalyData] = useState(null);
  const [anomalyError, setAnomalyError] = useState('');
  const [predictionData, setPredictionData] = useState(null);
  const [predictionHours, setPredictionHours] = useState(6);
  const [predictionService, setPredictionService] = useState('all');
  const [predictionError, setPredictionError] = useState('');
  const [predictionLoading, setPredictionLoading] = useState(false);
  const [correlationData, setCorrelationData] = useState(null);
  const [correlationWindow, setCorrelationWindow] = useState(60);
  const [correlationError, setCorrelationError] = useState('');
  const [correlationLoading, setCorrelationLoading] = useState(false);
  const [auditRecords, setAuditRecords] = useState([]);
  const [auditEvents, setAuditEvents] = useState([]);
  const [auditError, setAuditError] = useState('');
  const [categories, setCategories] = useState([]);
  const [categoryError, setCategoryError] = useState('');
  const [opsToken, setOpsToken] = useState('');
  const [categoryForm, setCategoryForm] = useState({category_id:'',name:'',description:'',service_id:'payments-api',metric:'cpu_percent',warning_threshold:'70',critical_threshold:'95',unit:'%',auto_remediation_enabled:false});
  const [injectCategoryId, setInjectCategoryId] = useState('');
  const [injectValue, setInjectValue] = useState('72');
  const [categoryBusy, setCategoryBusy] = useState(false);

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
      // Automatically open the newest incident so the AI analysis control
      // is visible immediately, without requiring an extra row click.
      const incidentToOpen = selected || incidentData?.[0]?.incident_id;
      if (incidentToOpen) {
        const detailRes = await fetch(`${API_BASE}/api/incidents/${incidentToOpen}`);
        if (detailRes.ok) {
          setSelected(incidentToOpen);
          setSelectedDetail(await detailRes.json());
          const actionsRes = await fetch(`${API_BASE}/api/incidents/${incidentToOpen}/remediation/actions`);
          setRemediationActions(actionsRes.ok ? await actionsRes.json() : []);
        }
      } else {
        setSelected(null);
        setSelectedDetail(null);
        setRemediationActions([]);
      }
    } catch (err) { setApiStatus('Backend unavailable'); setError('Start the FastAPI backend and refresh this page.'); }
  }, [selected]);

  const [selectedDetail, setSelectedDetail] = useState(null);
  const [forensicReport, setForensicReport] = useState(null);
  const [forensicLoading, setForensicLoading] = useState(false);
  const [forensicError, setForensicError] = useState('');
  const [sliReport, setSliReport] = useState(null);
  const [sliError, setSliError] = useState('');
  useEffect(() => {
    if (!selectedDetail?.incident?.incident_id) { setSliReport(null); return; }
    let cancelled = false;
    fetch(`${API_BASE}/api/sli?service_id=payments-api&slo_target=99.9`)
      .then(async response => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Could not load SLI');
        return data;
      })
      .then(data => { if (!cancelled) { setSliReport(data); setSliError(''); } })
      .catch(err => { if (!cancelled) setSliError(err.message); });
    return () => { cancelled = true; };
  }, [selectedDetail?.incident?.incident_id]);
  useEffect(() => {
    if (!selectedDetail?.incident?.incident_id) {
      setForensicReport(null);
      return;
    }
    let cancelled = false;
    setForensicLoading(true);
    setForensicError('');
    fetch(`${API_BASE}/api/incidents/${selectedDetail.incident.incident_id}/forensics`)
      .then(async response => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Could not load forensic context');
        return data;
      })
      .then(data => { if (!cancelled) setForensicReport(data); })
      .catch(err => { if (!cancelled) setForensicError(err.message); })
      .finally(() => { if (!cancelled) setForensicLoading(false); });
    return () => { cancelled = true; };
  }, [selectedDetail?.incident?.incident_id]);
  useEffect(() => { loadData(); }, [loadData]);

  const loadTelemetryHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError('');
    try {
      const params = new URLSearchParams({ hours: String(historyHours) });
      if (historyService !== 'all') params.set('service_id', historyService);
      const response = await fetch(`${API_BASE}/api/telemetry/history?${params.toString()}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load telemetry history');
      setHistoryData(data.points || []);
      setLastHistoryRefresh(new Date());
    } catch (err) {
      setHistoryError(err.message);
      setHistoryData([]);
    } finally {
      setHistoryLoading(false);
    }
  }, [historyHours, historyService]);

  const loadAnomalies = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/anomalies/latest`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load anomaly findings');
      setAnomalyData(data);
      setAnomalyError('');
    } catch (err) { setAnomalyError(err.message); }
  }, []);

  useEffect(() => { loadTelemetryHistory(); }, [loadTelemetryHistory, services.length]);
  const loadPredictions = useCallback(async () => {
    setPredictionLoading(true);
    setPredictionError('');
    try {
      const params = new URLSearchParams({ hours: String(predictionHours) });
      if (predictionService !== 'all') params.set('service_id', predictionService);
      const response = await fetch(`${API_BASE}/api/predictions/risk?${params.toString()}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load predictive risk');
      setPredictionData(data);
    } catch (err) {
      setPredictionError(err.message);
      setPredictionData(null);
    } finally { setPredictionLoading(false); }
  }, [predictionHours, predictionService]);

  useEffect(() => { loadAnomalies(); }, [loadAnomalies, services.length]);
  const loadCorrelations = useCallback(async () => {
    setCorrelationLoading(true);
    setCorrelationError('');
    try {
      const response = await fetch(`${API_BASE}/api/incidents/correlations?window_minutes=${correlationWindow}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load incident correlations');
      setCorrelationData(data);
    } catch (err) {
      setCorrelationError(err.message);
      setCorrelationData(null);
    } finally { setCorrelationLoading(false); }
  }, [correlationWindow]);

  useEffect(() => { loadPredictions(); }, [loadPredictions, services.length]);
  const loadCategories = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/intelligence/categories`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load incident categories');
      setCategories(data.categories || []);
      setCategoryError('');
      if (!injectCategoryId && data.categories?.length) setInjectCategoryId(data.categories[0].category_id);
    } catch (err) { setCategoryError(err.message); }
  }, [injectCategoryId]);

  async function registerCategory(event) {
    event.preventDefault(); setCategoryBusy(true); setError(''); setNotice('');
    try {
      const response = await fetch(`${API_BASE}/api/developer/categories`, {
        method:'POST', headers:{'Content-Type':'application/json','x-ops-token':opsToken},
        body:JSON.stringify({...categoryForm,warning_threshold:Number(categoryForm.warning_threshold),critical_threshold:Number(categoryForm.critical_threshold)})
      });
      const data=await response.json(); if(!response.ok) throw new Error(data.detail || 'Category registration failed');
      setNotice(`Incident category ${data.category_id} registered.`); await loadCategories();
    } catch(err) { setError(err.message); } finally { setCategoryBusy(false); }
  }

  async function injectCustomIncident(event) {
    event.preventDefault(); setCategoryBusy(true); setError(''); setNotice('');
    try {
      const response=await fetch(`${API_BASE}/api/developer/incidents/inject`, {
        method:'POST', headers:{'Content-Type':'application/json','x-ops-token':opsToken},
        body:JSON.stringify({category_id:injectCategoryId,measured_value:Number(injectValue)})
      });
      const data=await response.json(); if(!response.ok) throw new Error(data.detail || 'Incident injection failed');
      const result=data.classification;
      setNotice(result.detected ? `Detected ${result.priority} incident. Decision: ${result.decision}.` : result.message);
      await loadData(); await loadAudit(); await loadCategories();
      if(result.incident_id) { const detail=await fetch(`${API_BASE}/api/incidents/${result.incident_id}`); if(detail.ok){setSelected(result.incident_id);setSelectedDetail(await detail.json());await refreshRemediation(result.incident_id);} }
    } catch(err) { setError(err.message); } finally { setCategoryBusy(false); }
  }

  const loadAudit = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/audit?limit=200`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load audit history');
      setAuditRecords(data.records || []);
      setAuditEvents(data.events || []);
      setAuditError('');
    } catch (err) { setAuditError(err.message); }
  }, []);

  useEffect(() => { loadCorrelations(); }, [loadCorrelations, services.length]);
  useEffect(() => { loadAudit(); }, [loadAudit]);
  useEffect(() => { loadCategories(); }, [loadCategories]);
  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = window.setInterval(() => {
      loadData();
      loadTelemetryHistory();
      loadAnomalies();
      loadPredictions();
      loadCorrelations();
      loadAudit();
      loadCategories();
    }, 15000);
    return () => window.clearInterval(timer);
  }, [autoRefresh, loadData, loadTelemetryHistory, loadAnomalies, loadPredictions, loadCorrelations, loadAudit, loadCategories]);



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
      await loadTelemetryHistory();
      await loadAnomalies(); await loadPredictions(); await loadCorrelations();
      if (data.detection.incident_id) {
        const detail = await fetch(`${API_BASE}/api/incidents/${data.detection.incident_id}`);
        if (detail.ok) {
          setSelected(data.detection.incident_id); setSelectedDetail(await detail.json());
          setRemediationActions([]);
        }
      }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }


  async function analyzeSelectedIncident() {
    if (!selected) return;
    setAnalysisBusy(true); setError(''); setNotice('');
    try {
      const response = await fetch(`${API_BASE}/api/incidents/${selected}/analyze`, { method: 'POST' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Analysis failed');
      setSelectedDetail(prev => prev ? { ...prev, latest_analysis: data } : prev);
      setNotice(`Analysis generated using ${data.analysis.provider}.`);
    } catch (err) { setError(err.message); }
    finally { setAnalysisBusy(false); }
  }


  async function refreshRemediation(incidentId = selected) {
    if (!incidentId) return;
    const response = await fetch(`${API_BASE}/api/incidents/${incidentId}/remediation/actions`);
    if (!response.ok) throw new Error('Could not load remediation actions');
    setRemediationActions(await response.json());
  }

  async function remediationRequest(path, body) {
    const response = await fetch(`${API_BASE}${path}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'Remediation request failed');
    return data;
  }

  async function createRemediationPlan() {
    if (!selected) return;
    setRemediationBusy(true); setError(''); setNotice('');
    try {
      const action = await remediationRequest(`/api/incidents/${selected}/remediation/plan`);
      await refreshRemediation(selected); await loadAudit();
      setNotice(`Remediation plan ${action.action_id} created and awaits human approval.`);
    } catch (err) { setError(err.message); }
    finally { setRemediationBusy(false); }
  }

  async function approveRemediation(actionId) {
    setRemediationBusy(true); setError(''); setNotice('');
    try {
      await remediationRequest(`/api/remediation/actions/${actionId}/approve`,
        { approved_by: 'demo-operator', note: 'Approved from Operations Control Center' });
      await refreshRemediation(); await loadAudit();
      setNotice('Remediation approved. Execution is now available.');
    } catch (err) { setError(err.message); }
    finally { setRemediationBusy(false); }
  }

  async function rejectRemediation(actionId) {
    setRemediationBusy(true); setError(''); setNotice('');
    try {
      await remediationRequest(`/api/remediation/actions/${actionId}/reject`,
        { rejected_by: 'demo-operator', note: 'Rejected from Operations Control Center' });
      await refreshRemediation(); await loadAudit();
      setNotice('Remediation rejected and recorded in the audit history.');
    } catch (err) { setError(err.message); }
    finally { setRemediationBusy(false); }
  }

  async function executeRemediation(actionId) {
    setRemediationBusy(true); setError(''); setNotice('');
    try {
      await remediationRequest(`/api/remediation/actions/${actionId}/execute`);
      await refreshRemediation(); await loadData(); await loadAudit();
      setNotice('Approved action executed in the simulated environment. Verify recovery next.');
    } catch (err) { setError(err.message); }
    finally { setRemediationBusy(false); }
  }

  async function verifyRemediation(actionId) {
    setRemediationBusy(true); setError(''); setNotice('');
    try {
      const action = await remediationRequest(`/api/remediation/actions/${actionId}/verify`);
      await refreshRemediation(); await loadData(); await loadAudit();
      setNotice(action.status === 'verified'
        ? 'Recovery verified. All checks passed and the incident was marked resolved.'
        : 'Recovery verification failed. The incident remains open.');
    } catch (err) { setError(err.message); }
    finally { setRemediationBusy(false); }
  }

  async function resetScenario() {
    setBusy(true); setSelected(null); setSelectedDetail(null); setRemediationActions([]);
    try {
      const response = await fetch(`${API_BASE}/api/simulation/reset`, { method: 'POST' });
      if (!response.ok) throw new Error('Reset failed');
      setNotice('Simulation reset. All services are back to baseline telemetry.');
      await loadData();
      await loadTelemetryHistory();
      await loadAnomalies(); await loadPredictions(); await loadCorrelations();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function openIncident(id) {
    const response = await fetch(`${API_BASE}/api/incidents/${id}`);
    if (response.ok) {
      setSelected(id); setSelectedDetail(await response.json());
      const actionResponse = await fetch(`${API_BASE}/api/incidents/${id}/remediation/actions`);
      setRemediationActions(actionResponse.ok ? await actionResponse.json() : []);
    }
  }

  return (
    <div className="workspace">
      <aside className="sidebar">
        <button type="button" className="sidebar-brand brand-button" onClick={() => setActivePage("dashboard")}>
          <span className="brand-mark">⌁</span>
          <span><strong>CHA-BAGAN</strong><small>OPS AI COMMAND CENTER</small></span>
        </button>
        <p className="sidebar-label">MAIN MENU</p>
        <nav className="side-nav" aria-label="Main navigation">
          {[
            ['dashboard','▦','Dashboard'],
            ['incidents','△','Incidents'],
            ['services','♧','Services'],
            ['topology','⌘','Service Topology'],
            ['telemetry','⌁','Telemetry'],
            ['analytics','▥','Performance Analytics'],
            ['investigations','✳','AI Investigations'],
            ['scenario','⚗','Scenario Lab'],
            ['categories','◇','Incident Categories'],
            ['recovery','⬡','Recovery & Approvals'],
            ['audit','◷','Audit History'],
            ['predictive','⌁','Predictive Intelligence'],
            ['correlations','⤳','Incident Correlation'],
          ].map(([id, icon, label]) => <button type="button" key={id}
              className={activePage === id ? 'active' : ''}
              onClick={() => setActivePage(id)}>
              <span>{icon}</span>{label}
          </button>)}
        </nav>
        <div className="sidebar-bottom">
          <div className="operator-mini"><span className="operator-avatar">OP</span><span><strong>Operator</strong><small>Site Reliability Engineer</small></span></div>
          <small className="version-label">CHA-BAGAN OPS AI v1.1 · DEMO</small>
        </div>
      </aside>
      <div className="main-column">
        <header className="topbar">
          <div className="topbar-title"><strong>{({dashboard:'Operations Center',incidents:'Incident Management',services:'Service Inventory',topology:'Service Topology',telemetry:'Telemetry Monitor',analytics:'Performance Analytics',investigations:'AI Investigations',scenario:'Scenario Lab',categories:'Incident Categories',recovery:'Recovery & Approvals',audit:'Audit History',predictive:'Predictive Intelligence',correlations:'Incident Correlation'})[activePage]}</strong><small>Monitor and manage your service mesh</small></div>
          <div className="topbar-right">
            <span className="environment-pill"><i />Simulation</span>
            <span className="connection"><i />{apiStatus}</span>
            <span className="operator-avatar">OP</span>
            <span className="operator-label"><strong>Operator</strong><small>Site Reliability Engineer</small></span>
          </div>
        </header>
      <main className="app-shell" data-active-page={activePage}>
      <section className="intro" id="dashboard" data-page="dashboard">
        <p className="eyebrow">OPERATIONS CONTROL CENTER · AI INCIDENT COMMANDER</p>
        <h2>Service operations overview</h2>
        <p>Simulate service telemetry, detect failures and inspect evidence based incident attribution.</p>
      </section>
      {notice && <div className="notice">{notice}</div>}
      {error && <div className="alert">{error}</div>}
      <section className="metric-grid" data-page="dashboard">
        <article className="metric-card"><span>Monitored services</span><strong>{pretty(overview?.service_count)}</strong><small>Fictional local environment</small></article>
        <article className="metric-card"><span>Active incidents</span><strong>{pretty(overview?.active_incidents)}</strong><small className="warning-text">Requires investigation</small></article>
        <article className="metric-card"><span>Healthy services</span><strong>{pretty(overview?.healthy_services)}</strong><small>Latest telemetry snapshot</small></article>
      </section>
      <section className="panel anomaly-panel" id="anomalies" data-page="dashboard">
        <div className="panel-heading">
          <div><p className="eyebrow">ANOMALY INTELLIGENCE</p><h3>Cross-service anomaly findings</h3>
            <p className="muted">Explainable threshold checks across the latest recorded service metrics.</p></div>
          <button className="secondary-button" onClick={loadAnomalies}>Refresh findings</button>
        </div>
        {anomalyError && <div className="alert">{anomalyError}</div>}
        {anomalyData && <>
          <div className="anomaly-summary">
            <div><strong>{anomalyData.services_checked}</strong><span>Services checked</span></div>
            <div><strong>{anomalyData.anomaly_count}</strong><span>Findings</span></div>
            <div><strong className="critical-text">{anomalyData.critical_count}</strong><span>Critical</span></div>
            <div><strong className="warning-text">{anomalyData.warning_count}</strong><span>Warnings</span></div>
          </div>
          {anomalyData.findings.length ? <div className="anomaly-list">
            {anomalyData.findings.map((finding, index) => <article className="anomaly-row" key={`${finding.service_id}-${finding.metric}-${index}`}>
              <div className={`anomaly-severity ${finding.severity}`}>{finding.severity}</div>
              <div className="anomaly-main"><strong>{finding.service_name} · {finding.metric_label}</strong>
                <p>{finding.explanation}</p>
                {finding.upstream_anomalies?.length > 0 && <small>Related dependency anomalies: {finding.upstream_anomalies.map(x => x.service_name).join(', ')}</small>}
              </div>
              <div className="anomaly-value">{finding.value} {finding.unit}</div>
            </article>)}
          </div> : <div className="chart-empty"><strong>No threshold anomalies detected</strong><p>All latest recorded metrics are currently below the configured warning thresholds.</p></div>}
          <p className="anomaly-footnote">{anomalyData.method} · {anomalyData.data_source}</p>
        </>}
      </section>
      <section className="panel correlation-panel" id="correlations" data-page="correlations">
        <div className="panel-heading predictive-heading">
          <div><p className="eyebrow">INCIDENT INTELLIGENCE</p><h3>Correlated incidents and service impact</h3>
            <p className="muted">Group related symptoms using service dependencies and telemetry evidence.</p></div>
          <div className="chart-filters">
            <label>Correlation window
              <select value={correlationWindow} onChange={e => setCorrelationWindow(Number(e.target.value))}>
                <option value={15}>15 minutes</option><option value={30}>30 minutes</option>
                <option value={60}>1 hour</option><option value={180}>3 hours</option><option value={360}>6 hours</option>
              </select>
            </label>
            <button className="secondary-button" onClick={loadCorrelations} disabled={correlationLoading}>
              {correlationLoading ? 'Analyzing…' : 'Refresh groups'}
            </button>
          </div>
        </div>
        {correlationError && <div className="alert">{correlationError}</div>}
        {correlationData && <>
          <div className="anomaly-summary">
            <div><strong>{correlationData.active_incident_count}</strong><span>Active incidents</span></div>
            <div><strong>{correlationData.correlation_group_count}</strong><span>Correlation groups</span></div>
            <div><strong>{correlationData.groups.reduce((n,g)=>n+g.potentially_impacted_services.length,0)}</strong><span>Potentially impacted services</span></div>
            <div><strong>{correlationData.ungrouped_incidents.length}</strong><span>Ungrouped incidents</span></div>
          </div>
          {correlationData.groups.length ? <div className="correlation-groups">
            {correlationData.groups.map(group => <article className="correlation-card" key={group.group_id}>
              <div className="correlation-card-head">
                <div><small>{group.group_id}</small><strong>{group.root_service_name}</strong><span>Candidate root service</span></div>
                <span className={`prediction-status ${group.severity === 'critical' ? 'critical' : group.severity === 'warning' ? 'watch' : 'low'}`}>{group.severity}</span>
              </div>
              <div className="correlation-flow">
                <div className="correlation-node root"><strong>{group.root_service_name}</strong><small>{group.root_evidence.length} root metric findings</small></div>
                <div className="correlation-arrow">Potential downstream impact ↓</div>
                {group.potentially_impacted_services.length ? group.potentially_impacted_services.map(service =>
                  <div className={`correlation-node ${service.has_anomaly ? 'affected' : ''}`} key={service.service_id}>
                    <strong>{service.name}</strong><small>{service.has_anomaly ? `${service.anomalies.length} anomaly findings` : 'Dependency only · no current anomaly'}</small>
                  </div>) : <p className="muted">No downstream services declared.</p>}
              </div>
              {group.related_incidents.length > 0 && <div className="correlation-incidents"><strong>Related active incidents</strong>
                {group.related_incidents.map(item => <div key={item.incident_id}><span>{item.incident_id}</span> {item.title} <small>{item.severity} · {item.status}</small></div>)}
              </div>}
              <p className="correlation-warning">{group.causality_warning}</p>
            </article>)}
          </div> : <div className="chart-empty"><strong>No correlation groups found</strong><p>Inject a scenario or wait for telemetry anomalies. Groups are created only when dependency and evidence conditions support a relationship.</p></div>}
          {correlationData.ungrouped_incidents.length > 0 && <details className="prediction-insufficient"><summary>Ungrouped active incidents ({correlationData.ungrouped_incidents.length})</summary>
            {correlationData.ungrouped_incidents.map(item => <p key={item.incident_id}>{item.incident_id} · {item.title}</p>)}
          </details>}
          <p className="anomaly-footnote">{correlationData.method} Correlation is not causal proof.</p>
        </>}
      </section>
      <section className="panel predictive-panel" id="predictive" data-page="predictive">
        <div className="panel-heading predictive-heading">
          <div><p className="eyebrow">PREDICTIVE INTELLIGENCE</p><h3>Early warning and service risk</h3>
            <p className="muted">Trend-based risk indicators from recorded telemetry history.</p></div>
          <div className="chart-filters">
            <label>Service
              <select value={predictionService} onChange={e => setPredictionService(e.target.value)}>
                <option value="all">All services</option>
                {services.map(service => <option key={service.service_id} value={service.service_id}>{service.display_name}</option>)}
              </select>
            </label>
            <label>History window
              <select value={predictionHours} onChange={e => setPredictionHours(Number(e.target.value))}>
                <option value={1}>1 hour</option><option value={6}>6 hours</option>
                <option value={24}>24 hours</option><option value={168}>7 days</option>
              </select>
            </label>
            <button className="secondary-button" onClick={loadPredictions} disabled={predictionLoading}>
              {predictionLoading ? 'Analyzing…' : 'Refresh risk'}
            </button>
          </div>
        </div>
        {predictionError && <div className="alert">{predictionError}</div>}
        {predictionData && <>
          <div className="anomaly-summary predictive-summary">
            <div><strong>{predictionData.services_analyzed}</strong><span>Services analyzed</span></div>
            <div><strong>{predictionData.predictions.filter(x => x.overall_risk === 'critical').length}</strong><span>Critical now</span></div>
            <div><strong>{predictionData.predictions.filter(x => x.overall_risk === 'elevated').length}</strong><span>Elevated risk</span></div>
            <div><strong>{predictionData.insufficient_data.length}</strong><span>Need more history</span></div>
          </div>
          {predictionData.predictions.length ? <div className="prediction-list">
            {predictionData.predictions.map(item => <article className="prediction-card" key={item.service_id}>
              <div className="prediction-card-head">
                <div><strong>{item.service_name}</strong><small>{item.samples} snapshots · {item.rising_metrics} rising metrics</small></div>
                <span className={`prediction-status ${item.overall_risk}`}>{item.overall_risk.replace('_',' ')}</span>
                <div className="prediction-score"><strong>{item.risk_score}</strong><small>Risk score / 100</small></div>
              </div>
              <div className="prediction-metrics">
                {item.metrics.map(metric => <div className="prediction-metric" key={metric.metric}>
                  <div><strong>{metric.label}</strong><span>{metric.current} {metric.unit}</span></div>
                  <div className="prediction-track"><span className={metric.status === 'critical_now' ? 'critical' : metric.status === 'warning_now' || metric.status === 'early_warning' ? 'warning' : ''} style={{width:`${Math.min(100,metric.risk_score)}%`}} /></div>
                  <small>{metric.direction} · {metric.estimated_minutes_to_warning == null ? 'No ETA available' : `~${metric.estimated_minutes_to_warning} min to warning threshold`}</small>
                </div>)}
              </div>
              <p className="prediction-interpretation">{item.interpretation}</p>
            </article>)}
          </div> : <div className="chart-empty"><strong>More telemetry history is needed</strong><p>Leave automatic collection running until at least three snapshots spanning 15 seconds are available for each service.</p></div>}
          {predictionData.insufficient_data.length > 0 && <details className="prediction-insufficient"><summary>Services with insufficient history ({predictionData.insufficient_data.length})</summary>
            {predictionData.insufficient_data.map(x => <p key={x.service_id}>{x.service_name}: {x.message} ({x.samples} samples)</p>)}
          </details>}
          <p className="anomaly-footnote">{predictionData.method} {predictionData.score_note}</p>
        </>}
      </section>
      <section className="panel analytics-panel" id="analytics" data-page="analytics">
        <div className="panel-heading analytics-heading">
          <div>
            <p className="eyebrow">HISTORICAL TELEMETRY</p>
            <h3>Performance trends</h3>
            <p className="muted">Explore recorded service metrics across a selected time window.</p>
          </div>
          <div className="chart-filters">
            <label>Service
              <select value={historyService} onChange={e => setHistoryService(e.target.value)}>
                <option value="all">All services · average</option>
                {services.map(service => <option key={service.service_id} value={service.service_id}>{service.display_name}</option>)}
              </select>
            </label>
            <label>Time range
              <select value={historyHours} onChange={e => setHistoryHours(Number(e.target.value))}>
                <option value={1}>Last 1 hour</option>
                <option value={6}>Last 6 hours</option>
                <option value={24}>Last 24 hours</option>
                <option value={168}>Last 7 days</option>
              </select>
            </label>
            <label className="auto-refresh-control">
              <input type="checkbox" checked={autoRefresh} onChange={e => setAutoRefresh(e.target.checked)} />
              Auto refresh
            </label>
            <button className="secondary-button chart-refresh" onClick={loadTelemetryHistory} disabled={historyLoading}>
              {historyLoading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </div>
        {historyError && <div className="alert">{historyError}</div>}
        <div className="chart-meta">
          <span>{historyData.length} recorded telemetry rows</span>
          <span>Source: synthetic simulator snapshots · {lastHistoryRefresh ? `Updated ${lastHistoryRefresh.toLocaleTimeString()}` : 'Waiting for first refresh'}</span>
        </div>
        {historyData.length === 0
          ? <div className="chart-empty">
              <strong>No recorded snapshots in this time range</strong>
              <p>Run an incident simulation or reset to baseline to create a new telemetry snapshot. The charts only display stored measurements and do not invent historical values.</p>
            </div>
          : <TelemetryCharts rows={historyData} selectedService={historyService} />}
      </section>
      <section className="panel action-panel scenario-library" id="scenario" data-page="scenario">
        <div className="panel-heading">
          <div><p className="eyebrow">SCENARIO LAB</p><h3>Inject an operational incident</h3>
            <p className="muted">Choose a controlled synthetic failure to test detection, investigation, correlation and remediation workflows.</p></div>
          <button className="secondary-button" disabled={busy} onClick={resetScenario}>Reset to baseline</button>
        </div>
        <div className="scenario-grid">
          {[
            {id:'ledger_pool_saturation',name:'Database pool saturation',service:'Ledger Service',detail:'Exhausted connections and downstream payment failures',icon:'▤'},
            {id:'api_latency_spike',name:'API latency spike',service:'Payments API',detail:'Slow request processing and degraded response times',icon:'◷'},
            {id:'memory_pressure',name:'Memory pressure',service:'Ledger Service',detail:'Critical memory utilization and instability risk',icon:'▥'},
            {id:'cpu_overload',name:'CPU overload',service:'Payments API',detail:'Processor saturation and increased latency',icon:'⌁'},
            {id:'network_degradation',name:'Network degradation',service:'Edge Gateway',detail:'Elevated communication latency across services',icon:'⇄'},
            {id:'cache_failure',name:'Cache failure',service:'FX Cache',detail:'Cache errors and downstream FX service degradation',icon:'▦'},
            {id:'deployment_regression',name:'Deployment regression',service:'Payments API',detail:'Synthetic release associated with increased errors',icon:'↗'},
          ].map(item => <article className="scenario-tile" key={item.id}>
            <div className="scenario-tile-icon">{item.icon}</div>
            <div className="scenario-tile-copy"><strong>{item.name}</strong><small>{item.service}</small><p>{item.detail}</p></div>
            <button className="primary-button scenario-inject" disabled={busy} onClick={() => runScenario(item.id)}>
              {busy ? 'Injecting…' : 'Inject scenario'}
            </button>
          </article>)}
        </div>
        <p className="scenario-disclaimer">All scenarios generate synthetic telemetry and demonstration incidents. They do not affect real infrastructure.</p>
      </section>
      <section className="panel category-manager" id="categories" data-page="categories">
        <div className="panel-heading"><div><p className="eyebrow">MILESTONE 11 · DEVELOPER CONTROL</p><h3>Incident category registry</h3><p className="muted">Register new incident categories without changing application code. Developer endpoints require the OPS_TOKEN configured on the backend.</p></div><button className="secondary-button" onClick={loadCategories}>Refresh categories</button></div>
        <div className="category-token"><label>Developer operations token<input type="password" value={opsToken} onChange={e=>setOpsToken(e.target.value)} placeholder="Enter OPS_TOKEN for this session" autoComplete="off" /></label><small>The token stays in this page's memory and is not saved to local storage.</small></div>
        {categoryError && <div className="alert">{categoryError}</div>}
        <div className="category-layout">
          <form className="category-form" onSubmit={registerCategory}>
            <h4>Register a new category</h4>
            <label>Category ID<input required pattern="[a-z0-9_-]+" maxLength="64" value={categoryForm.category_id} onChange={e=>setCategoryForm(v=>({...v,category_id:e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g,'')}))} placeholder="worker_cpu_pressure" /></label>
            <label>Display name<input required maxLength="100" value={categoryForm.name} onChange={e=>setCategoryForm(v=>({...v,name:e.target.value}))} placeholder="Worker CPU pressure" /></label>
            <label>Description<textarea required rows="2" value={categoryForm.description} onChange={e=>setCategoryForm(v=>({...v,description:e.target.value}))} placeholder="Describe the incident and expected impact" /></label>
            <div className="category-fields">
              <label>Service<select value={categoryForm.service_id} onChange={e=>setCategoryForm(v=>({...v,service_id:e.target.value}))}>{services.map(x=><option key={x.service_id} value={x.service_id}>{x.display_name}</option>)}</select></label>
              <label>Metric<select value={categoryForm.metric} onChange={e=>{const metric=e.target.value;setCategoryForm(v=>({...v,metric,unit:metric==='latency_ms'?'ms':metric==='error_rate'||metric==='cpu_percent'||metric==='memory_percent'||metric==='pool_utilization'?'%':'units',auto_remediation_enabled:metric==='cpu_percent'||metric==='memory_percent'?v.auto_remediation_enabled:false}))}}><option value="cpu_percent">CPU utilization</option><option value="memory_percent">Memory utilization</option><option value="latency_ms">Latency</option><option value="error_rate">Error rate</option><option value="pool_utilization">Connection pool</option></select></label>
            </div>
            <div className="category-fields"><label>Warning threshold<input type="number" min="0" step="any" required value={categoryForm.warning_threshold} onChange={e=>setCategoryForm(v=>({...v,warning_threshold:e.target.value}))}/></label><label>Critical threshold<input type="number" min="0" step="any" required value={categoryForm.critical_threshold} onChange={e=>setCategoryForm(v=>({...v,critical_threshold:e.target.value}))}/></label></div>
            <label>Unit<input required value={categoryForm.unit} onChange={e=>setCategoryForm(v=>({...v,unit:e.target.value}))}/></label>
            <label className="category-check"><input type="checkbox" checked={categoryForm.auto_remediation_enabled} disabled={!['cpu_percent','memory_percent'].includes(categoryForm.metric)} onChange={e=>setCategoryForm(v=>({...v,auto_remediation_enabled:e.target.checked}))}/> Allow safe P4 automatic baseline restoration</label>
            <p className="muted">Automatic restoration is restricted to CPU and memory signals. P1, P2 and P3 always require approval.</p>
            <button className="primary-button" disabled={categoryBusy || !opsToken.trim()}>{categoryBusy?'Saving…':'Register category'}</button>
          </form>
          <div className="category-inject">
            <h4>Inject a signal for detection</h4>
            <form onSubmit={injectCustomIncident}>
              <label>Registered category<select required value={injectCategoryId} onChange={e=>setInjectCategoryId(e.target.value)}>{categories.filter(x=>x.active).map(x=><option key={x.category_id} value={x.category_id}>{x.name} · {x.service_id}</option>)}</select></label>
              <label>Measured value<input type="number" min="0" step="any" required value={injectValue} onChange={e=>setInjectValue(e.target.value)}/></label>
              <button className="primary-button" disabled={categoryBusy || !opsToken.trim() || !injectCategoryId}>{categoryBusy?'Processing…':'Inject and classify incident'}</button>
            </form>
            <div className="policy-note"><strong>Classification policy</strong><p>P1, P2 and P3 are routed for engineer approval. P4 can be automatically remediated only when the category explicitly enables the safe policy.</p></div>
            <h4>Registered categories ({categories.length})</h4>
            {categories.length ? <div className="table-wrap"><table><thead><tr><th>Category</th><th>Service</th><th>Metric</th><th>Thresholds</th><th>Automation</th></tr></thead><tbody>{categories.map(c=><tr key={c.category_id}><td><strong>{c.name}</strong><small className="cell-sub">{c.category_id}</small></td><td>{c.service_id}</td><td>{c.metric}</td><td>{c.warning_threshold} / {c.critical_threshold} {c.unit}</td><td>{c.auto_remediation_enabled?'P4 safe':'Manual'}</td></tr>)}</tbody></table></div>:<p className="muted">No developer categories registered yet.</p>}
          </div>
        </div>
      </section>
      <section className="panel" id="services" data-page="services">
        <div className="panel-heading"><div><p className="eyebrow">SERVICE INVENTORY</p><h3>Eight monitored services</h3></div><span className="subtle-label">Synthetic telemetry</span></div>
        <div className="table-wrap"><table><thead><tr><th>Service</th><th>Status</th><th>Latency</th><th>Error rate</th><th>Connections</th></tr></thead><tbody>
          {services.map(s => <tr key={s.service_id}><td><strong>{s.display_name}</strong><small className="cell-sub">{s.service_id}</small></td><td><span className={`service-status ${s.telemetry?.status || 'unknown'}`}>{s.telemetry?.status || 'unknown'}</span></td><td>{s.telemetry?.latency_ms ?? '—'} ms</td><td>{s.telemetry?.error_rate ?? '—'}%</td><td>{s.telemetry ? `${s.telemetry.active_connections}/${s.telemetry.max_connections}` : '—'}</td></tr>)}
        </tbody></table></div>
      </section>
      <section className="panel" id="topology" data-page="topology">
        <div className="panel-heading">
          <div><p className="eyebrow">DEPENDENCY MAP</p><h3>Service topology</h3></div>
          <span className="subtle-label">Declared service dependencies</span>
        </div>
        <ServiceTopology services={services} />
      </section>
      <section className="panel" id="telemetry" data-page="telemetry">
        <div className="panel-heading">
          <div><p className="eyebrow">TELEMETRY SNAPSHOT</p><h3>Service performance indicators</h3></div>
          <span className="subtle-label">Latest recorded values · synthetic data</span>
        </div>
        <TelemetryOverview services={services} />
      </section>
      <section className="panel" id="incidents" data-page="incidents">
        <div className="panel-heading"><div><p className="eyebrow">DETECTION RESULTS</p><h3>Incidents</h3></div><span className="subtle-label">Persisted in SQLite</span></div>
        {incidents.length ? incidents.map(i => <button className="incident-row" key={i.incident_id} onClick={() => openIncident(i.incident_id)}><span><strong>{i.title}</strong><small>{i.incident_id} · {i.affected_service}</small></span><span className="status-pill">{i.severity} · {i.status}</span></button>) : <p className="muted empty-state">No incidents detected. Open Scenario Lab to inject a synthetic incident.</p>}
      </section>
      {!selectedDetail && ['investigations','recovery'].includes(activePage) && <section className="panel" data-page="investigations recovery"><h3>No incident selected</h3><p className="muted">Open an incident from the Incidents page to investigate it or prepare a recovery plan.</p><button className="secondary-button" onClick={() => setActivePage('incidents')}>Open incidents</button></section>}
      {selectedDetail && <section className="panel" id="investigation" data-page="investigations recovery">
        <div className="panel-heading"><div><p className="eyebrow">INCIDENT INVESTIGATION</p><h3>{selectedDetail.incident.title}</h3></div><span className="status-pill">{selectedDetail.incident.severity}</span></div>
        <p className="root-cause"><strong>Rule-based probable root cause:</strong> {selectedDetail.incident.probable_root_cause}</p>
        {selectedDetail.classification && <div className="classification-summary"><div><small>AI policy classification</small><strong>{selectedDetail.classification.priority}</strong></div><div><small>Risk score</small><strong>{selectedDetail.classification.risk_score}/100</strong></div><div><small>Confidence heuristic</small><strong>{Math.round(selectedDetail.classification.confidence*100)}%</strong></div><div><small>Decision</small><strong>{selectedDetail.classification.decision.replaceAll('_',' ')}</strong></div><p>{selectedDetail.classification.rationale.join(' ')}</p></div>}
        <p className="muted">{selectedDetail.incident.summary}</p>
        <h4>Supporting evidence</h4>
        {selectedDetail.evidence.map(e => <div className="evidence-item" key={e.evidence_id}><strong>Evidence #{e.evidence_id} · {e.service_id} · {e.evidence_type}</strong><p>{e.observation}</p><small>Measured: {e.measured_value} · Threshold: {e.threshold_value}</small></div>)}
        <section className="forensic-panel">
          <div className="analysis-action"><div><p className="eyebrow">MILESTONE 12 · FORENSIC INTELLIGENCE</p><h4>Correlated logs and distributed traces</h4><p className="muted">Inspect synthetic log events, trace spans and ranked service candidates before accepting a root cause.</p></div><span className="provider-tag">{forensicReport?.data_source || 'Loading evidence'}</span></div>
          {forensicLoading && <p className="muted">Building incident forensic context…</p>}
          {forensicError && <div className="alert">{forensicError}</div>}
          {forensicReport && <>
            <div className="classification-summary">
              <div><small>Log events</small><strong>{forensicReport.summary.log_count}</strong></div>
              <div><small>Error logs</small><strong>{forensicReport.summary.error_count}</strong></div>
              <div><small>Trace spans</small><strong>{forensicReport.summary.trace_count}</strong></div>
              <div><small>Slow spans</small><strong>{forensicReport.summary.slow_span_count}</strong></div>
            </div>
            <h4>Root cause candidates</h4>
            {forensicReport.root_cause_candidates.map(item=><div className="evidence-item" key={item.service_id}><strong>{item.service_id} · heuristic score {Math.round(item.correlation_score*100)}%</strong><p>{item.interpretation}</p><small>{item.error_log_count} error logs · {item.slow_span_count} slow spans</small></div>)}
            <h4>Correlated log events</h4>
            <div className="table-wrap"><table><thead><tr><th>Level</th><th>Service</th><th>Source</th><th>Message</th></tr></thead><tbody>
              {forensicReport.logs.map(log=><tr key={log.log_id}><td><span className={`status-pill ${log.level==='ERROR'?'critical':''}`}>{log.level}</span></td><td>{log.service_id}</td><td>{log.source}</td><td>{log.message}</td></tr>)}
            </tbody></table></div>
            <h4>Distributed trace spans</h4>
            <div className="table-wrap"><table><thead><tr><th>Service</th><th>Operation</th><th>Duration</th><th>Status</th><th>Trace ID</th></tr></thead><tbody>
              {forensicReport.trace_spans.map(span=><tr key={span.span_id}><td>{span.service_id}</td><td>{span.operation}</td><td>{span.duration_ms.toFixed(1)} ms</td><td>{span.status}</td><td>{span.trace_id}</td></tr>)}
            </tbody></table></div>
            <h4>Configuration attribution</h4>
            {forensicReport.attribution?.configuration_changes?.length ? forensicReport.attribution.configuration_changes.map(change=><div className="evidence-item" key={change.change_id}><strong>{change.change_id} · {change.service_id}</strong><p>{change.setting_name}: {change.old_value} → {change.new_value}</p><small>{change.description}</small></div>) : <p className="muted">No scenario-linked configuration revision found.</p>}
            {forensicReport.attribution?.related_commits?.map(commit=><div className="evidence-item" key={commit.commit_hash}><strong>Commit {commit.commit_hash}</strong><p>{commit.message}</p><small>{commit.author} · {commit.service_id}</small></div>)}
            <h4>Blast radius</h4>
            <div className="classification-summary">
              <div><small>Probable origin</small><strong>{forensicReport.blast_radius?.root_service}</strong></div>
              <div><small>Direct impact</small><strong>{forensicReport.blast_radius?.directly_affected_services?.length || 0}</strong></div>
              <div><small>Indirect impact</small><strong>{forensicReport.blast_radius?.indirectly_affected_services?.length || 0}</strong></div>
              <div><small>Severity</small><strong>{forensicReport.blast_radius?.severity}</strong></div>
              <p>Direct: {(forensicReport.blast_radius?.directly_affected_services || []).join(', ') || 'None'} · Indirect: {(forensicReport.blast_radius?.indirectly_affected_services || []).join(', ') || 'None'}</p>
            </div>
            <h4>User visible SLI and error budget</h4>
            {sliError && <div className="alert">{sliError}</div>}
            {sliReport ? <div className="classification-summary">
              <div><small>1 hour SLI</small><strong>{sliReport.short_window.sli_percent ?? 'N/A'}%</strong></div>
              <div><small>1 hour burn rate</small><strong>{sliReport.short_window.error_budget_burn_rate ?? 'N/A'}x</strong></div>
              <div><small>6 hour SLI</small><strong>{sliReport.long_window.sli_percent ?? 'N/A'}%</strong></div>
              <div><small>6 hour burn rate</small><strong>{sliReport.long_window.error_budget_burn_rate ?? 'N/A'}x</strong></div>
              <p>Eligible requests: {sliReport.short_window.total_user_requests} · Failed: {sliReport.short_window.failed_user_requests} · Excluded: {sliReport.short_window.excluded_requests} · SLO: {sliReport.short_window.slo_target_percent}%</p>
            </div> : <p className="muted">Calculating service level indicators…</p>}
            <div className="limitations"><strong>Forensic limitations</strong><ul>{forensicReport.limitations.map((item,i)=><li key={i}>{item}</li>)}</ul></div>
          </>}
        </section>
        <div className="analysis-action"><div><h4>AI-assisted root cause analysis</h4><p className="muted">Analyzes telemetry, the scenario's configuration change and commit metadata. It does not execute remediation.</p></div><button className="primary-button" disabled={analysisBusy} onClick={analyzeSelectedIncident}>{analysisBusy ? 'Analyzing…' : '✦ Analyze with AI'}</button></div>
        {selectedDetail.latest_analysis && <AnalysisPanel result={selectedDetail.latest_analysis} />}
        <section className="remediation-section" id="recovery" data-page="recovery">
          <div className="analysis-action">
            <div>
              <p className="eyebrow">HUMAN-IN-THE-LOOP RESPONSE</p>
              <h4>Safe remediation center</h4>
              <p className="muted">Generate an allow-listed recovery proposal. Execution requires explicit operator approval and recovery is checked against fresh synthetic telemetry.</p>
            </div>
            <button className="primary-button" disabled={remediationBusy || ['resolved','closed'].includes(selectedDetail.incident.status)} onClick={createRemediationPlan}>
              {remediationBusy ? 'Working…' : 'Generate remediation plan'}
            </button>
          </div>
          {remediationActions.length === 0
            ? <p className="muted empty-state">No remediation plans yet. Generate a plan after reviewing the incident evidence.</p>
            : remediationActions.map(action => <RemediationCard key={action.action_id} action={action}
                busy={remediationBusy} onApprove={approveRemediation} onReject={rejectRemediation}
                onExecute={executeRemediation} onVerify={verifyRemediation} />)}
        </section>
      </section>}
      <section className="panel audit-anchor" id="audit" data-page="audit">
        <div className="panel-heading"><div><p className="eyebrow">AUDIT &amp; GOVERNANCE</p><h3>Action history</h3><p className="muted">Persisted approval, execution and verification events across incidents.</p></div><button className="secondary-button" onClick={loadAudit}>Refresh history</button></div>
        {auditError && <div className="alert">{auditError}</div>}
        {auditRecords.length ? <div className="table-wrap"><table><thead><tr><th>Action</th><th>Incident</th><th>Risk</th><th>Status</th><th>Requested</th><th>Approved</th><th>Executed</th><th>Verified</th></tr></thead><tbody>
          {auditRecords.map(record => <tr key={record.action_id}><td><strong>{record.action_type.replaceAll('_',' ')}</strong><small className="cell-sub">{record.action_id}</small></td><td>{record.incident_id}</td><td>{record.risk_level}</td><td><span className="status-pill">{record.status}</span></td><td>{record.created_at ? new Date(record.created_at).toLocaleString() : '—'}</td><td>{record.approved_at ? new Date(record.approved_at).toLocaleString() : '—'}</td><td>{record.executed_at ? new Date(record.executed_at).toLocaleString() : '—'}</td><td>{record.verified_at ? new Date(record.verified_at).toLocaleString() : '—'}</td></tr>)}
        </tbody></table></div> : <p className="muted empty-state">No remediation actions have been recorded yet.</p>}
        <h4>Platform and detection events</h4>
        {auditEvents.length ? <div className="table-wrap"><table><thead><tr><th>Event</th><th>Actor</th><th>Resource</th><th>Details</th><th>Time</th></tr></thead><tbody>
          {auditEvents.map(event=><tr key={event.event_id}><td><strong>{event.event_type.replaceAll('_',' ')}</strong></td><td>{event.actor}</td><td>{event.resource_id}</td><td>{Object.entries(event.details || {}).map(([k,v])=>`${k}: ${v}`).join(' · ')}</td><td>{event.created_at ? new Date(event.created_at).toLocaleString() : '—'}</td></tr>)}
        </tbody></table></div> : <p className="muted">No category or detection events recorded yet.</p>}
      </section>
      <footer>CHA-BAGAN OPS AI <span>Simulation environment · AI investigation and human-approved remediation</span></footer>
      </main>
      </div>
    </div>
  );
}



function RemediationCard({ action, busy, onApprove, onReject, onExecute, onVerify }) {
  return <article className="remediation-card">
    <div className="remediation-card-head">
      <div><span className="eyebrow">ACTION {action.action_id}</span><h4>{action.title || (action.action_type || 'Remediation action').replaceAll('_',' ')}</h4></div>
      <span className={`remediation-status ${action.status}`}>{(action.status || '').replaceAll('_',' ')}</span>
    </div>
    <div className="remediation-grid">
      <div><small>Service</small><strong>{action.parameters?.service_id || 'ledger-service'}</strong></div>
      <div><small>Current setting</small><strong>{action.parameters?.from ?? '—'}</strong></div>
      <div><small>Proposed setting</small><strong>{action.parameters?.to ?? '—'}</strong></div>
      <div><small>Risk</small><strong>{action.risk_level}</strong></div>
    </div>
    <p className="muted">This action changes only the fictional local simulation. No production infrastructure is connected.</p>
    {action.approved_by && <p className="audit-line">Approved by {action.approved_by} · {action.approval_note || 'No note'}</p>}
    <div className="actions remediation-buttons">
      {action.status === 'pending_approval' && <>
        <button className="primary-button" disabled={busy} onClick={() => onApprove(action.action_id)}>Approve</button>
        <button className="secondary-button" disabled={busy} onClick={() => onReject(action.action_id)}>Reject</button>
      </>}
      {action.status === 'approved' && <button className="primary-button" disabled={busy} onClick={() => onExecute(action.action_id)}>Execute approved action</button>}
      {action.status === 'executed' && <button className="primary-button" disabled={busy} onClick={() => onVerify(action.action_id)}>Verify recovery</button>}
    </div>
    {action.verification && <div className="verification-box">
      <strong>{action.verification.verified ? 'Recovery verified' : 'Verification failed'}</strong>
      {Object.entries(action.verification.checks || {}).map(([key,value]) =>
        <div className="verification-check" key={key}><span>{key.replaceAll('_',' ')}</span><b className={value ? 'pass' : 'fail'}>{value ? 'PASS' : 'FAIL'}</b></div>)}
      <small>{action.verification.note}</small>
    </div>}
    <details className="audit-details"><summary>View action audit details</summary>
      <pre>{JSON.stringify({action_id:action.action_id,status:action.status,requested_by:action.requested_by,
        approved_by:action.approved_by,created_at:action.created_at,approved_at:action.approved_at,
        executed_at:action.executed_at,verified_at:action.verified_at,before_state:action.before_state,
        after_state:action.after_state},null,2)}</pre>
    </details>
  </article>;
}

function AnalysisPanel({ result }) {
  const analysis = result.analysis || result;
  const percent = Math.round((analysis.confidence || 0) * 100);
  return <div className="analysis-result">
    <div className="analysis-topline"><span className="eyebrow">ANALYSIS RESULT</span><span className="provider-tag">{analysis.provider || result.provider || 'analysis'}</span></div>
    <h3>{analysis.root_cause}</h3>
    <div className="confidence-row"><strong>{percent}% confidence</strong><span>Confidence is an estimate, not a calibrated probability.</span></div>
    <p className="muted">{analysis.explanation}</p>
    <h4>Evidence-based findings</h4>
    {(analysis.findings || []).map((item, index) => <div className="evidence-item" key={index}><strong>{item.claim}</strong><p>{item.interpretation}</p><small>Evidence IDs: {(item.evidence_ids || []).join(', ') || 'Not supplied'}</small></div>)}
    <h4>Configuration changes considered</h4>
    {(analysis.configuration_changes || []).length ? (analysis.configuration_changes || []).map((item, index) => <div className="context-item" key={index}><strong>{item.change_id || 'Configuration change'} · {item.service_id}</strong><p>{item.description || item.note}</p><small>{item.note || `Risk: ${item.risk}`}</small></div>) : <p className="muted">No configuration changes were recorded for this scenario.</p>}
    <h4>Related commits considered</h4>
    {(analysis.related_commits || []).length ? (analysis.related_commits || []).map((item, index) => <div className="context-item" key={index}><strong>{item.commit_hash} · {item.service_id}</strong><p>{item.message}</p><small>{item.note || `Author: ${item.author}`}</small></div>) : <p className="muted">No commit metadata was recorded for this scenario.</p>}
    <h4>Recommended next checks</h4>
    <ul>{(analysis.recommended_next_checks || []).map((item, index) => <li key={index}>{item}</li>)}</ul>
    <h4>Alternative hypotheses</h4>
    <ul>{(analysis.alternative_hypotheses || []).map((item, index) => <li key={index}>{item}</li>)}</ul>
    <div className="limitations"><strong>Limitations</strong><ul>{(analysis.limitations || []).map((item, index) => <li key={index}>{item}</li>)}</ul></div>
  </div>;
}


function ServiceTopology({ services }) {
  if (!services.length) return <p className="muted">Waiting for service inventory.</p>;
  const byId = Object.fromEntries(services.map(service => [service.service_id, service]));
  return <div className="topology-grid">
    {services.map(service => {
      const dependencies = service.dependencies || [];
      const telemetry = service.telemetry || {};
      return <article className={`topology-node ${telemetry.status || 'unknown'}`} key={service.service_id}>
        <div className="topology-node-head">
          <span className={`topology-dot ${telemetry.status || 'unknown'}`} />
          <strong>{service.display_name}</strong>
          <span className={`service-status ${telemetry.status || 'unknown'}`}>{telemetry.status || 'unknown'}</span>
        </div>
        <small>{service.service_id}</small>
        <div className="dependency-list">
          <span>Depends on</span>
          {dependencies.length
            ? dependencies.map(id => <span className="dependency-chip" key={id}>{byId[id]?.display_name || id}</span>)
            : <span className="dependency-chip none">No declared dependencies</span>}
        </div>
      </article>;
    })}
  </div>;
}

function TelemetryOverview({ services }) {
  if (!services.length) return <p className="muted">No telemetry available.</p>;
  return <div className="telemetry-grid">
    {services.map(service => {
      const t = service.telemetry || {};
      const latency = Number(t.latency_ms || 0);
      const errors = Number(t.error_rate || 0);
      const pool = t.max_connections ? (Number(t.active_connections) / Number(t.max_connections)) * 100 : 0;
      return <article className="telemetry-card" key={service.service_id}>
        <div className="telemetry-card-head"><strong>{service.display_name}</strong><span className={`service-status ${t.status || 'unknown'}`}>{t.status || 'unknown'}</span></div>
        <MetricBar label="Latency" value={`${latency.toFixed(0)} ms`} percent={Math.min(100, latency / 20)} tone={latency >= 500 ? 'danger' : 'normal'} />
        <MetricBar label="Error rate" value={`${errors.toFixed(2)}%`} percent={Math.min(100, errors * 5)} tone={errors >= 5 ? 'danger' : 'normal'} />
        <MetricBar label="Connection pool" value={`${pool.toFixed(0)}%`} percent={pool} tone={pool >= 95 ? 'danger' : pool >= 80 ? 'warning' : 'normal'} />
      </article>;
    })}
  </div>;
}

function MetricBar({ label, value, percent, tone }) {
  return <div className="metric-bar-row">
    <div><span>{label}</span><strong>{value}</strong></div>
    <div className="metric-track"><span className={tone} style={{ width: `${Math.max(0, Math.min(100, percent))}%` }} /></div>
  </div>;
}


const CHART_METRICS = [
  { key: 'latency_ms', label: 'Request latency', unit: 'ms', color: '#3267df' },
  { key: 'error_rate', label: 'Error rate', unit: '%', color: '#e16b54' },
  { key: 'cpu_percent', label: 'CPU utilization', unit: '%', color: '#8a5bd6' },
  { key: 'memory_percent', label: 'Memory utilization', unit: '%', color: '#159b83' },
  { key: 'pool_percent', label: 'Connection pool usage', unit: '%', color: '#c18a27' },
];

function TelemetryCharts({ rows, selectedService }) {
  const grouped = selectedService === 'all'
    ? Object.values(rows.reduce((acc, row) => {
        const key = row.timestamp;
        if (!acc[key]) acc[key] = { timestamp: key, count: 0, latency_ms: 0, error_rate: 0, cpu_percent: 0, memory_percent: 0, pool_percent: 0 };
        acc[key].count += 1;
        acc[key].latency_ms += Number(row.latency_ms || 0);
        acc[key].error_rate += Number(row.error_rate || 0);
        acc[key].cpu_percent += Number(row.cpu_percent || 0);
        acc[key].memory_percent += Number(row.memory_percent || 0);
        acc[key].pool_percent += row.max_connections ? (Number(row.active_connections) / Number(row.max_connections)) * 100 : 0;
        return acc;
      }, {})).map(item => ({
        ...item,
        latency_ms: item.latency_ms / item.count,
        error_rate: item.error_rate / item.count,
        cpu_percent: item.cpu_percent / item.count,
        memory_percent: item.memory_percent / item.count,
        pool_percent: item.pool_percent / item.count,
      }))
    : rows.map(row => ({ ...row, pool_percent: row.max_connections ? (Number(row.active_connections) / Number(row.max_connections)) * 100 : 0 }));
  grouped.sort((x, y) => new Date(x.timestamp) - new Date(y.timestamp));
  return <div className="charts-grid">
    {CHART_METRICS.map(metric => <MetricChart key={metric.key} metric={metric} rows={grouped} />)}
  </div>;
}

function MetricChart({ metric, rows }) {
  const values = rows.map(row => Number(row[metric.key] || 0));
  const maxValue = Math.max(...values, 1);
  const minValue = Math.min(...values, 0);
  const range = Math.max(maxValue - minValue, maxValue * 0.12, 1);
  const width = 560, height = 190, left = 48, right = 14, top = 14, bottom = 34;
  const plotW = width - left - right, plotH = height - top - bottom;
  const coords = values.map((value, index) => ({
    x: left + (values.length === 1 ? plotW / 2 : (index / (values.length - 1)) * plotW),
    y: top + plotH - ((value - minValue) / range) * plotH,
    value,
    timestamp: rows[index].timestamp,
  }));
  const path = coords.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
  const formatTime = (value) => {
    const date = new Date(value);
    return date.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  };
  return <article className="metric-chart-card">
    <div className="metric-chart-title"><div><strong>{metric.label}</strong><small>{rows.length} recorded points</small></div>
      <span style={{ color: metric.color }}>{values.length ? `${values[values.length - 1].toFixed(1)} ${metric.unit}` : '—'}</span>
    </div>
    <svg className="metric-chart-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${metric.label} over time`}>
      {[0,1,2,3].map(i => {
        const y = top + (plotH / 3) * i;
        const val = maxValue - (range / 3) * i;
        return <g key={i}><line x1={left} x2={width-right} y1={y} y2={y} className="chart-grid-line"/>
          <text x={left-8} y={y+4} textAnchor="end" className="chart-axis-label">{val.toFixed(metric.unit === 'ms' ? 0 : 1)}</text></g>;
      })}
      {coords.length > 1 && <path d={path} fill="none" stroke={metric.color} strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round"/>}
      {coords.map((point, i) => <circle key={i} cx={point.x} cy={point.y} r="4.5" fill={metric.color}>
        <title>{`${formatTime(point.timestamp)} · ${point.value.toFixed(2)} ${metric.unit}`}</title>
      </circle>)}
      <text x={left} y={height-8} className="chart-axis-label">{coords.length ? formatTime(coords[0].timestamp) : ''}</text>
      <text x={width-right} y={height-8} textAnchor="end" className="chart-axis-label">{coords.length > 1 ? formatTime(coords[coords.length-1].timestamp) : 'Latest sample'}</text>
    </svg>
  </article>;
}
