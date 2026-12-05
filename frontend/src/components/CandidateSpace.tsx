import { useCallback, useEffect, useState } from "react";
import { ApiError, AuthUser, apiRequest, auth, fmtDate, json, login, refreshMe, register } from "../services/api";
import type { Program } from "./IitReplica";

interface PreReg {
  id: number;
  status: string;
  program: { id: number; title: string; cycle: string };
  submitted_at: string | null;
  qcm: { id: number; status: string; score: number | null; n_questions: number } | null;
  appointment: { id: number; starts_at: string; location: string; status: string; outcome: string } | null;
}

interface Dossier {
  user: { full_name: string; email: string; phone: string };
  profile: Record<string, unknown>;
  pre_registrations: PreReg[];
}

interface QcmQuestion {
  id: string;
  type: "knowledge" | "motivation" | "support";
  domain?: string;
  skill: string;
  question: string;
  choices: string[];
}

interface QcmResult {
  score: number;
  correct: number;
  total: number;
  level: string;
  domain_scores: Record<string, number>;
  strengths: string[];
  weaknesses: string[];
}

interface Notif {
  id: number;
  kind: string;
  subject: string;
  body: string;
  status: string;
  created_at: string;
}

const STEPS = [
  { key: "SUBMITTED", label: "Préinscription" },
  { key: "QCM_DONE", label: "QCM" },
  { key: "INTERVIEW_SCHEDULED", label: "Entretien planifié" },
  { key: "INTERVIEWED", label: "Entretien passé" },
  { key: "ACCEPTED", label: "Décision" },
  { key: "ENROLLED", label: "Inscription" },
];

function Timeline({ status }: { status: string }) {
  const idx = STEPS.findIndex((s) => s.key === status);
  const current = status === "REJECTED" ? 4 : idx;
  return (
    <div className="timeline">
      {STEPS.map((s, i) => (
        <div key={s.key} className={`step ${i < current || status === "ENROLLED" ? "done" : i === current ? "current" : ""}`}>
          {i === 4 && status === "REJECTED" ? "Non retenu" : s.label}
        </div>
      ))}
    </div>
  );
}

function AuthForms({ onDone }: { onDone: (u: AuthUser) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [form, setForm] = useState({ full_name: "", email: "", password: "", phone: "" });
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const u = mode === "login" ? await login(form.email, form.password) : await register(form.full_name, form.email, form.password, form.phone);
      onDone(u);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erreur réseau");
    }
  };
  return (
    <div className="panel" style={{ maxWidth: 460, margin: "30px auto" }}>
      <h2>{mode === "login" ? "Connexion à l'espace candidat" : "Créer mon compte candidat"}</h2>
      <p className="muted">
        Si vous vous êtes préinscrit via le chat, vos identifiants (mot de passe provisoire) vous ont été envoyés par e-mail.
      </p>
      {error && <div className="alert">{error}</div>}
      <form onSubmit={submit}>
        {mode === "register" && (
          <>
            <label className="field">
              Nom et prénom
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </label>
            <label className="field">
              Téléphone
              <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </label>
          </>
        )}
        <label className="field">
          E-mail
          <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </label>
        <label className="field">
          Mot de passe
          <input type="password" required minLength={mode === "register" ? 8 : 1} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </label>
        <button className="btn" type="submit">
          {mode === "login" ? "Se connecter" : "Créer le compte"}
        </button>{" "}
        <button type="button" className="btn secondary" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Créer un compte" : "J'ai déjà un compte"}
        </button>
      </form>
    </div>
  );
}

function QcmRunner({ qcmId, onDone }: { qcmId: number; onDone: () => void }) {
  const [questions, setQuestions] = useState<QcmQuestion[]>([]);
  const [program, setProgram] = useState("");
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<QcmResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<{ program: string; status: string; questions: QcmQuestion[]; result?: QcmResult }>(`/me/qcm/${qcmId}`)
      .then((q) => {
        setQuestions(q.questions);
        setProgram(q.program);
        if (q.result) setResult(q.result);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Erreur"));
  }, [qcmId]);

  const submit = async () => {
    try {
      setResult(await apiRequest<QcmResult>(`/me/qcm/${qcmId}/submit`, json({ answers })));
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Erreur");
    }
  };

  if (error) return <div className="alert">{error}</div>;
  if (result)
    return (
      <div className="panel">
        <h3>Résultat du QCM — {program}</h3>
        <div className="grid-kpi">
          <div className="kpi">
            <div className="label">Score</div>
            <div className="value">{result.score}/100</div>
            <div className="sub">
              {result.correct}/{result.total} bonnes réponses · niveau {result.level}
            </div>
          </div>
        </div>
        {Object.entries(result.domain_scores).map(([d, s]) => (
          <div key={d} className="bar-row">
            <span>{d}</span>
            <div className="track">
              <div className="fill" style={{ width: `${s}%` }} />
            </div>
            <span>{s}%</span>
          </div>
        ))}
        <p className="muted">Ce QCM prépare votre entretien : il ne décide pas de votre admission. Étape suivante : réservez votre entretien ci-dessous.</p>
      </div>
    );
  const answered = Object.keys(answers).length;
  return (
    <div className="panel">
      <h3>QCM personnalisé — {program}</h3>
      <p className="muted">
        {questions.length} questions · connaissances du domaine, motivation et besoins d'accompagnement. Prenez votre temps.
      </p>
      {questions.map((q, i) => (
        <div key={q.id} className="qcm-question">
          <div style={{ fontWeight: 600, marginBottom: 4 }}>
            {i + 1}. {q.question}{" "}
            <span className="status">{q.type === "knowledge" ? q.skill : q.type === "motivation" ? "Motivation" : "Accompagnement"}</span>
          </div>
          {q.choices.map((c, ci) => (
            <label key={ci}>
              <input type="radio" name={q.id} checked={answers[q.id] === ci} onChange={() => setAnswers({ ...answers, [q.id]: ci })} />
              {c}
            </label>
          ))}
        </div>
      ))}
      <button className="btn gold" disabled={answered < questions.length} onClick={submit}>
        Valider mes réponses ({answered}/{questions.length})
      </button>
    </div>
  );
}

function Booking({ preregId, onBooked }: { preregId: number; onBooked: () => void }) {
  const [slots, setSlots] = useState<{ id: number; starts_at: string; location: string }[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    apiRequest<typeof slots>("/me/slots").then(setSlots).catch(() => setSlots([]));
  }, []);
  const book = async (slotId: number) => {
    try {
      await apiRequest("/me/appointments", json({ slot_id: slotId, pre_registration_id: preregId }));
      onBooked();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Erreur");
    }
  };
  return (
    <div>
      <h3>Réserver mon entretien</h3>
      {error && <div className="alert">{error}</div>}
      {!slots.length && <p className="muted">Aucun créneau disponible pour le moment : un conseiller vous contactera.</p>}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
        {slots.slice(0, 10).map((s) => (
          <button key={s.id} className="btn secondary small" onClick={() => book(s.id)}>
            {fmtDate(s.starts_at)}
          </button>
        ))}
      </div>
    </div>
  );
}

export function CandidateSpace() {
  const [user, setUser] = useState<AuthUser | null>(auth.user());
  const [dossier, setDossier] = useState<Dossier | null>(null);
  const [notifs, setNotifs] = useState<Notif[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [openQcm, setOpenQcm] = useState<number | null>(null);
  const [newPrereg, setNewPrereg] = useState({ program_id: 0, consent: false });
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    apiRequest<Dossier>("/me/dossier").then(setDossier).catch(() => setDossier(null));
    apiRequest<Notif[]>("/me/notifications").then(setNotifs).catch(() => setNotifs([]));
  }, []);

  useEffect(() => {
    if (auth.token() && !user) refreshMe().then(setUser);
    const onAuth = () => setUser(auth.user());
    window.addEventListener("sc-auth", onAuth);
    return () => window.removeEventListener("sc-auth", onAuth);
  }, [user]);

  useEffect(() => {
    if (auth.token()) {
      refreshMe().then((u) => u && setUser(u));
      load();
      apiRequest<Program[]>("/catalog/programs").then(setPrograms).catch(() => setPrograms([]));
    }
  }, [user?.id, load]);

  const createPrereg = async () => {
    try {
      await apiRequest("/me/pre-registrations", json(newPrereg));
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Erreur");
    }
  };

  return (
    <div className="app-shell">
      <header className="app-topbar">
        <a className="brand" href="#/">
          ← SmartCampus AI · Espace candidat
        </a>
        {user && (
          <span>
            {user.full_name}{" "}
            <button
              className="link"
              onClick={() => {
                auth.clear();
                setUser(null);
                setDossier(null);
              }}
            >
              · Déconnexion
            </button>
          </span>
        )}
      </header>
      <main className="app-main">
        {!user || !auth.token() ? (
          <AuthForms onDone={setUser} />
        ) : (
          <>
            {error && <div className="alert">{error}</div>}
            {dossier?.pre_registrations.map((pr) => (
              <div className="panel" key={pr.id}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
                  <h2>
                    Dossier n°{pr.id} — {pr.program.title}
                  </h2>
                  <span className={`status ${pr.status}`}>{pr.status}</span>
                </div>
                <Timeline status={pr.status} />
                <div className="grid-2" style={{ marginTop: 14 }}>
                  <div>
                    <h3>QCM ciblé</h3>
                    {pr.qcm?.status === "SUBMITTED" ? (
                      <p>
                        ✅ Passé — score <strong>{pr.qcm.score}/100</strong>{" "}
                        <button className="btn secondary small" onClick={() => setOpenQcm(pr.qcm!.id)}>
                          Détail
                        </button>
                      </p>
                    ) : pr.qcm ? (
                      <button className="btn gold" onClick={() => setOpenQcm(pr.qcm!.id)}>
                        Passer mon QCM ({pr.qcm.n_questions} questions)
                      </button>
                    ) : (
                      <p className="muted">Non disponible.</p>
                    )}
                  </div>
                  <div>
                    {pr.appointment ? (
                      <>
                        <h3>Entretien</h3>
                        <p>
                          📅 {fmtDate(pr.appointment.starts_at)}
                          <br />
                          {pr.appointment.location} · <span className={`status ${pr.appointment.status}`}>{pr.appointment.status}</span>
                        </p>
                        <p className="muted">Munissez-vous des copies de vos diplômes et relevés de notes.</p>
                      </>
                    ) : pr.status === "QCM_DONE" ? (
                      <Booking preregId={pr.id} onBooked={load} />
                    ) : (
                      <>
                        <h3>Entretien</h3>
                        <p className="muted">Disponible après le QCM.</p>
                      </>
                    )}
                  </div>
                </div>
                {openQcm && openQcm === pr.qcm?.id && (
                  <QcmRunner
                    qcmId={openQcm}
                    onDone={() => {
                      load();
                    }}
                  />
                )}
              </div>
            ))}
            {dossier && dossier.pre_registrations.length === 0 && (
              <div className="panel">
                <h2>Nouvelle préinscription</h2>
                <p className="muted">Vous hésitez ? Le chat SmartCampus AI (en bas à droite de l'accueil) vous propose un parcours adapté.</p>
                <label className="field">
                  Formation
                  <select value={newPrereg.program_id} onChange={(e) => setNewPrereg({ ...newPrereg, program_id: Number(e.target.value) })}>
                    <option value={0}>— Choisir —</option>
                    {programs.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title} ({p.cycle})
                      </option>
                    ))}
                  </select>
                </label>
                <label style={{ display: "flex", gap: 8, fontSize: 13.5, margin: "8px 0 12px" }}>
                  <input type="checkbox" checked={newPrereg.consent} onChange={(e) => setNewPrereg({ ...newPrereg, consent: e.target.checked })} />
                  J'accepte que l'IIT/ISB traite mes données pour ma candidature et me recontacte.
                </label>
                <button className="btn" disabled={!newPrereg.program_id || !newPrereg.consent} onClick={createPrereg}>
                  Envoyer ma préinscription
                </button>
              </div>
            )}
            <div className="panel">
              <h2>Mes notifications</h2>
              {!notifs.length && <p className="muted">Aucune notification.</p>}
              {notifs.map((n) => (
                <details key={n.id} style={{ marginBottom: 8 }}>
                  <summary>
                    <span className={`status ${n.kind}`}>{n.kind}</span> {n.subject} <span className="muted">· {fmtDate(n.created_at)}</span>
                  </summary>
                  <pre className="mail">{n.body}</pre>
                </details>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}
