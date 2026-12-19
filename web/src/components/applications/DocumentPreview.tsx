/** Read-only, print-like rendering of a CV variant or cover letter (the small Markdown subset the package
 * builder emits: #/##/### headings, "- " bullets and **bold**). Builds React nodes — never injects HTML. */

function inline(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : part);
}

export function DocumentPreview({ text, label }: { text: string; label: string }) {
  const blocks: React.ReactNode[] = [];
  let bullets: string[] = [];
  const flush = () => {
    if (bullets.length) blocks.push(<ul key={`ul-${blocks.length}`} className="list-disc space-y-1 pl-5">{bullets.map((b, i) => <li key={i}>{inline(b)}</li>)}</ul>);
    bullets = [];
  };
  text.split("\n").forEach((raw, i) => {
    const line = raw.trimEnd();
    if (/^\s*[-•*]\s+/.test(line)) { bullets.push(line.replace(/^\s*[-•*]\s+/, "")); return; }
    flush();
    if (!line.trim()) return;
    if (line.startsWith("# ")) blocks.push(<h2 key={i} className="text-2xl font-semibold text-text">{line.slice(2)}</h2>);
    else if (line.startsWith("## ")) blocks.push(<h3 key={i} className="mt-4 border-b border-border pb-1 text-sm font-semibold uppercase tracking-wide text-text">{line.slice(3)}</h3>);
    else if (line.startsWith("### ")) blocks.push(<h4 key={i} className="mt-2 font-semibold text-text">{inline(line.slice(4))}</h4>);
    else blocks.push(<p key={i}>{inline(line)}</p>);
  });
  flush();
  return (
    <article aria-label={label} className="space-y-2 rounded-md border border-border bg-surface p-6 text-sm leading-relaxed text-text">
      {blocks}
    </article>
  );
}
