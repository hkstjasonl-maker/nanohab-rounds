import React from "react";

// The debrief, styled as a clinical educator's note. This is what the product
// lives on, so it gets the warmth and the detail.
export default function Debrief({ debrief, onRetry }) {
  if (!debrief) return null;
  const { coach, ended_on } = debrief;
  return (
    <div className="debrief-card" role="region" aria-label="Debrief">
      <header className="debrief-head">
        <span className={`pill ${ended_on === "resolution" ? "pill-good" : "pill-soft"}`}>
          {ended_on === "resolution" ? "Reached a resolution" : "Ended to retry"}
        </span>
        <h3>A note from your coach</h3>
      </header>

      <p className="coach-prose">{coach.coach_message}</p>

      <div className="debrief-cols">
        <section>
          <h4>What went well</h4>
          <ul>{(coach.what_went_well || []).map((w, i) => <li key={i}>{w}</li>)}</ul>
        </section>
        <section>
          <h4>Try differently</h4>
          <ul>{(coach.try_differently || []).map((w, i) => <li key={i}>{w}</li>)}</ul>
        </section>
      </div>

      <div className="retry-focus">
        <span className="rf-label">Your one focus for next time</span>
        <p>{coach.retry_focus}</p>
      </div>

      <button className="btn btn-primary" onClick={onRetry}>Retry this encounter →</button>
    </div>
  );
}
