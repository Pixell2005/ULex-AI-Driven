import type { ExerciseQuestion } from "../src/lib/backend";
const question = (text: string, options = ["At dawn", "At noon", "In the evening", "At midnight"]): ExerciseQuestion => ({ question_index: 0, question: text, options });
const short = question("When does the group meet?");
const long = question("Which explanation best describes the relationship between the group's plans and the events described in the passage? ".repeat(5), ["The group changes its plans because the weather forecast suggests heavy rain and the outdoor location would be unsuitable. ".repeat(3), "They retain their original schedule while making a different arrangement for transportation. ".repeat(3), "They decide to divide the activity over two days so each person can attend at a convenient time. ".repeat(3), "They postpone every activity until the next week despite having already prepared the necessary equipment. ".repeat(3)]);
const prose = "The group met in the village garden. They planted flowers together because they wanted a welcoming place for visitors. Afterward, they shared lunch and planned their next meeting. ";
const dialogue = "Mira: When do you arrive?\nNoah: I usually arrive before sunrise.\nMira: Why do you come early?\nNoah: It helps me prepare the garden before the visitors arrive.";
export const cases = [
  { name: "short-short", passage: prose, questions: [short] },
  { name: "long-short", passage: Array(22).fill(prose).join("\n\n"), questions: [short] },
  { name: "short-long", passage: prose, questions: [long] },
  { name: "long-long", passage: Array(22).fill(prose).join("\n\n"), questions: [long] },
  { name: "dialogue", passage: Array(5).fill(dialogue).join("\n\n"), questions: [short] },
  { name: "prose", passage: Array(4).fill(prose).join("\n\n"), questions: [short] },
  { name: "mixed", passage: `${prose}\n\n${dialogue}\n\n- Bring a hat.\n- Bring water.\n\n${prose}`, questions: [short] },
  { name: "unbroken-option", passage: prose, questions: [question("Choose a label.", ["x".repeat(300), "Normal", "Other", "Last"])] },
];
export const navigationQuestions = [short, long, short, { ...long, question: "Which reason is given?" }, short].map((q, i) => ({ ...q, question_index: i }));
