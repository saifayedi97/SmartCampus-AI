import { IitPageData, IIT_PAGES } from "../data/iitPages";
import { Program, Tuition } from "./IitReplica";

interface IitSubpageProps {
  page: IitPageData;
  programs: Program[];
  tuitions: Tuition[];
  onNavigate: (slug: string) => void;
}

const SLUG_TO_CYCLE: Record<string, string> = {
  prepa: "PREPA",
  "architecture-2": "ARCHITECTURE",
  licences: "LICENCE",
  mastere: "MASTER",
  "filieres-ingenieur": "INGENIEUR",
  "filieres-ingenieur/genie-informatique-2": "INGENIEUR",
  "genie-logiciel-systemes-intelligents": "LICENCE",
};

export function IitSubpage({ page, programs, tuitions, onNavigate }: IitSubpageProps) {
  const cycle = SLUG_TO_CYCLE[page.slug];
  const matchingPrograms = cycle
    ? programs.filter((p) => p.cycle === cycle)
    : page.slug === "formation" || page.slug.startsWith("test")
      ? programs
      : [];

  // Related sibling links from same top-level section
  const related = IIT_PAGES.filter(
    (p) => p.slug !== page.slug && (p.slug.startsWith(page.slug.split("/")[0]) || page.slug.startsWith(p.slug.split("/")[0]))
  ).slice(0, 6);

  return (
    <main style={{ paddingTop: 78 }}>
      {/* Page Hero Banner */}
      <section
        style={{
          background: "linear-gradient(135deg, var(--iit-blue) 0%, var(--iit-navy) 100%)",
          color: "#ffffff",
          padding: "56px 24px",
        }}
      >
        <div className="iit-container">
          <div style={{ fontSize: 13, color: "#cbd5e1", marginBottom: 10 }}>
            <button
              type="button"
              onClick={() => onNavigate("")}
              style={{ background: "none", border: "none", color: "#ffd700", cursor: "pointer", padding: 0, fontWeight: 600 }}
            >
              Accueil
            </button>{" "}
            &rsaquo; <span>{page.label}</span>
          </div>
          <h1 style={{ margin: 0, fontSize: "clamp(32px, 4.5vw, 48px)", fontWeight: 800 }}>
            {page.title}
          </h1>
        </div>
      </section>

      {/* Page Body */}
      <section className="iit-section">
        <div className="iit-container" style={{ display: "grid", gridTemplateColumns: "minmax(0, 2.2fr) minmax(260px, 1fr)", gap: 36, alignItems: "start" }}>
          <div>
            {page.images.length > 0 && (
              <img
                src={page.images[0]}
                alt={page.title}
                style={{ width: "100%", maxHeight: 380, objectFit: "cover", borderRadius: 6, marginBottom: 24 }}
              />
            )}

            {page.headings.map((h, idx) => (
              <h2 key={idx} style={{ color: "var(--iit-blue)", fontSize: 22, marginTop: idx === 0 ? 0 : 24 }}>
                {h}
              </h2>
            ))}

            {page.paragraphs.length === 0 ? (
              <p style={{ color: "var(--iit-muted)" }}>
                Consultez l&apos;assistant SmartCampus AI en bas à droite pour obtenir les détails complets sur {page.label}.
              </p>
            ) : (
              page.paragraphs.map((p, idx) => (
                <p key={idx} style={{ color: "var(--iit-text)", marginBottom: 14 }}>
                  {p}
                </p>
              ))
            )}

            {matchingPrograms.length > 0 && (
              <div style={{ marginTop: 32, padding: 24, background: "var(--iit-news-bg)", borderRadius: 6, border: "1px solid var(--iit-border)" }}>
                <h3 style={{ margin: "0 0 14px", color: "var(--iit-blue)" }}>
                  Parcours &amp; Tarifs Officiels (PostgreSQL)
                </h3>
                <div style={{ display: "grid", gap: 14 }}>
                  {matchingPrograms.map((p) => {
                    const fee = tuitions.find((t) => t.program_id === p.id);
                    return (
                      <div key={p.id} style={{ padding: 16, background: "#ffffff", borderRadius: 4, border: "1px solid #e2e8f0" }}>
                        <strong style={{ color: "var(--iit-blue)" }}>
                          {p.code} — {p.title}
                        </strong>
                        <p style={{ margin: "6px 0", fontSize: 14 }}>{p.description}</p>
                        <div style={{ fontSize: 13, color: "var(--iit-muted)" }}>
                          Cycle : {p.cycle} — Durée : {p.duration_years} ans — Conditions : {p.admission_requirements}
                          {fee && ` — Tarif ${fee.academic_year} : ${fee.amount_tnd} TND (${fee.payment_terms})`}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Sidebar */}
          <aside style={{ background: "var(--iit-news-bg)", padding: 22, borderRadius: 6, border: "1px solid var(--iit-border)" }}>
            <h3 style={{ margin: "0 0 12px", fontSize: 18, color: "var(--iit-blue)" }}>Navigation</h3>
            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 8 }}>
              <li>
                <button
                  type="button"
                  onClick={() => onNavigate("")}
                  style={{ background: "none", border: "none", color: "var(--iit-blue)", cursor: "pointer", padding: 0, fontWeight: 600 }}
                >
                  ← Retour à l&apos;accueil
                </button>
              </li>
              {related.map((r) => (
                <li key={r.slug}>
                  <button
                    type="button"
                    onClick={() => onNavigate(r.slug)}
                    style={{ background: "none", border: "none", color: "var(--iit-text)", cursor: "pointer", padding: 0, textAlign: "left" }}
                  >
                    {r.label}
                  </button>
                </li>
              ))}
            </ul>
            <hr style={{ margin: "18px 0", border: "none", borderTop: "1px solid var(--iit-border)" }} />
            <a
              href={page.url}
              target="_blank"
              rel="noreferrer"
              style={{ fontSize: 13, color: "var(--iit-muted)", textDecoration: "underline" }}
            >
              Voir la page originale sur iit.tn ↗
            </a>
          </aside>
        </div>
      </section>
    </main>
  );
}
