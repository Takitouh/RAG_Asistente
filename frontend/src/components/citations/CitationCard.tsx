import React from 'react';
import { ExternalLink } from 'lucide-react';
import { authorizedPdf, documentTitle, pageLabel } from '../../utils/documentPresentation';
import { Citation } from '../../types';

interface CitationCardProps {
  citation: Citation;
  index: number;
}

export const CitationCard: React.FC<CitationCardProps> = ({ citation, index }) => {
  const pages = pageLabel(citation.page_start, citation.page_end);
  const source = [
    citation.tipo, citation.codigo, citation.version_institucional && `Versión ${citation.version_institucional}`,
    citation.acuerdo && `Acuerdo ${citation.acuerdo}`,
  ].filter(Boolean);
  const pdf = authorizedPdf(citation.pdf_url);

  return (
    <article className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm space-y-2 [overflow-wrap:anywhere]">
      <h3 className="font-semibold text-slate-900">[{index + 1}] {documentTitle(citation.document_name, citation.tipo, citation.codigo)}</h3>
      {source.length > 0 && <p className="text-xs text-slate-700">{source.join(' · ')}</p>}
      {citation.location_hint && <p className="text-xs text-slate-700">{citation.location_hint.replace(/\s*\(págs?\.\s*\d+(?:\s*[-–]\s*\d+)?\)/gi, '')}</p>}
      {pages && <p className="text-xs font-medium text-slate-700">{pages}</p>}
      <details className="rounded-lg bg-white border border-slate-200">
        <summary className="cursor-pointer px-3 py-2.5 font-medium text-uts-green-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-uts-green-700 rounded-lg">
          Ver el fragmento que respalda la respuesta
        </summary>
        <blockquote className="border-t border-slate-200 px-3 py-3 text-slate-800 leading-relaxed whitespace-pre-wrap">
          {citation.texto_fragmento}
        </blockquote>
      </details>
      {pdf && (
        <>
          <a href={pdf} target="_blank" rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 py-2 font-medium text-uts-green-800 underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-uts-green-700">
            Abrir PDF oficial <ExternalLink aria-hidden="true" className="w-3.5 h-3.5" />
          </a>
        </>
      )}
    </article>
  );
};
