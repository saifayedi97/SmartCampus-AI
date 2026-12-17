import { MouseEvent, useEffect, useState } from "react";
import { auth } from "../services/api";

export interface Program {
  id: number;
  code: string;
  title: string;
  cycle: string;
  duration_years: number;
  description: string;
  admission_requirements: string;
}

export interface Tuition {
  id: number;
  program_id: number;
  academic_year: string;
  amount_tnd: number;
  payment_terms: string;
}

interface IitReplicaProps {
  programs: Program[];
  tuitions: Tuition[];
}

interface ShellPayload {
  header: string;
  footer: string;
}

interface PagePayload {
  slug: string;
  title: string;
  content: string;
}

export function IitReplica({ programs, tuitions }: IitReplicaProps) {
  const currentUser = auth.token() ? auth.user() : null;
  const [slug, setSlug] = useState<string>(() => window.location.hash.replace(/^#\/?/, ""));
  const [shell, setShell] = useState<ShellPayload | null>(null);
  const [page, setPage] = useState<PagePayload | null>(null);
  const [catalogOpen, setCatalogOpen] = useState(false);

  useEffect(() => {
    fetch("/iit-twin/shell.json")
      .then((r) => r.json())
      .then(setShell)
      .catch(() => {});
  }, []);

  useEffect(() => {
    const onHash = () => {
      setSlug(window.location.hash.replace(/^#\/?/, ""));
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const file = slug ? `${slug.replace(/\//g, "__")}.json` : "home.json";
    fetch(`/iit-twin/${file}`)
      .then((r) => {
        if (!r.ok) throw new Error("not found");
        return r.json();
      })
      .then((data: PagePayload) => {
        setPage(data);
        if (data.title) document.title = data.title;
      })
      .catch(() => {
        fetch("/iit-twin/home.json")
          .then((r) => r.json())
          .then(setPage)
          .catch(() => {});
      });
  }, [slug]);

  useEffect(() => {
    // Set exact final values on BoldThemes counters (21+, 50+, 20+)
    document.querySelectorAll(".bt_bb_counter").forEach((el) => {
      const digits = Array.from(el.querySelectorAll(".onedigit"))
        .map((d) => d.getAttribute("data-digit") ?? "")
        .join("");
      if (digits) {
        el.textContent = digits;
      }
      el.classList.add("animated");
    });

    // Inject crisp US & FR flag SVGs into gtranslate_wrapper
    const gt = document.querySelector(".mainHeader .gtranslate_wrapper");
    if (gt && !gt.querySelector("svg")) {
      gt.innerHTML =
        '<span style="display:inline-flex;align-items:center;gap:4px;"><svg width="16" height="11" viewBox="0 0 16 11"><rect width="16" height="11" fill="#b22234"/><path d="M0 1.7h16M0 3.4h16M0 5.1h16M0 6.8h16M0 8.5h16M0 10.2h16" stroke="#fff" stroke-width=".9"/><rect width="7" height="6" fill="#3c3b6e"/></svg><span>EN</span></span>' +
        '<span style="display:inline-flex;align-items:center;gap:4px;"><svg width="16" height="11" viewBox="0 0 16 11"><rect width="5.33" height="11" fill="#002395"/><rect x="5.33" width="5.34" height="11" fill="#fff"/><rect x="10.67" width="5.33" height="11" fill="#ed2939"/></svg><span>FR</span></span>';
    }

    // Inject the unified role-based login button into the navbar beside Campus 3D / International
    const topBarCell = document.querySelector(".mainHeader .topBarInMenuCell");
    if (topBarCell) {
      const targetHref = !currentUser ? "#/login" : currentUser.role !== "CANDIDATE" ? "#/staff" : "#/espace";
      const label = currentUser ? "Mon espace" : "Se connecter";
      let loginWrap = topBarCell.querySelector(".sc-nav-login");
      if (!loginWrap) {
        loginWrap = document.createElement("div");
        loginWrap.className = "btBox widget_bt_button_widget btIconWidget sc-nav-login";
        const divider = topBarCell.querySelector(".widget_bt_divider_widget");
        if (divider) {
          topBarCell.insertBefore(loginWrap, divider);
        } else {
          topBarCell.appendChild(loginWrap);
        }
      }
      loginWrap.innerHTML =
        `<a class="bt_button_widget bt_bb_button_link bt_button_widget_accent" href="${targetHref}" title="${label}">` +
        `<span class="bt_bb_button_text">${label}</span>` +
        `</a>`;
    }
  }, [page, shell, currentUser]);

  const handleLinkClick = (e: MouseEvent<HTMLDivElement>) => {
    const accTitle = (e.target as HTMLElement).closest(".bt_bb_accordion_item_title");
    if (accTitle && accTitle.parentElement) {
      accTitle.parentElement.classList.toggle("on");
      return;
    }

    const target = (e.target as HTMLElement).closest("a");
    if (!target) return;
    const href = target.getAttribute("href");
    if (!href) return;

    if (href.startsWith("https://iit.tn") || href.startsWith("/")) {
      if (href.endsWith(".pdf") || href.endsWith(".docx")) return;
      e.preventDefault();
      try {
        const parsed = new URL(href, "https://iit.tn");
        const nextSlug = parsed.pathname.replace(/^\/+|\/+$/g, "");
        window.location.hash = nextSlug ? `#/${nextSlug}` : "#/";
      } catch {
        // ignore invalid URLs
      }
    }
  };

  return (
    <div className="btPageWrap" onClick={handleLinkClick}>
      {shell && (
        <div dangerouslySetInnerHTML={{ __html: shell.header }} />
      )}

      {page ? (
        <div
          style={slug ? { paddingTop: 100 } : undefined}
          dangerouslySetInnerHTML={{ __html: page.content }}
        />
      ) : (
        <div style={{ minHeight: "80vh", display: "flex", alignItems: "center", justifyContent: "center" }}>
          Chargement...
        </div>
      )}

      {shell && (
        <div dangerouslySetInnerHTML={{ __html: shell.footer }} />
      )}

      {/* Subtle SmartCampus Controls (bottom-right) */}
      <div style={{ position: "fixed", right: 18, bottom: 18, zIndex: 99998, display: "flex", gap: 8 }}>
        <button
          type="button"
          className="sc-admin-pill"
          style={{ position: "static", background: "#e3a32b", color: "#1a2f5e" }}
          onClick={() => setCatalogOpen((o) => !o)}
        >
          Catalogue PostgreSQL ({programs.length})
        </button>
      </div>

      {catalogOpen && (
        <div
          role="dialog"
          aria-label="Catalogue officiel PostgreSQL"
          style={{
            position: "fixed",
            right: 18,
            bottom: 64,
            width: 420,
            maxWidth: "calc(100vw - 36px)",
            maxHeight: "60vh",
            overflowY: "auto",
            background: "#ffffff",
            border: "1px solid #cbd5e1",
            borderRadius: 12,
            padding: 18,
            boxShadow: "0 18px 40px rgba(0,0,0,0.22)",
            zIndex: 99999,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
            <strong style={{ color: "#1e4b9a" }}>Formations &amp; Tarifs (PostgreSQL)</strong>
            <button type="button" onClick={() => setCatalogOpen(false)} style={{ background: "none", border: "none", cursor: "pointer", fontSize: 16 }}>
              ✕
            </button>
          </div>
          {programs.map((p) => {
            const fee = tuitions.find((t) => t.program_id === p.id);
            return (
              <div key={p.id} style={{ padding: 10, marginBottom: 8, background: "#f4f7fb", borderRadius: 6, fontSize: 13 }}>
                <strong style={{ color: "#1a2f5e" }}>{p.code} — {p.title}</strong>
                <div>{p.cycle} · {p.duration_years} ans {fee ? `· ${fee.amount_tnd} TND (${fee.academic_year})` : ""}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
