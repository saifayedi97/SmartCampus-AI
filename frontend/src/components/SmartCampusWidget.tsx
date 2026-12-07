import { useCallback, useEffect, useRef, useState } from "react";
import { DotLottieReact } from "@lottiefiles/dotlottie-react";
import { ApiError, apiForm, apiRequest, auth, json } from "../services/api";
import { Icon, OPEN_CHAT_EVENT } from "./ui";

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
  ui: { type?: string; auth_token?: string; login_url?: string; account_created?: boolean; qcm_id?: number; ticket_id?: number; email?: string };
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

function BotAvatar() {
  return (
    <span className="avatar sm" aria-hidden="true">
      <DotLottieReact src="/iit-twin/sp-robot.lottie" loop autoplay style={{ width: "100%", height: "100%" }} />
    </span>
  );
}

function RecommendationCard({ card, onPreregister }: { card: RecoCard; onPreregister: () => void }) {
  const score = Math.round(Math.min(100, card.score));
  return (
    <div className="sc-reco">
      <div className="r-top">
        <div className="r-title">
          {card.rank && <span className="r-rank">{card.rank}.</span>}
          {card.title}
        </div>
        <span className="score">
          {score}
          <small> %</small>
        </span>
      </div>
      <div className="meter" aria-label={`Compatibilité ${score} %`}>
        <i style={{ width: `${score}%` }} />
      </div>
      <div className="meta">
        <span className={`badge ${card.institution.toLowerCase()}`}>{card.institution}</span>
        <span>{card.duration_years} ans</span>
        {card.fee && <span>· {card.fee}</span>}
      </div>
      <ul>
        {card.reasons.slice(0, 2).map((r) => (
          <li key={r} className="ok">
            <Icon name="check" size={14} /> {r}
          </li>
        ))}
        {card.attention.slice(0, 1).map((r) => (
          <li key={r} className="warn">
            <Icon name="alert" size={14} /> {r}
          </li>
        ))}
      </ul>
      <button type="button" className="btn small" onClick={onPreregister}>
        Me préinscrire
      </button>
    </div>
  );
}

export function SmartCampusWidget({ teaser = true }: { teaser?: boolean }) {
  // The welcome bubble appears after a short delay, on the home page only.
  const [bubbleOpen, setBubbleOpen] = useState(false);
  useEffect(() => {
    if (!teaser || sessionStorage.getItem("sc_teaser_seen")) return;
    const t = window.setTimeout(() => {
      setBubbleOpen(true);
      sessionStorage.setItem("sc_teaser_seen", "1");
    }, 4000);
    return () => window.clearTimeout(t);
  }, [teaser]);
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

  // Any "Parler à l'assistant" button on the site opens the chat (optionally with a message to send).
  const pendingRef = useRef<string | null>(null);
  useEffect(() => {
    const onOpen = (e: Event) => {
      const message = (e as CustomEvent<{ message?: string }>).detail?.message;
      setChatOpen(true);
      setBubbleOpen(false);
      if (message) pendingRef.current = message;
    };
    window.addEventListener(OPEN_CHAT_EVENT, onOpen);
    return () => window.removeEventListener(OPEN_CHAT_EVENT, onOpen);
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
    if (res.ui?.auth_token) {
      auth.save(res.ui.auth_token);
      if (res.ui.account_created) sessionStorage.setItem("sc_via_link", "1");
    }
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

  // Send a message requested by an "open chat" button once the conversation is ready.
  useEffect(() => {
    if (chatOpen && pendingRef.current && messages.length && !isTyping) {
      const m = pendingRef.current;
      pendingRef.current = null;
      sendMessage(m);
    }
  });

  const ctaLabel = (type?: string) =>
    type === "login_required" ? "Me connecter à mon espace candidat" : type === "appointment" ? "Voir mon rendez-vous" : "Passer mon QCM dans mon espace";

  return (
    <div className="sc-widget-root">
      {chatOpen && expanded && <div className="sc-backdrop" onClick={() => setExpanded(false)} aria-hidden="true" />}
      {chatOpen && (
        <div className={`sc-panel ${expanded ? "expanded" : ""}`} role="dialog" aria-label="Assistant SmartCampus AI">
          <div className="sc-head">
            <span className="avatar" aria-hidden="true">
              <DotLottieReact src="/iit-twin/sp-robot.lottie" loop autoplay style={{ width: "100%", height: "100%" }} />
            </span>
            <div className="who">
              <strong>Assistant SmartCampus</strong>
              <span title="Langue détectée">En ligne · {LANG_LABEL[language] ?? language}</span>
            </div>
            <div className="tools">
              <button
                type="button"
                className={`sc-icon-btn ${speak ? "on" : ""}`}
                onClick={() => setSpeak((v) => !v)}
                aria-label={speak ? "Désactiver la lecture audio" : "Activer la lecture audio"}
                title={speak ? "Lecture audio activée" : "Lire les réponses à voix haute"}
              >
                <Icon name={speak ? "volume" : "volumeOff"} />
              </button>
              <button type="button" className="sc-icon-btn" onClick={resetConversation} aria-label="Nouvelle conversation" title="Nouvelle conversation">
                <Icon name="refresh" />
              </button>
              <button type="button" className="sc-icon-btn hide-sm" onClick={() => setExpanded((e) => !e)} aria-label={expanded ? "Réduire" : "Agrandir"} title={expanded ? "Réduire" : "Agrandir"}>
                <Icon name={expanded ? "shrink" : "expand"} />
              </button>
              <button type="button" className="sc-icon-btn" onClick={() => setChatOpen(false)} aria-label="Fermer le chat" title="Fermer">
                <Icon name="close" />
              </button>
            </div>
          </div>

          <div ref={scrollRef} className="sc-body">
            {messages.map((m) => (
              <div key={m.id} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div className={`sc-row ${m.sender}`}>
                  {m.sender === "assistant" && <BotAvatar />}
                  <div className="sc-bubble" dir={m.language === "tn_arabic" || m.language === "ar" ? "auto" : undefined}>
                    {m.audio && (
                      <span style={{ display: "inline-flex", verticalAlign: "-3px", marginRight: 6, opacity: 0.8 }} title="Message vocal">
                        <Icon name="mic" size={15} />
                      </span>
                    )}
                    {m.text}
                  </div>
                </div>
                {((m.cards && m.cards.length > 0) || (m.sources && m.sources.length > 0) || m.ui?.ticket_id ||
                  (m.ui && ["prereg_done", "qcm", "login_required", "appointment"].includes(m.ui.type ?? ""))) && (
                  <div className="sc-extra">
                    {m.cards?.map((c) => (
                      <RecommendationCard
                        key={c.program_id}
                        card={c}
                        onPreregister={() => sendMessage((PREREG_PHRASE[language] ?? PREREG_PHRASE.fr)(c.title))}
                      />
                    ))}
                    {m.ui && ["prereg_done", "qcm", "login_required", "appointment"].includes(m.ui.type ?? "") && (
                      <a
                        className="sc-cta"
                        href={m.ui.login_url ? m.ui.login_url.slice(m.ui.login_url.indexOf("#")) : m.ui.type === "login_required" ? "#/login" : "#/espace"}
                      >
                        {ctaLabel(m.ui.type)} <Icon name="arrowRight" size={16} />
                      </a>
                    )}
                    {m.ui?.ticket_id && (
                      <span className="sc-ticket">
                        Demande transmise à un conseiller (ticket n°{m.ui.ticket_id})
                      </span>
                    )}
                    {m.sources && m.sources.length > 0 && (
                      <div className="sc-sources">
                        <span>Sources</span>
                        {m.sources.map((src, i) =>
                          src.url && src.url.startsWith("http") ? (
                            <a key={i} href={src.url} target="_blank" rel="noreferrer" className="sc-source" title={src.title}>
                              <Icon name="link" size={12} />
                              <span>{src.title}</span>
                            </a>
                          ) : (
                            <span key={i} className="sc-source" title={src.title}>
                              <Icon name="book" size={12} />
                              <span>{src.title}</span>
                            </span>
                          )
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}

            {isTyping && (
              <div className="sc-row assistant">
                <BotAvatar />
                <div className="sc-typing" aria-label="L'assistant rédige">
                  <i />
                  <i />
                  <i />
                </div>
              </div>
            )}
            {error && <div className="sc-error">{error}</div>}
          </div>

          {suggestions.length > 0 && !isTyping && (
            <div className="sc-suggest">
              {suggestions.map((sug) => (
                <button key={sug} type="button" className="sc-chip" onClick={() => sendMessage(sug)}>
                  {sug}
                </button>
              ))}
            </div>
          )}

          <div className="sc-compose">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage(input);
              }}
              className="sc-input"
            >
              <input
                aria-label="Message pour SmartCampus AI"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={recording ? "Enregistrement… appuyez sur ■ pour envoyer" : "Écrivez en français, tounsi ou arabizi…"}
                disabled={recording}
                dir="auto"
              />
              <button
                type="button"
                className={`sc-round mic ${recording ? "rec" : ""}`}
                onClick={toggleRecording}
                aria-label={recording ? "Arrêter et envoyer le vocal" : "Envoyer un message vocal"}
                title={recording ? "Arrêter et envoyer" : "Message vocal"}
              >
                <Icon name={recording ? "stop" : "mic"} />
              </button>
              <button type="submit" className="sc-round send" aria-label="Envoyer" disabled={isTyping || !input.trim()}>
                <Icon name="send" />
              </button>
            </form>
            <div className="sc-disclaimer">Assistant IA : les décisions d'admission sont prises par la commission.</div>
          </div>
        </div>
      )}

      {!chatOpen && bubbleOpen && (
        <div className="sc-teaser" role="status" aria-live="polite">
          <button type="button" onClick={() => setBubbleOpen(false)} aria-label="Fermer" className="close">
            <Icon name="close" size={16} />
          </button>
          <p>
            <strong>Aslema.</strong> Une question sur une formation, les frais ou l'admission ? Écrivez en français, en tounsi ou en arabizi.
          </p>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="sc-chip" onClick={() => sendMessage("Trouver mon orientation")}>
              Trouver mon orientation
            </button>
            <button type="button" className="sc-chip ghost" onClick={() => sendMessage("Frais de scolarité")}>
              Frais de scolarité
            </button>
          </div>
        </div>
      )}

      {!chatOpen && (
        <button
          type="button"
          className="sc-mascot-trigger"
          aria-label="Ouvrir l'assistant SmartCampus"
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
