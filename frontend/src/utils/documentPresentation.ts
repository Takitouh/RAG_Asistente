export function documentTitle(name?: string | null, type?: string | null, code?: string | null): string {
  const label = name?.trim() ?? '';
  const compact = (value: string) => value.toLowerCase().replace(/[^a-z0-9]/g, '');
  const stem = label.replace(/\.pdf$/i, '');
  if (/\s/.test(stem) && compact(stem) !== compact(code ?? '')) return stem;
  const identifier = code?.trim() || (/^[pf]-?dc-?\d+$/i.test(stem) ? stem : '');
  if (identifier) {
    const formatted = identifier.replace(/^([pf])-?dc-?(\d+)$/i, (_, prefix, number) => `${prefix.toUpperCase()}-DC-${number}`);
    const fallbackType = formatted.startsWith('P-DC-') ? 'Procedimiento' : formatted.startsWith('F-DC-') ? 'Formato' : '';
    return [type?.trim() || fallbackType, formatted].filter(Boolean).join(' ');
  }
  const regulation = /^reglamento[-_ ]?(\d{4})$/i.exec(stem);
  if (regulation) return `Reglamento de Trabajo de Grado ${regulation[1]}`;
  return stem.replace(/[_-]+/g, ' ').trim() || type?.trim() || 'Documento institucional';
}

export function pageLabel(start?: number | null, end?: number | null): string | null {
  const valid = (value?: number | null): value is number => Number.isInteger(value) && Number(value) > 0;
  if (valid(start) && valid(end) && end > start) return `pp. ${start}–${end}`;
  if (valid(start)) return `p. ${start}`;
  return valid(end) ? `p. ${end}` : null;
}

export function authorizedPdf(url?: string | null): string | null {
  return url && /^\/api\/documents\/[0-9a-f]{64}#page=[1-9]\d*$/.test(url) ? url : null;
}
