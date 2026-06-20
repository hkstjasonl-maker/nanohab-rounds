import React, { useCallback, useEffect, useState } from "react";
import Avatar from "./components/Avatar.jsx";
import Conversation from "./components/Conversation.jsx";
import { api } from "./lib/api.js";
import { useSpeech } from "./lib/useSpeech.js";

export default function App() {
  const [persona, setPersona] = useState(null);
  const [caseInfo, setCaseInfo] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);   // {speaker, content}
  const [layer, setLayer] = useState(1);
  const [turnIndex, setTurnIndex] = useState(0);
  const [turnCap, setTurnCap] = useState(12);
  const [retryFocus, setRetryFocus] = useState(null);
  const [locked, setLocked] = useState(false);
  const [ended, setEnded] = useState(false);
  const [debrief, setDebrief] = useState(null);
  const [voiceOn, setVoiceOn] = useState(false);
  const [error, setError] = useState(null);

  const { viseme, speaking, speak, stop } = useSpeech(voiceOn);

  // Speak a persona line: lock input while she "talks", then unlock.
  const sayPersona = useCallback(async (line) => {
    setLocked(true);
    setMessages((m) => [...m, { speaker: "persona", content: line }]);
    await speak(line);
    setLocked(false);
  }, [speak]);

  const begin = useCallback(async (session) => {
    setSessionId(session.session_id);
    setPersona(session.persona);
    setTurnCap(session.turn_cap);
    setLayer(session.allowed_layer);
    setTurnIndex(0);
    setRetryFocus(session.retry_focus || null);
    setMessages([]);
    setEnded(false);
    setDebrief(null);
    await sayPersona(session.opening_line);
  }, [sayPersona]);

  useEffect(() => {
    (async () => {
      try {
        setCaseInfo(await api.caseInfo());
        await begin(await api.start());
      } catch (e) { setError(String(e)); }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onSend = async (text) => {
    setMessages((m) => [...m, { speaker: "learner", content: text }]);
    setLocked(true);
    try {
      const r = await api.turn(sessionId, text);
      setLayer(r.allowed_layer);
      setTurnIndex(r.turn_index);
      await sayPersona(r.persona_reply);
      if (r.end_encounter) await finish();
    } catch (e) { setError(String(e)); setLocked(false); }
  };

  const finish = async () => {
    stop();
    setLocked(true);
    try {
      const d = await api.end(sessionId);
      setDebrief(d);
      setEnded(true);
    } catch (e) { setError(String(e)); }
    finally { setLocked(false); }
  };

  const onRetry = async () => {
    try {
      const session = await api.retry(sessionId);
      await begin(session);
    } catch (e) { setError(String(e)); }
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">◐</span>
          <span className="brand-name">NanoHab <em>Rounds</em></span>
        </div>
        <div className="top-meta">
          {caseInfo && (
            <span className="case-chip">
              {caseInfo.case_code} · {caseInfo.persona?.languages}
              {!caseInfo.scope_scored && <em className="scope-note"> · scope unscored (SC-3)</em>}
            </span>
          )}
          <label className="voice-toggle">
            <input type="checkbox" checked={voiceOn} onChange={(e) => setVoiceOn(e.target.checked)} />
            <span>Voice</span>
          </label>
        </div>
      </header>

      {error && <div className="error-bar">{error}</div>}

      <main className="layout">
        <Avatar viseme={viseme} speaking={speaking} layer={layer} persona={persona} />
        <Conversation
          messages={messages} locked={locked} turnIndex={turnIndex} turnCap={turnCap}
          retryFocus={retryFocus} ended={ended} debrief={debrief}
          onSend={onSend} onEnd={finish} onRetry={onRetry}
        />
      </main>
    </div>
  );
}
