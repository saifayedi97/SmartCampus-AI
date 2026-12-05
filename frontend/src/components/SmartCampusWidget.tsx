import { DotLottieReact } from "@lottiefiles/dotlottie-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, apiForm, apiRequest, auth, json } from "../services/api";

interface Source {
  title: string;
  url?: string;
  category?: string;
}

interface RecoCard {
  program_id: number;
  title: string;
  institution: string;
  cycle: string;
  duration_years: number;
  score: number;
  reasons: string[];
  advantages: string[];
  attention: string[];
  prerequisites: string;
  fee: string | null;
  rank?: number;
}

interface ChatReply {
  conversation_id: number;
  reply: string;
  language: string;
  code_switching: boolean;
  intent: string;
  action: string;
  sources: Source[];
  cards: RecoCard[];
  suggestions: string[];
  profile: Record<string, unknown>;
  ui: { type?: string; auth_token?: string; qcm_id?: number; ticket_id?: number; email?: string };
  used_llm: boolean;
  latency_ms: number;
  transcript?: string | null;
}

interface ChatMessage {
  id: number;
  sender: "assistant" | "user";
  text: string;
  language?: string;
  audio?: boolean;
  sources?: Source[];
  cards?: RecoCard[];
  ui?: ChatReply["ui"];
}

interface StoredSession {
  token: string;
  conversation_id: number;
}

const SESSION_KEY = "sc_chat_session";
const LANG_LABEL: Record<string, string> = {
  fr: "FR",
  tn_arabizi: "Arabizi",
  tn_arabic: "تونسي",
  ar: "عربي",
  en: "EN",
};
const TTS_LANG: Record<string, string> = { fr: "fr-FR", tn_arabizi: "fr-FR", tn_arabic: "ar-TN", ar: "ar-SA", en: "en-US" };
const PREREG_PHRASE: Record<string, (title: string) => string> = {
  fr: (t) => `Je veux m'inscrire en ${t}`,
  tn_arabizi: (t) => `nheb nsajel fi ${t}`,
  tn_arabic: (t) => `نحب نسجل في ${t}`,
  ar: (t) => `أريد التسجيل في ${t}`,
  en: (t) => `I want to register for ${t}`,
};

function RobotMiniAvatar({ size = 34 }: { size?: number }) {
  return (
    <div style={{ width: size, height: size, flexShrink: 0 }}>
      <DotLottieReact src="/iit-twin/sp-robot.lottie" loop autoplay style={{ width: "100%", height: "100%" }} />
    </div>
  );
}

function RecommendationCard({ card, onPreregister }: { card: RecoCard; onPreregister: () => void }) {
  return (
    <div className="sc-reco-card">
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "baseline" }}>
        <strong style={{ fontSize: 13.5, color: "#1e293b" }}>
          {card.rank ? `${card.rank}. ` : ""}
          {card.title}
        </strong>
        <span className="sc-badge">{card.institution}</span>
      </div>
      <div className="sc-meter" aria-label={`Compatibilité ${card.score}%`}>
        <div style={{ width: `${Math.min(100, card.score)}%` }} />
      </div>
      <div style={{ fontSize: 12, color: "#475569", margin: "4px 0" }}>
        Compatibilité {Math.round(card.score)} % · {card.duration_years} ans{card.fee ? ` · ${card.fee}` : ""}
      </div>
      {card.reasons.slice(0, 2).map((r) => (
        <div key={r} style={{ fontSize: 12, color: "#166534" }}>
          ✓ {r}
        </div>
      ))}
      {card.attention.slice(0, 1).map((r) => (
        <div key={r} style={{ fontSize: 12, color: "#b45309" }}>
          ⚠ {r}
        </div>
      ))}
      <button type="button" className="sc-chip" style={{ marginTop: 6 }} onClick={onPreregister}>
        Me préinscrire
      </button>
    </div>
  );
}

export function SmartCampusWidget() {
  const [bubbleOpen, setBubbleOpen] = useState(true);
  const [chatOpen, setChatOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [input, setInput] = useState("");
  const [session, setSession] = useState<StoredSession | null>(() => {
    const raw = localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as StoredSession) : null;
  });
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>(["Les parcours IIT / ISB", "Trouver mon orientation", "Frais de scolarité"]);
  const [language, setLanguage] = useState("fr");
  const [speak, setSpeak] = useState(false);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setChatOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, isTyping]);

  const ensureSession = useCallback(async (): Promise<StoredSession> => {
    if (session) return session;
    const res = await apiRequest<{ session_token: string; conversation_id: number; greeting: string; suggestions: string[] }>(
      "/chat/sessions",
      { method: "POST" }
    );
    const s = { token: res.session_token, conversation_id: res.conversation_id };
    localStorage.setItem(SESSION_KEY, JSON.stringify(s));
    setSession(s);
    setMessages([{ id: 1, sender: "assistant", text: res.greeting, language: "fr" }]);
    setSuggestions(res.suggestions);
    return s;
  }, [session]);

  // Restore history when the chat opens.
  useEffect(() => {
    if (!chatOpen || messages.length) return;
    if (!session) {
      ensureSession().catch(() => setError("Le serveur SmartCampus AI est injoignable."));
      return;
    }
    apiRequest<{ id: number; sender: string; content: string; language: string | null; is_audio: boolean; sources_json: Source[] | null }[]>(
      `/chat/conversations/${session.conversation_id}/messages`,
      { headers: { "X-Session-Token": session.token } }
    )
      .then((rows) => {
        if (!rows.length) {
          setMessages([
            { id: 1, sender: "assistant", text: "Bonjour ! Je suis SmartCampus AI. Parlez-moi de vous (niveau, matières préférées) ou posez votre question.", language: "fr" },
          ]);
          return;
        }
        setMessages(
          rows.map((r) => ({
            id: r.id,
            sender: r.sender === "USER" ? "user" : "assistant",
            text: r.content,
            language: r.language ?? undefined,
            audio: r.is_audio,
            sources: r.sources_json ?? undefined,
          }))
        );
        const lastLang = [...rows].reverse().find((r) => r.language)?.language;
        if (lastLang) setLanguage(lastLang);
      })
      .catch(() => {
        localStorage.removeItem(SESSION_KEY);
        setSession(null);
      });
  }, [chatOpen, session, messages.length, ensureSession]);

  const speakText = (text: string, lang: string) => {
    if (!speak || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text.replace(/[•■✅📅⚠✓«»]/g, ""));
    utter.lang = TTS_LANG[lang] ?? "fr-FR";
    window.speechSynthesis.speak(utter);
  };

  const handleReply = (res: ChatReply) => {
    if (res.ui?.auth_token) auth.save(res.ui.auth_token);
    setLanguage(res.language);
    setSuggestions(res.suggestions ?? []);
    setMessages((prev) => [
      ...prev,
      {
        id: Date.now() + 1,
        sender: "assistant",
        text: res.reply,
        language: res.language,
        sources: res.sources,
        cards: res.cards,
        ui: res.ui,
      },
    ]);
    speakText(res.reply, res.language);
  };

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isTyping) return;
    setChatOpen(true);
    setBubbleOpen(false);
    setError(null);
    setInput("");
    setMessages((prev) => [...prev, { id: Date.now(), sender: "user", text: trimmed }]);
    setIsTyping(true);
    try {
      const s = await ensureSession();
      const res = await apiRequest<ChatReply>("/chat/messages", {
        ...json({ conversation_id: s.conversation_id, text: trimmed }),
        headers: { "X-Session-Token": s.token },
      });
      handleReply(res);
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) {
        localStorage.removeItem(SESSION_KEY);
        setSession(null);
      }
      setError(e instanceof ApiError ? e.message : "Le serveur SmartCampus AI est injoignable.");
    } finally {
      setIsTyping(false);
    }
  };

  const toggleRecording = async () => {
    if (recording) {
      recorderRef.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
        setIsTyping(true);
        setError(null);
        try {
          const s = await ensureSession();
          const form = new FormData();
          form.append("conversation_id", String(s.conversation_id));
          form.append("file", blob, "message.webm");
          const res = await apiForm<ChatReply>("/chat/audio", form, { "X-Session-Token": s.token });
          setMessages((prev) => [...prev, { id: Date.now(), sender: "user", text: res.transcript ?? "🎤", audio: true }]);
          handleReply(res);
        } catch (e) {
          setError(e instanceof ApiError ? e.message : "Message vocal non envoyé.");
        } finally {
          setIsTyping(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
      setChatOpen(true);
    } catch {
      setError("Micro indisponible : autorisez l'accès au micro dans le navigateur.");
    }
  };

  const resetConversation = () => {
    localStorage.removeItem(SESSION_KEY);
    setSession(null);
    setMessages([]);
    setSuggestions(["Les parcours IIT / ISB", "Trouver mon orientation", "Frais de scolarité"]);
  };

  return (
    <div className="sc-widget-root">
      {chatOpen && expanded && <div className="sc-backdrop" onClick={() => setExpanded(false)} aria-hidden="true" />}
      {chatOpen && (
        <div className={`sc-chat-drawer ${expanded ? "expanded" : ""}`} role="dialog" aria-label="SmartCampus AI Assistant">
          <div className="sc-chat-header">
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <div style={{ position: "relative" }}>
                <RobotMiniAvatar size={38} />
                <span className="sc-online-dot" />
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 14.5, color: "#1e293b" }}>SmartCampus Assistant</div>
                <div style={{ fontSize: 11.5, color: "#64748b" }}>
                  AI · FR / Tounsi / Arabizi · texte & audio <span className="sc-badge">{LANG_LABEL[language] ?? language}</span>
                </div>
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 2 }}>
              <button
                type="button"
                className="sc-icon-btn"
                onClick={() => setSpeak((v) => !v)}
                aria-label={speak ? "Désactiver la lecture audio" : "Activer la lecture audio"}
                title={speak ? "Lecture audio activée" : "Lecture audio désactivée"}
              >
                {speak ? "🔊" : "🔈"}
              </button>
              <button type="button" className="sc-icon-btn" onClick={resetConversation} aria-label="Nouvelle conversation" title="Nouvelle conversation">
                ↺
              </button>
              <button type="button" className="sc-icon-btn" onClick={() => setExpanded((e) => !e)} aria-label={expanded ? "Réduire" : "Agrandir"}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
                </svg>
              </button>
              <button type="button" className="sc-icon-btn" onClick={() => setChatOpen(false)} aria-label="Fermer le chat">
                ✕
              </button>
            </div>
          </div>

          <div ref={scrollRef} className="sc-chat-body">
            {messages.map((m) => (
              <div key={m.id}>
                <div style={{ display: "flex", alignItems: "flex-start", justifyContent: m.sender === "user" ? "flex-end" : "flex-start", gap: 8 }}>
                  {m.sender === "assistant" && <RobotMiniAvatar size={28} />}
                  <div
                    className={`sc-bubble ${m.sender}`}
                    dir={m.language === "tn_arabic" || m.language === "ar" ? "auto" : undefined}
                  >
                    {m.audio && <span title="Message vocal">🎤 </span>}
                    {m.text}
                  </div>
                </div>
                {m.cards && m.cards.length > 0 && (
                  <div className="sc-cards">
                    {m.cards.map((c) => (
                      <RecommendationCard
                        key={c.program_id}
                        card={c}
                        onPreregister={() => sendMessage((PREREG_PHRASE[language] ?? PREREG_PHRASE.fr)(c.title))}
                      />
                    ))}
                  </div>
                )}
                {m.sources && m.sources.length > 0 && (
                  <div className="sc-sources">
                    Sources :
                    {m.sources.map((s, i) =>
                      s.url && s.url.startsWith("http") ? (
                        <a key={i} href={s.url} target="_blank" rel="noreferrer" className="sc-source">
                          {s.title}
                        </a>
                      ) : (
                        <span key={i} className="sc-source">
                          {s.title}
                        </span>
                      )
                    )}
                  </div>
                )}
                {m.ui && (m.ui.type === "prereg_done" || m.ui.type === "qcm" || m.ui.type === "login_required" || m.ui.type === "appointment") && (
                  <div style={{ paddingLeft: 36, marginTop: 6 }}>
                    <a className="sc-cta" href="#/espace">
                      {m.ui.type === "login_required" ? "Me connecter à mon espace candidat" : m.ui.type === "appointment" ? "Voir mon rendez-vous" : "Passer mon QCM dans l'espace candidat →"}
                    </a>
                  </div>
                )}
                {m.ui?.ticket_id && (
                  <div style={{ paddingLeft: 36, marginTop: 4, fontSize: 11.5, color: "#64748b" }}>👤 Ticket conseiller n°{m.ui.ticket_id}</div>
                )}
              </div>
            ))}

            {isTyping && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, color: "#64748b", fontSize: 12.5 }}>
                <RobotMiniAvatar size={28} />
                <span>SmartCampus AI rédige...</span>
              </div>
            )}
            {error && <div className="sc-error">{error}</div>}
          </div>

          {suggestions.length > 0 && !isTyping && (
            <div className="sc-suggestions">
              {suggestions.map((s) => (
                <button key={s} type="button" className="sc-chip" onClick={() => sendMessage(s)}>
                  {s}
                </button>
              ))}
            </div>
          )}

          <div style={{ padding: "10px 14px 12px", borderTop: "1px solid #f1f5f9", background: "#ffffff" }}>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage(input);
              }}
              className="sc-input-bar"
            >
              <input
                aria-label="Message pour SmartCampus AI"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={recording ? "Enregistrement… cliquez sur ■ pour envoyer" : "Posez votre question (FR / Tounsi / Arabizi)..."}
                disabled={recording}
                dir="auto"
              />
              <button
                type="button"
                className={`sc-round-btn ${recording ? "recording" : "secondary"}`}
                onClick={toggleRecording}
                aria-label={recording ? "Arrêter et envoyer le vocal" : "Envoyer un message vocal"}
                title="Message vocal"
              >
                {recording ? "■" : "🎤"}
              </button>
              <button type="submit" className="sc-round-btn" aria-label="Envoyer" disabled={isTyping}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                  <path d="M5 12h14M13 5l7 7-7 7" />
                </svg>
              </button>
            </form>
            <div style={{ textAlign: "center", fontSize: 11, color: "#94a3b8", marginTop: 6 }}>
              Assistant IA : les décisions d'admission sont prises par la commission.
            </div>
          </div>
        </div>
      )}

      {!chatOpen && bubbleOpen && (
        <div className="sc-proactive-bubble" role="status" aria-live="polite">
          <button type="button" onClick={() => setBubbleOpen(false)} aria-label="Dismiss" className="sc-bubble-close">
            ✕
          </button>
          <p style={{ margin: "0 0 6px", fontSize: 13.5, lineHeight: 1.45, color: "#334155" }}>
            Envie de rejoindre l&apos;IIT ou l&apos;ISB ? Je peux vous orienter, en français, en tounsi ou en arabizi.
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
          <DotLottieReact src="/iit-twin/sp-robot.lottie" loop autoplay style={{ width: "100%", height: "100%" }} />
        </button>
      )}
    </div>
  );
}
