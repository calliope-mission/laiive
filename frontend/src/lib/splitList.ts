/** "Torino, Girona" → ["Torino", "Girona"]: trimmed, empties and repeats dropped. */
export function splitList(text: string): string[] {
  const out: string[] = [];
  for (const part of text.split(",")) {
    const item = part.trim();
    if (item && !out.some((seen) => seen.toLowerCase() === item.toLowerCase())) out.push(item);
  }
  return out;
}
