// Browser contract fixture only. All IDs, content, audio bytes and scores are
// deterministic synthetic values. This does not simulate PDF or model quality.
const levels = ["A1", "A2", "B1", "B2", "C1", "C2"];
const skills = ["reading", "listening", "writing", "speaking"] as const;
const id = (suffix: number) => "50000000-0000-4000-8000-" + String(suffix).padStart(12, "0");
const owner = id(1);
const classroom = id(2);
const chapter = id(3);
const material = {
  id: id(4), class_id: classroom, chapter_id: chapter, title: "Synthetic garden lesson",
  file_name: "fixture.pdf", file_size_bytes: 640, description: "An invented lesson for UI testing.",
};
const answer = "I would start by choosing a bright window for the plant. I would check the soil every morning and water it if it was dry. This routine would help me notice changes before the plant began to wilt.";
const passage = "The class put a plant near a sunny window. They checked its soil each morning and watered it when it was dry.";
const questions = Array.from({ length: 5 }, (_, index) => ({
  question_index: index,
  question: "Which option matches the lesson? Question " + (index + 1),
  options: ["They checked the soil.", "They moved the window.", "They watered the books.", "They put the plant in a cupboard."],
}));
const rows = levels.flatMap((level, levelIndex) => skills.map((skill, skillIndex) => {
  const index = 4 * levelIndex + skillIndex;
  const sid = id(100 + index);
  const objective = skill === "reading" || skill === "listening";
  const score = objective ? 100 : 75;
  const evaluation = {
    success: true, session_id: sid, skill, score, feedback: "Synthetic saved feedback.",
    strengths: [], improvements: [], score_breakdown: null, review: null,
  };
  return {
    skill, level, evaluation, saved: evaluation,
    exercise: {
      success: true, session_id: sid, material_id: material.id, level, skill,
      instruction: "Complete the practice from the lesson.", question: objective ? "" : "Describe how you would look after a plant.",
      options: null, script: null, passage: skill === "reading" ? passage : null,
      questions: objective ? questions : [],
    },
    submission: objective ? { answers: { "0": 0, "1": 0, "2": 0, "3": 0, "4": 0 } }
      : skill === "writing" ? { answer } : {},
    session: {
      id: sid, student_id: owner, material_id: material.id, score, skill,
      cefr_level_at_session: level, created_at: new Date(Date.UTC(2026, 0, index + 2)).toISOString(),
    },
    stt: skill === "speaking" ? {
      success: true, session_id: sid, completed: false, version: 1, receipt: id(200 + index), transcript: answer,
    } : undefined,
    // ID3v2.4 header for the frontend gate. Playback is mocked.
    audio: skill === "listening" ? "SUQzBAAAAAAAAA==" : undefined,
    download: { url: "https://offline.invalid/private/synthetic.pdf", expires_in: 300 },
  };
}));

export const syntheticIntegrationFixture = {
  owner, class: classroom, material, rows,
  chapters: [{ id: chapter, class_id: classroom, title: "Synthetic chapter",
    number: 1, sort_order: 1, material_count: 1 }],
  history: [
    ...rows.map(row => row.session),
    ...[50, 51].map(suffix => ({
      id: id(suffix), student_id: owner, material_id: material.id, skill: "reading",
      cefr_level_at_session: "A1", score: 60, created_at: "2025-12-31T00:00:00.000Z",
    })),
  ],
};
