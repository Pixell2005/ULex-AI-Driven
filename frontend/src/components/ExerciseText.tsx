// Presentation only. Preserve every character; never format passage/evidence offsets.
export function exerciseTextParts(text: string): string[] {
  const markers = [...text.matchAll(/(^|\s)([1-9][0-9]?)([.)])(?=\s+\S)/g)];
  const first = markers.findIndex(marker => {
    if (marker[2] !== "1") return false;
    const before = text.slice(0, marker.index! + marker[1].length);
    return !before.trim() || /[:\n]\s*$/.test(before);
  });
  if (first < 0) return [text];
  const list = markers.slice(first);
  // Ambiguous numbering stays untouched rather than guessing the author's intent.
  if (list.length < 2 || list.some((marker, index) =>
    Number(marker[2]) !== index + 1 || marker[3] !== list[0][3])) return [text];
  const starts = list.map(marker => marker.index! + marker[1].length);
  return [text.slice(0, starts[0]), ...starts.map((start, index) => text.slice(start, starts[index + 1]))];
}

export default function ExerciseText({ text, className = "" }: { text: string; className?: string }) {
  const parts = exerciseTextParts(text);
  return <div className={`whitespace-pre-wrap break-words ${className}`}>
    {parts.map((part, index) => <span key={index} className={index > 0 ? "block mt-2" : undefined}>{part}</span>)}
  </div>;
}
