import { useCallback, useEffect, useState } from "react";
import { ApiError, AuthUser, apiForm, apiRequest, auth, fmtDate, json, login, patch } from "../services/api";
import { AuthLayout, Icon, IconName, Logo, StatusBadge, initials, statusLabel } from "./ui";

type Tab = "candidates" | "interviews" | "tasks" | "dashboard" | "catalog" | "admin";
const TABS: Record<AuthUser["role"], Tab[]> = {
  RESPONSIBLE: ["candidates", "tasks", "dashboard", "catalog"],
  INTERVIEWER: ["candidates", "interviews", "tasks"],
  DIRECTION: ["dashboard", "candidates", "tasks"],
  ADMIN: ["dashboard", "candidates", "interviews", "tasks", "catalog", "admin"],
  CANDIDATE: [],
};
const TAB_ICON: Record<Tab, IconName> = {
  candidates: "users",
  interviews: "calendar",
  tasks: "hand",
  dashboard: "chart",
  catalog: "book",
  admin: "settings",
};
const ROLE_LABEL: Record<AuthUser["role"], string> = {
  RESPONSIBLE: "Responsable admissions",
  INTERVIEWER: "Responsable entretiens",
  DIRECTION: "Direction",
  ADMIN: "Administrateur",
  CANDIDATE: "Candidat",
};
const TAB_LABEL: Record<Tab, string> = {
  candidates: "Candidats",
  interviews: "Entretiens",
  tasks: "Interventions humaines",
  dashboard: "Tableau de bord",
  catalog: "Formations",
  admin: "Administration",
};

const LANG_NAME: Record<string, string> = { fr: "Français", tn_arabizi: "Arabizi", tn_arabic: "Tounsi (arabe)", ar: "Arabe", en: "Anglais" };
const ACTION_NAME: Record<string, string> = {
  ask_profile: "Questions de profil",
  recommend: "Recommandations",
  rag_answer: "Réponses documentées",
  list_programs: "Liste des formations",
  compare: "Comparaisons",
  prereg: "Préinscriptions",
  qcm_info: "Infos QCM",
  appointment: "Rendez-vous",
  escalate: "Escalades humaines",
  smalltalk: "Échanges courants",
  error: "Erreurs",
};
const PROFILE_FIELD: Record<string, string> = {
  level: "Niveau",
  bac_section: "Section du bac",
  average: "Moyenne",
  interests: "Centres d'intérêt",
  dislikes: "N'aime pas",
  considered: "Parcours envisagés",
  pedagogy: "Pédagogie préférée",
  progressive: "Parcours progressif",
  career_goal: "Projet professionnel",
  constraints: "Contraintes",
  institution: "Établissement",
};
const fmtValue = (v: unknown) => (Array.isArray(v) ? v.join(", ") : v === true ? "Oui" : v === false ? "Non" : String(v));

const TAB_INTRO: Record<Tab, string> = {
  dashboard: "Entonnoir de conversion, demande par formation et performance de l'agent.",
  candidates: "Dossiers de préinscription, synthèse des échanges, recommandations à valider et décisions.",
  interviews: "Entretiens planifiés, comptes rendus et créneaux disponibles.",
  tasks: "Situations que l'agent a transmises à un humain : questions sans réponse, demandes de conseiller, inactivité.",
  catalog: "Formations et frais utilisés par l'agent pour orienter et répondre.",
  admin: "Documents du RAG, comptes et rôles, journaux de l'agent, e-mails et modèles IA.",
};

function useLoad<T>(path: string | null, deps: unknown[] = []): [T | null, () => void, string | null] {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(() => {
    if (!path) return;
    apiRequest<T>(path)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Erreur réseau"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);
  useEffect(reload, [reload]);
  return [data, reload, error];
}

function Bars({ rows, alt = false }: { rows: [string, number][]; alt?: boolean }) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return (
    <>
      {rows.map(([label, value]) => (
        <div key={label} className="bar-row">
          <span title={label} style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {label}
          </span>
          <div className="track">
            <div className={`fill ${alt ? "alt" : ""}`} style={{ width: `${(100 * value) / max}%` }} />
          </div>
          <span>{value}</span>
        </div>
      ))}
      {!rows.length && <p className="muted">Pas encore de données.</p>}
    </>
  );
}

// ---------------------------------------------------------------------------
interface Dashboard {
  funnel: { stage: string; count: number }[];
  conversion: Record<string, number>;
  statuses: Record<string, number>;
  demand_by_program: [string, number][];
  recommended_programs: [string, number][];
  institutions: { pre_registrations: Record<string, number>; recommendations: Record<string, number> };
  pending: Record<string, number>;
  agent: {
    turns: number;
    languages: Record<string, number>;
    intents: Record<string, number>;
    actions: Record<string, number>;
    latency_ms_p50: number;
    latency_ms_p95: number;
    escalation_rate: number;
    llm_usage_rate: number;
    errors: number;
  };
  qcm: { count: number; average: number | null };
}

function DashboardTab() {
  const [d, reload, error] = useLoad<Dashboard>("/staff/dashboard");
  if (error) return <div className="alert">{error}</div>;
  if (!d) return <p className="muted">Chargement…</p>;
  const pendingLabels: Record<string, string> = {
    waiting_qcm: "QCM non passé",
    waiting_interview_booking: "Entretien à réserver",
    waiting_decision: "Décision en attente",
    abandoned: "Abandons",
    open_human_tasks: "Interventions ouvertes",
  };
  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, flexWrap: "wrap" }}>
        <p className="finding">
          {d.funnel[0]?.count ?? 0} conversations ont mené à{" "}
          <b>
            {d.funnel.find((f) => /pr[ée]inscription/i.test(f.stage))?.count ?? 0} préinscription(s)
          </b>
          , soit {d.conversion.visitor_to_prereg} % ; {Object.values(d.pending).reduce((a, b) => a + b, 0)} dossier(s) attendent une action.
        </p>
        <button className="btn secondary small" onClick={reload}>
          <Icon name="refresh" size={15} /> Actualiser
        </button>
      </div>
      <div className="grid-kpi">
        {d.funnel.map((f) => (
          <div key={f.stage} className="kpi">
            <div className="label">{f.stage}</div>
            <div className="value">{f.count}</div>
          </div>
        ))}
      </div>
      <div className="grid-2">
        <div className="panel">
          <h3>Taux de transformation</h3>
          <Bars
            rows={[
              ["Visiteur → préinscription (%)", d.conversion.visitor_to_prereg],
              ["Préinscription → entretien (%)", d.conversion.prereg_to_interview],
              ["Entretien → inscription (%)", d.conversion.interview_to_enrolled],
            ]}
          />
        </div>
        <div className="panel">
          <h3>Dossiers en attente</h3>
          <Bars rows={Object.entries(d.pending).map(([k, v]) => [pendingLabels[k] ?? k, v])} alt />
        </div>
        <div className="panel">
          <h3>Formations les plus demandées (préinscriptions)</h3>
          <Bars rows={d.demand_by_program} />
        </div>
        <div className="panel">
          <h3>Formations les plus recommandées par l'agent</h3>
          <Bars rows={d.recommended_programs} alt />
        </div>
        <div className="panel">
          <h3>IIT vs ISB</h3>
          <Bars
            rows={[
              ["Préinscriptions IIT", d.institutions.pre_registrations.IIT ?? 0],
              ["Préinscriptions ISB", d.institutions.pre_registrations.ISB ?? 0],
              ["Recommandations IIT", d.institutions.recommendations.IIT ?? 0],
              ["Recommandations ISB", d.institutions.recommendations.ISB ?? 0],
            ]}
          />
        </div>
        <div className="panel">
          <h3>Performance du système agentique</h3>
          <div className="grid-kpi">
            <div className="kpi">
              <div className="label">Tours d'agent</div>
              <div className="value">{d.agent.turns}</div>
            </div>
            <div className="kpi">
              <div className="label">Latence p50 / p95</div>
              <div className="value" style={{ fontSize: 20 }}>
                {d.agent.latency_ms_p50} / {d.agent.latency_ms_p95} ms
              </div>
            </div>
            <div className="kpi">
              <div className="label">Escalade humaine</div>
              <div className="value">{d.agent.escalation_rate}%</div>
            </div>
            <div className="kpi">
              <div className="label">QCM moyen</div>
              <div className="value">{d.qcm.average ?? "—"}</div>
              <div className="sub">{d.qcm.count} QCM</div>
            </div>
          </div>
          <h3>Langues détectées</h3>
          <Bars rows={Object.entries(d.agent.languages).map(([k, v]) => [LANG_NAME[k] ?? k, v])} />
          <h3 style={{ marginTop: 10 }}>Actions de l'agent</h3>
          <Bars rows={Object.entries(d.agent.actions).map(([k, v]) => [ACTION_NAME[k] ?? k, v])} alt />
        </div>
      </div>
    </>
  );
}

// ---------------------------------------------------------------------------
interface CandidateRow {
  pre_registration_id: number;
  status: string;
  submitted_at: string;
  reminders_sent: number;
  candidate: { full_name: string; email: string; phone: string };
  program: { title: string };
  institution: string;
  qcm_score: number | null;
  appointment: string | null;
  recommendation: { score: number; status: string } | null;
}

interface CandidateDetail {
  pre_registration: { id: number; status: string; consent: boolean };
  candidate: { full_name: string; email: string; phone: string };
  program: { id: number; title: string };
  profile: Record<string, unknown>;
  conversation_summary: { text: string; languages: Record<string, number>; questions: string[]; n_messages?: number };
  recommendations: { id: number; title: string; rank: number; score: number; justification: string; status: string; review_notes: string }[];
  qcm: {
    status: string;
    score: number | null;
    report: {
      summary?: string;
      domain_scores?: Record<string, number>;
      points_to_explore?: string[];
      motivations?: { question: string; answer: string }[];
      support_needs?: { question: string; answer: string }[];
    };
  } | null;
  appointment: { id: number; starts_at: string; location: string; status: string; outcome: string; interviewer_notes: string } | null;
  notifications: { kind: string; subject: string; status: string; created_at: string }[];
  tasks: { id: number; kind: string; reason: string; status: string }[];
}

function CandidateDetailPanel({ id, user, onChange }: { id: number; user: AuthUser; onChange: () => void }) {
  const [d, reload, error] = useLoad<CandidateDetail>(`/staff/candidates/${id}`, [id]);
  const [notes, setNotes] = useState("");
  const [outcome, setOutcome] = useState("PASSED");
  const [msg, setMsg] = useState<string | null>(null);
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      setMsg(ok);
      reload();
      onChange();
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : "Erreur");
    }
  };
  if (error) return <div className="alert">{error}</div>;
  if (!d) return <p className="muted">Chargement…</p>;
  const canDecide = ["RESPONSIBLE", "ADMIN"].includes(user.role);
  const canInterview = ["INTERVIEWER", "RESPONSIBLE", "ADMIN"].includes(user.role);
  const profileEntries = Object.entries(d.profile).filter(([, v]) => v !== null && v !== "" && !(Array.isArray(v) && !v.length));
  return (
    <div className="panel" style={{ borderColor: "#1e4b9a" }}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <h2>
          {d.candidate.full_name} — {d.program.title}
        </h2>
        <StatusBadge code={d.pre_registration.status} />
      </div>
      <p className="muted">
        {d.candidate.email} · {d.candidate.phone || "—"} · consentement {d.pre_registration.consent ? "donné" : "absent"}
      </p>
      {msg && <div className="notice">{msg}</div>}
      <div className="grid-2">
        <div>
          <h3>Synthèse du parcours conversationnel</h3>
          <p>{d.conversation_summary.text}</p>
          <p className="muted">
            Langues : {Object.entries(d.conversation_summary.languages).map(([k, v]) => `${LANG_NAME[k] ?? k} (${v})`).join(", ") || "—"}
          </p>
          {d.conversation_summary.questions.length > 0 && (
            <>
              <strong style={{ fontSize: 13 }}>Questions posées :</strong>
              <ul style={{ fontSize: 13, marginTop: 4 }}>
                {d.conversation_summary.questions.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </>
          )}
          <h3>Profil</h3>
          <div className="table-wrap"><table className="data">
            <tbody>
              {profileEntries.map(([k, v]) => (
                <tr key={k}>
                  <td className="muted">{PROFILE_FIELD[k] ?? k}</td>
                  <td>{fmtValue(v)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </div>
        <div>
          <h3>Recommandations de l'agent</h3>
          {d.recommendations.map((r) => (
            <div key={r.id} style={{ borderBottom: "1px solid #f1f5f9", padding: "6px 0" }}>
              <strong>
                {r.rank}. {r.title}
              </strong>{" "}
              — {r.score}% <StatusBadge code={r.status} />
              <div className="muted">{r.justification}</div>
              {canDecide && r.status === "PROPOSED" && (
                <div style={{ marginTop: 4, display: "flex", gap: 6 }}>
                  <button className="btn small" onClick={() => act(() => apiRequest(`/staff/recommendations/${r.id}/review`, json({ status: "CONFIRMED" })), "Recommandation confirmée.")}>
                    Confirmer
                  </button>
                  <button
                    className="btn secondary small"
                    onClick={() => {
                      const note = window.prompt("Ajustement (motif) :");
                      if (note !== null) act(() => apiRequest(`/staff/recommendations/${r.id}/review`, json({ status: "ADJUSTED", notes: note })), "Recommandation ajustée.");
                    }}
                  >
                    Ajuster
                  </button>
                </div>
              )}
            </div>
          ))}
          {!d.recommendations.length && <p className="muted">Aucune (préinscription directe).</p>}
          <h3 style={{ marginTop: 12 }}>QCM généré automatiquement</h3>
          {d.qcm?.status === "SUBMITTED" ? (
            <>
              <p>
                <strong>{d.qcm.score}/100</strong> — {d.qcm.report.summary}
              </p>
              <Bars rows={Object.entries(d.qcm.report.domain_scores ?? {})} />
              {!!d.qcm.report.points_to_explore?.length && (
                <>
                  <strong style={{ fontSize: 13 }}>Points à approfondir en entretien :</strong>
                  <ul style={{ fontSize: 13 }}>
                    {d.qcm.report.points_to_explore.map((p) => (
                      <li key={p}>{p}</li>
                    ))}
                  </ul>
                </>
              )}
              {d.qcm.report.motivations?.map((m) => (
                <div key={m.question} className="muted">
                  {m.question} → <strong>{m.answer}</strong>
                </div>
              ))}
              {d.qcm.report.support_needs?.map((m) => (
                <div key={m.question} className="muted">
                  Accompagnement → <strong>{m.answer}</strong>
                </div>
              ))}
            </>
          ) : (
            <p className="muted">{d.qcm ? "Pas encore passé." : "—"}</p>
          )}
        </div>
      </div>

      <div className="grid-2" style={{ marginTop: 12 }}>
        <div>
          <h3>Entretien</h3>
          {d.appointment ? (
            <>
              <p>
                {fmtDate(d.appointment.starts_at)} · {d.appointment.location} <StatusBadge code={d.appointment.outcome} />
              </p>
              {d.appointment.interviewer_notes && <pre className="mail">{d.appointment.interviewer_notes}</pre>}
              {canInterview && (
                <>
                  <label className="field">
                    Résultat
                    <select value={outcome} onChange={(e) => setOutcome(e.target.value)}>
                      <option value="PASSED">Favorable</option>
                      <option value="FAILED">Défavorable</option>
                      <option value="NEEDS_INFO">Complément d'information demandé</option>
                    </select>
                  </label>
                  <label className="field">
                    Observations
                    <textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} />
                  </label>
                  <button
                    className="btn small"
                    onClick={() => act(() => apiRequest(`/staff/appointments/${d.appointment!.id}`, patch({ outcome, interviewer_notes: notes, forward: true })), "Résultat enregistré et dossier transmis.")}
                  >
                    Enregistrer et transmettre
                  </button>
                </>
              )}
            </>
          ) : (
            <p className="muted">Non planifié.</p>
          )}
        </div>
        <div>
          <h3>Décision (humaine)</h3>
          {canDecide ? (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {[
                ["ACCEPTED", "Accepter", "btn"],
                ["REJECTED", "Refuser", "btn danger"],
                ["ENROLLED", "Inscription finale", "btn gold"],
              ].map(([status, label, cls]) => (
                <button key={status} className={`${cls} small`} onClick={() => act(() => apiRequest(`/staff/pre-registrations/${id}`, patch({ status })), `Statut : ${status}`)}>
                  {label}
                </button>
              ))}
            </div>
          ) : (
            <p className="muted">Réservée aux responsables académiques.</p>
          )}
          <h3 style={{ marginTop: 12 }}>Notifications envoyées</h3>
          {d.notifications.map((n, i) => (
            <div key={i} className="muted">
              <StatusBadge code={n.kind} /> {n.subject} · {fmtDate(n.created_at)}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function CandidatesTab({ user }: { user: AuthUser }) {
  const [institution, setInstitution] = useState("");
  const [status, setStatus] = useState("");
  const qs = new URLSearchParams({ ...(institution ? { institution } : {}), ...(status ? { status } : {}) }).toString();
  const [rows, reload, error] = useLoad<CandidateRow[]>(`/staff/candidates${qs ? `?${qs}` : ""}`, [qs]);
  const [selected, setSelected] = useState<number | null>(null);
  return (
    <>
      <div className="panel">
        <div style={{ display: "flex", gap: 12, alignItems: "end", flexWrap: "wrap", marginBottom: 6 }}>
          {!user.institution_code && (
            <label className="field">
              Établissement
              <select value={institution} onChange={(e) => setInstitution(e.target.value)}>
                <option value="">Tous</option>
                <option value="IIT">IIT</option>
                <option value="ISB">ISB</option>
              </select>
            </label>
          )}
          <label className="field">
            Statut
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Tous</option>
              {["SUBMITTED", "QCM_DONE", "INTERVIEW_SCHEDULED", "INTERVIEWED", "ACCEPTED", "REJECTED", "ENROLLED"].map((s) => (
                <option key={s} value={s}>
                  {statusLabel(s)}
                </option>
              ))}
            </select>
          </label>
          {user.institution_code && <span className="notice">Périmètre : {user.institution_code}</span>}
        </div>
        {error && <div className="alert">{error}</div>}
        <div className="table-wrap"><table className="data">
          <thead>
            <tr>
              <th>#</th>
              <th>Candidat</th>
              <th>Formation</th>
              <th>Statut</th>
              <th>Reco.</th>
              <th>QCM</th>
              <th>Entretien</th>
              <th>Relances</th>
            </tr>
          </thead>
          <tbody>
            {rows?.map((r) => (
              <tr key={r.pre_registration_id} className="clickable" onClick={() => setSelected(r.pre_registration_id)}>
                <td>{r.pre_registration_id}</td>
                <td>
                  {r.candidate.full_name}
                  <div className="muted">{r.candidate.email}</div>
                </td>
                <td>
                  <span className="status">{r.institution}</span> {r.program.title}
                </td>
                <td>
                  <StatusBadge code={r.status} />
                </td>
                <td>{r.recommendation ? `${Math.round(r.recommendation.score)}%` : "—"}</td>
                <td>{r.qcm_score ?? "—"}</td>
                <td>{fmtDate(r.appointment)}</td>
                <td>{r.reminders_sent}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
        {rows && !rows.length && <p className="muted">Aucun dossier.</p>}
      </div>
      {selected && <CandidateDetailPanel id={selected} user={user} onChange={reload} />}
    </>
  );
}

// ---------------------------------------------------------------------------
function InterviewsTab() {
  const [slots, reloadSlots] = useLoad<{ id: number; starts_at: string; location: string; is_available: boolean }[]>("/staff/slots");
  const [appts] = useLoad<{ id: number; starts_at: string; candidate: string; program: string; status: string; outcome: string; pre_registration_id: number }[]>(
    "/staff/appointments"
  );
  const [form, setForm] = useState({ starts_at: "", duration: 45, location: "IIT Sfax — Bureau des admissions" });
  const [msg, setMsg] = useState<string | null>(null);
  const create = async () => {
    try {
      const start = new Date(form.starts_at);
      const end = new Date(start.getTime() + form.duration * 60000);
      await apiRequest("/staff/slots", json({ starts_at: start.toISOString(), ends_at: end.toISOString(), location: form.location }));
      setMsg("Créneau créé.");
      reloadSlots();
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : "Erreur");
    }
  };
  return (
    <div className="grid-2">
      <div className="panel">
        <h2>Entretiens planifiés</h2>
        <div className="table-wrap"><table className="data">
          <thead>
            <tr>
              <th>Date</th>
              <th>Candidat</th>
              <th>Formation</th>
              <th>Résultat</th>
            </tr>
          </thead>
          <tbody>
            {appts?.map((a) => (
              <tr key={a.id}>
                <td>{fmtDate(a.starts_at)}</td>
                <td>
                  {a.candidate} <span className="muted">#{a.pre_registration_id}</span>
                </td>
                <td>{a.program}</td>
                <td>
                  <StatusBadge code={a.outcome} />
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>
        <p className="muted">Ouvrez le dossier dans l'onglet Candidats pour saisir le résultat et les observations.</p>
      </div>
      <div className="panel">
        <h2>Créneaux</h2>
        {msg && <div className="notice">{msg}</div>}
        <div style={{ display: "flex", gap: 8, alignItems: "end", flexWrap: "wrap" }}>
          <label className="field">
            Début
            <input type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} />
          </label>
          <label className="field">
            Durée (min)
            <input type="number" value={form.duration} onChange={(e) => setForm({ ...form, duration: Number(e.target.value) })} style={{ width: 80 }} />
          </label>
          <label className="field">
            Lieu
            <input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
          </label>
          <button className="btn" disabled={!form.starts_at} onClick={create} style={{ marginBottom: 10 }}>
            Ajouter
          </button>
        </div>
        <div style={{ maxHeight: 360, overflowY: "auto" }}>
          {slots?.map((s) => (
            <div key={s.id} className="muted" style={{ padding: "3px 0" }}>
              {fmtDate(s.starts_at)} · {s.location} {s.is_available ? <span className="status DONE">libre</span> : <span className="status">réservé</span>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function TasksTab() {
  const [onlyOpen, setOnlyOpen] = useState(true);
  const [tasks, reload] = useLoad<{ id: number; kind: string; institution: string | null; reason: string; status: string; resolution: string; created_at: string }[]>(
    `/staff/tasks?only_open=${onlyOpen}`,
    [onlyOpen]
  );
  const resolve = async (id: number) => {
    const resolution = window.prompt("Réponse / action réalisée (sera ajoutée à la conversation du candidat si applicable) :");
    if (resolution === null) return;
    await apiRequest(`/staff/tasks/${id}/resolve`, json({ resolution }));
    reload();
  };
  return (
    <div className="panel">
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <h2>Interventions humaines (human-in-the-loop)</h2>
        <label style={{ fontSize: 13 }}>
          <input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} /> Ouvertes uniquement
        </label>
      </div>
      <div className="table-wrap"><table className="data">
        <thead>
          <tr>
            <th>#</th>
            <th>Type</th>
            <th>Motif</th>
            <th>Statut</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {tasks?.map((t) => (
            <tr key={t.id}>
              <td>{t.id}</td>
              <td>
                <span className="status">{t.kind}</span> {t.institution && <span className="muted">{t.institution}</span>}
                <div className="muted">{fmtDate(t.created_at)}</div>
              </td>
              <td>
                {t.reason}
                {t.resolution && <div className="muted">→ {t.resolution}</div>}
              </td>
              <td>
                <StatusBadge code={t.status} />
              </td>
              <td>
                {t.status === "OPEN" && (
                  <button className="btn small" onClick={() => resolve(t.id)}>
                    Traiter
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table></div>
      {tasks && !tasks.length && <p className="muted">Rien à traiter 🎉</p>}
    </div>
  );
}

function CatalogTab() {
  const [programs, reload] = useLoad<{ id: number; code: string; title: string; cycle: string; is_published: boolean; admission_requirements: string; description: string }[]>(
    "/catalog/programs?published_only=false"
  );
  const toggle = async (id: number, is_published: boolean) => {
    await apiRequest(`/catalog/programs/${id}`, patch({ is_published }));
    reload();
  };
  const edit = async (id: number, field: "description" | "admission_requirements", current: string) => {
    const value = window.prompt(field === "description" ? "Description :" : "Conditions d'accès :", current);
    if (value === null) return;
    await apiRequest(`/catalog/programs/${id}`, patch({ [field]: value }));
    reload();
  };
  return (
    <div className="panel">
      <h2>Formations utilisées par l'agent</h2>
      <p className="muted">Après modification, relancez la réindexation RAG (Administration) pour mettre à jour les fiches.</p>
      <div className="table-wrap"><table className="data">
        <thead>
          <tr>
            <th>Code</th>
            <th>Formation</th>
            <th>Cycle</th>
            <th>Publiée</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {programs?.map((p) => (
            <tr key={p.id}>
              <td>{p.code}</td>
              <td>
                {p.title}
                <div className="muted">{p.admission_requirements}</div>
              </td>
              <td>{p.cycle}</td>
              <td>
                <input type="checkbox" checked={p.is_published} onChange={(e) => toggle(p.id, e.target.checked)} />
              </td>
              <td style={{ whiteSpace: "nowrap" }}>
                <button className="btn secondary small" onClick={() => edit(p.id, "description", p.description)}>
                  Description
                </button>{" "}
                <button className="btn secondary small" onClick={() => edit(p.id, "admission_requirements", p.admission_requirements)}>
                  Accès
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table></div>
    </div>
  );
}

// ---------------------------------------------------------------------------
function AdminTab() {
  const [section, setSection] = useState<"docs" | "users" | "traces" | "outbox" | "config">("docs");
  const [docs, reloadDocs] = useLoad<{ id: number; title: string; category: string; status: string; version: number; chunks: number; institution_code: string | null; source_url: string }[]>(
    section === "docs" ? "/admin/documents" : null,
    [section]
  );
  const [users, reloadUsers] = useLoad<{ id: number; email: string; full_name: string; role: string; institution_code: string | null; is_active: boolean }[]>(
    section === "users" ? "/admin/users" : null,
    [section]
  );
  const [traces] = useLoad<{ id: number; language: string; intent: string; action: string; path: string[]; latency_ms: number; used_llm: boolean; error: string | null; created_at: string }[]>(
    section === "traces" ? "/admin/traces" : null,
    [section]
  );
  const [outbox] = useLoad<{ id: number; kind: string; to: string; subject: string; body: string; status: string; created_at: string }[]>(
    section === "outbox" ? "/admin/notifications" : null,
    [section]
  );
  const [config] = useLoad<Record<string, unknown>>(section === "config" ? "/admin/ai-config" : null, [section]);
  const [msg, setMsg] = useState<string | null>(null);
  const [upload, setUpload] = useState({ title: "", category: "procedure", institution_code: "IIT", text: "" });
  const [file, setFile] = useState<File | null>(null);
  const [newUser, setNewUser] = useState({ email: "", full_name: "", password: "", role: "RESPONSIBLE", institution_code: "IIT" });

  const run = async (fn: () => Promise<unknown>, label: string) => {
    try {
      const res = await fn();
      setMsg(`${label} ${res ? JSON.stringify(res) : ""}`);
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : "Erreur");
    }
  };

  return (
    <>
      <div className="app-tabs">
        {(
          [
            ["docs", "Documents RAG"],
            ["users", "Comptes & rôles"],
            ["traces", "Journaux de l'agent"],
            ["outbox", "E-mails"],
            ["config", "Modèles IA"],
          ] as const
        ).map(([k, l]) => (
          <button key={k} className={section === k ? "active" : ""} onClick={() => setSection(k)}>
            {l}
          </button>
        ))}
        <span style={{ flex: 1 }} />
        <button className="btn gold small" onClick={() => run(() => apiRequest("/admin/followup/run", { method: "POST" }), "Relances exécutées :")}>
          Lancer les relances agentiques
        </button>
      </div>
      {msg && <div className="notice">{msg}</div>}

      {section === "docs" && (
        <>
          <div className="panel">
            <h3>Ajouter un document officiel</h3>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "end" }}>
              <label className="field">
                Titre
                <input value={upload.title} onChange={(e) => setUpload({ ...upload, title: e.target.value })} />
              </label>
              <label className="field">
                Catégorie
                <select value={upload.category} onChange={(e) => setUpload({ ...upload, category: e.target.value })}>
                  {["procedure", "faq", "brochure", "reglement", "formation"].map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label className="field">
                Établissement
                <select value={upload.institution_code} onChange={(e) => setUpload({ ...upload, institution_code: e.target.value })}>
                  <option>IIT</option>
                  <option>ISB</option>
                </select>
              </label>
              <label className="field">
                Fichier (PDF, TXT, MD, HTML)
                <input type="file" accept=".pdf,.txt,.md,.html,.htm" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              </label>
            </div>
            <label className="field">
              … ou texte
              <textarea rows={3} value={upload.text} onChange={(e) => setUpload({ ...upload, text: e.target.value })} />
            </label>
            <button
              className="btn"
              disabled={!upload.title || (!file && !upload.text)}
              onClick={() =>
                run(async () => {
                  const form = new FormData();
                  Object.entries(upload).forEach(([k, v]) => v && form.append(k, v));
                  if (file) form.append("file", file);
                  const res = await apiForm<{ chunks: number }>("/admin/documents", form);
                  reloadDocs();
                  return { chunks: res.chunks };
                }, "Document indexé :")
              }
            >
              Publier et indexer
            </button>{" "}
            <button className="btn secondary" onClick={() => run(async () => { const r = await apiRequest("/admin/rag/reindex", { method: "POST" }); reloadDocs(); return r; }, "Réindexation :")}>
              Réindexer tout le corpus
            </button>
          </div>
          <div className="panel">
            <div className="table-wrap"><table className="data">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Catégorie</th>
                  <th>Chunks</th>
                  <th>Version</th>
                  <th>Statut</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {docs?.map((d) => (
                  <tr key={d.id}>
                    <td>
                      {d.title} <span className="muted">{d.institution_code}</span>
                    </td>
                    <td>{d.category}</td>
                    <td>{d.chunks}</td>
                    <td>v{d.version}</td>
                    <td>
                      <select
                        value={d.status}
                        onChange={(e) => run(async () => { await apiRequest(`/admin/documents/${d.id}`, patch({ status: e.target.value })); reloadDocs(); return null; }, "Statut mis à jour.")}
                      >
                        {["DRAFT", "PUBLISHED", "ARCHIVED"].map((s) => (
                          <option key={s} value={s}>
                  {statusLabel(s)}
                </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <button
                        className="btn danger small"
                        onClick={() => window.confirm("Supprimer ce document ?") && run(async () => { await apiRequest(`/admin/documents/${d.id}`, { method: "DELETE" }); reloadDocs(); return null; }, "Supprimé.")}
                      >
                        ✕
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          </div>
        </>
      )}

      {section === "users" && (
        <div className="panel">
          <h3>Créer un compte staff</h3>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "end" }}>
            {(["full_name", "email", "password"] as const).map((k) => (
              <label key={k} className="field">
                {k}
                <input type={k === "password" ? "password" : "text"} value={newUser[k]} onChange={(e) => setNewUser({ ...newUser, [k]: e.target.value })} />
              </label>
            ))}
            <label className="field">
              Rôle
              <select value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}>
                {["RESPONSIBLE", "INTERVIEWER", "DIRECTION", "ADMIN"].map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            </label>
            <label className="field">
              Périmètre
              <select value={newUser.institution_code} onChange={(e) => setNewUser({ ...newUser, institution_code: e.target.value })}>
                <option value="">Tous</option>
                <option>IIT</option>
                <option>ISB</option>
              </select>
            </label>
            <button className="btn" style={{ marginBottom: 10 }} onClick={() => run(async () => { await apiRequest("/admin/users", json({ ...newUser, institution_code: newUser.institution_code || null })); reloadUsers(); return null; }, "Compte créé.")}>
              Créer
            </button>
          </div>
          <div className="table-wrap"><table className="data">
            <thead>
              <tr>
                <th>Utilisateur</th>
                <th>Rôle</th>
                <th>Périmètre</th>
                <th>Actif</th>
              </tr>
            </thead>
            <tbody>
              {users?.map((u) => (
                <tr key={u.id}>
                  <td>
                    {u.full_name}
                    <div className="muted">{u.email}</div>
                  </td>
                  <td>
                    <select value={u.role} onChange={(e) => run(async () => { await apiRequest(`/admin/users/${u.id}`, patch({ role: e.target.value })); reloadUsers(); return null; }, "Rôle modifié.")}>
                      {["CANDIDATE", "RESPONSIBLE", "INTERVIEWER", "DIRECTION", "ADMIN"].map((r) => (
                        <option key={r}>{r}</option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <select value={u.institution_code ?? ""} onChange={(e) => run(async () => { await apiRequest(`/admin/users/${u.id}`, patch({ institution_code: e.target.value })); reloadUsers(); return null; }, "Périmètre modifié.")}>
                      <option value="">Tous</option>
                      <option>IIT</option>
                      <option>ISB</option>
                    </select>
                  </td>
                  <td>
                    <input type="checkbox" checked={u.is_active} onChange={(e) => run(async () => { await apiRequest(`/admin/users/${u.id}`, patch({ is_active: e.target.checked })); reloadUsers(); return null; }, "Compte mis à jour.")} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </div>
      )}

      {section === "traces" && (
        <div className="panel">
          <div className="table-wrap"><table className="data">
            <thead>
              <tr>
                <th>Date</th>
                <th>Langue</th>
                <th>Intention</th>
                <th>Chemin LangGraph</th>
                <th>LLM</th>
                <th>ms</th>
              </tr>
            </thead>
            <tbody>
              {traces?.map((t) => (
                <tr key={t.id}>
                  <td>{fmtDate(t.created_at)}</td>
                  <td>{t.language}</td>
                  <td>{t.intent}</td>
                  <td>
                    {t.path.join(" → ")}
                    {t.error && <div className="alert">{t.error}</div>}
                  </td>
                  <td>{t.used_llm ? "Oui" : "—"}</td>
                  <td>{t.latency_ms}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </div>
      )}

      {section === "outbox" && (
        <div className="panel">
          <p className="muted">Sans SMTP configuré, les e-mails restent dans cette boîte d'envoi (statut OUTBOX) — pratique pour la démo.</p>
          {outbox?.map((n) => (
            <details key={n.id} style={{ marginBottom: 8 }}>
              <summary>
                <StatusBadge code={n.status} label={n.status === "FAILED" ? "Échec d'envoi" : undefined} /> <StatusBadge code={n.kind} /> {n.to} — {n.subject}{" "}
                <span className="muted">{fmtDate(n.created_at)}</span>
              </summary>
              <pre className="mail">{n.body}</pre>
            </details>
          ))}
        </div>
      )}

      {section === "config" && (
        <div className="panel">
          <p className="muted">Paramètres lus depuis backend/.env (modèle LLM, embeddings, transcription Whisper, e-mail, règles de relance).</p>
          <pre className="mail">{JSON.stringify(config, null, 2)}</pre>
        </div>
      )}
    </>
  );
}

// ---------------------------------------------------------------------------
function StaffLogin({ onDone }: { onDone: (u: AuthUser) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  return (
    <AuthLayout
      title="Pilotez les admissions avec l'assistant."
      subtitle="Synthèses des conversations, recommandations à valider, résultats des QCM, entretiens et indicateurs, dans un seul espace."
      points={["Validation humaine des recommandations", "Préparation des entretiens", "Tableau de bord et entonnoir de conversion"]}
    >
      <h1>Espace staff</h1>
      <p className="sub">Responsables IIT / ISB, entretiens, direction et administration.</p>
      {error && (
        <div className="alert">
          <Icon name="alert" /> {error}
        </div>
      )}
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const u = await login(email, password);
            if (u.role === "CANDIDATE") {
              setError("Ce compte est un compte candidat : utilisez l'espace candidat.");
              auth.clear();
              return;
            }
            onDone(u);
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "Erreur réseau");
          }
        }}
      >
        <label className="field">
          E-mail
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label className="field">
          Mot de passe
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        <button className="btn" type="submit">
          Se connecter
        </button>
      </form>
      <div className="demo-hint">
        Démo : <b>admin@smartcampus.tn</b>, <b>responsable.iit@smartcampus.tn</b>, <b>entretien@smartcampus.tn</b>, <b>direction@smartcampus.tn</b>
        {" — "}mot de passe <b>Admin123!</b>
      </div>
    </AuthLayout>
  );
}

export function StaffDashboard() {
  const [user, setUser] = useState<AuthUser | null>(() => {
    const u = auth.user();
    return u && u.role !== "CANDIDATE" && auth.token() ? u : null;
  });
  const tabs = user ? TABS[user.role] : [];
  const [tab, setTab] = useState<Tab | null>(null);
  const active = tab && tabs.includes(tab) ? tab : tabs[0];

  if (!user) return <StaffLogin onDone={setUser} />;

  return (
    <div className="app-shell">
      <header className="app-topbar">
        <div className="inner" style={{ maxWidth: "none" }}>
          <Logo />
          <span className="space">Espace staff</span>
          <div className="right">
            <span className="user-chip">
              <span className="initials">{initials(user.full_name)}</span>
              <span className="who">
                {user.full_name}
                <small>
                  {ROLE_LABEL[user.role]}
                  {user.institution_code ? ` · ${user.institution_code}` : ""}
                </small>
              </span>
            </span>
            <button
              className="btn ghost small"
              onClick={() => {
                auth.clear();
                setUser(null);
              }}
            >
              <Icon name="logout" size={16} /> Déconnexion
            </button>
          </div>
        </div>
      </header>
      <div className="staff-layout">
        <aside className="sidebar">
          <div className="label">Navigation</div>
          {tabs.map((t) => (
            <button key={t} className={active === t ? "active" : ""} onClick={() => setTab(t)}>
              <Icon name={TAB_ICON[t]} /> {TAB_LABEL[t]}
            </button>
          ))}
          <div className="role">
            <b>{ROLE_LABEL[user.role]}</b>
            {user.institution_code ? `Périmètre : ${user.institution_code}` : "Périmètre : IIT et ISB"}
          </div>
        </aside>
        <main className="staff-main">
          <div className="page-head">
            <div>
              <h1>{active ? TAB_LABEL[active] : ""}</h1>
              <p>{active ? TAB_INTRO[active] : ""}</p>
            </div>
          </div>
          {active === "dashboard" && <DashboardTab />}
          {active === "candidates" && <CandidatesTab user={user} />}
          {active === "interviews" && <InterviewsTab />}
          {active === "tasks" && <TasksTab />}
          {active === "catalog" && <CatalogTab />}
          {active === "admin" && <AdminTab />}
        </main>
      </div>
    </div>
  );
}
