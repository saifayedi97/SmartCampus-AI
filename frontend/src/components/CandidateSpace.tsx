import { useCallback, useEffect, useState } from "react";
import { ApiError, AuthUser, apiRequest, auth, fmtDate, json, login, refreshMe, register } from "../services/api";
import { AuthLayout, CYCLE_LABEL, Icon, Logo, Program, StatusBadge, initials, openChat } from "./ui";
import { SmartCampusWidget } from "./SmartCampusWidget";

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
  const idx = STEPS.findIndex((st) => st.key === status);
  const current = status === "REJECTED" ? 4 : idx;
  return (
    <div className="timeline">
      {STEPS.map((st, i) => {
        const cls =
          i === 4 && status === "REJECTED" ? "rejected" : i < current || status === "ENROLLED" ? "done" : i === current ? "current" : "";
        return (
          <div key={st.key} className={`step ${cls}`} data-n={i + 1}>
            {i === 4 && status === "REJECTED" ? "Non retenu" : st.label}
          </div>
        );
      })}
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
    <AuthLayout
      title="Suivez votre candidature, étape par étape."
      subtitle="Votre espace réunit votre dossier, votre QCM personnalisé, la réservation de votre entretien et les messages de l'équipe d'admission."
      points={["QCM ciblé avant l'entretien", "Réservation d'entretien en ligne", "Notifications et décisions au même endroit"]}
    >
      <h1>{mode === "login" ? "Connexion" : "Créer mon compte"}</h1>
      <p className="sub">
        {mode === "login"
          ? "Préinscrit via le chat ? Vos identifiants provisoires vous ont été envoyés par e-mail."
          : "Créez votre compte pour déposer une préinscription."}
      </p>
      {error && (
        <div className="alert">
          <Icon name="alert" /> {error}
        </div>
      )}
      <form onSubmit={submit}>
        {mode === "register" && (
          <>
            <label className="field">
              Nom et prénom
              <input required autoComplete="name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </label>
            <label className="field">
              Téléphone
              <input autoComplete="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </label>
          </>
        )}
        <label className="field">
          E-mail
          <input type="email" required autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </label>
        <label className="field">
          Mot de passe
          <input
            type="password"
            required
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={mode === "register" ? 8 : 1}
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
        </label>
        <button className="btn" type="submit">
          {mode === "login" ? "Se connecter" : "Créer le compte"}
        </button>
      </form>
      <div className="switch">
        {mode === "login" ? "Pas encore de compte ? " : "Déjà un compte ? "}
        <button type="button" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Créer un compte" : "Se connecter"}
        </button>
      </div>
      <div className="demo-hint">
        Démo candidat : <b>candidat.demo@smartcampus.tn</b> / <b>Demo123!</b>
        <br />
        Démo staff : <b>admin@smartcampus.tn</b> / <b>Admin123!</b>
      </div>
    </AuthLayout>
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

  if (error)
    return (
      <div className="alert" style={{ marginTop: 18 }}>
        <Icon name="alert" /> {error}
      </div>
    );
  if (result)
    return (
      <div className="panel" style={{ marginTop: 18, marginBottom: 0, background: "var(--bg)", boxShadow: "none" }}>
        <div className="panel-head">
          <h3>Résultat du QCM — {program}</h3>
        </div>
        <div style={{ display: "flex", gap: 28, flexWrap: "wrap", alignItems: "center", marginBottom: 18 }}>
          <div className="score-big">
            {result.score}
            <small>/100</small>
          </div>
          <div className="muted">
            {result.correct} bonnes réponses sur {result.total}
            <br />
            Niveau : <b style={{ color: "var(--ink-900)" }}>{result.level}</b>
          </div>
        </div>
        {Object.entries(result.domain_scores).map(([d, sc]) => (
          <div key={d} className="bar-row">
            <span style={{ textTransform: "capitalize" }}>{d}</span>
            <div className="track">
              <div className="fill" style={{ width: `${sc}%` }} />
            </div>
            <span>{sc}%</span>
          </div>
        ))}
        <div className="notice" style={{ marginTop: 14, marginBottom: 0 }}>
          <Icon name="checkCircle" /> Ce QCM prépare votre entretien : il ne décide pas de votre admission.
        </div>
      </div>
    );
  const answered = Object.keys(answers).length;
  return (
    <div className="panel" style={{ marginTop: 18, marginBottom: 0, background: "var(--bg)", boxShadow: "none" }}>
      <div className="panel-head">
        <h3>QCM personnalisé — {program}</h3>
        <span className="muted">
          {answered}/{questions.length} réponses
        </span>
      </div>
      <p className="muted" style={{ marginTop: -6 }}>
        Connaissances du domaine, motivation et besoins d'accompagnement. Il n'y a pas de piège : répondez sincèrement.
      </p>
      <div className="progress">
        <div style={{ width: `${questions.length ? (100 * answered) / questions.length : 0}%` }} />
      </div>
      {questions.map((q, i) => (
        <div key={q.id} className="qcm-question">
          <div className="q">
            <span>
              {i + 1}. {q.question}
            </span>
            <span className="badge plain">{q.type === "knowledge" ? q.skill : q.type === "motivation" ? "Motivation" : "Accompagnement"}</span>
          </div>
          {q.choices.map((c, ci) => (
            <label key={ci} className={answers[q.id] === ci ? "checked" : ""}>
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
      {error && (
        <div className="alert">
          <Icon name="alert" /> {error}
        </div>
      )}
      {!slots.length && <p>Aucun créneau disponible pour le moment : un conseiller vous contactera.</p>}
      {slots.length > 0 && <p>Choisissez un créneau : vous recevrez une invitation par e-mail.</p>}
      <div className="slots">
        {slots.slice(0, 10).map((sl) => (
          <button key={sl.id} onClick={() => book(sl.id)}>
            {fmtDate(sl.starts_at)}
          </button>
        ))}
      </div>
    </div>
  );
}

function PasswordPanel({ viaLink, onDone }: { viaLink: boolean; onDone: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/auth/password", json({ current_password: viaLink ? null : current, new_password: next }));
      setMsg({ ok: true, text: "Mot de passe enregistré : vous pourrez vous connecter avec votre e-mail et ce mot de passe." });
      setCurrent("");
      setNext("");
      onDone();
    } catch (err) {
      setMsg({ ok: false, text: err instanceof ApiError ? err.message : "Erreur" });
    }
  };
  return (
    <form onSubmit={submit}>
      {msg && <div className={msg.ok ? "success-box" : "alert"}>{msg.text}</div>}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "flex-end" }}>
        {!viaLink && (
          <label className="field" style={{ flex: "1 1 220px", marginBottom: 0 }}>
            Mot de passe actuel
            <input id="pw-current" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
          </label>
        )}
        <label className="field" style={{ flex: "1 1 220px", marginBottom: 0 }}>
          Nouveau mot de passe (8 caractères minimum)
          <input id="pw-new" type="password" autoComplete="new-password" minLength={8} required value={next} onChange={(e) => setNext(e.target.value)} />
        </label>
        <button className="btn" type="submit">
          Enregistrer
        </button>
      </div>
    </form>
  );
}

/** "#/espace?cle=…" (button in the chat, link in the confirmation e-mail) signs the candidate in. */
function useLoginLink(onUser: (u: AuthUser) => void) {
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const consume = () => {
      const query = window.location.hash.split("?")[1] ?? "";
      const token = new URLSearchParams(query).get("cle");
      if (!token) return;
      apiRequest<{ access_token: string; user: AuthUser }>("/auth/link", json({ token }))
        .then((res) => {
          window.history.replaceState(null, "", "#/espace");
          auth.save(res.access_token, res.user);
          sessionStorage.setItem("sc_via_link", "1");
          setError(null);
          onUser(res.user);
        })
        .catch((e) => {
          window.history.replaceState(null, "", "#/login");
          setError(e instanceof ApiError ? e.message : "Lien de connexion invalide.");
        });
    };
    consume();
    window.addEventListener("hashchange", consume);
    return () => window.removeEventListener("hashchange", consume);
  }, [onUser]);
  return error;
}

export function CandidateSpace() {
  const [user, setUser] = useState<AuthUser | null>(auth.user());
  const [dossier, setDossier] = useState<Dossier | null>(null);
  const [notifs, setNotifs] = useState<Notif[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [openQcm, setOpenQcm] = useState<number | null>(null);
  const [newPrereg, setNewPrereg] = useState({ program_id: 0, consent: false });
  const [error, setError] = useState<string | null>(null);
  const [viaLink, setViaLink] = useState(() => sessionStorage.getItem("sc_via_link") === "1");
  const linkError = useLoginLink(
    useCallback((u: AuthUser) => {
      setUser(u);
      setViaLink(true);
    }, [])
  );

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
    if (auth.token() && user?.role === "CANDIDATE") {
      refreshMe().then((u) => u && setUser(u));
      load();
      apiRequest<Program[]>("/catalog/programs").then(setPrograms).catch(() => setPrograms([]));
    }
  }, [user?.id, user?.role, load]);

  const createPrereg = async () => {
    try {
      await apiRequest("/me/pre-registrations", json(newPrereg));
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Erreur");
    }
  };

  const handleAuth = (u: AuthUser) => {
    if (u.role !== "CANDIDATE") {
      window.location.hash = "#/staff";
      return;
    }
    sessionStorage.removeItem("sc_via_link");
    setViaLink(false);
    setUser(u);
    if (window.location.hash.startsWith("#/login") || window.location.pathname === "/login") {
      window.history.replaceState(null, "", "/#/espace");
      window.location.hash = "#/espace";
    }
  };

  useEffect(() => {
    if (user && auth.token() && user.role !== "CANDIDATE") {
      window.location.hash = "#/staff";
    } else if ((!user || !auth.token()) && window.location.hash.startsWith("#/espace") && !window.location.hash.includes("cle=")) {
      // (a login link "#/espace?cle=…" is being exchanged: no redirect to the login page)
      window.location.hash = "#/login";
    }
  }, [user]);

  if (!user || !auth.token())
    return (
      <>
        {linkError && (
          <div className="alert" style={{ position: "fixed", top: 16, left: "50%", transform: "translateX(-50%)", zIndex: 10, maxWidth: 520 }}>
            {linkError}
          </div>
        )}
        <AuthForms onDone={handleAuth} />
      </>
    );
  if (user.role !== "CANDIDATE") return null;

  const firstName = user.full_name.split(" ")[0];
  return (
    <div className="app-shell">
      <header className="app-topbar">
        <div className="inner">
          <Logo />
          <span className="space">Espace candidat</span>
          <div className="right">
            <span className="user-chip">
              <span className="initials">{initials(user.full_name)}</span>
              <span className="who">
                {user.full_name}
                <small>{user.email}</small>
              </span>
            </span>
            <button
              className="btn ghost small"
              onClick={() => {
                auth.clear();
                sessionStorage.removeItem("sc_via_link");
                setViaLink(false);
                setUser(null);
                setDossier(null);
                window.location.hash = "#/login";
              }}
            >
              <Icon name="logout" size={16} /> Déconnexion
            </button>
          </div>
        </div>
      </header>
      <main className="app-main" style={{ maxWidth: 1040 }}>
        <div className="page-head">
          <div>
            <h1>Bonjour {firstName}</h1>
            <p>Suivez votre candidature et les prochaines étapes.</p>
          </div>
          <button className="btn secondary" onClick={() => openChat()}>
            <Icon name="chat" size={16} /> Poser une question
          </button>
        </div>
        {error && (
          <div className="alert">
            <Icon name="alert" /> {error}
          </div>
        )}

        {dossier?.pre_registrations.map((pr) => (
          <section className="panel" key={pr.id}>
            <div className="dossier-head">
              <div>
                <div className="ref">
                  Dossier n°{pr.id} · {CYCLE_LABEL[pr.program.cycle] ?? pr.program.cycle}
                </div>
                <h2>{pr.program.title}</h2>
              </div>
              <StatusBadge code={pr.status} />
            </div>
            <Timeline status={pr.status} />
            <div className="action-cards">
              <div className="action-card">
                <div className="ac-head">
                  <span className="ico">
                    <Icon name="file" />
                  </span>
                  <h3>QCM ciblé</h3>
                </div>
                {pr.qcm?.status === "SUBMITTED" ? (
                  <>
                    <p>
                      Passé — score <b>{pr.qcm.score}/100</b>
                    </p>
                    <button className="btn secondary small" onClick={() => setOpenQcm(openQcm === pr.qcm!.id ? null : pr.qcm!.id)}>
                      {openQcm === pr.qcm.id ? "Masquer le détail" : "Voir le détail"}
                    </button>
                  </>
                ) : pr.qcm ? (
                  <>
                    <p>{pr.qcm.n_questions} questions adaptées à la formation, environ 10 minutes.</p>
                    <button className="btn gold small" onClick={() => setOpenQcm(pr.qcm!.id)}>
                      Commencer le QCM <Icon name="arrowRight" size={15} />
                    </button>
                  </>
                ) : (
                  <p className="muted">Non disponible.</p>
                )}
              </div>
              <div className="action-card">
                <div className="ac-head">
                  <span className="ico">
                    <Icon name="calendar" />
                  </span>
                  <h3>Entretien</h3>
                </div>
                {pr.appointment ? (
                  <>
                    <p>
                      <b>{fmtDate(pr.appointment.starts_at)}</b>
                      <br />
                      {pr.appointment.location}
                    </p>
                    <p className="muted" style={{ marginBottom: 0 }}>
                      Pensez à apporter les copies de vos diplômes et relevés de notes.
                    </p>
                  </>
                ) : pr.status === "QCM_DONE" ? (
                  <Booking preregId={pr.id} onBooked={load} />
                ) : (
                  <p className="muted" style={{ marginBottom: 0 }}>
                    La réservation s'ouvre après le QCM.
                  </p>
                )}
              </div>
            </div>
            {openQcm && openQcm === pr.qcm?.id && <QcmRunner qcmId={openQcm} onDone={load} />}
          </section>
        ))}

        {dossier && dossier.pre_registrations.length === 0 && (
          <section className="panel">
            <h2>Nouvelle préinscription</h2>
            <p className="muted" style={{ marginTop: -6, marginBottom: 18 }}>
              Vous hésitez ? L'assistant vous propose des parcours adaptés à votre profil.{" "}
              <button className="btn ghost small" style={{ padding: "2px 6px" }} onClick={() => openChat("Trouver mon orientation")}>
                Demander conseil
              </button>
            </p>
            <label className="field">
              Formation
              <select value={newPrereg.program_id} onChange={(e) => setNewPrereg({ ...newPrereg, program_id: Number(e.target.value) })}>
                <option value={0}>— Choisir une formation —</option>
                {programs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title} · {CYCLE_LABEL[p.cycle] ?? p.cycle}
                  </option>
                ))}
              </select>
            </label>
            <label className="check">
              <input type="checkbox" checked={newPrereg.consent} onChange={(e) => setNewPrereg({ ...newPrereg, consent: e.target.checked })} />
              J'accepte que l'IIT/ISB traite mes données pour ma candidature et me recontacte.
            </label>
            <button className="btn" disabled={!newPrereg.program_id || !newPrereg.consent} onClick={createPrereg}>
              Envoyer ma préinscription
            </button>
          </section>
        )}

        {viaLink && (
          <section className="panel" style={{ borderColor: "var(--blue)" }}>
            <h2>Choisissez votre mot de passe</h2>
            <p className="muted" style={{ marginTop: -6 }}>
              Vous êtes connecté grâce au lien de l'assistant. Choisissez un mot de passe pour revenir plus tard avec votre e-mail ({user.email}).
            </p>
            <PasswordPanel
              viaLink
              onDone={() => {
                sessionStorage.removeItem("sc_via_link");
                window.setTimeout(() => setViaLink(false), 2500);
              }}
            />
          </section>
        )}

        <section className="panel">
          <div className="panel-head">
            <h2>Mes notifications</h2>
            <span className="muted">{notifs.length} message(s)</span>
          </div>
          {!notifs.length && (
            <div className="empty">
              <div className="ico">
                <Icon name="mail" size={24} />
              </div>
              <h3>Aucune notification</h3>
              Les confirmations, invitations et décisions apparaîtront ici.
            </div>
          )}
          {notifs.map((n) => (
            <details key={n.id} className="notif">
              <summary>
                <StatusBadge code={n.kind} /> <b>{n.subject}</b> <span className="when">{fmtDate(n.created_at)}</span>
              </summary>
              <pre className="mail">{n.body}</pre>
            </details>
          ))}
        </section>
        {!viaLink && (
          <details className="panel" style={{ padding: "16px 24px" }}>
            <summary style={{ cursor: "pointer", fontWeight: 600 }}>Changer mon mot de passe</summary>
            <div style={{ marginTop: 16 }}>
              <PasswordPanel viaLink={false} onDone={() => undefined} />
            </div>
          </details>
        )}
      </main>
      <SmartCampusWidget teaser={false} />
    </div>
  );
}
