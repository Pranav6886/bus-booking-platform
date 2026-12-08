import { useEffect, useState } from "react";
import {
  Search, BusFront, ShieldCheck, Ticket, Armchair,
  MapPin, CalendarDays, ArrowLeftRight, ArrowLeft,
  User, Lock, CreditCard, CheckCircle, LogOut
} from "lucide-react";
import api from "./services/api";
import "./index.css";

export default function App() {
  const [source, setSource] = useState("");
  const [destination, setDestination] = useState("");
  const [travelDate, setTravelDate] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [user, setUser] = useState(null);
  const [authMode, setAuthMode] = useState("login");
  const [authOpen, setAuthOpen] = useState(false);
  const [auth, setAuth] = useState({
    first_name: "", last_name: "", email: "", password: ""
  });

  const [step, setStep] = useState("search");
  const [selectedTrip, setSelectedTrip] = useState(null);
  const [stops, setStops] = useState([]);
  const [boarding, setBoarding] = useState("");
  const [dropping, setDropping] = useState("");
  const [seats, setSeats] = useState([]);
  const [activeFloor, setActiveFloor] = useState(null);
  const [selectedSeats, setSelectedSeats] = useState([]);
  const [locks, setLocks] = useState([]);
  const [passengers, setPassengers] = useState([]);
  const [booking, setBooking] = useState(null);
  const [payment, setPayment] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    function handleSessionExpired() {
      setUser(null);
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


  const busConfig = `${selectedTrip?.bus_type || ""} ${selectedTrip?.layout_type || ""}`.toUpperCase();
  const isSleeper = busConfig.includes("SLEEPER");
  const floorNumbers = [...new Set(seats.map(s => Number(s.floor_number)))].sort((a,b) => a-b);
  const currentFloor = floorNumbers.includes(Number(activeFloor)) ? Number(activeFloor) : floorNumbers[0];
  const layoutText = String(selectedTrip?.layout_type || "").replace(/\\s/g, "");
  const leftSideCount = layoutText.includes("2+1") ? 1 : 2;

  function showError(message) {
    setError(typeof message === "string" ? message : "Something went wrong.");
  }

  async function searchBuses(event) {
    event.preventDefault();
    setError("");
    setResults([]);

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
      let response;

      if (authMode === "register") {
        await api.post("/auth/register", {
          first_name: auth.first_name,
          last_name: auth.last_name,
          email: auth.email,
          password: auth.password,
        });
      }

      response = await api.post("/auth/login", {
        email: auth.email,
        password: auth.password,
      });

      localStorage.setItem("access_token", response.data.access_token);
      setUser(auth.email);
      setAuthOpen(false);
      setAuth({ first_name: "", last_name: "", email: "", password: "" });
      setError("");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("access_token");
    setUser(null);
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
      if (current.length >= 6) {
        showError("Maximum six seats per booking.");
        return current;
      }
      return [...current, seat];
    });
    setError("");
  }

  async function continueToPassengers() {
    if (!selectedSeats.length) return showError("Select at least one seat.");

    if (!localStorage.getItem("access_token")) {
      setAuthOpen(true);
      return showError("Please log in before locking seats.");
    }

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
      const response = await api.post("/bookings", {
        trip_id: selectedTrip.trip_id,
        passengers: passengers.map((p, index) => ({
          passenger_name: p.passenger_name.trim(),
          passenger_age: p.passenger_age === "" ? null : Number(p.passenger_age),
          passenger_gender: p.passenger_gender || null,
          lock_token: locks[index].lock_token,
        })),
      });

      setBooking(response.data);
      setStep("payment");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  async function payNow() {
    setBusy(true);
    setError("");

    try {
      const response = await api.post(`/payments/mock/${booking.payment_id}`, {
        outcome: "SUCCESS",
      });
      setPayment(response.data);
      setStep("confirmed");
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setBusy(false);
    }
  }

  async function downloadTicket() {
    setBusy(true);
    try {
      const response = await api.get(`/bookings/${booking.id}/ticket`, {
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ticket_${booking.booking_reference}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showError("Ticket download failed. " + (err.response?.data?.detail || ""));
    } finally {
      setBusy(false);
    }
  }

  function backToSearch() {
    setStep("search");
    setSelectedTrip(null);
    setError("");
    setLocks([]);
    setSelectedSeats([]);
    setBooking(null);
    setPayment(null);
  }

  const selectedBoarding = stops.find(s => s.trip_stop_id === Number(boarding));
  const selectedDropping = stops.find(s => s.trip_stop_id === Number(dropping));

  return (
    <div className="app">
      <header className="navbar">
        <a className="brand" href="/" onClick={backToSearch}>
          <span className="brand-icon"><BusFront /></span>GoBus
        </a>
        <nav>
          <a href="#home" onClick={backToSearch}>Home</a>
          <a href="#results" onClick={backToSearch}>Find Buses</a>
          <a href="#features">Why GoBus</a>
          {user ? (
            <button className="nav-action" onClick={logout}><LogOut size={15}/> Logout</button>
          ) : (
            <button className="nav-action" onClick={() => { window.alert("Login button click detected!"); setAuthOpen(true); }}>Login / Register</button>
          )}
        </nav>
      </header>

      {authOpen && (
        <div className="modal-backdrop">
          <form className="modal-card" onSubmit={authenticate}>
            <button type="button" className="modal-close" onClick={() => setAuthOpen(false)}>×</button>
            <span className="eyebrow">GOBUS ACCOUNT</span>
            <h2>{authMode === "login" ? "Welcome back" : "Create your account"}</h2>
            <p className="form-subtitle">Sign in to reserve your seats.</p>
            {error && <div className="message" role="alert">{error}</div>}

            {authMode === "register" && <>
              <input className="form-input" placeholder="First name" required value={auth.first_name} onChange={e => setAuth({...auth, first_name: e.target.value})}/>
              <input className="form-input" placeholder="Last name" required value={auth.last_name} onChange={e => setAuth({...auth, last_name: e.target.value})}/>
            </>}

            <input className="form-input" type="email" placeholder="Email address" required value={auth.email} onChange={e => setAuth({...auth, email: e.target.value})}/>
            <input className="form-input" type="password" placeholder="Password" required value={auth.password} onChange={e => setAuth({...auth, password: e.target.value})}/>
            <button className="primary-wide" disabled={busy}>{busy ? "Please wait..." : authMode === "login" ? "Login" : "Register"}</button>
            <p className="switch-auth">
              {authMode === "login" ? "New to GoBus?" : "Already registered?"}
              <button type="button" onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}>
                {authMode === "login" ? " Create account" : " Login"}
              </button>
            </p>
          </form>
        </div>
      )}

      <main>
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
                <p className="form-subtitle">Find the perfect bus for your journey.</p>
                <div className="search-fields">
                  <label className="field">
                    <span><MapPin size={17}/> FROM</span>
                    <input value={source} onChange={e => setSource(e.target.value)} placeholder="Enter source city" required/>
                  </label>
                  <button className="swap-button" type="button" onClick={() => {setSource(destination);setDestination(source);}}><ArrowLeftRight size={19}/></button>
                  <label className="field">
                    <span><MapPin size={17}/> TO</span>
                    <input value={destination} onChange={e => setDestination(e.target.value)} placeholder="Enter destination city" required/>
                  </label>
                  <label className="field date-field">
                    <span><CalendarDays size={17}/> JOURNEY DATE</span>
                    <input type="date" value={travelDate} min={new Date().toLocaleDateString("en-CA")} onChange={e => setTravelDate(e.target.value)} required/>
                  </label>
                  <button className="search-button" disabled={loading}><Search size={19}/>{loading ? "Searching..." : "Search Buses"}</button>
                </div>
              </form>
            </section>

            <section className="results-section" id="results">
              <div className="section-heading">
                <div><span className="eyebrow">YOUR NEXT ADVENTURE</span><h2>Available journeys</h2></div>
                <span className="result-count">{results.length} buses found</span>
              </div>
              {error && <div className="message">{error}</div>}
              <div className="bus-list">
                {results.map(bus => (
                  <article className="bus-card" key={bus.trip_id}>
                    <div><h3>{bus.operator_name}</h3><p>{bus.bus_name} · {bus.bus_type}</p><p>{bus.route_name}</p></div>
                    <div className="bus-time"><strong>{new Date(bus.departure_datetime).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</strong><span>{bus.source_city}</span></div>
                    <div className="bus-time"><strong>{new Date(bus.arrival_datetime).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</strong><span>{bus.destination_city}</span></div>
                    <div className="bus-price"><strong>₹{Number(bus.fare_amount).toLocaleString("en-IN")}</strong><span>{bus.total_seats} seats</span></div>
                    <button className="view-button" disabled={busy} onClick={() => openTrip(bus)}>View seats</button>
                  </article>
                ))}
              </div>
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

        {step !== "search" && (
          <section className="booking-page">
            <button className="back-button" onClick={() => step === "stops" ? backToSearch() : setStep(step === "seats" ? "stops" : step === "passengers" ? "seats" : "passengers")}>
              <ArrowLeft size={17}/> Back
            </button>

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
                  <span><i className="seat unavailable"/> Unavailable</span>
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
                                        className={`reference-berth ${
                                          chosen ? "chosen" :
                                          seat.is_available ? "available" : "unavailable"
                                        }`}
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
                                  className={`seat seater-chair ${
                                    chosen ? "chosen" : seat.is_available ? "available" : "unavailable"
                                  }`}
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
                <div className="message">Development demo: this button simulates a successful payment. It does not collect real money.</div>
                <button className="primary-wide" disabled={busy} onClick={payNow}>{busy ? "Processing..." : "Pay with demo payment"}</button>
              </div>
            )}

            {step === "confirmed" && booking && (
              <div className="booking-panel confirmation-panel">
                <CheckCircle className="success-icon" size={52}/>
                <h2>Your booking is confirmed!</h2>
                <p>Booking reference: <strong>{booking.booking_reference}</strong></p>
                <p>Booking ID: {booking.id}</p>
                <p>Payment status: <strong>{payment?.payment_status || payment?.payment?.status || "SUCCESS"}</strong></p>
                <p>Total: <strong>₹{Number(booking.total_fare).toLocaleString("en-IN")}</strong></p>
                <button className="primary-wide" disabled={busy} onClick={downloadTicket}>{busy ? "Preparing ticket..." : "Download PDF ticket"}</button>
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
