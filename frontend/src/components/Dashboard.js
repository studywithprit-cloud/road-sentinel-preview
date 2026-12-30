import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { PieChart, Pie, Cell } from 'recharts';
import Table from 'react-bootstrap/Table';

const COLORS = ['#00C853', '#FFB300', '#D81B60'];

function Dashboard() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [offline, setOffline] = useState(false);
  const [data, setData] = useState([]);
  const [stats, setStats] = useState({});
  const [analytics, setAnalytics] = useState({});

  useEffect(() => {
    const load = async () => {
      try {
        const s = await axios.get('/risk-reports');
        setStats(s.data);
        const a = await axios.get('/analytics');
        setAnalytics(a.data);
        setOffline(false);
      } catch { setOffline(true); }
    };
    load();
    const timer = setInterval(load, 6000);
    return () => clearInterval(timer);
  }, []);

  const handleFile = async (e) => {
    const file = e.target.files[0];
    if (!file || busy) return;
    e.target.value = "";
    if (file.type !== "video/mp4" || !file.size || file.size > 25 * 1024 * 1024) {
      setMessage("Choose a nonempty MP4 up to 25 MiB.");
      return;
    }
    setBusy(true);
    setMessage("Processing video…");
    const f = new FormData();
    f.append('file', file);
    try {
      const res = await axios.post('/upload-video', f);
      setData(res.data.results || []);
      setMessage(res.data.results?.length ? "Report ready." : "No detections in this clip.");
    } catch(e) {
      const detail = e.response?.data?.detail;
      setMessage(typeof detail === "string" ? detail : "Upload failed. Check the local video service.");
    } finally {
      setBusy(false);
    }
  };

  const sample = async () => {
    setBusy(true);
    try {
      const response = await axios.post('/sample');
      setData(response.data.results);
      setMessage("Synthetic sample loaded. No video was processed.");
      setStats((await axios.get('/risk-reports')).data);
      setAnalytics((await axios.get('/analytics')).data);
      setOffline(false);
    } catch {
      setMessage("Start the local API to load a sample.");
    } finally {
      setBusy(false);
    }
  };

  const pieData = Object.entries(analytics.risk_distribution || {}).map(([name, value]) => ({name, value}));

  return (
    <div className="container mt-4">
      {offline && <p role="alert">Reports unavailable. Check the local API connection.</p>}
      <button className="btn btn-primary mb-2" disabled={busy} onClick={sample}>Load synthetic sample</button>
      <p role="status">{message}</p>
      <input aria-label="Traffic sample" disabled={busy} type="file" accept="video/mp4" onChange={handleFile} className="mb-3 form-control" />

      <h3>Detected Vehicles</h3>
      <Table striped bordered hover size="sm">
        <thead>
          <tr><th>Plate</th><th>Speed</th><th>Risk</th><th>Flags</th></tr>
        </thead>
        <tbody>
          {data.map((v,i) => (
            <tr key={i}>
              <td>{v.plate}</td>
              <td>{v.speed}</td>
              <td>{v.risk.level} ({v.risk.score})</td>
              <td>{v.flags.join(', ')}</td>
            </tr>
          ))}
        </tbody>
      </Table>

      <div className="row mt-4">
        <div className="col-md-6">
          <h4>Stats</h4>
          <ul>
            <li>Total: {stats.total}</li>
            <li>Violators: {stats.violators}</li>
            <li>Avg Speed: {stats.avg_speed}</li>
            <li>High Risk: {stats.high_risk}</li>
          </ul>
        </div>
        <div className="col-md-6">
          <h4>Risk Distribution</h4>
          <PieChart width={300} height={250}>
            <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label>
              {pieData.map((entry, i) => <Cell key={`cell-${i}`} fill={COLORS[i]} />)}
            </Pie>
          </PieChart>
        </div>
      </div>

      <p className="mt-3 text-muted">Local demo · Use a de-identified MP4 up to 25 MiB. Speed and risk are illustrative.</p>
    </div>
  );
}

export default Dashboard;