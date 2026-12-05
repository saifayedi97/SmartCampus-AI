import type { ReactNode } from "react";

// ---------------------------------------------------------------------------
// Catalogue types (public API)
export interface Program {
  id: number;
  institution_id: number;
  code: string;
  title: string;
  cycle: string;
  duration_years: number;
  description: string;
  admission_requirements: string;
  career_outcomes?: string;
  tags_json?: string[];
  source_url?: string | null;
}

export interface Tuition {
  id: number;
  program_id: number;
  academic_year: string;
  amount_tnd: number;
  payment_terms: string;
}

export const institutionOf = (p: Pick<Program, "code">) => (p.code.startsWith("ISB") ? "ISB" : "IIT");

export const CYCLE_LABEL: Record<string, string> = {
  PREPA: "Cycle préparatoire",
  LICENCE: "Licence",
  INGENIEUR: "Cycle ingénieur",
  MASTER: "Master",
  ARCHITECTURE: "Architecture",
  ISB: "Licence (ISB)",
  ISB_MASTER: "Master (ISB)",
};

// ---------------------------------------------------------------------------
// Opening the assistant from anywhere in the app
export const OPEN_CHAT_EVENT = "sc-open-chat";
export function openChat(message?: string) {
  window.dispatchEvent(new CustomEvent(OPEN_CHAT_EVENT, { detail: { message } }));
}

// ---------------------------------------------------------------------------
// Icons (inline SVG, stroke = currentColor)
const PATHS = {
  chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z",
  spark: "M12 3v4M12 17v4M3 12h4M17 12h4M6.3 6.3l2.8 2.8M14.9 14.9l2.8 2.8M6.3 17.7l2.8-2.8M14.9 9.1l2.8-2.8",
  target: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10ZM12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z",
  file: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5ZM14 3v5h5M9 13h6M9 17h4",
  calendar: "M8 3v3M16 3v3M4 9h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z",
  check: "M5 12.5l4.2 4.2L19 7",
  checkCircle: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM8 12.5l2.7 2.7L16 9.8",
  alert: "M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z",
  mic: "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM19 11a7 7 0 0 1-14 0M12 18v3",
  send: "M5 12h14M13 5l7 7-7 7",
  stop: "M7 7h10v10H7z",
  close: "M6 6l12 12M18 6 6 18",
  expand: "M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7",
  shrink: "M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7",
  refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7",
  volume: "M11 5 6 9H3v6h3l5 4V5ZM15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13",
  volumeOff: "M11 5 6 9H3v6h3l5 4V5ZM22 9l-6 6M16 9l6 6",
  link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1",
  arrowLeft: "M19 12H5M11 18l-6-6 6-6",
  arrowRight: "M5 12h14M13 6l6 6-6 6",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21a8 8 0 0 1 16 0",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM2 21a7 7 0 0 1 14 0M16 3.1a4 4 0 0 1 0 7.8M22 21a7 7 0 0 0-4-6.3",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  hand: "M18 11V6a2 2 0 0 0-4 0M14 10V4a2 2 0 0 0-4 0v2M10 10.5V6a2 2 0 0 0-4 0v8a8 8 0 0 0 16 0v-3a2 2 0 0 0-4 0",
  book: "M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5v14ZM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z",
  logout: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
  globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18",
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  money: "M3 6h18v12H3zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM6 9v.01M18 15v.01",
  mail: "M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1ZM3 7l9 6 9-6",
  cap: "M22 9 12 4 2 9l10 5 10-5ZM6 11v5c3 2 9 2 12 0v-5M22 9v6",
  bot: "M12 3v3M8 21h8M5 8h14a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2ZM9 13h.01M15 13h.01",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18, stroke = 2 }: { name: IconName; size?: number; stroke?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}

// ---------------------------------------------------------------------------
export function Logo({ subtitle, light = false }: { subtitle?: string; light?: boolean }) {
  return (
    <a className="brand" href="#/" style={light ? { color: "#fff" } : undefined}>
      <span className="brand-mark">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M22 9 12 4 2 9l10 5 10-5Z" fill="#fff" />
          <path d="M6 11.2v4.6c3 2 9 2 12 0v-4.6L12 14l-6-2.8Z" fill="#fff" opacity=".7" />
          <circle cx="19.5" cy="4.5" r="2.5" fill="#f2b01e" />
        </svg>
      </span>
      <span>
        SmartCampus <span className="brand-ai">AI</span>
        {subtitle && <small style={light ? { color: "rgba(255,255,255,.7)" } : undefined}>{subtitle}</small>}
      </span>
    </a>
  );
}

// ---------------------------------------------------------------------------
// Human-readable statuses (the API speaks in codes)
const STATUS: Record<string, [string, "warning" | "info" | "success" | "danger" | "neutral"]> = {
  SUBMITTED: ["Préinscrit", "warning"],
  QCM_DONE: ["QCM passé", "info"],
  INTERVIEW_SCHEDULED: ["Entretien planifié", "info"],
  INTERVIEWED: ["Entretien passé", "info"],
  ACCEPTED: ["Admis", "success"],
  REJECTED: ["Non retenu", "danger"],
  ENROLLED: ["Inscrit", "success"],
  ABANDONED: ["Abandon", "danger"],
  PROPOSED: ["À valider", "warning"],
  CONFIRMED: ["Validée", "success"],
  ADJUSTED: ["Ajustée", "info"],
  OPEN: ["Ouverte", "warning"],
  DONE: ["Traitée", "success"],
  RESOLVED: ["Résolue", "success"],
  PENDING: ["À venir", "warning"],
  BOOKED: ["Réservé", "info"],
  CANCELLED: ["Annulé", "danger"],
  NEEDS_INFO: ["Infos à compléter", "warning"],
  IN_PROGRESS: ["En cours", "info"],
  DRAFT: ["Brouillon", "neutral"],
  PROCESSING: ["En traitement", "info"],
  PASSED: ["Favorable", "success"],
  FAILED: ["Défavorable", "danger"],
  SENT: ["Envoyé", "success"],
  OUTBOX: ["En attente d'envoi", "warning"],
  PUBLISHED: ["Publié", "success"],
  ARCHIVED: ["Archivé", "danger"],
  INDEXED: ["Indexé", "success"],
  CONFIRMATION: ["Confirmation", "info"],
  REMINDER: ["Relance", "warning"],
  INVITATION: ["Invitation", "info"],
  DECISION: ["Décision", "success"],
  ESCALATION: ["Demande de conseiller", "warning"],
  QUESTION_UNANSWERED: ["Question sans réponse", "warning"],
  INACTIVE_CANDIDATE: ["Candidat inactif", "danger"],
  VALIDATE_RECOMMENDATION: ["Recommandation à valider", "info"],
};

export function statusLabel(code: string | null | undefined): string {
  if (!code) return "—";
  return STATUS[code]?.[0] ?? code.charAt(0) + code.slice(1).toLowerCase().replace(/_/g, " ");
}

export function StatusBadge({ code, label }: { code: string | null | undefined; label?: string }) {
  const tone = (code && STATUS[code]?.[1]) || "neutral";
  return <span className={`status tone-${tone}`}>{label ?? statusLabel(code)}</span>;
}

export function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join("");
}

// ---------------------------------------------------------------------------
// Two-column authentication layout shared by the candidate and staff spaces
export function AuthLayout({ title, subtitle, points, children }: { title: string; subtitle: string; points: string[]; children: ReactNode }) {
  return (
    <div className="auth-wrap">
      <aside className="auth-side">
        <Logo light />
        <div style={{ position: "relative", zIndex: 1 }}>
          <h2>{title}</h2>
          <p>{subtitle}</p>
          <ul>
            {points.map((p) => (
              <li key={p}>
                <Icon name="checkCircle" size={20} />
                {p}
              </li>
            ))}
          </ul>
        </div>
        <div style={{ fontSize: 13, color: "rgba(255,255,255,.6)", position: "relative", zIndex: 1 }}>
          IIT &amp; ISB · Sfax · Admissions 2026–2027
        </div>
      </aside>
      <div className="auth-form">
        <div className="box">
          <a className="back" href="#/">
            <Icon name="arrowLeft" size={16} /> Retour à l'accueil
          </a>
          {children}
        </div>
      </div>
    </div>
  );
}
