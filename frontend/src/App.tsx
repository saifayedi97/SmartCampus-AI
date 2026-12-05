import { useEffect, useState } from "react";
import { CandidateSpace } from "./components/CandidateSpace";
import { Landing } from "./components/Landing";
import { SmartCampusWidget } from "./components/SmartCampusWidget";
import { StaffDashboard } from "./components/StaffDashboard";
import type { Program, Tuition } from "./components/ui";
import { apiRequest } from "./services/api";

type Route = "home" | "candidate" | "staff";

function routeFromHash(): Route {
  const hash = window.location.hash;
  if (hash.startsWith("#/espace")) return "candidate";
  if (hash.startsWith("#/staff")) return "staff";
  return "home";
}

const TITLES: Record<Route, string> = {
  home: "SmartCampus AI — Orientation IIT & ISB",
  candidate: "Espace candidat · SmartCampus AI",
  staff: "Espace staff · SmartCampus AI",
};

export default function App() {
  const [route, setRoute] = useState<Route>(routeFromHash);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [tuitions, setTuitions] = useState<Tuition[]>([]);

  useEffect(() => {
    const onHash = () => {
      const next = routeFromHash();
      setRoute(next);
      // In-page anchors (#formations) scroll by themselves; route changes start at the top.
      if (window.location.hash.startsWith("#/")) window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    document.title = TITLES[route];
  }, [route]);

  useEffect(() => {
    apiRequest<Program[]>("/catalog/programs").then(setPrograms).catch(() => setPrograms([]));
    apiRequest<Tuition[]>("/catalog/tuitions").then(setTuitions).catch(() => setTuitions([]));
  }, []);

  if (route === "staff") return <StaffDashboard />;
  return (
    <>
      {route === "candidate" ? <CandidateSpace /> : <Landing programs={programs} tuitions={tuitions} />}
      <SmartCampusWidget teaser={route === "home"} />
    </>
  );
}
