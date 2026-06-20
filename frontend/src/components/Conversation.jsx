import React, { useEffect, useRef, useState } from "react";
import Debrief from "./Debrief.jsx";

export default function Conversation({
  messages, locked, turnIndex, turnCap, retryFocus,
  ended, debrief, onSend, onEnd, onRetry,
}) {
  const [text, setText] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages, debrief]);

  const submit = (e) => {
    e.preventDefault();
    const t = text.trim();
    if (!t || locked || ended) return;
    setText("");
    onSend(t);
  };

  return (
    <section className="convo-pane">
      <div className="convo-head">
        <div>
          <h1>Family meeting</h1>
          <p className="convo-sub">You are the speech therapist. The patient, Mr&nbsp;Chan, is not in the room.</p>
        </div>
        <div className="turn-counter" aria-label={`Turn ${turnIndex} of ${turnCap}`}>
          <span className="tc-num">{turnIndex}</span><span className="tc-cap">/ {turnCap}</span>
        </div>
      </div>

      {retryFocus && !ended && (
        <div className="retry-banner">
          <strong>Your focus this time:</strong> {retryFocus}
        </div>
      )}

      <div className="messages" ref={scrollRef}>
        {messages.map((m, i) => (
          <div key={i} className={`bubble-row ${m.speaker}`}>
            <div className={`bubble ${m.speaker}`}>{m.content}</div>
          </div>
        ))}
        {locked && !ended && (
          <div className="bubble-row persona">
            <div className="bubble persona typing"><i></i><i></i><i></i></div>
          </div>
        )}
        {ended && <Debrief debrief={debrief} onRetry={onRetry} />}
      </div>

      {!ended ? (
        <form className="composer" onSubmit={submit}>
          <input
            type="text" value={text} onChange={(e) => setText(e.target.value)}
            placeholder={locked ? "Mei-ling is speaking…" : "Type what you'd say…"}
            disabled={locked} aria-label="Your message" autoFocus
          />
          <button type="submit" className="btn btn-primary" disabled={locked || !text.trim()}>
            Send
          </button>
          <button type="button" className="btn btn-ghost" onClick={onEnd} disabled={locked}>
            End &amp; get debrief
          </button>
        </form>
      ) : (
        <div className="composer ended-note">This encounter has ended. Review your debrief above.</div>
      )}
    </section>
  );
}
