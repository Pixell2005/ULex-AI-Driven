import type { CSSProperties } from "react";

/** A visual ring for an already-saved score; never calculates or changes the score. */
export default function ScoreMedallion({ score, caption = true, captionText = "Overall score" }: { score: number; caption?: boolean; captionText?: string }) {
  return <div className="classroom-score-ring" style={{ "--classroom-score": `${score}%` } as CSSProperties}>
    <div className="classroom-score-inner"><strong>{score}%</strong>{caption && <span>{captionText}</span>}</div>
  </div>;
}
