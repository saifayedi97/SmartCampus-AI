import { useMemo, useState } from "react";
import { CYCLE_LABEL, Icon, IconName, Logo, Program, Tuition, institutionOf, openChat } from "./ui";

const STEPS: { icon: IconName; title: string; text: string }[] = [
  { icon: "chat", title: "Discutez librement", text: "Écrivez ou parlez en français, en tounsi ou en arabizi. L'assistant comprend votre profil au fil de la conversation." },
  { icon: "target", title: "Recevez 2 à 3 pistes", text: "Des formations classées et justifiées selon vos intérêts, votre bac et vos objectifs. Vous gardez le dernier mot." },
  { icon: "file", title: "Préinscription + QCM", text: "Préinscrivez-vous dans la conversation, puis passez un QCM ciblé qui prépare votre entretien." },
  { icon: "calendar", title: "Entretien & suivi", text: "Réservez votre entretien en ligne. Confirmations, rappels et décision vous arrivent par e-mail." },
];

const FEATURES: { icon: IconName; title: string; text: string; langs?: string[] }[] = [
  { icon: "globe", title: "Votre langue, votre façon d'écrire", text: "Détection automatique de la langue et du mélange de langues, à l'écrit comme à l'oral.", langs: ["Français", "Tounsi", "Arabizi", "العربية", "English"] },
  { icon: "book", title: "Réponses sourcées", text: "Frais, conditions d'accès, débouchés : les réponses viennent des documents officiels, avec leurs sources." },
  { icon: "shield", title: "L'humain décide", text: "L'IA oriente et prépare ; les recommandations et les admissions sont validées par les responsables." },
  { icon: "mic", title: "Messages vocaux", text: "Parlez plutôt qu'écrire : votre message vocal est transcrit puis traité comme un texte." },
  { icon: "cap", title: "Un modèle adapté au tunisien", text: "Un modèle open-source fine-tuné sur le dialecte tunisien et l'arabizi, hébergé localement." },
  { icon: "clock", title: "Disponible 24h/24", text: "Posez vos questions quand vous voulez ; un conseiller reprend la main si besoin." },
];

const FILTERS: { key: string; label: string; match: (p: Program) => boolean }[] = [
  { key: "all", label: "Toutes", match: () => true },
  { key: "PREPA", label: "Prépa", match: (p) => p.cycle === "PREPA" },
  { key: "LICENCE", label: "Licences", match: (p) => p.cycle === "LICENCE" || p.cycle === "ISB" },
  { key: "INGENIEUR", label: "Ingénieur", match: (p) => p.cycle === "INGENIEUR" || p.cycle === "ARCHITECTURE" },
  { key: "MASTER", label: "Masters", match: (p) => p.cycle === "MASTER" || p.cycle === "ISB_MASTER" },
  { key: "ISB", label: "ISB", match: (p) => institutionOf(p) === "ISB" },
];

const fmtTnd = (n: number) => `${Math.round(n).toLocaleString("fr-FR")} DT`;

export function Landing({ programs, tuitions }: { programs: Program[]; tuitions: Tuition[] }) {
  const [filter, setFilter] = useState("all");
  const fees = useMemo(() => new Map(tuitions.map((t) => [t.program_id, t])), [tuitions]);
  const shown = programs.filter(FILTERS.find((f) => f.key === filter)!.match);

  return (
    <>
      <header className="site-nav">
        <div className="inner">
          <Logo />
          <nav aria-label="Navigation principale">
            <a href="#how">Comment ça marche</a>
            <a href="#formations">Formations</a>
            <a href="#features">L'assistant</a>
          </nav>
          <div className="actions">
            <a className="btn ghost small hide-sm" href="#/staff">
              Espace staff
            </a>
            <a className="btn secondary small" href="#/espace">
              Espace candidat
            </a>
          </div>
        </div>
      </header>

      <section className="hero">
        <div className="container">
          <div>
            <span className="pill">
              <span className="dot" /> Admissions 2026–2027 · IIT &amp; ISB Sfax
            </span>
            <h1>
              Trouvez la formation <em>qui vous ressemble</em>.
            </h1>
            <p className="lead">
              Un conseiller d'orientation intelligent qui parle français, tounsi et arabizi. Il comprend votre profil, compare les parcours
              et vous accompagne jusqu'à l'entretien.
            </p>
            <div className="cta">
              <button className="btn gold large" onClick={() => openChat()}>
                <Icon name="chat" /> Parler à l'assistant
              </button>
              <a className="btn light large" href="#formations">
                Voir les formations
              </a>
            </div>
            <div className="trust">
              <span>
                <Icon name="check" /> Recommandations justifiées
              </span>
              <span>
                <Icon name="check" /> Sources officielles
              </span>
              <span>
                <Icon name="check" /> Décision finale humaine
              </span>
            </div>
          </div>

          <div className="hero-chat" aria-hidden="true">
            <div className="hc-head">
              <span className="avatar sm">
                <Icon name="bot" size={17} />
              </span>
              <div>
                <strong>SmartCampus AI</strong>
                <span className="online">En ligne</span>
              </div>
            </div>
            <div className="hc-body">
              <div className="hc-msg user">aslema, 3andi bac math w n7eb l'informatique ama mhayer bin prepa w licence</div>
              <div className="hc-msg bot">Behi ! T7eb 7aja pratique (projets) walla théorique w intensive akther ?</div>
              <div className="hc-msg user">pratique, nheb nwalli ingénieur logiciel</div>
              <div className="hc-reco">
                <b>
                  Licence Génie Logiciel <span style={{ color: "var(--blue-700)" }}>94 %</span>
                </b>
                <div className="meter">
                  <i style={{ width: "94%" }} />
                </div>
                <span style={{ color: "var(--success)", fontSize: 12.5 }}>✓ Correspond à vos intérêts · ✓ Bac math admis</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <div className="container stats">
        <div className="grid">
          <div className="stat">
            <b>{programs.length || "—"}</b>
            <span>formations référencées</span>
          </div>
          <div className="stat">
            <b>2</b>
            <span>établissements : IIT &amp; ISB</span>
          </div>
          <div className="stat">
            <b>5</b>
            <span>langues comprises</span>
          </div>
          <div className="stat">
            <b>24/7</b>
            <span>assistant disponible</span>
          </div>
        </div>
      </div>

      <section className="section" id="how">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Comment ça marche</span>
            <h2>De la première question à l'inscription, un seul fil.</h2>
            <p>L'assistant orchestre chaque étape et passe la main à l'équipe d'admission quand une décision humaine est nécessaire.</p>
          </div>
          <div className="steps">
            {STEPS.map((s, i) => (
              <div key={s.title} className="step-card">
                <span className="num">0{i + 1}</span>
                <div className="ico">
                  <Icon name={s.icon} size={22} />
                </div>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section alt" id="formations">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Formations</span>
            <h2>Explorez les parcours IIT et ISB</h2>
            <p>Frais et conditions issus du catalogue officiel. Une question sur une formation ? Demandez directement à l'assistant.</p>
          </div>
          <div className="filters" role="tablist">
            {FILTERS.map((f) => (
              <button key={f.key} role="tab" aria-selected={filter === f.key} className={filter === f.key ? "active" : ""} onClick={() => setFilter(f.key)}>
                {f.label}
                <span className="count">{programs.filter(f.match).length}</span>
              </button>
            ))}
          </div>
          {!programs.length && <p className="muted">Catalogue indisponible pour le moment.</p>}
          <div className="programs">
            {shown.map((p) => {
              const inst = institutionOf(p);
              const fee = fees.get(p.id);
              return (
                <article key={p.id} className="program-card">
                  <div className="top">
                    <span className={`badge ${inst.toLowerCase()}`}>{inst}</span>
                    <span className="badge plain">{CYCLE_LABEL[p.cycle] ?? p.cycle}</span>
                  </div>
                  <h3>{p.title}</h3>
                  <p>{p.description}</p>
                  {inst === "ISB" && <span className="demo">Données ISB de démonstration</span>}
                  <div className="meta">
                    <span>
                      <Icon name="clock" size={15} /> <b>{p.duration_years} ans</b>
                    </span>
                    {fee && (
                      <span>
                        <Icon name="money" size={15} /> <b>{fmtTnd(fee.amount_tnd)}</b>/an
                      </span>
                    )}
                  </div>
                  <div className="actions">
                    <button className="btn secondary small" onClick={() => openChat(`Parle-moi de la formation « ${p.title} »`)}>
                      <Icon name="chat" size={15} /> Demander à l'assistant
                    </button>
                    {p.source_url && (
                      <a className="btn ghost small" href={p.source_url} target="_blank" rel="noreferrer">
                        Fiche officielle
                      </a>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </section>

      <section className="section" id="features">
        <div className="container">
          <div className="section-head center">
            <span className="eyebrow">L'assistant</span>
            <h2>Pensé pour les futurs étudiants tunisiens</h2>
            <p>Une IA générative encadrée : elle explique, compare et prépare, sans jamais décider à votre place.</p>
          </div>
          <div className="features">
            {FEATURES.map((f) => (
              <div key={f.title} className="feature">
                <div className="ico">
                  <Icon name={f.icon} size={20} />
                </div>
                <h3>{f.title}</h3>
                <p>{f.text}</p>
                {f.langs && (
                  <div className="langs">
                    {f.langs.map((l) => (
                      <span key={l}>{l}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section" style={{ paddingTop: 0 }}>
        <div className="container">
          <div className="cta-band">
            <div style={{ position: "relative", zIndex: 1 }}>
              <h2>Vous hésitez encore ? Parlons-en.</h2>
              <p>Dites simplement « aslema » : l'assistant vous pose les bonnes questions et vous propose des parcours adaptés en quelques minutes.</p>
            </div>
            <div className="cta">
              <button className="btn gold large" onClick={() => openChat("aslema")}>
                Commencer la conversation <Icon name="arrowRight" />
              </button>
              <a className="btn light large" href="#/espace">
                Mon espace candidat
              </a>
            </div>
          </div>
        </div>
      </section>

      <footer className="site-footer">
        <div className="container">
          <div className="cols">
            <div>
              <Logo light />
              <p style={{ marginTop: 16, maxWidth: 380, lineHeight: 1.6 }}>
                Plateforme agentique d'orientation universitaire pour l'IIT et l'ISB (Sfax). Projet académique d'IA générative, 2026–2027.
              </p>
            </div>
            <div>
              <h4>Espaces</h4>
              <a href="#/espace">Espace candidat</a>
              <a href="#/staff">Espace staff</a>
              <a href="#formations">Formations</a>
            </div>
            <div>
              <h4>Bon à savoir</h4>
              <a href="#how">Comment ça marche</a>
              <a href="#features">Langues prises en charge</a>
              <button className="btn ghost small" style={{ color: "rgba(255,255,255,.7)", padding: 0 }} onClick={() => openChat()}>
                Ouvrir l'assistant
              </button>
            </div>
          </div>
          <div className="legal">
            <span>Les décisions d'admission sont prises par les commissions de l'IIT et de l'ISB, jamais par l'IA.</span>
            <span>Données ISB : démonstration.</span>
          </div>
        </div>
      </footer>
    </>
  );
}
