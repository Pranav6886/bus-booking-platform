import { useEffect, useState } from "react";
import { BusFront, Building2, Check, CircleAlert, ClipboardList, LayoutDashboard, LogOut, MapPin, Plus, RefreshCw, Route as RouteIcon, ShieldCheck, X } from "lucide-react";
import api from "./services/api";

const label = (value = "") => String(value).replaceAll("_", " ").toLowerCase().replace(/\b\w/g, c => c.toUpperCase());
const errorText = error => error.response?.data?.detail || error.message || "Something went wrong.";

export default function Portal({ role, onLogout }) {
  const isAdmin = role === "ADMIN";
  const [tab, setTab] = useState(isAdmin ? "operators" : "overview");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState({});

  async function load(nextTab = tab) {
    setLoading(true);
    setError("");
    try {
      let response;
      if (isAdmin) {
        const paths = {
          operators: "/admin/operators/pending",
          requests: "/admin/operator-stop-requests/pending",
          stops: "/admin/stops/approved",
        };
        response = await api.get(paths[nextTab]);
      } else if (nextTab === "overview") response = await api.get("/operators/dashboard");
      else if (nextTab === "buses") response = await api.get("/buses");
      else if (nextTab === "routes") response = await api.get("/routes");
      else if (nextTab === "stops") {
        const [approved, requests] = await Promise.all([api.get("/stops/approved"), api.get("/stops/requests")]);
        response = { data: { approved: approved.data, requests: requests.data } };
      }
      setData(response?.data ?? null);
    } catch (err) {
      setData(null);
      setError(errorText(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(tab); }, [tab, role]);

  async function act(id, path, body = {}) {
    setBusyId(id ?? path);
    setError(""); setNotice("");
    try {
      if (path.endsWith("/status")) await api.patch(path, body);
      else await api.post(path, body);
      setNotice("Saved successfully.");
      await load(tab);
    } catch (err) { setError(errorText(err)); }
    finally { setBusyId(null); }
  }

  async function submit(event) {
    event.preventDefault();
    setBusyId("form"); setError(""); setNotice("");
    try {
      if (isAdmin && tab === "stops") await api.post("/admin/stops", form);
      else if (!isAdmin && tab === "buses") await api.post("/buses", { ...form, total_seats: Number(form.total_seats) });
      else if (!isAdmin && tab === "routes") await api.post("/routes", form);
      else if (!isAdmin && tab === "stops") await api.post("/stops/requests", { stop_id: Number(form.stop_id) });
      setForm({}); setFormOpen(false); setNotice("Saved successfully."); await load(tab);
    } catch (err) { setError(errorText(err)); }
    finally { setBusyId(null); }
  }

  const nav = isAdmin
    ? [["operators", ShieldCheck, "Operator approvals"], ["requests", ClipboardList, "Stop requests"], ["stops", MapPin, "Platform stops"]]
    : [["overview", LayoutDashboard, "Overview"], ["buses", BusFront, "Buses"], ["routes", RouteIcon, "Routes"], ["stops", MapPin, "Stops"]];

  return <div className="portal-shell">
    <aside className="portal-sidebar">
      <a className="brand" href="#home"><span className="brand-icon"><BusFront /></span>GoBus</a>
      <div className="portal-workspace"><span className="portal-workspace-icon">{isAdmin ? <ShieldCheck size={17}/> : <Building2 size={17}/>}</span><span><b>{isAdmin ? "Platform admin" : "Operator workspace"}</b><small>{isAdmin ? "Administration" : "Management portal"}</small></span></div>
      <span className="portal-nav-label">WORKSPACE</span>
      <nav className="portal-nav" aria-label="Workspace">
        {nav.map(([id, Icon, text]) => <button key={id} className={tab === id ? "active" : ""} onClick={() => { setTab(id); setNotice(""); setFormOpen(false); }}><Icon size={17}/>{text}</button>)}
      </nav>
      <button className="portal-logout" onClick={onLogout}><LogOut size={16}/> Sign out</button>
    </aside>
    <main className="portal-main">
      <header className="portal-topbar"><span>{isAdmin ? "GoBus administration" : "Operator workspace"}</span><button className="portal-refresh" onClick={() => load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></header>
      <section className="portal-content">
        <div className="portal-heading"><div><span className="eyebrow">{isAdmin ? "PLATFORM MANAGEMENT" : "BUSINESS MANAGEMENT"}</span><h1>{nav.find(item => item[0] === tab)?.[2]}</h1><p>{isAdmin ? "Review applications and manage platform stop access." : "Manage your fleet and routes from one place."}</p></div>
          {((isAdmin && tab === "stops") || (!isAdmin && ["buses", "routes", "stops"].includes(tab))) && <button className="portal-primary" onClick={() => { setForm({}); setFormOpen(true); }}><Plus size={16}/>{tab === "buses" ? "Add bus" : tab === "routes" ? "Add route" : isAdmin ? "Add platform stop" : "Request stop access"}</button>}
        </div>
        {error && <div className="portal-alert error"><CircleAlert size={17}/>{error}</div>}
        {notice && <div className="portal-alert success"><Check size={17}/>{notice}</div>}
        {formOpen && <form className="portal-form" onSubmit={submit}>
          <div className="portal-form-title"><h2>{tab === "buses" ? "Bus details" : tab === "routes" ? "Route details" : tab === "stops" ? (isAdmin ? "New platform stop" : "Request access to a stop") : "Details"}</h2><button type="button" className="icon-button" aria-label="Close" onClick={() => setFormOpen(false)}><X size={17}/></button></div>
          {!isAdmin && tab === "buses" && <div className="portal-form-grid"><Field label="Bus name" name="bus_name" form={form} setForm={setForm} required/><Field label="Registration number" name="registration_number" form={form} setForm={setForm} required/><SelectField label="Bus type" name="bus_type" options={["AC", "NON_AC"]} form={form} setForm={setForm}/><SelectField label="Layout" name="layout_type" options={["SEATER", "SLEEPER", "SEMI_SLEEPER"]} form={form} setForm={setForm}/><Field label="Seat count" name="total_seats" type="number" form={form} setForm={setForm} required/></div>}
          {!isAdmin && tab === "routes" && <div className="portal-form-grid"><Field label="Route name" name="route_name" form={form} setForm={setForm} required/><Field label="From city" name="source_city" form={form} setForm={setForm} required/><Field label="To city" name="destination_city" form={form} setForm={setForm} required/></div>}
          {tab === "stops" && isAdmin && <div className="portal-form-grid"><Field label="City" name="city" form={form} setForm={setForm} required/><Field label="Stop name" name="stop_name" form={form} setForm={setForm} required/><Field label="Address" name="address" form={form} setForm={setForm} required/><Field label="Latitude (optional)" name="latitude" type="number" form={form} setForm={setForm}/><Field label="Longitude (optional)" name="longitude" type="number" form={form} setForm={setForm}/></div>}
          {tab === "stops" && !isAdmin && <label className="portal-field"><span>Approved platform stop</span><select required value={form.stop_id || ""} onChange={event => setForm({ ...form, stop_id: event.target.value })}><option value="">Select a stop</option>{data?.approved?.map(stop => <option key={stop.id} value={stop.id}>{stop.city} — {stop.stop_name}</option>)}</select></label>}
          <div className="portal-form-actions"><button type="button" className="portal-secondary" onClick={() => setFormOpen(false)}>Cancel</button><button className="portal-primary" disabled={busyId === "form"}>{busyId === "form" ? "Saving…" : "Save"}</button></div>
        </form>}
        {loading ? <div className="portal-loading">Loading workspace…</div> : <PortalContent role={role} tab={tab} data={data} act={act} busyId={busyId}/>}
      </section>
    </main>
  </div>;
}

function Field({ label: title, name, form, setForm, type = "text", required = false }) {
  return <label className="portal-field"><span>{title}</span><input type={type} step={type === "number" ? "any" : undefined} required={required} min={type === "number" ? 0 : undefined} value={form[name] || ""} onChange={event => setForm({ ...form, [name]: event.target.value })}/></label>;
}
function SelectField({ label: title, name, options, form, setForm }) {
  return <label className="portal-field"><span>{title}</span><select value={form[name] || options[0]} onChange={event => setForm({ ...form, [name]: event.target.value })}>{options.map(option => <option key={option}>{option}</option>)}</select></label>;
}

function PortalContent({ role, tab, data, act, busyId }) {
  const admin = role === "ADMIN";
  if (admin && tab === "operators") return <DataList rows={data} empty="There are no operator applications waiting for review." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.company_name}</b><span>{item.legal_name || "Legal name not provided"}</span><small>Registration: {item.registration_number || "Not provided"} · Submitted {new Date(item.created_at).toLocaleDateString()}</small></div><div className="portal-actions"><button className="portal-primary" disabled={busyId === item.id} onClick={() => act(item.id, `/admin/operators/${item.id}/approve`, {})}><Check size={15}/> Approve</button><button className="portal-danger" disabled={busyId === item.id} onClick={() => act(item.id, `/admin/operators/${item.id}/reject`, {})}><X size={15}/> Reject</button></div></article>}/>
  if (admin && tab === "requests") return <DataList rows={data} empty="No operator stop requests are pending." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>Stop request #{item.id}</b><span>Operator #{item.operator_id} · Stop #{item.stop_id}</span><small>Submitted {new Date(item.created_at).toLocaleDateString()}</small></div><div className="portal-actions"><button className="portal-primary" onClick={() => act(item.id, `/admin/operator-stop-requests/${item.id}/approve`)}><Check size={15}/> Approve</button><button className="portal-danger" onClick={() => act(item.id, `/admin/operator-stop-requests/${item.id}/reject`)}><X size={15}/> Reject</button></div></article>}/>
  if (admin && tab === "stops") return <DataList rows={data} empty="No approved platform stops yet." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.stop_name}</b><span>{item.city}</span><small>{item.address}</small></div><StatusBadge value={item.status}/></article>}/>
  if (tab === "overview") {
    const stats = data?.statistics || {};
    return <><div className="portal-welcome"><Building2 size={23}/><div><b>{data?.company?.company_name || "Your operator account"}</b><span>Here’s a summary of your operation.</span></div></div><div className="portal-stat-grid">{[["Total buses", stats.total_buses], ["Active buses", stats.active_buses], ["Routes", stats.total_routes], ["Trips", stats.total_trips], ["Bookings", stats.total_bookings], ["Confirmed", stats.confirmed_bookings]].map(([title, count]) => <div className="portal-stat" key={title}><span>{title}</span><b>{count ?? 0}</b></div>)}</div><div className="portal-note"><CircleAlert size={17}/><span>Trip scheduling is not available in the current backend API. You can set up buses, routes and stop access here; trips need a scheduling endpoint before customers can book operator services.</span></div></>;
  }
  if (!admin && tab === "buses") return <DataList rows={data} empty="No buses added yet. Add your first bus to start building your fleet." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.bus_name}</b><span>{item.registration_number} · {label(item.bus_type)} · {label(item.layout_type)}</span><small>{item.total_seats} seats · Added {new Date(item.created_at).toLocaleDateString()}</small></div><StatusBadge value={item.status}/><button className="portal-secondary compact" disabled={item.status === "SUSPENDED" || busyId === item.id} onClick={() => act(item.id, `/buses/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button></article>}/>
  if (!admin && tab === "routes") return <DataList rows={data} empty="No routes configured yet. Add a route to connect your stops." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.route_name}</b><span>{item.source_city} <span aria-hidden="true">→</span> {item.destination_city}</span><small>Route #{item.id}</small></div><StatusBadge value={item.status}/><button className="portal-secondary compact" disabled={busyId === item.id} onClick={() => act(item.id, `/routes/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button></article>}/>
  if (!admin && tab === "stops") return <><div className="portal-subheading"><h2>Approved platform stops</h2><span>{data?.approved?.length || 0} available</span></div><DataList rows={data?.approved} empty="No approved platform stops are available." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.stop_name}</b><span>{item.city}</span><small>{item.address}</small></div><StatusBadge value="APPROVED"/></article>}/><div className="portal-subheading top-space"><h2>Your requests</h2></div><DataList rows={data?.requests} empty="You have not requested stop access yet." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>Stop #{item.stop_id}</b><small>Requested {new Date(item.created_at).toLocaleDateString()}</small></div><StatusBadge value={item.approval_status}/></article>}/></>;
  return <div className="portal-loading">No records to show.</div>;
}

function DataList({ rows, empty, render }) {
  if (!rows?.length) return <div className="portal-empty"><ClipboardList size={24}/><b>{empty}</b></div>;
  return <div className="portal-list">{rows.map(render)}</div>;
}
function StatusBadge({ value }) { return <span className={`status-badge ${String(value || "").toLowerCase()}`}>{label(value)}</span>; }
