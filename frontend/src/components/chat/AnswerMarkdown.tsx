function inline(text: string) {
  return text.split(/(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*]+\*|_[^_]+_)/g).map((part, index) => {
    if (/^(\*\*|__)/.test(part) && part.length > 4) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    if (/^`.+`$/.test(part)) return <code key={index}>{part.slice(1, -1)}</code>;
    if (/^(\*.*\*|_.*_)$/.test(part) && part.length > 2) return <em key={index}>{part.slice(1, -1)}</em>;
    return part;
  });
}

export function AnswerMarkdown({ text }: { text: string }) {
  return <div className="space-y-2 [overflow-wrap:anywhere]">{text.split(/\n{2,}/).map((block, index) => {
    const lines = block.split('\n');
    const bullets = /^\s*[-*+]\s+/;
    const numbers = /^\s*\d+[.)]\s+/;
    const marker = lines.every((line) => bullets.test(line)) ? bullets
      : lines.every((line) => numbers.test(line)) ? numbers : null;
    if (marker) {
      const items = lines.map((line, row) => <li key={row}>{inline(line.replace(marker, ''))}</li>);
      return marker === bullets ? <ul key={index} className="list-disc pl-5">{items}</ul>
        : <ol key={index} start={Number(lines[0].match(/\d+/)?.[0])} className="list-decimal pl-5">{items}</ol>;
    }
    if (lines.length === 1 && /^#{1,6}\s/.test(block)) {
      return <h3 key={index} className="font-semibold">{inline(block.replace(/^#{1,6}\s+/, ''))}</h3>;
    }
    return <p key={index} className="whitespace-pre-wrap">{inline(block)}</p>;
  })}</div>;
}
