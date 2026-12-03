import { DotLottieReact } from "@lottiefiles/dotlottie-react";
import { useEffect, useState } from "react";

interface Program {
  id: number;
  code: string;
  title: string;
  cycle: string;
  duration_years: number;
  description: string;
  admission_requirements: string;
}

interface ChatMessage {
  id: number;
  sender: "assistant" | "user";
  text: string;
}

interface SmartCampusWidgetProps {
  programs: Program[];
}

function RobotMiniAvatar({ size = 34 }: { size?: number }) {
  return (
    <div style={{ width: size, height: size, flexShrink: 0 }}>
      <DotLottieReact src="/iit-twin/sp-robot.lottie" loop autoplay style={{ width: "100%", height: "100%" }} />
    </div>
  );
}

export function SmartCampusWidget({ programs }: SmartCampusWidgetProps) {
  const [bubbleOpen, setBubbleOpen] = useState(true);
  const [chatOpen, setChatOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 1,
      sender: "assistant",
      text: "Envie de rejoindre l'IIT ou l'ISB ? Je peux vous orienter sur les parcours, les tarifs et la préinscription.",
    },
  ]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setChatOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const sendMessage = (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;

    setChatOpen(true);
    setBubbleOpen(false);
    const userMsg: ChatMessage = { id: Date.now(), sender: "user", text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsTyping(true);

    setTimeout(() => {
      let reply =
        "Je note votre demande ! Dès que le module LLM/RAG (SA-30 / SA-51) est connecté, je vous répondrai avec les sources officielles IIT/ISB.";
      const lower = trimmed.toLowerCase();
      if (lower.includes("parcours") || lower.includes("formation")) {
        const list = programs.map((p) => `• ${p.title} (${p.cycle}, ${p.duration_years} ans)`).join("\n");
        reply = list
          ? `Voici les formations officielles actuellement publiées :\n${list}`
          : "Les formations IIT (Licence, Prépa, Ingénieur) et ISB sont disponibles dans la section Formations.";
      } else if (lower.includes("orientation")) {
        reply =
          "Avec plaisir ! Quel est votre niveau actuel (Bac, Licence, Prépa...) et quelles matières préférez-vous (maths, info, gestion) ?";
      } else if (lower.includes("tarif") || lower.includes("préinscription")) {
        reply =
          "Vous pouvez consulter les tarifs officiels 2026-2027 sur chaque fiche formation, et je pourrai lancer votre préinscription dès que vous aurez choisi un parcours.";
      }

      setMessages((prev) => [...prev, { id: Date.now() + 1, sender: "assistant", text: reply }]);
      setIsTyping(false);
    }, 350);
  };

  return (
    <div className="sc-widget-root">
      {chatOpen && expanded && (
        <div
          className="sc-backdrop"
          onClick={() => setExpanded(false)}
          aria-hidden="true"
        />
      )}
      {chatOpen && (
        <div className={`sc-chat-drawer ${expanded ? "expanded" : ""}`} role="dialog" aria-label="SmartCampus AI Assistant">
          {/* Satoripop-style Clean White Header */}
          <div
            style={{
              background: "#ffffff",
              padding: "14px 16px",
              borderBottom: "1px solid #f1f5f9",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <div style={{ position: "relative" }}>
                <RobotMiniAvatar size={38} />
                <span
                  style={{
                    position: "absolute",
                    right: 2,
                    bottom: 2,
                    width: 9,
                    height: 9,
                    borderRadius: "50%",
                    background: "#16a34a",
                    border: "2px solid #ffffff",
                  }}
                />
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 14.5, color: "#1e293b" }}>SmartCampus Assistant</div>
                <div style={{ fontSize: 11.5, color: "#64748b" }}>AI · FR / Tounsi / Arabizi</div>
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <button
                type="button"
                onClick={() => setExpanded((e) => !e)}
                aria-label={expanded ? "Réduire" : "Agrandir"}
                style={{ background: "none", border: "none", color: "#64748b", cursor: "pointer", padding: 6 }}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
                </svg>
              </button>
              <button
                type="button"
                onClick={() => setChatOpen(false)}
                aria-label="Fermer le chat"
                style={{ background: "none", border: "none", color: "#64748b", fontSize: 16, cursor: "pointer", padding: 6 }}
              >
                ✕
              </button>
            </div>
          </div>

          {/* Messages */}
          <div style={{ flex: 1, padding: 16, overflowY: "auto", display: "flex", flexDirection: "column", gap: 12, background: "#ffffff" }}>
            {messages.map((m, idx) => (
              <div key={m.id}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    justifyContent: m.sender === "user" ? "flex-end" : "flex-start",
                    gap: 8,
                  }}
                >
                  {m.sender === "assistant" && <RobotMiniAvatar size={28} />}
                  <div
                    style={{
                      background: m.sender === "user" ? "#1e4b9a" : "#f3f5f9",
                      color: m.sender === "user" ? "#ffffff" : "#1e293b",
                      borderRadius: 16,
                      padding: "10px 14px",
                      maxWidth: "82%",
                      fontSize: 13.5,
                      lineHeight: 1.5,
                      whiteSpace: "pre-line",
                    }}
                  >
                    {m.text}
                  </div>
                </div>

                {idx === 0 && messages.length === 1 && (
                  <div style={{ paddingLeft: 36, marginTop: 4 }}>
                    <button type="button" className="sc-chip" onClick={() => sendMessage("Les parcours IIT / ISB")}>
                      Les parcours IIT / ISB
                    </button>
                    <button type="button" className="sc-chip" onClick={() => sendMessage("Trouver mon orientation")}>
                      Trouver mon orientation
                    </button>
                    <button type="button" className="sc-chip" onClick={() => sendMessage("Tarifs & préinscription")}>
                      Tarifs &amp; préinscription
                    </button>
                  </div>
                )}
              </div>
            ))}

            {isTyping && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, color: "#64748b", fontSize: 12.5 }}>
                <RobotMiniAvatar size={28} />
                <span>SmartCampus AI rédige...</span>
              </div>
            )}
          </div>

          {/* Pill Input Bar + Disclaimer */}
          <div style={{ padding: "10px 14px 12px", borderTop: "1px solid #f1f5f9", background: "#ffffff" }}>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage(input);
              }}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                border: "1.5px solid #1e4b9a",
                borderRadius: 999,
                padding: "5px 6px 5px 14px",
                background: "#ffffff",
              }}
            >
              <input
                aria-label="Message pour SmartCampus AI"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Posez votre question (FR / Tounsi / Arabizi)..."
                style={{
                  flex: 1,
                  border: "none",
                  outline: "none",
                  fontSize: 13.5,
                  background: "transparent",
                }}
              />
              <button
                type="submit"
                aria-label="Envoyer"
                style={{
                  width: 34,
                  height: 34,
                  borderRadius: "50%",
                  border: "none",
                  background: "#1e4b9a",
                  color: "#ffffff",
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                  <path d="M5 12h14M13 5l7 7-7 7" />
                </svg>
              </button>
            </form>
            <div style={{ textAlign: "center", fontSize: 11, color: "#94a3b8", marginTop: 6 }}>
              AI assistant: answers may contain mistakes.
            </div>
          </div>
        </div>
      )}

      {!chatOpen && bubbleOpen && (
        <div className="sc-proactive-bubble" role="status" aria-live="polite">
          <button
            type="button"
            onClick={() => setBubbleOpen(false)}
            aria-label="Dismiss"
            style={{
              position: "absolute",
              top: 10,
              right: 10,
              background: "none",
              border: "none",
              color: "#94a3b8",
              cursor: "pointer",
              fontSize: 14,
              padding: 4,
            }}
          >
            ✕
          </button>
          <p style={{ margin: "0 0 6px", fontSize: 13.5, lineHeight: 1.45, color: "#334155" }}>
            Envie de rejoindre l&apos;IIT ou l&apos;ISB ? Je peux vous parler des parcours et comment vous inscrire.
          </p>
          <div>
            <button type="button" className="sc-chip" onClick={() => sendMessage("Les parcours IIT / ISB")}>
              Les parcours IIT / ISB
            </button>
            <button type="button" className="sc-chip" onClick={() => sendMessage("Trouver mon orientation")}>
              Trouver mon orientation
            </button>
          </div>
        </div>
      )}

      {!chatOpen && (
        <button
          type="button"
          className="sc-mascot-trigger"
          aria-label="Open the virtual assistant"
          onClick={() => {
            setChatOpen(true);
            setBubbleOpen(false);
          }}
        >
          <DotLottieReact
            src="/iit-twin/sp-robot.lottie"
            loop
            autoplay
            style={{ width: "100%", height: "100%" }}
          />
        </button>
      )}
    </div>
  );
}
