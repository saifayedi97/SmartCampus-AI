import { useEffect, useState } from "react";
import "./styles/iit.css";
import { CandidateSpace } from "./components/CandidateSpace";
import { IitReplica, Program, Tuition } from "./components/IitReplica";
import { SmartCampusWidget } from "./components/SmartCampusWidget";
import { StaffDashboard } from "./components/StaffDashboard";
import { apiRequest } from "./services/api";

type Route = "visitor" | "candidate" | "staff";

function routeFromHash(): Route {
  const hash = window.location.hash;
  if (hash.startsWith("#/espace")) return "candidate";
  if (hash.startsWith("#/staff")) return "staff";
  return "visitor";
}

export default function App() {
  const [route, setRoute] = useState<Route>(routeFromHash);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [tuitions, setTuitions] = useState<Tuition[]>([]);

  useEffect(() => {
    const onHash = () => setRoute(routeFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // The candidate and staff spaces use the SmartCampus app styles; the public site keeps its own.
  useEffect(() => {
    document.body.classList.toggle("sc-app", route !== "visitor");
    if (route !== "visitor") window.scrollTo(0, 0);
  }, [route]);

  useEffect(() => {
    apiRequest<Program[]>("/catalog/programs").then(setPrograms).catch(() => setPrograms([]));
    apiRequest<Tuition[]>("/catalog/tuitions").then(setTuitions).catch(() => setTuitions([]));
  }, []);

  if (route === "staff") return <StaffDashboard />;
  if (route === "candidate")
    return (
      <>
        <CandidateSpace />
        <SmartCampusWidget teaser={false} />
      </>
    );

  return (
    <>
      <IitReplica programs={programs} tuitions={tuitions} onSwitchToDashboard={() => (window.location.hash = "#/staff")} />
      <SmartCampusWidget />
    </>
  );
}
