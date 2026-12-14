import { useEffect, useState } from "react";
import { apiRequest } from "../api";

export default function Dashboard({ user, onLogout }) {
  const [latestVital, setLatestVital] = useState(null);
  const [history, setHistory] = useState([]);
  const [bookings, setBookings] = useState([]);

  const [syncing, setSyncing] = useState(false);
  const [sosLoading, setSosLoading] = useState(false);
  const [sosBanner, setSosBanner] = useState(null);
  const [bookingLoading, setBookingLoading] = useState(false);
  const [bookingMsg, setBookingMsg] = useState("");
  const [error, setError] = useState("");

  const [bookingForm, setBookingForm] = useState({
    visitDate: "",
    timeSlot: "09:00 AM - 11:00 AM",
    careType: "General Vitals & Checkup",
    notes: "",
  });

  useEffect(() => {
    loadDashboardData();
  }, []);

  async function loadDashboardData() {
    setError("");
    try {
      const [vitalsData, bookingsData] = await Promise.all([
        apiRequest("/vitals"),
        apiRequest("/bookings"),
      ]);
      setLatestVital(vitalsData.latest);
      setHistory(vitalsData.history || []);
      setBookings(bookingsData.bookings || []);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSimulateSync() {
    setSyncing(true);
    setError("");
    try {
      const data = await apiRequest("/vitals/sync", { method: "POST" });
      setLatestVital(data.reading);
      setHistory((prev) => [data.reading, ...prev]);
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncing(false);
    }
  }

  async function handleTriggerSos() {
    setSosLoading(true);
    setError("");
    try {
      const data = await apiRequest("/sos", { method: "POST" });
      setSosBanner(data.alert);
    } catch (err) {
      setError(err.message);
    } finally {
      setSosLoading(false);
    }
  }

  async function handleBookingSubmit(e) {
    e.preventDefault();
    setBookingLoading(true);
    setBookingMsg("");
    setError("");
    try {
      const data = await apiRequest("/bookings", {
        method: "POST",
        body: JSON.stringify(bookingForm),
      });
      setBookings((prev) => [data.booking, ...prev]);
      setBookingMsg("Nurse visit confirmed!");
      setBookingForm((prev) => ({ ...prev, visitDate: "", notes: "" }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBookingLoading(false);
    }
  }

  const isAbnormal =
    latestVital &&
    (latestVital.status === "WARNING" ||
      latestVital.heartRateBpm > 100 ||
      latestVital.heartRateBpm < 50 ||
      latestVital.spo2Percent < 94);

  return (
    <div className="dashboard-wrapper">
      <header className="topbar">
        <div>
          <h1>ElderCare Health Portal</h1>
          <p className="subtitle">
            Welcome, <strong>{user.fullName}</strong> (Age: {user.age})
          </p>
        </div>
        <button onClick={onLogout} className="btn btn-outline">
          Logout
        </button>
      </header>

      {error && (
        <div className="alert-box alert-danger" role="alert">
          {error}
        </div>
      )}

      {sosBanner && (
        <div className="alert-box alert-sos" role="alert">
          <strong>EMERGENCY SOS TRIGGERED!</strong> Care team notified at{" "}
          {new Date(sosBanner.triggeredAt).toLocaleTimeString()} (HR:{" "}
          {sosBanner.heartRateBpm ?? "N/A"} bpm, SpO2:{" "}
          {sosBanner.spo2Percent ?? "N/A"}%).
        </div>
      )}

      {/* SOS Section */}
      <section className="card sos-card">
        <div>
          <h2>Emergency Assistance</h2>
          <p>
            Feeling dizzy, breathless, or unwell? Press the button to immediately
            alert caregivers with your latest vitals.
          </p>
        </div>
        <button
          onClick={handleTriggerSos}
          className="btn btn-sos"
          disabled={sosLoading}
        >
          {sosLoading ? "Sending SOS..." : "TRIGGER SOS ALERT"}
        </button>
      </section>

      {/* Vitals Monitor Section */}
      <section className="card">
        <div className="section-header">
          <div>
            <h2>Live Vitals Monitor</h2>
            {latestVital && (
              <p className="subtitle">
                Device: {latestVital.device} • Last synced:{" "}
                {new Date(latestVital.timestamp).toLocaleString()}
              </p>
            )}
          </div>
          <button
            onClick={handleSimulateSync}
            className="btn btn-primary"
            disabled={syncing}
          >
            {syncing ? "Syncing..." : "Simulate Sync"}
          </button>
        </div>

        {isAbnormal && (
          <div className="alert-box alert-warning" role="alert">
            <strong>Abnormal Reading Alert:</strong> Heart Rate (
            {latestVital.heartRateBpm} bpm) or SpO2 ({latestVital.spo2Percent}
            %) is outside normal range. Please rest or trigger SOS if needed.
          </div>
        )}

        {latestVital ? (
          <div className="vitals-grid">
            <div
              className={`vital-tile ${
                latestVital.heartRateBpm > 100 || latestVital.heartRateBpm < 50
                  ? "vital-abnormal"
                  : ""
              }`}
            >
              <span className="vital-label">Heart Rate</span>
              <span className="vital-value">{latestVital.heartRateBpm} bpm</span>
              <span className="vital-hint">Normal: 60–100 bpm</span>
            </div>

            <div
              className={`vital-tile ${
                latestVital.spo2Percent < 94 ? "vital-abnormal" : ""
              }`}
            >
              <span className="vital-label">Blood Oxygen (SpO2)</span>
              <span className="vital-value">{latestVital.spo2Percent}%</span>
              <span className="vital-hint">Normal: 95–100%</span>
            </div>

            <div className="vital-tile">
              <span className="vital-label">Daily Steps</span>
              <span className="vital-value">{latestVital.steps}</span>
              <span className="vital-hint">Today&apos;s activity</span>
            </div>

            <div className="vital-tile">
              <span className="vital-label">Sleep Duration</span>
              <span className="vital-value">{latestVital.sleepHours} hrs</span>
              <span className="vital-hint">Last night</span>
            </div>
          </div>
        ) : (
          <p>No vitals recorded yet. Click &quot;Simulate Sync&quot;.</p>
        )}

        <h3 className="history-title">Recent Vitals History</h3>
        <div className="table-wrap">
          <table className="vitals-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Heart Rate</th>
                <th>SpO2</th>
                <th>Steps</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {history.slice(0, 6).map((item) => (
                <tr key={item.readingId}>
                  <td>{new Date(item.timestamp).toLocaleString()}</td>
                  <td>{item.heartRateBpm} bpm</td>
                  <td>{item.spo2Percent}%</td>
                  <td>{item.steps}</td>
                  <td>
                    <span
                      className={`badge ${
                        item.status === "WARNING"
                          ? "badge-warning"
                          : "badge-normal"
                      }`}
                    >
                      {item.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Nurse Booking Section */}
      <section className="card">
        <h2>Book Home Nurse Visit</h2>
        <p className="subtitle">
          Schedule a certified nurse for routine checkups or medication support
        </p>

        {bookingMsg && (
          <div className="alert-box alert-success" role="status">
            {bookingMsg}
          </div>
        )}

        <form onSubmit={handleBookingSubmit} className="booking-grid">
          <label>
            Preferred Date
            <input
              type="date"
              value={bookingForm.visitDate}
              onChange={(e) =>
                setBookingForm((p) => ({ ...p, visitDate: e.target.value }))
              }
              required
            />
          </label>

          <label>
            Time Slot
            <select
              value={bookingForm.timeSlot}
              onChange={(e) =>
                setBookingForm((p) => ({ ...p, timeSlot: e.target.value }))
              }
            >
              <option>09:00 AM - 11:00 AM</option>
              <option>12:00 PM - 02:00 PM</option>
              <option>04:00 PM - 06:00 PM</option>
            </select>
          </label>

          <label>
            Care Type
            <select
              value={bookingForm.careType}
              onChange={(e) =>
                setBookingForm((p) => ({ ...p, careType: e.target.value }))
              }
            >
              <option>General Vitals &amp; Checkup</option>
              <option>Blood Sample Collection</option>
              <option>Medication &amp; Dressing</option>
              <option>Physiotherapy Assistance</option>
            </select>
          </label>

          <label>
            Notes (Optional)
            <input
              type="text"
              placeholder="e.g., Check blood pressure twice"
              value={bookingForm.notes}
              onChange={(e) =>
                setBookingForm((p) => ({ ...p, notes: e.target.value }))
              }
            />
          </label>

          <button
            type="submit"
            className="btn btn-primary"
            disabled={bookingLoading}
          >
            {bookingLoading ? "Booking..." : "Confirm Nurse Visit"}
          </button>
        </form>

        {bookings.length > 0 && (
          <div className="bookings-list">
            <h3>Scheduled Visits</h3>
            {bookings.map((b) => (
              <div key={b.id} className="booking-item">
                <div>
                  <strong>{b.careType}</strong> — {b.visitDate} ({b.timeSlot})
                  {b.notes && <div className="subtitle">Note: {b.notes}</div>}
                </div>
                <span className="badge badge-normal">{b.status}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}