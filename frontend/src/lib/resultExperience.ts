import type { EvaluateResponse, LearningReview } from "./backend";
import { validReview } from "./review";
import { writingPerformance } from "./writing-band";
import { panelistSavedOnly } from "./panelist-mode";

// Existing scale for other skills. Writing uses its validated saved rubric below.
export function performance(score: number) {
  if (score >= 90) return { label: "Excellent", heading: "Excellent work!", tone: "text-success", message: "A strong result on this practice." };
  if (score >= 75) return { label: "Strong", heading: "Strong work!", tone: "text-success", message: "You handled much of this practice successfully." };
  if (score >= 60) return { label: "Developing", heading: "Practice complete", tone: "text-write", message: "This result shows successes and areas to strengthen." };
  if (score >= 40) return { label: "Needs more practice", heading: "Practice complete", tone: "text-write", message: "Use the review to choose your next practice focus." };
  return { label: "Needs focused practice", heading: "Practice complete", tone: "text-danger", message: "Take this review one question or criterion at a time." };
}

type Question = NonNullable<LearningReview["question_reviews"]>[number];
export type Focus = "Detail" | "Main Idea" | "Vocabulary" | "Cause & Effect" | "Inference" | "Sequence" | "Purpose" | "Interpretation" | "Implication" | "Question review";
export function reviewFocus(q: Question): Focus {
  if (q.legacy_review === false || q.listening_native === true) return ({detail:"Detail",main_idea:"Main Idea",vocabulary:"Vocabulary",cause_effect:"Cause & Effect",inference:"Inference",sequence:"Sequence",purpose:"Purpose",interpretation:"Interpretation",implication:"Implication"} as Record<string,Focus>)[q.question_type ?? ""] ?? "Question review";
  return questionFocus(q.question);
}
// Focus is a reading aid inferred from explicit wording, NOT persisted generator metadata.
// Unknown wording deliberately stays unknown; never infer from position or option values.
export function questionFocus(question: string): Focus {
  if (/\b(infer|inferred|inference|imply|implied|suggests? about|most likely)\b/i.test(question)) return "Inference";
  if (/\b(main idea|mainly about|main topic|best title|overall message|central idea|primary purpose)\b/i.test(question)) return "Main Idea";
  if (/\b(mean|means|meaning|closest in meaning|synonym|refers to)\b/i.test(question)) return "Vocabulary";
  if (/\b(why|because|cause|caused|as a result|resulted|consequence)\b/i.test(question)) return "Cause & Effect";
  if (/^(what time|when|where|who|how many|how much|which (class|activity|person|place|day))\b/i.test(question.trim())) return "Detail";
  return "Question review";
}
const guidance: Record<Focus, [string, string]> = {
  Detail: ["Locate the specific person, time, place or activity asked about.", "Check the surrounding sentence so a nearby detail does not distract you."],
  "Main Idea": ["Ask what most of the passage is about, rather than choosing one interesting detail.", "Compare the beginning and ending, then choose the answer that covers the whole text."],
  Vocabulary: ["Use the surrounding words to work out the meaning in this context.", "Replace the word with each option and check whether the sentence keeps its meaning."],
  "Cause & Effect": ["Identify what happened and the reason or result connected to it.", "Separate the cause from the effect before comparing the options."],
  Inference: ["Combine clues before choosing a conclusion; avoid adding assumptions.", "Check which conclusion the clues support, rather than looking for an exact answer phrase."],
  Sequence: ["Track the order of events and the words that connect them.", "Check which event happened before or after the others."],
  Purpose: ["Connect the stated purpose to the action described in the passage.", "Separate the purpose supported by the passage from a possible motive."],
  Interpretation: ["Check how the surrounding context shapes the meaning of the statement.", "Read the statement with the surrounding passage before choosing its meaning."],
  Implication: ["Use the clues to identify a cautious implication without adding assumptions.", "Check whether the conclusion goes beyond what the passage supports."],
  "Question review": ["Identify what the question asks, then compare each option with the source.", "Explain your choice using the source before looking at the other options."],
};
export function questionFeedback(q: Question, listening = false, audioReviewAvailable = false, transcriptAvailable = true) {
  const focus = reviewFocus(q);
  const source = listening ? (transcriptAvailable ? "transcript" : "task context") : "passage";
  const tip = guidance[focus][(q.question_index + (q.is_correct ? 0 : 1)) % 2].replace(/\b(passage|text|source)\b/g, source);
  // A literal quote is context, not proof of semantic entailment. Do not invent
  // a rejection reason for a distractor or a causal/inference relationship.
  const task: Record<Focus, string> = {
    Detail: "Check the specific fact asked about against this answer.",
    "Main Idea": "Compare how much of the overall topic this answer covers. A single detail can be true without being the main idea.",
    Vocabulary: "Read the word in its original sentence, then try the answer as a replacement. The surrounding meaning matters more than a definition in isolation.",
    "Cause & Effect": "Trace the reason and the resulting event in the source. Check the direction of that relationship against this answer.",
    Inference: "Look for clues that support this conclusion. An inference needs support from the source even when the answer is not stated word for word.",
    Sequence: "Check the order of the events against this answer.",
    Purpose: "Check the purpose supported by the source against this answer.",
    Interpretation: "Check the meaning of this statement in its surrounding context.",
    Implication: "Check whether the source clues support this cautious conclusion.",
    "Question review": "Compare the answer with what the question asks and the source, rather than relying on familiar words alone.",
  };
  const context = q.evidence?.toLocaleLowerCase().includes(q.correct_answer.toLocaleLowerCase()) ? ` The quoted context contains “${q.correct_answer}”. Check its role in that sentence against the question.` : "";
  return { focus, explanation: `${q.is_correct ? `You correctly chose “${q.correct_answer}”.` : `The correct choice is “${q.correct_answer}”; you chose “${q.selected_answer}”.`} ${task[focus]}${context}`,
    tip: listening && audioReviewAvailable ? `${tip} Replay the relevant audio to check what you heard.` : tip };
}

export function reviewAudioAvailable(data: EvaluateResponse) {
  const c = data.listening_context;
  return !panelistSavedOnly && data.skill === "listening" && c?.version === 1 && c.audio_review_available === true
    && typeof c.objective === "string" && ["A1", "A2", "B1", "B2", "C1", "C2"].includes(c.level);
}

export function resultExperience(data: EvaluateResponse) {
  const band = data.skill === "writing" ? writingPerformance(data) : performance(data.score);
  const review = validReview(data.review) ? data.review : null;
  const objective = data.skill === "reading" || data.skill === "listening";
  // Inconsistent historical details must not contradict the saved score.
  const rows = objective && review?.question_reviews && Math.abs(data.score - 100 * review.correct_count! / review.total_questions!) <= .5 ? review.question_reviews : null;
  const breakdown = rows ? Array.from(new Set(rows.map(reviewFocus))).map(name => {
    const group = rows.filter(q => reviewFocus(q) === name);
    return { name, correct: group.filter(q => q.is_correct).length, total: group.length };
  }) : [];
  let well: string[] = [], priorities: string[] = [], summary = "";
  if (rows) {
    const correct = rows.filter(q => q.is_correct);
    well = correct.length ? [`You answered ${correct.length} question${correct.length === 1 ? "" : "s"} correctly: ${correct.map(q => `Question ${q.question_index + 1}`).join(", ")}.`, ...breakdown.filter(g => g.correct && g.name !== "Question review").slice(0, 2).map(g => `${g.correct} of ${g.total} correct on questions with a ${g.name.toLowerCase()} focus.`)] : [`You completed ${rows.length === 1 ? "the question" : `all ${rows.length} questions`}. This gives you a clear starting point for your next practice.`];
    const missed = rows.filter(q => !q.is_correct);
    const focuses = Array.from(new Set(missed.map(reviewFocus))).slice(0, 3);
    priorities = focuses.map(f => guidance[f][0].replace(/\b(passage|text|source)\b/g, data.skill === "listening" ? (review?.transcript ? "transcript" : "task context") : "passage"));
    if (!missed.length) priorities = ["All answers were correct on this practice. In your next practice, explain each choice using the source."];
    const successfulFocus = breakdown.filter(g => g.correct && g.name !== "Question review").map(g => g.name.toLowerCase()).join(", ");
    summary = `${band.message} You answered ${correct.length} of ${rows.length} questions correctly. ${successfulFocus ? `Your correct answers included questions with a ${successfulFocus} focus. ` : ""}${missed.length ? `Review ${missed.slice(0, 3).map(q => `Question ${q.question_index + 1}`).join(", ")} first. ${priorities[0]}` : "Review why each answer works, then try another practice for a new challenge."}`;
  } else if (!objective && review?.criteria_reviews) {
    const criteria = review.criteria_reviews;
    well = criteria.filter(c => c.score >= 60).sort((a,b) => b.score-a.score).slice(0, 2).map(c => `${c.criterion}: ${c.what_was_good}`);
    if (!well.length) well = ["You completed a response. Use the criterion feedback to choose a manageable next step."];
    priorities = criteria.filter(c => c.issue || c.score < 75).sort((a,b) => a.score-b.score).slice(0, 3).map(c => `${c.criterion}: ${c.practice_tip}`);
    if (!priorities.length) priorities = ["Review the criterion feedback and apply its advice to your next response."];
    summary = `${band.message} ${data.skill === "speaking" ? "This evaluation covers the content and language of your transcript only." : "This evaluation covers your written response."} ${priorities[0]}`;
    if (data.skill === "writing" && [3, 4].includes(review.version)) {
      well = review.criteria_reviews.filter(c => !c.issue && c.score >= 60).map(c => `${c.criterion}: ${c.what_was_good}`).slice(0, 2);
      if (!well.length) well = ["Your submitted writing is available in the review."];
      priorities = review.criteria_reviews.filter(c => c.issue).map(c => c.guidance ?? c.practice_tip).slice(0, 3);
      summary = `AI relevance assessment: ${review.assessment!.relevance.status.replace(/_/g, " ")}. These are model judgments, not independently verified facts.`;
    }
  } else {
    well = data.score >= 60 ? (data.strengths ?? []).filter(s => !/good comprehension/i.test(s)) : [];
    if (!well.length) well = ["This practice is complete. Detailed question or criterion results are unavailable for this saved attempt."];
    priorities = data.improvements?.slice(0, 3) ?? [];
    summary = data.feedback || `${band.message} Open another practice when you are ready.`;
    if (objective) {
      // Preserve historical storage, but do not re-present known mixed-skill
      // templates or infer particular errors from an aggregate score alone.
      well = ["This practice is complete. Detailed answer outcomes are unavailable for this saved attempt."];
      priorities = [data.skill === "reading"
        ? "In your next Reading practice, compare each option with evidence in the passage."
        : "In your next Listening practice, listen for evidence before choosing an option."];
      const canned = /good comprehension|review the passage or replay the audio/i;
      const savedStrengths = (data.strengths ?? []).filter(s => !canned.test(s)
        && !(data.skill === "reading" && /\b(audio|replay|transcript|pronunciation)\b/i.test(s)));
      if (data.score >= 60 && savedStrengths.length) well = savedStrengths.map(s => `Saved feedback: ${s}`);
      const wrongReadingMedia = data.skill === "reading" && /\b(audio|replay|transcript|pronunciation)\b/i.test(data.feedback ?? "");
      summary = data.feedback?.trim() && !canned.test(data.feedback) && !wrongReadingMedia
        ? data.feedback
        : `Saved ${data.skill} score: ${data.score}%. Detailed answers could not be confirmed; question-specific strengths and errors are unavailable.`;
    }
    if (data.skill === "writing" && ([3, 4, 5].includes(data.review?.version ?? 0) || data.review?.ai_assessment)) {
      well = []; priorities = []; summary = "Detailed Writing assessment could not be confirmed. Please reload the saved result.";
    }
  }
  if (data.skill === "writing" && review?.version === 4) {
    well = review.score_explanations!.filter((_, i) => review.assessment!.criteria[i].mode === "NO_ISSUE").map(x => `${x.criterion}: ${x.observations.join(" ")}`).slice(0, 2);
    priorities = review.score_explanations!.filter(x => x.guidance_kind === "SUPPORTED_TARGET").map(x => x.guidance);
    if (!priorities.length) priorities = ["No supported improvement target was identified. Optional criterion-specific practice is available below."];
  }
  if (data.skill === "writing" && review?.version === 5) {
    const a = review.ai_assessment!;
    well = Object.entries(a.criteria).filter(([, r]) => r.strength).map(([n, r]) => `${n}: ${r.strength}`).slice(0, 2);
    priorities = Object.entries(a.criteria).filter(([, r]) => r.guidance).map(([n, r]) => `${n}: ${r.guidance}`);
    summary = `AI relevance assessment: ${a.relevance.status.replace(/_/g, " ")}. ${a.criteria.content.explanation}`;
  }
  return { band, review: objective && !rows ? null : review, rows, breakdown, well, priorities, summary };
}
