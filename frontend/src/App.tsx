import { useEffect, useState } from "react";
import "./styles/iit.css";
import { IitReplica, Program, Tuition } from "./components/IitReplica";
import { SmartCampusWidget } from "./components/SmartCampusWidget";
import { apiRequest } from "./services/api";

type ViewMode = "visitor" | "responsible";

export default function App() {
  const [view, setView] = useState<ViewMode>("visitor");
  const [health, setHealth] = useState<string>("checking...");
  const [programs, setPrograms] = useState<Program[]>([]);
  const [tuitions, setTuitions] = useState<Tuition[]>([]);

  useEffect(() => {
    apiRequest<{ status: string }>("/health")
      .then((res) => setHealth(res.status))
      .catch(() => setHealth("offline"));

    apiRequest<Program[]>("/catalog/programs")
      .then(setPrograms)
      .catch(() => setPrograms([]));

    apiRequest<Tuition[]>("/catalog/tuitions")
      .then(setTuitions)
      .catch(() => setTuitions([]));
  }, []);

  if (view === "responsible") {
    return (
      <div style={{ maxWidth: 1020, margin: "0 auto", padding: 24 }}>
        <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid #e5e7eb", paddingBottom: 12 }}>
          <div>
            <h1 style={{ margin: 0, fontSize: 24, color: "var(--iit-navy)" }}>SmartCampus AI — Dashboard Responsable</h1>
            <small style={{ color: "#6b7280" }}>Backend status: {health}</small>
          </div>
          <button className="iit-cta-btn" onClick={() => setView("visitor")}>
            ← Retour Portail IIT
          </button>
        </header>
        <main style={{ marginTop: 24 }}>
          <p style={{ color: "#4b5563" }}>
            Catalogue actif ({programs.length} formations publiées, {tuitions.length} tarifs officiels).
          </p>
          <ul>
            {programs.map((p) => (
              <li key={p.id}>
                <strong>{p.code}</strong> — {p.title} ({p.cycle}, {p.duration_years} ans)
              </li>
            ))}
          </ul>
        </main>
      </div>
    );
  }

  return (
    <>
      <IitReplica
        programs={programs}
        tuitions={tuitions}
        onSwitchToDashboard={() => setView("responsible")}
      />
      <SmartCampusWidget programs={programs} />
    </>
  );
}
