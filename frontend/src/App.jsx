import { useEffect, useState } from "react";
import {
  Search, BusFront, ShieldCheck, Ticket, Armchair,
  MapPin, CalendarDays, ArrowLeftRight, ArrowLeft,
  User, CreditCard, CheckCircle, LogOut
} from "lucide-react";
import api from "./services/api";
import Portal from "./Portal";
import "./index.css";
import "./seat-layout.css";

function formatDuration(start, end) {
  const totalMinutes = Math.max(0, Math.round((new Date(end).getTime() - new Date(start).getTime()) / 60000));
  if (!Number.isFinite(totalMinutes) || totalMinutes === 0) return "";
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  return hours ? `${hours}h${minutes ? ` ${minutes}m` : ""}` : `${minutes}m`;
}

export default function App() {
  const [source, setSource] = useState("Mumbai");
  const [destination, setDestination] = useState("Pune");
  const [travelDate, setTravelDate] = useState(() => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    return `${tomorrow.getFullYear()}-${String(tomorrow.getMonth() + 1).padStart(2, "0")}-${String(tomorrow.getDate()).padStart(2, "0")}`;
  });
  const [passengerCount, setPassengerCount] = useState(1);
  const [results, setResults] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [user, setUser] = useState(() => localStorage.getItem("access_token") ? "Signed in" : null);
  const [accountType, setAccountType] = useState(() => localStorage.getItem("account_type") || "CUSTOMER");
  const [authMode, setAuthMode] = useState("login");
  const [authRole, setAuthRole] = useState("CUSTOMER");
  const [authOpen, setAuthOpen] = useState(false);
  const [authNotice, setAuthNotice] = useState("");
  const [auth, setAuth] = useState({
    first_name: "", last_name: "", email: "", password: ""
  });

  const [step, setStep] = useState(() => ["OPERATOR", "ADMIN"].includes(localStorage.getItem("account_type")) ? "portal" : "search");
  const [selectedTrip, setSelectedTrip] = useState(null);
  const [stops, setStops] = useState([]);
  const [boarding, setBoarding] = useState("");
  const [dropping, setDropping] = useState("");
  const [seats, setSeats] = useState([]);
  const [selectedSeats, setSelectedSeats] = useState([]);
  const [locks, setLocks] = useState([]);
  const [passengers, setPassengers] = useState([]);
  const [booking, setBooking] = useState(null);
  const [payment, setPayment] = useState(null);
  const [guestContact, setGuestContact] = useState({ email: "", mobile_number: "" });
  const [guestAccessToken, setGuestAccessToken] = useState(null);
  const [cancelledSegments, setCancelledSegments] = useState([]);
  const [bookingNotice, setBookingNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const [minTravelDate] = useState(() => {
    const today = new Date();
    return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  });

  useEffect(() => {
    function handleSessionExpired() {
      setUser(null);
      localStorage.removeItem("account_type");
      setAccountType("CUSTOMER");
      setStep("search");
      setAuthMode("login");
      setAuthOpen(true);
      setError("Your session has expired. Please log in again.");
    }

    window.addEventListener("auth:session-expired", handleSessionExpired);

    return () => {
      window.removeEventListener(
        "auth:session-expired",
        handleSessionExpired
      );
    };
  }, []);


  const isSleeper = selectedTrip?.layout_type === "SLEEPER";
  const floorNumbers = [...new Set(seats.map(s => Number(s.floor_number)))].sort((a,b) => a-b);

  function showError(message) {
    setError(typeof message === "string" ? message : "Something went wrong.");
  }

  async function searchBuses(event) {
    event.preventDefault();
    setError("");
    setResults([]);
    setHasSearched(true);

    if (!source.trim() || !destination.trim() || !travelDate) {
      return showError("Enter source, destination and travel date.");
    }

    setLoading(true);
    try {
      const response = await api.get("/trips/search", {
        params: {
          source_city: source.trim(),
          destination_city: destination.trim(),
          travel_date: travelDate,
          passenger_count: passengerCount,
        },
      });
      setResults(response.data);
      if (!response.data.length) showError("No buses found for this journey.");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  }

  async function authenticate(event) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      const credentials = { email: auth.email, password: auth.password };
      if (authMode === "register") {
        if (authRole === "OPERATOR") {
          await api.post("/operators/register", {
            ...credentials,
            first_name: auth.first_name,
            last_name: auth.last_name,
            company_name: auth.company_name,
            legal_name: auth.legal_name || null,
            registration_number: auth.registration_number || null,
          });
          setAuthMode("login");
          setAuthNotice("Your operator application was submitted. You can sign in after an administrator approves the company.");
          return;
        }
        await api.post("/auth/register", {
          first_name: auth.first_name,
          last_name: auth.last_name,
          email: auth.email,
          password: auth.password,
        });
      }

      const loginPath = authRole === "ADMIN" ? "/auth/admin/login" : authRole === "OPERATOR" ? "/auth/operator/login" : "/auth/login";
      const response = await api.post(loginPath, credentials);

      localStorage.setItem("access_token", response.data.access_token);
      localStorage.setItem("account_type", authRole);
      setAccountType(authRole);
      setUser(auth.email);
      setAuthOpen(false);
      setAuth({ first_name: "", last_name: "", email: "", password: "" });
      setAuthNotice("");
      setStep(authRole === "CUSTOMER" ? (step === "seats" ? "seats" : "search") : "portal");
      setError("");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("account_type");
    setUser(null);
    setAccountType("CUSTOMER");
    setStep("search");
  }

  async function openTrip(trip) {
    setError("");
    setBusy(true);

    try {
      const response = await api.get(`/trips/${trip.trip_id}/stops`);
      setSelectedTrip(trip);
      setStops(response.data.stops || []);
      setBoarding("");
      setDropping("");
      setSelectedSeats([]);
      setLocks([]);
      setSeats([]);
      setStep("stops");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  async function loadSeats() {
    setError("");

    if (!boarding || !dropping) {
      return showError("Select both boarding and dropping points.");
    }

    const from = stops.find(s => s.trip_stop_id === Number(boarding));
    const to = stops.find(s => s.trip_stop_id === Number(dropping));

    if (!from || !to || from.stop_sequence >= to.stop_sequence) {
      return showError("Dropping point must be after the boarding point.");
    }

    if (!from.is_boarding_allowed || !to.is_dropping_allowed) {
      return showError("The selected stop does not allow this journey.");
    }

    setBusy(true);
    try {
      const response = await api.get(`/trips/${selectedTrip.trip_id}/seats`, {
        params: {
          boarding_trip_stop_id: boarding,
          dropping_trip_stop_id: dropping,
        },
      });

      setSeats(response.data.seats || []);
      setSelectedSeats([]);
      setLocks([]);
      setStep("seats");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  function toggleSeat(seat) {
    if (!seat.is_available) return;

    setSelectedSeats(current => {
      if (current.some(s => s.bus_seat_id === seat.bus_seat_id)) {
        return current.filter(s => s.bus_seat_id !== seat.bus_seat_id);
      }
      if (current.length >= passengerCount) {
        showError(`You selected ${passengerCount} passenger(s). Change the passenger count to add more seats.`);
        return current;
      }
      return [...current, seat];
    });
    setError("");
  }

  async function continueToPassengers() {
    if (selectedSeats.length !== passengerCount) return showError(`Select exactly ${passengerCount} seat(s) for this booking.`);

    setBusy(true);
    setError("");
    const createdLocks = [];

    try {
      for (const seat of selectedSeats) {
        const response = await api.post("/bookings/seat-locks", {
          trip_id: selectedTrip.trip_id,
          bus_seat_id: seat.bus_seat_id,
          boarding_trip_stop_id: Number(boarding),
          dropping_trip_stop_id: Number(dropping),
        });
        createdLocks.push({
          ...response.data,
          bus_seat_id: seat.bus_seat_id,
        });
      }

      setLocks(createdLocks);
      setPassengers(selectedSeats.map(() => ({
        passenger_name: "",
        passenger_age: "",
        passenger_gender: "",
      })));
      setStep("passengers");
    } catch (err) {
      for (const item of createdLocks) {
        try {
          await api.delete(`/bookings/seat-locks/${item.lock_token}`);
        } catch {
          // Lock expiry will release any remaining temporary lock.
        }
      }
      showError(err.response?.data?.detail || err.message);
      await refreshSeats();
    } finally {
      setBusy(false);
    }
  }

  async function refreshSeats() {
    try {
      const response = await api.get(`/trips/${selectedTrip.trip_id}/seats`, {
        params: {
          boarding_trip_stop_id: boarding,
          dropping_trip_stop_id: dropping,
        },
      });
      setSeats(response.data.seats || []);
    } catch {
      // Keep the current seat display if refresh fails.
    }
  }

  function updatePassenger(index, field, value) {
    setPassengers(current =>
      current.map((p, i) => i === index ? { ...p, [field]: value } : p)
    );
  }

  async function createBooking(event) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      const payload = {
        trip_id: selectedTrip.trip_id,
        passengers: passengers.map((p, index) => ({
          passenger_name: p.passenger_name.trim(),
          passenger_age: p.passenger_age === "" ? null : Number(p.passenger_age),
          passenger_gender: p.passenger_gender || null,
          lock_token: locks[index].lock_token,
        })),
      };
      if (!localStorage.getItem("access_token")) {
        payload.guest_email = guestContact.email.trim();
        payload.guest_mobile_number = guestContact.mobile_number.trim() || null;
      }
      const response = await api.post("/bookings", payload);

      setBooking(response.data);
      setGuestAccessToken(response.data.guest_access_token || null);
      if (response.data.guest_access_token) localStorage.setItem(`gobus_guest_${response.data.booking_reference}`, response.data.guest_access_token);
      setStep("payment");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  async function payNow(outcome = "SUCCESS") {
    setBusy(true);
    setError("");

    try {
      const response = await api.post(`/payments/mock/${booking.payment_id}`, {
        outcome,
        ...(guestAccessToken ? { guest_access_token: guestAccessToken } : {}),
      });
      setPayment(response.data);
      if (response.data.payment_status === "SUCCESS" && response.data.booking_status === "CONFIRMED") {
        setStep("confirmed");
      } else {
        showError("The demo payment failed. Your booking was not confirmed and the seats have been released.");
      }
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  async function downloadTicket() {
    setBusy(true);
    try {
      const ticketPath = guestAccessToken
        ? `/bookings/guest/${booking.booking_reference}/ticket`
        : `/bookings/${booking.id}/ticket`;
      const response = await api.get(ticketPath, {
        responseType: "blob",
        headers: guestAccessToken ? { "X-Guest-Access-Token": guestAccessToken } : undefined,
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ticket_${booking.booking_reference}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      showError("Ticket download failed. " + (err.response?.data?.detail || ""));
    } finally {
      setBusy(false);
    }
  }

  async function cancelGuestSegment(segmentId) {
    if (!window.confirm("Cancel this passenger seat? The refund is simulated and follows the operator policy.")) return;
    setBusy(true); setError("");
    try {
      const response = await api.post(`/cancellations/bookings/${booking.id}/segments/${segmentId}`, {
        reason: "Customer requested cancellation",
        ...(guestAccessToken ? { guest_access_token: guestAccessToken } : {}),
      });
      setCancelledSegments(current => [...current, segmentId]);
      setPayment(current => ({ ...current, booking_status: response.data.booking_status }));
      setBookingNotice("Cancellation recorded. Any refund will be processed as a simulated refund under the operator policy.");
    } catch (err) { showError(err.response?.data?.detail || err.message); }
    finally { setBusy(false); }
  }

  function backToSearch() {
    setStep("search");
    setSelectedTrip(null);
    setError("");
    setLocks([]);
    setSelectedSeats([]);
    setBooking(null);
    setPayment(null);
    setGuestContact({ email: "", mobile_number: "" });
    if (booking?.booking_reference) localStorage.removeItem(`gobus_guest_${booking.booking_reference}`);
    setGuestAccessToken(null);
  }

  async function goBack() {
    if (step === "stops") return backToSearch();
    if (step === "seats") return setStep("stops");
    if (step === "passengers") {
      setBusy(true);
      for (const item of locks) {
        try { await api.delete(`/bookings/seat-locks/${item.lock_token}`); } catch { /* Temporary locks expire automatically. */ }
      }
      setLocks([]);
      setPassengers([]);
      await refreshSeats();
      setBusy(false);
      return setStep("seats");
    }
  }

  const selectedBoarding = stops.find(s => s.trip_stop_id === Number(boarding));
  const selectedDropping = stops.find(s => s.trip_stop_id === Number(dropping));
  const confirmedBooking = payment?.booking_status === "CONFIRMED";

  return (
    <div className="app">
      <header className="navbar">
        <a className="brand" href="/" onClick={backToSearch}>
          <span className="brand-icon"><BusFront /></span>GoBus
        </a>
        <nav aria-label="Main navigation">
          <a href="#home" onClick={backToSearch}>Home</a>
          <a href="#results" onClick={backToSearch}>Find Buses</a>
          <a href="#features">Why GoBus</a>
          {user ? (
            <><span className="signed-in-label">{accountType === "ADMIN" ? "Admin" : accountType === "OPERATOR" ? "Operator" : "My account"}</span>{accountType === "CUSTOMER" && <><button className="nav-action" onClick={() => setStep("customer-profile")}><User size={15}/> Profile</button><button className="nav-action" onClick={() => setStep("customer-portal")}><Ticket size={15}/> My bookings</button></>}<button className="nav-action" onClick={logout}><LogOut size={15}/> Logout</button></>
          ) : (
            <button className="nav-action" onClick={() => setAuthOpen(true)}><User size={15}/> Login / Register</button>
          )}
        </nav>
      </header>

      {authOpen && (
        <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) setAuthOpen(false); }}>
          <form className="modal-card" onSubmit={authenticate} role="dialog" aria-modal="true" aria-labelledby="auth-title">
            <button type="button" className="modal-close" aria-label="Close sign in" onClick={() => setAuthOpen(false)}>×</button>
            <span className="eyebrow">GOBUS ACCOUNT</span>
            <h2 id="auth-title">{authMode === "login" ? "Welcome back" : "Create your account"}</h2>
            <p className="form-subtitle">{authMode === "login" ? "Choose your account type to sign in." : "Create a passenger account or apply as an operator."}</p>
            <div className="auth-role-tabs" role="group" aria-label="Account type">
              {["CUSTOMER", "OPERATOR", "ADMIN"].map(role => <button type="button" key={role} className={authRole === role ? "active" : ""} onClick={() => { setAuthRole(role); setAuthMode("login"); setAuthNotice(""); setError(""); }}>{role === "CUSTOMER" ? "Passenger" : role === "OPERATOR" ? "Operator" : "Admin"}</button>)}
            </div>
            {authNotice && <div className="portal-alert success">{authNotice}</div>}
            {error && <div className="message" role="alert">{error}</div>}

            {authMode === "register" && <>
              <input className="form-input" autoComplete="given-name" placeholder="First name" required value={auth.first_name} onChange={e => setAuth({...auth, first_name: e.target.value})}/>
              <input className="form-input" autoComplete="family-name" placeholder="Last name" required value={auth.last_name} onChange={e => setAuth({...auth, last_name: e.target.value})}/>
              {authRole === "OPERATOR" && <>
                <input className="form-input" placeholder="Company name" required value={auth.company_name || ""} onChange={e => setAuth({...auth, company_name: e.target.value})}/>
                <input className="form-input" placeholder="Legal name (optional)" value={auth.legal_name || ""} onChange={e => setAuth({...auth, legal_name: e.target.value})}/>
                <input className="form-input" placeholder="Business registration number (optional)" value={auth.registration_number || ""} onChange={e => setAuth({...auth, registration_number: e.target.value})}/>
              </>}
            </>}

            <input className="form-input" autoComplete="email" type="email" placeholder="Email address" required value={auth.email} onChange={e => setAuth({...auth, email: e.target.value})}/>
            <input className="form-input" autoComplete={authMode === "login" ? "current-password" : "new-password"} type="password" minLength={authMode === "register" ? 8 : 1} placeholder="Password" required value={auth.password} onChange={e => setAuth({...auth, password: e.target.value})}/>
            <button className="primary-wide" disabled={busy}>{busy ? "Please wait..." : authMode === "login" ? "Login" : "Register"}</button>
            <p className="switch-auth">
              {authRole === "ADMIN" ? "Administrator accounts are provisioned by the platform." : <>{authMode === "login" ? "New to GoBus?" : "Already registered?"}<button type="button" onClick={() => { setAuthMode(authMode === "login" ? "register" : "login"); setAuthNotice(""); setError(""); }}>{authMode === "login" ? " Create account" : " Login"}</button></>}
            </p>
          </form>
        </div>
      )}

      <main>
        {step === "portal" && <Portal role={accountType} onLogout={logout}/>}
        {step === "customer-portal" && <CustomerBookings onBack={() => setStep("search")}/>}
        {step === "customer-profile" && <CustomerProfile onBack={() => setStep("search")}/>}
        {step === "search" && (
          <>
            <section className="hero" id="home">
              <div className="hero-content">
                <span className="eyebrow">YOUR JOURNEY, OUR PRIORITY</span>
                <h1>Travel smarter.<br/><span>Travel better.</span></h1>
                <p>Discover comfortable bus journeys, choose your favourite seat and book your next trip with confidence.</p>
              </div>
              <form className="search-card" onSubmit={searchBuses}>
                <h2>Where would you like to go?</h2>
                <p className="form-subtitle">Compare daily Mumbai to Pune demo trips, or search for another route.</p>
                <div className="search-fields">
                  <label className="field">
                    <span><MapPin size={17}/> FROM</span>
                    <input value={source} onChange={e => setSource(e.target.value)} placeholder="Enter source city" required/>
                  </label>
                  <button className="swap-button" type="button" aria-label="Swap source and destination" onClick={() => {setSource(destination);setDestination(source);}}><ArrowLeftRight size={17}/></button>
                  <label className="field">
                    <span><MapPin size={17}/> TO</span>
                    <input value={destination} onChange={e => setDestination(e.target.value)} placeholder="Enter destination city" required/>
                  </label>
                  <label className="field date-field">
                    <span><CalendarDays size={17}/> JOURNEY DATE</span>
                    <input type="date" value={travelDate} min={minTravelDate} onChange={e => setTravelDate(e.target.value)} required/>
                  </label>
                  <label className="field passenger-field">
                    <span><User size={16}/> PASSENGERS</span>
                    <select value={passengerCount} onChange={event => setPassengerCount(Number(event.target.value))}>{[1, 2, 3, 4, 5, 6].map(count => <option value={count} key={count}>{count} passenger{count > 1 ? "s" : ""}</option>)}</select>
                  </label>
                  <button className="search-button" disabled={loading}><Search size={19}/>{loading ? "Searching..." : "Search Buses"}</button>
                </div>
              </form>
            </section>

            <section className="results-section" id="results">
              <div className="section-heading">
                <div><span className="eyebrow">YOUR NEXT ADVENTURE</span><h2>Available journeys</h2></div>
                <span className="result-count">{hasSearched && !loading ? `${results.length} ${results.length === 1 ? "bus" : "buses"} found` : "Search your next journey"}</span>
              </div>
              {error && <div className="message">{error}</div>}
              {loading && <div className="empty-state" role="status"><strong>Finding your ride…</strong><p>Checking available buses for your route.</p></div>}
              {!loading && hasSearched && results.length === 0 && !error && <div className="empty-state"><strong>No buses found for this journey</strong><p>Try another date or check the city names.</p></div>}
              {!loading && !hasSearched && <div className="empty-state"><strong>Ready when you are</strong><p>Choose your cities and travel date above to see available buses.</p></div>}
              {!loading && <div className="bus-list">
                {results.map(bus => (
                  <article className="bus-card" key={bus.trip_id}>
                    <div className="bus-operator"><h3>{bus.operator_name}</h3><p>{bus.bus_name} · {bus.bus_type}</p><p>{bus.route_name}</p>{bus.amenities?.length > 0 && <small className="bus-amenities">{bus.amenities.join(" · ")}</small>}</div>
                    <div className="bus-time"><strong>{new Date(bus.departure_datetime).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</strong><span>{bus.source_city}</span></div>
                    <div className="bus-time"><strong>{new Date(bus.arrival_datetime).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</strong><span>{bus.destination_city} · {formatDuration(bus.departure_datetime, bus.arrival_datetime)}</span></div>
                    <div className="bus-price"><strong>From ₹{Number(bus.fare_amount).toLocaleString("en-IN")}</strong><span>{bus.available_seats ?? bus.total_seats} seats available</span></div>
                    <button className="view-button" disabled={busy} onClick={() => openTrip(bus)}>View seats <ArrowLeftRight size={14}/></button>
                  </article>
                ))}
              </div>}
            </section>

            <section className="features" id="features">
              <h2>Travel with confidence</h2>
              <div className="feature-grid">
                <div><Armchair/><h3>Choose your seat</h3><p>Select the seat that suits you.</p></div>
                <div><ShieldCheck/><h3>Simple booking</h3><p>A straightforward booking experience.</p></div>
                <div><Ticket/><h3>Digital tickets</h3><p>Access your ticket after booking.</p></div>
              </div>
            </section>
          </>
        )}

        {!["search", "portal", "customer-portal"].includes(step) && (
          <section className="booking-page">
            {step !== "payment" && step !== "confirmed" && <button className="back-button" disabled={busy} onClick={goBack}>
              <ArrowLeft size={16}/> Back
            </button>}

            {!["payment", "confirmed"].includes(step) && <div className="booking-progress" aria-label="Booking progress">
              {["stops", "seats", "passengers"].map((item, index) => {
                const activeIndex = ["stops", "seats", "passengers"].indexOf(step);
                return <div key={item} className={`progress-item ${index === activeIndex ? "active" : index < activeIndex ? "complete" : ""}`}>
                  <span className="progress-dot">{index < activeIndex ? "✓" : index + 1}</span>{["Stops", "Seats", "Passengers"][index]}
                </div>;
              })}
            </div>}

            <div className="booking-heading">
              <span className="eyebrow">COMPLETE YOUR JOURNEY</span>
              <h1>{step === "stops" ? "Choose your stops" : step === "seats" ? "Select your seats" : step === "passengers" ? "Passenger details" : step === "payment" ? "Confirm your payment" : "Booking confirmed!"}</h1>
              <p>{selectedTrip?.operator_name} · {selectedTrip?.bus_name} · Trip #{selectedTrip?.trip_id}</p>
            </div>

            {error && <div className="message">{error}</div>}

            {step === "stops" && (
              <div className="booking-panel">
                <label className="form-label">Boarding point
                  <select className="form-input" value={boarding} onChange={e => setBoarding(e.target.value)}>
                    <option value="">Select boarding point</option>
                    {stops.filter(s => s.is_boarding_allowed).map(s => <option key={s.trip_stop_id} value={s.trip_stop_id}>{s.city} — {s.stop_name}</option>)}
                  </select>
                </label>
                <label className="form-label">Dropping point
                  <select className="form-input" value={dropping} onChange={e => setDropping(e.target.value)}>
                    <option value="">Select dropping point</option>
                    {stops.filter(s => s.is_dropping_allowed && (!boarding || s.stop_sequence > (stops.find(x => x.trip_stop_id === Number(boarding))?.stop_sequence || 0))).map(s => <option key={s.trip_stop_id} value={s.trip_stop_id}>{s.city} — {s.stop_name}</option>)}
                  </select>
                </label>
                <button className="primary-wide" disabled={busy} onClick={loadSeats}>{busy ? "Loading..." : "Continue to seat selection"}</button>
              </div>
            )}

            {step === "seats" && (
              <div className="booking-panel">
                <div className="journey-summary">
                  <div><small>BOARDING</small><strong>{selectedBoarding?.city} — {selectedBoarding?.stop_name}</strong></div>
                  <div><small>DROPPING</small><strong>{selectedDropping?.city} — {selectedDropping?.stop_name}</strong></div>
                </div>
                <div className="seat-legend">
                  <span><i className="seat available"/> Available</span>
                  <span><i className="seat chosen"/> Selected</span>
                  <span><i className="seat locked"/> Temporarily held</span>
                  <span><i className="seat booked"/> Booked</span>
                </div>
                {isSleeper ? (
                  <div className="double-deck-layout">
                    {[...floorNumbers].sort((a, b) => b - a).map((floor) => {
                      const deckSeats = seats.filter(
                        seat => Number(seat.floor_number) === floor
                      );

                      const deckRows = [...new Set(
                        deckSeats.map(seat => Number(seat.row_number))
                      )].sort((a, b) => a - b);

                      return (
                        <section className="sleeper-deck" key={floor}>
                          <h3 className="deck-heading">
                            {floor === 2 ? "UPPER" : "LOWER"}
                          </h3>

                          <div className="sleeper-deck-grid">
                            {deckRows.map(row => (
                              <div className="reference-berth-row" key={`${floor}-${row}`}>
                                {deckSeats
                                  .filter(seat => Number(seat.row_number) === row)
                                  .sort((a, b) => Number(a.column_number) - Number(b.column_number))
                                  .map(seat => {
                                    const chosen = selectedSeats.some(
                                      selected => selected.bus_seat_id === seat.bus_seat_id
                                    );

                                    return (
                                      <button
                                        key={seat.bus_seat_id}
                                        type="button"
                                        disabled={!seat.is_available}
                                        onClick={() => toggleSeat(seat)}
                                        className={`reference-berth ${chosen ? "chosen" : seat.is_available ? "available" : String(seat.availability_status || "BOOKED").toLowerCase()}`}
                                        title={`${seat.seat_number} · ${seat.seat_type}`}
                                      >
                                        <span>{seat.seat_number}</span>
                                        <i className="berth-indicator" />
                                      </button>
                                    );
                                  })}
                              </div>
                            ))}
                          </div>
                        </section>
                      );
                    })}
                  </div>
                ) : (
                  <div className="bus-layout seater-layout">
                    <div className="driver-label">
                      <span>FRONT OF BUS</span>
                      <span>STEERING ◉</span>
                    </div>
                    {[...new Set(seats.map(s => `${s.floor_number}-${s.row_number}`))]
                      .sort((a, b) => {
                        const [af, ar] = a.split("-").map(Number);
                        const [bf, br] = b.split("-").map(Number);
                        return af - bf || ar - br;
                      }).map(rowKey => {
                        const [floor, row] = rowKey.split("-").map(Number);
                        const rowSeats = seats
                          .filter(s => Number(s.floor_number) === floor && Number(s.row_number) === row)
                          .sort((a, b) => a.column_number - b.column_number);

                        return (
                          <div className="seat-row seater-row" key={rowKey}>
                            {rowSeats.map(seat => {
                              const chosen = selectedSeats.some(
                                selected => selected.bus_seat_id === seat.bus_seat_id
                              );
                              return (
                                <button
                                  key={seat.bus_seat_id}
                                  type="button"
                                  disabled={!seat.is_available}
                                  onClick={() => toggleSeat(seat)}
                                  style={{ gridColumn: Number(seat.column_number) > 2 ? Number(seat.column_number) + 1 : Number(seat.column_number) }}
                                  className={`seat seater-chair ${chosen ? "chosen" : seat.is_available ? "available" : String(seat.availability_status || "BOOKED").toLowerCase()}`}
                                  title={`${seat.seat_number} · ${seat.seat_type}`}
                                >
                                  {seat.seat_number}
                                </button>
                              );
                            })}
                          </div>
                        );
                      })}
                  </div>
                )}

                {!seats.length && <p>No seats returned for this journey.</p>}
                <p className="selection-count">{selectedSeats.length} seat(s) selected</p>
                <button className="primary-wide" disabled={busy || !selectedSeats.length} onClick={continueToPassengers}>{busy ? "Locking seats..." : "Continue with selected seats"}</button>
                <p className="hint">Selected seats will be temporarily locked for five minutes after you continue.</p>
              </div>
            )}

            {step === "passengers" && (
              <form className="booking-panel" onSubmit={createBooking}>
                {!localStorage.getItem("access_token") && <><div className="form-section-heading"><h2>Contact details</h2><p>We’ll use this email to provide your guest ticket and booking access.</p></div><input className="form-input" type="email" autoComplete="email" placeholder="Email address" required value={guestContact.email} onChange={event => setGuestContact({ ...guestContact, email: event.target.value })}/><input className="form-input" type="tel" autoComplete="tel" placeholder="Mobile number (optional)" value={guestContact.mobile_number} onChange={event => setGuestContact({ ...guestContact, mobile_number: event.target.value })}/></>}
                <h2>Passenger information</h2>
                {passengers.map((p, i) => (
                  <div className="passenger-card" key={i}>
                    <h3>Passenger {i + 1} · Seat {selectedSeats[i]?.seat_number}</h3>
                    <input className="form-input" placeholder="Full passenger name" required minLength={2} value={p.passenger_name} onChange={e => updatePassenger(i,"passenger_name",e.target.value)}/>
                    <div className="passenger-fields">
                      <input className="form-input" type="number" min="0" max="120" placeholder="Age" value={p.passenger_age} onChange={e => updatePassenger(i,"passenger_age",e.target.value)}/>
                      <select className="form-input" value={p.passenger_gender} onChange={e => updatePassenger(i,"passenger_gender",e.target.value)}>
                        <option value="">Gender (optional)</option><option value="MALE">Male</option><option value="FEMALE">Female</option><option value="OTHER">Other</option>
                      </select>
                    </div>
                  </div>
                ))}
                <p className="hint">Your seat locks expire five minutes after creation. Complete this step promptly.</p>
                <button className="primary-wide" disabled={busy}>{busy ? "Creating booking..." : "Create booking and continue to payment"}</button>
              </form>
            )}

            {step === "payment" && booking && (
              <div className="booking-panel confirmation-panel">
                <CreditCard size={38}/>
                <h2>Booking created</h2>
                <p>Reference: <strong>{booking.booking_reference}</strong></p>
                <p>Total amount: <strong>₹{Number(booking.total_fare).toLocaleString("en-IN")}</strong></p>
                <p>Payment ID: {booking.payment_id}</p>
                <div className="message">Demo only: no real money is collected. A successful payment confirms your booking; a failed payment releases the seats.</div>
                {payment?.payment_status === "FAILED" && <button className="secondary-wide" onClick={backToSearch}>Start a new search</button>}
                {!payment && <><button className="primary-wide" disabled={busy} onClick={() => payNow("SUCCESS")}>{busy ? "Processing..." : "Simulate successful payment"}</button><button className="secondary-wide" disabled={busy} onClick={() => payNow("FAILED")}>Simulate failed payment</button></>}
              </div>
            )}

            {step === "confirmed" && booking && (
              <div className="booking-panel confirmation-panel">
                <CheckCircle className="success-icon" size={52}/>
                <h2>{confirmedBooking ? "Your booking is confirmed!" : "This booking has been cancelled"}</h2>
                <p>Booking reference: <strong>{booking.booking_reference}</strong></p>
                <p>Booking ID: {booking.id}</p>
                <p>Payment status: <strong>{payment?.payment_status || payment?.payment?.status || "SUCCESS"}</strong></p>
                <p>Total: <strong>₹{Number(booking.total_fare).toLocaleString("en-IN")}</strong></p>
                {bookingNotice && <div className="portal-alert success">{bookingNotice}</div>}
                <div className="confirmed-passengers">{booking.passengers?.map((passenger, index) => <div className="customer-segment" key={passenger.id}><span>{passenger.passenger_name} · Seat {selectedSeats[index]?.seat_number} · ₹{Number(passenger.fare_amount).toLocaleString("en-IN")}</span>{cancelledSegments.includes(passenger.segment_id) ? <span className="status-badge cancelled">Cancelled</span> : <button className="portal-danger" disabled={busy} onClick={() => cancelGuestSegment(passenger.segment_id)}>Cancel seat</button>}</div>)}</div>
                {!localStorage.getItem("access_token") && <p className="hint">Your guest booking is stored in this browser for ticket access. Keep your booking reference and contact the operator if you need more help.</p>}
                {confirmedBooking && <button className="primary-wide" disabled={busy} onClick={downloadTicket}>{busy ? "Preparing ticket..." : "Download PDF ticket"}</button>}
                <button className="secondary-wide" onClick={backToSearch}>Search another bus</button>
              </div>
            )}
          </section>
        )}
      </main>

      <footer>© 2026 GoBus · Your journey starts here.</footer>
    </div>
  );
}

function CustomerBookings({ onBack }) {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load() {
    try { const response = await api.get("/bookings/mine"); setBookings(response.data); }
    catch (err) { setError(err.response?.data?.detail || err.message || "Unable to load bookings."); }
    finally { setLoading(false); }
  }

  // Fetch the signed-in customer's bookings when this view opens.
  // eslint-disable-next-line react/set-state-in-effect
  useEffect(() => { load(); }, []);

  async function cancelSegment(bookingId, segmentId) {
    if (!window.confirm("Cancel this passenger's journey segment? Refunds are simulated and follow the operator's cancellation policy.")) return;
    setBusy(segmentId); setError(""); setNotice(""); setLoading(true);
    try {
      const response = await api.post(`/cancellations/bookings/${bookingId}/segments/${segmentId}`, { reason: "Customer requested cancellation" });
      setNotice(`Cancellation requested. Estimated refund: ₹${Number(response.data.estimated_refund).toLocaleString("en-IN")}.`);
      await load();
    } catch (err) { setError(err.response?.data?.detail || err.message || "Cancellation failed."); }
    finally { setBusy(null); }
  }

  async function download(bookingId, reference) {
    setBusy(bookingId); setError("");
    try {
      const response = await api.get(`/bookings/${bookingId}/ticket`, { responseType: "blob" });
      const url = URL.createObjectURL(response.data); const link = document.createElement("a");
      link.href = url; link.download = `ticket_${reference}.pdf`; document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
    } catch (err) { setError(err.response?.data?.detail || "Ticket download failed."); }
    finally { setBusy(null); }
  }

  return <section className="booking-page customer-bookings">
    <button className="back-button" onClick={onBack}><ArrowLeft size={16}/> Back to search</button>
    <div className="booking-heading"><span className="eyebrow">YOUR ACCOUNT</span><h1>My bookings</h1><p>View your tickets, journey details and cancellation status.</p></div>
    {error && <div className="message" role="alert">{error}</div>}{notice && <div className="portal-alert success">{notice}</div>}
    {loading ? <div className="empty-state">Loading your bookings…</div> : !bookings.length ? <div className="empty-state"><strong>No bookings yet</strong><p>Your upcoming trips will appear here after you book.</p><button className="view-button" onClick={onBack}>Find a bus</button></div> : <div className="customer-booking-list">{bookings.map(item => <article className="customer-booking-card" key={item.id}>
      <div className="customer-booking-top"><div><span className="eyebrow">BOOKING REFERENCE</span><h2>{item.booking_reference}</h2></div><span className={`status-badge ${String(item.status).toLowerCase()}`}>{item.status}</span></div>
      <div className="customer-booking-route"><div><small>FROM</small><b>{item.segments[0]?.boarding_city || item.source_city}</b></div><ArrowLeftRight size={16}/><div><small>TO</small><b>{item.segments[0]?.dropping_city || item.destination_city}</b></div><div className="customer-booking-time"><small>DEPARTURE</small><b>{new Date(item.departure_datetime).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</b></div></div>
      <p className="customer-booking-meta">{item.operator_name} · {item.bus_name} · Total ₹{Number(item.total_fare).toLocaleString("en-IN")}</p>
      <div className="customer-segments">{item.segments.map(segment => <div className="customer-segment" key={segment.id}><span>{segment.passenger_name} · Seat {segment.seat_number} · {segment.status}{segment.cancellations?.length > 0 && ` · Cancellation ${segment.cancellations[0].status}`}</span>{item.status === "CONFIRMED" && segment.status === "CONFIRMED" && <button className="portal-danger" disabled={busy === segment.id} onClick={() => cancelSegment(item.id, segment.id)}>{busy === segment.id ? "Please wait…" : "Cancel seat"}</button>}</div>)}</div>
      {item.refunds?.length > 0 && <p className="customer-refund-note">Simulated refund: {item.refunds.map(refund => `${refund.status} · ₹${Number(refund.amount).toLocaleString("en-IN")}`).join("; ")}</p>}
      {item.status === "CONFIRMED" && <button className="secondary-wide" disabled={busy === item.id} onClick={() => download(item.id, item.booking_reference)}>{busy === item.id ? "Preparing ticket…" : "Download ticket"}</button>}
    </article>)}</div>}
  </section>;
}

function CustomerProfile({ onBack }) {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    api.get("/auth/me").then(response => setProfile(response.data))
      .catch(err => setError(err.response?.data?.detail || "Unable to load profile."))
      .finally(() => setLoading(false));
  }, []);
  async function save(event) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await api.patch("/auth/me", profile);
      setProfile(response.data); setNotice("Profile saved.");
    } catch (err) { setError(err.response?.data?.detail || "Unable to save profile."); }
    finally { setBusy(false); }
  }
  return <section className="booking-page customer-bookings">
    <button className="back-button" onClick={onBack}><ArrowLeft size={16}/> Back to search</button>
    <div className="booking-heading"><span className="eyebrow">YOUR ACCOUNT</span><h1>Profile</h1><p>Manage the contact details on your passenger account.</p></div>
    {error && <div className="message" role="alert">{error}</div>}{notice && <div className="portal-alert success">{notice}</div>}
    {loading ? <div className="empty-state">Loading profile…</div> : profile && <form className="booking-panel profile-form" onSubmit={save}>
      <label className="form-label">First name<input className="form-input" required minLength={1} maxLength={100} value={profile.first_name} onChange={event => setProfile({ ...profile, first_name: event.target.value })}/></label>
      <label className="form-label">Last name<input className="form-input" required minLength={1} maxLength={100} value={profile.last_name} onChange={event => setProfile({ ...profile, last_name: event.target.value })}/></label>
      <label className="form-label">Email<input className="form-input" type="email" value={profile.email} disabled/></label>
      <label className="form-label">Mobile number<input className="form-input" type="tel" maxLength={20} value={profile.mobile_number || ""} onChange={event => setProfile({ ...profile, mobile_number: event.target.value || null })}/></label>
      <button className="primary-wide" disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>
    </form>}
  </section>;
}
