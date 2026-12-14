import { useCallback, useEffect, useState } from "react";
import { BusFront, Building2, CalendarDays, Check, CircleAlert, ClipboardList, LayoutDashboard, LogOut, MapPin, Plus, RefreshCw, Route as RouteIcon, ShieldCheck, Ticket, X } from "lucide-react";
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
  const [permissions, setPermissions] = useState(["DASHBOARD_VIEW"]);

  useEffect(() => {
    if (!isAdmin) api.get("/operator/permissions").then(response => setPermissions(response.data)).catch(() => {});
  }, [isAdmin]);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState({});
  const [editingId, setEditingId] = useState(null);
  const [editInitial, setEditInitial] = useState(null);

  const load = useCallback(async (nextTab = tab) => {
    setLoading(true);
    setError("");
    try {
      let response;
      if (isAdmin) {
        const paths = {
          overview: "/admin/dashboard",
          operators: "/admin/operators/pending",
          allOperators: "/admin/operators",
          users: "/admin/users",
          buses: "/admin/buses",
          routes: "/admin/routes",
          trips: "/admin/trips",
          bookings: "/admin/bookings",
          stopReview: "/admin/stops/pending",
          requests: "/admin/operator-stop-requests/pending",
          stops: "/admin/stops/approved",
          documents: "/admin/documents",
          amenities: "/admin/amenities",
        };
        if (nextTab === "payments") {
          const [payments, refunds] = await Promise.all([api.get("/admin/payments"), api.get("/admin/refunds")]);
          response = { data: { payments: payments.data, refunds: refunds.data } };
        } else response = await api.get(paths[nextTab]);
      } else if (nextTab === "overview") response = await api.get("/operators/dashboard");
      else if (nextTab === "buses") response = await api.get("/buses");
      else if (nextTab === "routes") response = await api.get("/routes");
      else if (nextTab === "trips") {
        const [trips, buses, routes] = await Promise.all([api.get("/operator/trips"), api.get("/buses"), api.get("/routes")]);
        response = { data: { trips: trips.data, buses: buses.data, routes: routes.data } };
      }
      else if (nextTab === "bookings") response = await api.get("/operator/bookings");
      else if (nextTab === "staff") response = await api.get("/operator/staff");
      else if (nextTab === "documents") response = await api.get("/operator/documents");
      else if (nextTab === "amenities") {
        const [amenities, buses] = await Promise.all([api.get("/operator/amenities"), api.get("/buses")]);
        const assignments = await Promise.all(buses.data.map(bus => api.get(`/operator/buses/${bus.id}/amenities`)));
        response = { data: { amenities: amenities.data, buses: buses.data.map((bus, index) => ({ ...bus, amenities: assignments[index].data })) } };
      }
      else if (nextTab === "policy" || nextTab === "settings") {
        const path = nextTab === "policy" ? "/operator/cancellation-policy" : "/operator/settings";
        response = await api.get(path);
      }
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
  }, [isAdmin, tab]);

  // Loading the selected tab synchronizes this view with its API data.
  // eslint-disable-next-line react/set-state-in-effect
  useEffect(() => { load(tab); }, [load, tab]);

  async function act(id, path, body = {}) {
    setBusyId(id ?? path);
    setError(""); setNotice("");
    try {
      if (path.endsWith("/status") || path.endsWith("/review")) await api.patch(path, body);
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
      else if (isAdmin && tab === "amenities") await api.post("/admin/amenities", form);
      else if (isAdmin && tab === "documents") throw new Error("Review documents from the list below.");
      else if (!isAdmin && tab === "staff") await api.post("/operator/staff", form);
      else if (!isAdmin && tab === "settings") await api.put("/operator/settings", { turnaround_buffer_minutes: Number(form.turnaround_buffer_minutes) });
      else if (!isAdmin && tab === "policy") await api.put("/operator/cancellation-policy", {
        policy_name: form.policy_name || "Standard cancellation policy",
        slabs: [
          { min_hours_before_departure: 0, max_hours_before_departure: 2, charge_percentage: Number(form.charge_0_2 || 50), fixed_charge: 0 },
          { min_hours_before_departure: 2, max_hours_before_departure: 24, charge_percentage: Number(form.charge_2_24 || 25), fixed_charge: 0 },
          { min_hours_before_departure: 24, max_hours_before_departure: null, charge_percentage: Number(form.charge_24_plus || 0), fixed_charge: 0 },
        ],
      });
      else if (!isAdmin && tab === "buses") {
        const payload = { ...form, total_seats: Number(form.total_seats) };
        if (editingId) {
          delete payload.seats_per_row; delete payload.decks;
          if (Number(form.total_seats) === editInitial?.total_seats) delete payload.total_seats;
          if (form.layout_type === editInitial?.layout_type) delete payload.layout_type;
          await api.patch(`/buses/${editingId}`, payload);
        }
        else await api.post("/buses", payload);
      }
      else if (!isAdmin && tab === "routes") {
        if (editingId) await api.patch(`/routes/${editingId}`, form);
        else await api.post("/routes", form);
      }
      else if (!isAdmin && tab === "trips") await api.post("/operator/trips", {
        route_id: Number(form.route_id), bus_id: Number(form.bus_id),
        departure_datetime: form.departure_datetime,
        arrival_datetime: form.arrival_datetime,
      });
      else if (!isAdmin && tab === "stops") await api.post("/stops/requests", { stop_id: Number(form.stop_id) });
      setForm({}); setEditingId(null); setEditInitial(null); setFormOpen(false); setNotice("Saved successfully."); await load(tab);
    } catch (err) { setError(errorText(err)); }
    finally { setBusyId(null); }
  }

  const nav = isAdmin
    ? [["overview", LayoutDashboard, "Dashboard"], ["operators", ShieldCheck, "Applications"], ["documents", ClipboardList, "Operator documents"], ["allOperators", Building2, "Operators"], ["users", ClipboardList, "Users"], ["buses", BusFront, "Buses"], ["routes", RouteIcon, "Routes"], ["trips", CalendarDays, "Trips"], ["bookings", Ticket, "Bookings"], ["payments", ShieldCheck, "Payments & refunds"], ["stopReview", MapPin, "Stop approvals"], ["requests", ClipboardList, "Operator stop requests"], ["stops", MapPin, "Platform stops"], ["amenities", ClipboardList, "Amenities"]]
    : [["overview", LayoutDashboard, "Overview"], ["buses", BusFront, "Buses"], ["routes", RouteIcon, "Routes"], ["trips", CalendarDays, "Trips"], ["bookings", Ticket, "Bookings"], ["stops", MapPin, "Stops"], ["amenities", ClipboardList, "Bus amenities"], ["staff", Building2, "Staff accounts"], ["policy", ShieldCheck, "Cancellation policy"], ["settings", LayoutDashboard, "Schedule settings"], ["documents", ClipboardList, "Company documents"]];
  const permissionForTab = { overview: "DASHBOARD_VIEW", buses: "BUS_VIEW", routes: "ROUTE_VIEW", trips: "TRIP_VIEW", bookings: "BOOKING_VIEW", stops: "STOP_VIEW", amenities: "OPERATOR_AMENITY_MANAGE", staff: "OPERATOR_STAFF_MANAGE", policy: "OPERATOR_POLICY_MANAGE", settings: "OPERATOR_SETTINGS_MANAGE", documents: "OPERATOR_DOCUMENT_MANAGE" };
  const visibleNav = isAdmin ? nav : nav.filter(([id]) => permissions.includes(permissionForTab[id]));
  const createPermission = { buses: "BUS_CREATE", routes: "ROUTE_CREATE", trips: "TRIP_CREATE", stops: "STOP_REQUEST", staff: "OPERATOR_STAFF_MANAGE", policy: "OPERATOR_POLICY_MANAGE", settings: "OPERATOR_SETTINGS_MANAGE", amenities: "OPERATOR_AMENITY_MANAGE" };
  const canCreate = (isAdmin && ["stops", "amenities"].includes(tab)) || (!isAdmin && permissions.includes(createPermission[tab]));

  return <div className="portal-shell">
    <aside className="portal-sidebar">
      <a className="brand" href="#home"><span className="brand-icon"><BusFront /></span>GoBus</a>
      <div className="portal-workspace"><span className="portal-workspace-icon">{isAdmin ? <ShieldCheck size={17}/> : <Building2 size={17}/>}</span><span><b>{isAdmin ? "Platform admin" : "Operator workspace"}</b><small>{isAdmin ? "Administration" : "Management portal"}</small></span></div>
      <span className="portal-nav-label">WORKSPACE</span>
      <nav className="portal-nav" aria-label="Workspace">
        {visibleNav.map(([id, Icon, text]) => <button key={id} className={tab === id ? "active" : ""} onClick={() => { setTab(id); setNotice(""); setFormOpen(false); }}><Icon size={17}/>{text}</button>)}
      </nav>
      <button className="portal-logout" onClick={onLogout}><LogOut size={16}/> Sign out</button>
    </aside>
    <main className="portal-main">
      <header className="portal-topbar"><span>{isAdmin ? "GoBus administration" : "Operator workspace"}</span><button className="portal-refresh" onClick={() => load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></header>
      <section className="portal-content">
        <div className="portal-heading"><div><span className="eyebrow">{isAdmin ? "PLATFORM MANAGEMENT" : "BUSINESS MANAGEMENT"}</span><h1>{visibleNav.find(item => item[0] === tab)?.[2] || "Operator workspace"}</h1><p>{isAdmin ? "Review applications and manage platform stop access." : "Manage your fleet and routes from one place."}</p></div>
          {canCreate && <button className="portal-primary" onClick={() => { setEditingId(null); setEditInitial(null); setForm({}); setFormOpen(true); }}><Plus size={16}/>{tab === "buses" ? "Add bus" : tab === "routes" ? "Add route" : tab === "trips" ? "Schedule trip" : tab === "staff" ? "Add staff member" : tab === "policy" ? "Save policy" : tab === "settings" ? "Save settings" : tab === "amenities" ? "Add amenity" : isAdmin ? "Add platform stop" : "Request stop access"}</button>}
        </div>
        {error && <div className="portal-alert error"><CircleAlert size={17}/>{error}</div>}
        {notice && <div className="portal-alert success"><Check size={17}/>{notice}</div>}
        {formOpen && <form className="portal-form" onSubmit={submit}>
          <div className="portal-form-title"><h2>{editingId ? `Edit ${tab === "buses" ? "bus" : "route"}` : tab === "buses" ? "Bus details" : tab === "routes" ? "Route details" : tab === "trips" ? "Trip schedule" : tab === "stops" ? (isAdmin ? "New platform stop" : "Request access to a stop") : "Details"}</h2><button type="button" className="icon-button" aria-label="Close" onClick={() => { setFormOpen(false); setEditingId(null); setEditInitial(null); }}><X size={17}/></button></div>
          {!isAdmin && tab === "buses" && <div className="portal-form-grid"><Field label="Bus name" name="bus_name" form={form} setForm={setForm} required/><Field label="Registration number" name="registration_number" form={form} setForm={setForm} required/><SelectField label="Bus type" name="bus_type" options={["AC", "NON_AC"]} form={form} setForm={setForm}/><SelectField label="Layout" name="layout_type" options={["SEATER", "SLEEPER", "SEMI_SLEEPER"]} form={form} setForm={setForm}/><Field label="Seat count" name="total_seats" type="number" form={form} setForm={setForm} required/>{!editingId && <><SelectField label="Seats per row" name="seats_per_row" options={[4, 3]} form={form} setForm={setForm}/><SelectField label="Sleeper decks" name="decks" options={[1, 2]} form={form} setForm={setForm}/></>}</div>}
          {!isAdmin && tab === "routes" && <div className="portal-form-grid"><Field label="Route name" name="route_name" form={form} setForm={setForm} required/><Field label="From city" name="source_city" form={form} setForm={setForm} required/><Field label="To city" name="destination_city" form={form} setForm={setForm} required/></div>}
          {!isAdmin && tab === "staff" && <div className="portal-form-grid"><Field label="First name" name="first_name" form={form} setForm={setForm} required/><Field label="Last name" name="last_name" form={form} setForm={setForm} required/><Field label="Email" name="email" type="email" form={form} setForm={setForm} required/><Field label="Temporary password (10+ characters)" name="password" type="password" form={form} setForm={setForm} required/><SelectField label="Role" name="role" options={["OPERATOR_BOOKING_STAFF", "OPERATOR_FLEET_MANAGER", "OPERATOR_ACCOUNTANT", "OPERATOR_MANAGER"]} form={form} setForm={setForm}/></div>}
          {!isAdmin && tab === "settings" && <div className="portal-form-grid"><Field label="Turnaround buffer between trips (minutes)" name="turnaround_buffer_minutes" type="number" form={form} setForm={setForm} required/></div>}
          {!isAdmin && tab === "policy" && <div className="portal-form-grid"><Field label="Policy name" name="policy_name" form={form} setForm={setForm}/><Field label="Cancellation charge 0–2 hours (%)" name="charge_0_2" type="number" form={form} setForm={setForm} required/><Field label="Cancellation charge 2–24 hours (%)" name="charge_2_24" type="number" form={form} setForm={setForm} required/><Field label="Cancellation charge 24+ hours (%)" name="charge_24_plus" type="number" form={form} setForm={setForm} required/></div>}
          {!isAdmin && tab === "trips" && <div className="portal-form-grid"><label className="portal-field"><span>Active route</span><select required value={form.route_id || ""} onChange={event => setForm({ ...form, route_id: event.target.value })}><option value="">Choose a route</option>{data?.routes?.filter(route => route.status === "ACTIVE").map(route => <option key={route.id} value={route.id}>{route.route_name} ({route.source_city} → {route.destination_city})</option>)}</select></label><label className="portal-field"><span>Active bus</span><select required value={form.bus_id || ""} onChange={event => setForm({ ...form, bus_id: event.target.value })}><option value="">Choose a bus</option>{data?.buses?.filter(bus => bus.status === "ACTIVE").map(bus => <option key={bus.id} value={bus.id}>{bus.bus_name} · {bus.registration_number}</option>)}</select></label><Field label="Departure" name="departure_datetime" type="datetime-local" form={form} setForm={setForm} required/><Field label="Arrival" name="arrival_datetime" type="datetime-local" form={form} setForm={setForm} required/></div>}
          {tab === "stops" && isAdmin && <div className="portal-form-grid"><Field label="City" name="city" form={form} setForm={setForm} required/><Field label="Stop name" name="stop_name" form={form} setForm={setForm} required/><Field label="Address" name="address" form={form} setForm={setForm} required/><Field label="Latitude (optional)" name="latitude" type="number" form={form} setForm={setForm}/><Field label="Longitude (optional)" name="longitude" type="number" form={form} setForm={setForm}/></div>}
          {tab === "stops" && !isAdmin && <label className="portal-field"><span>Approved platform stop</span><select required value={form.stop_id || ""} onChange={event => setForm({ ...form, stop_id: event.target.value })}><option value="">Select a stop</option>{data?.approved?.map(stop => <option key={stop.id} value={stop.id}>{stop.city} — {stop.stop_name}</option>)}</select></label>}
          {isAdmin && tab === "amenities" && <div className="portal-form-grid"><Field label="Amenity name" name="amenity_name" form={form} setForm={setForm} required/><Field label="Description (optional)" name="description" form={form} setForm={setForm}/></div>}
          {tab === "trips" && (!data?.routes?.some(route => route.status === "ACTIVE") || !data?.buses?.some(bus => bus.status === "ACTIVE")) && <div className="portal-note form-note"><CircleAlert size={15}/><span>Activate a bus and a route with approved stops and fares before scheduling a trip.</span></div>}
          <div className="portal-form-actions"><button type="button" className="portal-secondary" onClick={() => setFormOpen(false)}>Cancel</button><button className="portal-primary" disabled={busyId === "form" || (tab === "trips" && (!data?.routes?.some(route => route.status === "ACTIVE") || !data?.buses?.some(bus => bus.status === "ACTIVE")))}>{busyId === "form" ? "Saving…" : "Save"}</button></div>
        </form>}
        {loading ? <div className="portal-loading">Loading workspace…</div> : <PortalContent role={role} tab={tab} data={data} act={act} busyId={busyId} hasPermission={permission => isAdmin || permissions.includes(permission)} refresh={() => load(tab)} onEdit={item => { setEditingId(item.id); setEditInitial(item); setForm({ ...item }); setFormOpen(true); }}/>}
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

function PortalContent({ role, tab, data, act, busyId, onEdit, refresh, hasPermission }) {
  const admin = role === "ADMIN";
  if (admin && tab === "overview") return <div className="portal-stat-grid">{[["Customers", data?.customers], ["Operators", data?.operators], ["Pending applications", data?.pending_operators], ["Buses", data?.buses], ["Routes", data?.routes], ["Trips", data?.trips], ["Bookings", data?.bookings], ["Payments", data?.payments], ["Pending refunds", data?.pending_refunds]].map(([title, count]) => <div className="portal-stat" key={title}><span>{title}</span><b>{count ?? 0}</b></div>)}</div>;
  if (admin && tab === "operators") return <DataList rows={data} empty="There are no operator applications waiting for review." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.company_name}</b><span>{item.legal_name || "Legal name not provided"}</span><small>Registration: {item.registration_number || "Not provided"} · Submitted {new Date(item.created_at).toLocaleDateString()}</small></div><div className="portal-actions"><button className="portal-primary" disabled={busyId === item.id} onClick={() => act(item.id, `/admin/operators/${item.id}/approve`, {})}><Check size={15}/> Approve</button><button className="portal-danger" disabled={busyId === item.id} onClick={() => { const remarks = window.prompt("Reason for rejecting this application:"); if (remarks?.trim()) act(item.id, `/admin/operators/${item.id}/reject`, { remarks }); }}><X size={15}/> Reject</button></div></article>}/>
  if (admin && tab === "allOperators") return <DataList rows={data} empty="No operators are registered." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.company_name}</b><span>{item.legal_name || "Legal name not provided"} · #{item.id}</span><small>Registration: {item.registration_number || "Not provided"}</small></div><StatusBadge value={item.status}/>{item.status === "APPROVED" && <button className="portal-danger compact" onClick={() => act(item.id, `/admin/operators/${item.id}/suspend`, {})}>Suspend</button>}</article>}/>
  if (admin && tab === "users") return <DataList rows={data} empty="No user accounts found." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.first_name} {item.last_name}</b><span>{item.email} · {item.account_type}</span><small>User #{item.id} · Joined {new Date(item.created_at).toLocaleDateString()}</small></div><StatusBadge value={item.status}/>{item.account_type !== "ADMIN" && <button className="portal-secondary compact" onClick={() => act(item.id, `/admin/users/${item.id}/status`, { status: item.status === "ACTIVE" ? "BLOCKED" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Block account" : "Reactivate"}</button>}</article>}/>
  if (admin && tab === "buses") return <DataList rows={data} empty="No buses have been registered." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.bus_name} · {item.registration_number}</b><span>Operator #{item.operator_id} · {label(item.bus_type)} · {label(item.layout_type)}</span><small>{item.total_seats} seats · Bus #{item.id}</small></div><StatusBadge value={item.status}/><button className="portal-secondary compact" onClick={() => act(item.id, `/admin/buses/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button></article>}/>
  if (admin && tab === "routes") return <DataList rows={data} empty="No routes have been configured." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.route_name}</b><span>{item.source_city} → {item.destination_city}</span><small>Operator #{item.operator_id} · Route #{item.id}</small></div><StatusBadge value={item.status}/><button className="portal-secondary compact" onClick={() => act(item.id, `/admin/routes/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button></article>}/>
  if (admin && tab === "trips") return <DataList rows={data} empty="No trips have been scheduled." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>Trip #{item.id}</b><span>Operator #{item.operator_id} · Route #{item.route_id} · Bus #{item.bus_id}</span><small>{new Date(item.departure_datetime).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</small></div><StatusBadge value={item.status}/>{hasPermission("TRIP_STATUS_UPDATE") && ["SCHEDULED", "ACTIVE"].includes(item.status) && <button className="portal-danger compact" onClick={() => act(item.id, `/admin/trips/${item.id}/status`, { status: "CANCELLED" })}>Cancel trip</button>}</article>}/>
  if (admin && tab === "bookings") return <DataList rows={data} empty="No bookings have been made." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.booking_reference}</b><span>Customer #{item.customer_id} · Trip #{item.trip_id}</span><small>Booking #{item.id}</small></div><StatusBadge value={item.status}/><b className="portal-amount">₹{Number(item.total_fare).toLocaleString("en-IN")}</b></article>}/>
  if (admin && tab === "payments") return <><div className="portal-subheading"><h2>Payments</h2></div><DataList rows={data?.payments} empty="No payments have been recorded." render={item => <article className="portal-card" key={`payment-${item.id}`}><div className="portal-card-copy"><b>Payment #{item.id} · Booking #{item.booking_id}</b><span>{item.currency} {Number(item.amount).toLocaleString("en-IN")}</span></div><StatusBadge value={item.status}/></article>}/><div className="portal-subheading top-space"><h2>Simulated refunds</h2></div><DataList rows={data?.refunds} empty="No refunds are pending." render={item => <article className="portal-card" key={`refund-${item.id}`}><div className="portal-card-copy"><b>Refund #{item.id} · Payment #{item.payment_id}</b><span>{item.currency} {Number(item.amount).toLocaleString("en-IN")}</span><small>{item.reason || "Cancellation refund"}</small></div><StatusBadge value={item.status}/>{item.status === "PENDING" && <button className="portal-primary compact" onClick={() => act(item.id, `/admin/refunds/${item.id}/process`)}>Process demo refund</button>}</article>}/></>;
  if (admin && tab === "stopReview") return <DataList rows={data} empty="No platform stops are waiting for review." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.stop_name}</b><span>{item.city}</span><small>{item.address}</small></div><div className="portal-actions"><button className="portal-primary" onClick={() => act(item.id, `/admin/stops/${item.id}/approve`)}><Check size={15}/> Approve</button><button className="portal-danger" onClick={() => act(item.id, `/admin/stops/${item.id}/reject`)}><X size={15}/> Reject</button></div></article>}/>
  if (admin && tab === "requests") return <DataList rows={data} empty="No operator stop requests are pending." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>Stop request #{item.id}</b><span>Operator #{item.operator_id} · Stop #{item.stop_id}</span><small>Submitted {new Date(item.created_at).toLocaleDateString()}</small></div><div className="portal-actions"><button className="portal-primary" onClick={() => act(item.id, `/admin/operator-stop-requests/${item.id}/approve`)}><Check size={15}/> Approve</button><button className="portal-danger" onClick={() => act(item.id, `/admin/operator-stop-requests/${item.id}/reject`)}><X size={15}/> Reject</button></div></article>}/>
  if (admin && tab === "stops") return <DataList rows={data} empty="No approved platform stops yet." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.stop_name}</b><span>{item.city}</span><small>{item.address}</small></div><StatusBadge value={item.status}/></article>}/>
  if (admin && tab === "documents") return <DataList rows={data} empty="No operator documents are awaiting review." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.company_name} · {item.document_type}</b><span>Operator #{item.operator_id} · Uploaded {new Date(item.uploaded_at).toLocaleDateString()}</span>{item.rejection_reason && <small>Reason: {item.rejection_reason}</small>}</div><StatusBadge value={item.verification_status}/><div className="portal-actions"><button className="portal-secondary compact" onClick={() => downloadDocument(`/admin/documents/${item.id}/file`, `operator-document-${item.id}`)}>View file</button>{item.verification_status === "PENDING" && <><button className="portal-primary compact" onClick={() => act(item.id, `/admin/documents/${item.id}/review`, { status: "VERIFIED" })}>Verify</button><button className="portal-danger compact" onClick={() => { const rejection_reason = window.prompt("Reason for rejecting this document:"); if (rejection_reason?.trim()) act(item.id, `/admin/documents/${item.id}/review`, { status: "REJECTED", rejection_reason }); }}>Reject</button></>}</div></article>}/>
  if (admin && tab === "amenities") return <DataList rows={data} empty="No bus amenities have been configured." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.amenity_name}</b><span>{item.description || "No description"}</span></div><StatusBadge value={item.status}/><button className="portal-secondary compact" onClick={() => act(item.id, `/admin/amenities/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button></article>}/>
  if (tab === "overview") {
    const stats = data?.statistics || {};
    return <><div className="portal-welcome"><Building2 size={23}/><div><b>{data?.company?.company_name || "Your operator account"}</b><span>Here’s a summary of your operation.</span></div></div><div className="portal-stat-grid">{[["Total buses", stats.total_buses], ["Active buses", stats.active_buses], ["Routes", stats.total_routes], ["Trips", stats.total_trips], ["Bookings", stats.total_bookings], ["Confirmed", stats.confirmed_bookings]].map(([title, count]) => <div className="portal-stat" key={title}><span>{title}</span><b>{count ?? 0}</b></div>)}</div><div className="portal-note"><CircleAlert size={17}/><span>To publish a bookable trip, activate a bus and a route with approved stops and fares, then schedule its departure and arrival.</span></div></>;
  }
  if (!admin && tab === "buses") return <DataList rows={data} empty="No buses added yet. Add your first bus to start building your fleet." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.bus_name}</b><span>{item.registration_number} · {label(item.bus_type)} · {label(item.layout_type)}</span><small>{item.total_seats} seats · Added {new Date(item.created_at).toLocaleDateString()}</small></div><StatusBadge value={item.status}/><div className="portal-actions"><button className="portal-secondary compact" disabled={item.status === "SUSPENDED" || !hasPermission("BUS_UPDATE")} onClick={() => onEdit(item)}>Edit</button>{hasPermission("BUS_STATUS_UPDATE") && <button className="portal-secondary compact" disabled={item.status === "SUSPENDED" || busyId === item.id} onClick={() => act(item.id, `/buses/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button>}</div></article>}/>
  if (!admin && tab === "routes") return <OperatorRoutes rows={data} act={act} busyId={busyId} onEdit={onEdit} hasPermission={hasPermission}/>;
  if (!admin && tab === "trips") return <DataList rows={data?.trips} empty="No trips scheduled yet. Activate a route and bus, then schedule a trip." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.route_name}</b><span>{item.bus_name} · {new Date(item.departure_datetime).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span><small>Trip #{item.id} · Arrives {new Date(item.arrival_datetime).toLocaleString([], { dateStyle: "short", timeStyle: "short" })}</small></div><StatusBadge value={item.status}/>{hasPermission("TRIP_STATUS_UPDATE") && ["SCHEDULED", "ACTIVE"].includes(item.status) && <button className="portal-danger compact" disabled={busyId === item.id} onClick={() => act(item.id, `/operator/trips/${item.id}/status`, { status: "CANCELLED" })}>Cancel trip</button>}</article>}/>
  if (!admin && tab === "bookings") return <DataList rows={data} empty="Bookings for your trips will appear here." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.booking_reference} · {item.route_name}</b><span>{item.bus_name} · Departure {new Date(item.departure_datetime).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span><small>{item.passengers.map(passenger => `${passenger.name} · Seat ${passenger.seat_number} · ${passenger.status}`).join(" | ")}</small></div><div className="portal-booking-aside"><StatusBadge value={item.booking_status}/><b>₹{Number(item.total_fare).toLocaleString("en-IN")}</b></div></article>}/>
  if (!admin && tab === "stops") return <><div className="portal-subheading"><h2>Approved platform stops</h2><span>{data?.approved?.length || 0} available</span></div><DataList rows={data?.approved} empty="No approved platform stops are available." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.stop_name}</b><span>{item.city}</span><small>{item.address}</small></div><StatusBadge value="APPROVED"/></article>}/><div className="portal-subheading top-space"><h2>Your requests</h2></div><DataList rows={data?.requests} empty="You have not requested stop access yet." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>Stop #{item.stop_id}</b><small>Requested {new Date(item.created_at).toLocaleDateString()}</small></div><StatusBadge value={item.approval_status}/></article>}/></>;
  if (!admin && tab === "staff") return <DataList rows={data} empty="No staff accounts have been added." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.first_name} {item.last_name}</b><span>{item.email} · {label(item.role)}</span></div><StatusBadge value={item.status}/><button className="portal-secondary compact" onClick={() => act(item.id, `/operator/staff/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Reactivate"}</button></article>}/>
  if (!admin && tab === "amenities") return <DataList rows={data?.buses} empty="Add buses before configuring amenities." render={bus => <BusAmenityEditor key={bus.id} bus={bus} amenities={data?.amenities || []} refresh={refresh}/>}/>
  if (!admin && tab === "documents") return <OperatorDocuments rows={data} refresh={refresh}/>;
  if (!admin && tab === "settings") return <div className="portal-card"><div className="portal-card-copy"><b>Trip turnaround buffer</b><span>{data?.turnaround_buffer_minutes ?? 60} minutes between trips assigned to the same bus</span><small>Schedule validation applies this buffer when creating operator trips.</small></div></div>;
  if (!admin && tab === "policy") return <section className="portal-card"><div className="portal-card-copy"><b>{data?.policy_name || "No cancellation policy configured"}</b><span>Cancellation charges are calculated per passenger and stored with each booking.</span>{data?.slabs?.map(slab => <small key={slab.min_hours_before_departure}>{slab.min_hours_before_departure}–{slab.max_hours_before_departure ?? "∞"} hours: {slab.charge_percentage}% + ₹{Number(slab.fixed_charge).toFixed(2)}</small>)}</div></section>;
  return <div className="portal-loading">No records to show.</div>;
}

function OperatorRoutes({ rows, act, busyId, onEdit, hasPermission }) {
  const [routeId, setRouteId] = useState(null);
  const [stops, setStops] = useState([]);
  const [fares, setFares] = useState([]);
  const [approvedStops, setApprovedStops] = useState([]);
  const [stopId, setStopId] = useState("");
  const [sequence, setSequence] = useState("");
  const [fare, setFare] = useState({ boarding_route_stop_id: "", dropping_route_stop_id: "", fare_amount: "" });
  const [editingFareId, setEditingFareId] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function open(route) {
    setRouteId(route.id); setError("");
    try {
      const [routeStops, routeFares, availableStops] = await Promise.all([
        api.get(`/routes/${route.id}/stops`), api.get(`/routes/${route.id}/fares`), api.get("/stops/approved"),
      ]);
      setStops(routeStops.data); setFares(routeFares.data); setApprovedStops(availableStops.data);
    } catch (err) { setError(errorText(err)); }
  }

  async function addStop(event) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      await api.post(`/routes/${routeId}/stops`, { stop_id: Number(stopId), stop_sequence: Number(sequence) });
      setStopId(""); setSequence(""); await open({ id: routeId });
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }
  async function addFare(event) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const payload = { ...fare, boarding_route_stop_id: Number(fare.boarding_route_stop_id), dropping_route_stop_id: Number(fare.dropping_route_stop_id), fare_amount: Number(fare.fare_amount) };
      if (editingFareId) await api.put(`/routes/${routeId}/fares/${editingFareId}`, payload);
      else await api.post(`/routes/${routeId}/fares`, payload);
      setFare({ boarding_route_stop_id: "", dropping_route_stop_id: "", fare_amount: "" }); setEditingFareId(null); await open({ id: routeId });
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }

  return <>
    <DataList rows={rows} empty="No routes configured yet. Add a route to connect your stops." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.route_name}</b><span>{item.source_city} <span aria-hidden="true">→</span> {item.destination_city}</span><small>Route #{item.id}</small></div><StatusBadge value={item.status}/>{item.status === "DRAFT" && hasPermission("ROUTE_UPDATE") && <button className="portal-secondary compact" onClick={() => onEdit(item)}>Edit</button>}{hasPermission("ROUTE_VIEW") && <button className="portal-secondary compact" onClick={() => open(item)}>{routeId === item.id ? "Configured" : "Stops & fares"}</button>}{hasPermission("ROUTE_STATUS_UPDATE") && <button className="portal-secondary compact" disabled={busyId === item.id} onClick={() => act(item.id, `/routes/${item.id}/status`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" })}>{item.status === "ACTIVE" ? "Deactivate" : "Activate"}</button>}</article>}/>
    {routeId && <section className="route-configurator"><div className="portal-subheading"><h2>Route stops and fare matrix</h2><button className="icon-button" onClick={() => setRouteId(null)} aria-label="Close route editor"><X size={16}/></button></div>{error && <div className="portal-alert error"><CircleAlert size={15}/>{error}</div>}
      <div className="route-stop-list">{stops.map(item => { const stop = approvedStops.find(value => value.id === item.stop_id); return <div className="route-stop-chip" key={item.id}><b>{item.stop_sequence}</b><span>{stop ? `${stop.city} — ${stop.stop_name}` : `Stop ${item.stop_id}`}</span></div>; })}{!stops.length && <small className="portal-inline-empty">Add the route’s first and last stops before activation.</small>}</div>
      {rows?.find(item => item.id === routeId)?.status === "DRAFT" && <>
        <form className="route-config-form" onSubmit={addStop}><label className="portal-field"><span>Approved stop</span><select required value={stopId} onChange={e => setStopId(e.target.value)}><option value="">Choose stop</option>{approvedStops.map(stop => <option key={stop.id} value={stop.id}>{stop.city} — {stop.stop_name}</option>)}</select></label><Field label="Sequence number" name="sequence" type="number" form={{ sequence }} setForm={value => setSequence(value.sequence)} required/><button className="portal-secondary" disabled={busy}><Plus size={13}/> Add stop</button></form>
        {stops.length >= 2 && <form className="route-config-form" onSubmit={addFare}><label className="portal-field"><span>Boarding stop</span><select required value={fare.boarding_route_stop_id} onChange={e => setFare({ ...fare, boarding_route_stop_id: e.target.value, dropping_route_stop_id: "" })}><option value="">From</option>{stops.map(item => { const stop = approvedStops.find(value => value.id === item.stop_id); return <option key={item.id} value={item.id}>{item.stop_sequence}. {stop?.city || `Stop ${item.stop_id}`}</option>; })}</select></label><label className="portal-field"><span>Dropping stop</span><select required value={fare.dropping_route_stop_id} onChange={e => setFare({ ...fare, dropping_route_stop_id: e.target.value })}><option value="">To</option>{stops.filter(item => item.stop_sequence > (stops.find(s => String(s.id) === fare.boarding_route_stop_id)?.stop_sequence || 0)).map(item => { const stop = approvedStops.find(value => value.id === item.stop_id); return <option key={item.id} value={item.id}>{item.stop_sequence}. {stop?.city || `Stop ${item.id}`}</option>; })}</select></label><Field label="Fare (₹)" name="fare_amount" type="number" form={fare} setForm={setFare} required/><button className="portal-secondary" disabled={busy}><Plus size={13}/>{editingFareId ? "Update fare" : "Add fare"}</button>{editingFareId && <button type="button" className="portal-secondary" onClick={() => { setEditingFareId(null); setFare({ boarding_route_stop_id: "", dropping_route_stop_id: "", fare_amount: "" }); }}>Cancel edit</button>}</form>}
      </>}
      <div className="route-fare-list"><b>Configured fares</b>{fares.length ? fares.map(item => <span key={item.id}>Stop #{item.boarding_route_stop_id} → #{item.dropping_route_stop_id}: ₹{Number(item.fare_amount).toLocaleString("en-IN")}{rows?.find(route => route.id === routeId)?.status === "DRAFT" && <button className="portal-secondary compact" onClick={() => { setEditingFareId(item.id); setFare({ boarding_route_stop_id: String(item.boarding_route_stop_id), dropping_route_stop_id: String(item.dropping_route_stop_id), fare_amount: String(item.fare_amount) }); }}>Edit</button>}</span>) : <small>No fares configured. Add a fare for every forward stop pair before scheduling.</small>}</div>
    </section>}
  </>;
}

function DataList({ rows, empty, render }) {
  if (!rows?.length) return <div className="portal-empty"><ClipboardList size={24}/><b>{empty}</b></div>;
  return <div className="portal-list">{rows.map(render)}</div>;
}
function StatusBadge({ value }) { return <span className={`status-badge ${String(value || "").toLowerCase()}`}>{label(value)}</span>; }

async function downloadDocument(path, filename) {
  const response = await api.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url; link.download = filename; link.click();
  URL.revokeObjectURL(url);
}

function BusAmenityEditor({ bus, amenities, refresh }) {
  const [selected, setSelected] = useState(bus.amenities.map(item => item.id));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function save() {
    setBusy(true); setError("");
    try { await api.put(`/operator/buses/${bus.id}/amenities`, { amenity_ids: selected }); await refresh(); }
    catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }
  return <article className="portal-card amenity-editor"><div className="portal-card-copy"><b>{bus.bus_name} · {bus.registration_number}</b><span>{label(bus.status)} · Select amenities on this bus</span>{error && <small className="field-error">{error}</small>}<div className="amenity-options">{amenities.map(item => <label key={item.id}><input type="checkbox" checked={selected.includes(item.id)} onChange={event => setSelected(event.target.checked ? [...selected, item.id] : selected.filter(id => id !== item.id))}/>{item.amenity_name}</label>)}</div></div><button className="portal-primary compact" disabled={busy} onClick={save}>{busy ? "Saving…" : "Save amenities"}</button></article>;
}

function OperatorDocuments({ rows, refresh }) {
  const [documentType, setDocumentType] = useState("");
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  async function upload(event) {
    event.preventDefault();
    if (!file) return setError("Choose a PDF, PNG, or JPEG file first.");
    setBusy(true); setError(""); setNotice("");
    try {
      await api.post(`/operator/documents?document_type=${encodeURIComponent(documentType)}`, file, { headers: { "Content-Type": file.type } });
      setFile(null); setDocumentType(""); setNotice("Document uploaded for administrator review."); await refresh();
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }
  return <><form className="portal-form document-upload" onSubmit={upload}><div className="portal-form-title"><h2>Upload company document</h2></div><div className="portal-form-grid"><label className="portal-field"><span>Document type</span><input required value={documentType} onChange={event => setDocumentType(event.target.value)} placeholder="Business registration"/></label><label className="portal-field"><span>PDF, PNG, or JPEG (up to 10 MB)</span><input required type="file" accept="application/pdf,image/png,image/jpeg" onChange={event => setFile(event.target.files?.[0] || null)}/></label></div>{error && <div className="portal-alert error">{error}</div>}{notice && <div className="portal-alert success">{notice}</div>}<button className="portal-primary" disabled={busy}>{busy ? "Uploading…" : "Upload document"}</button></form><DataList rows={rows} empty="No company documents uploaded." render={item => <article className="portal-card" key={item.id}><div className="portal-card-copy"><b>{item.document_type}</b><small>Uploaded {new Date(item.uploaded_at).toLocaleDateString()}</small>{item.rejection_reason && <small>Admin note: {item.rejection_reason}</small>}</div><StatusBadge value={item.verification_status}/><button className="portal-secondary compact" onClick={() => downloadDocument(`/operator/documents/${item.id}/file`, `company-document-${item.id}`)}>Download</button></article>}/></>;
}
