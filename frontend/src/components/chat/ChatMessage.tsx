import React, { useState } from 'react';
import { User, Bot, Copy, Check, Clock, AlertTriangle, ShieldCheck, HelpCircle } from 'lucide-react';
import { ChatMessageItem } from '../../types';
import { authorizedPdf, documentTitle } from '../../utils/documentPresentation';
import { CitationCard } from '../citations/CitationCard';
import { AbstentionAlert } from './AbstentionAlert';
import { AnswerMarkdown } from './AnswerMarkdown';

interface ChatMessageProps {
  message: ChatMessageItem;
}

export const ChatMessage: React.FC<ChatMessageProps> = ({ message }) => {
  const isUser = message.sender === 'user';
  const [copied, setCopied] = useState(false);
  const normalize = (value: string) => value.trim().replace(/\s+/g, ' ');
  const paragraphs = new Set(message.text.split(/\n\s*\n/).map(normalize));
  const pendingParts = [...new Map((message.unanswered_parts ?? [])
    .filter(part => !paragraphs.has(normalize(part)))
    .map(part => [normalize(part), part])).values()];
  const pendingQuestion = message.clarification_question;
  const showQuestion = pendingQuestion && !paragraphs.has(normalize(pendingQuestion))
    && !pendingParts.some(part => normalize(part) === normalize(pendingQuestion));
  const unverified = message.verification_status === 'unavailable';
  const partial = message.status === 'partial' || message.response_type === 'partial';

  const handleCopy = () => {
    if (!navigator.clipboard) return;
    void navigator.clipboard.writeText(message.text).catch(() => setCopied(false));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (isUser) {
    return (
      <div className="flex justify-end my-4">
        <div className="flex items-start gap-2.5 min-w-0 max-w-full sm:max-w-2xl">
          <div className="bg-uts-green-700 text-white rounded-2xl rounded-tr-xs px-4 py-3 shadow-xs">
            <p className="text-sm whitespace-pre-wrap leading-relaxed [overflow-wrap:anywhere]">
              {message.text}
            </p>
            <div className="text-[10px] text-uts-green-200 mt-1 text-right">
              {new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
            </div>
          </div>
          <div className="w-8 h-8 rounded-full bg-slate-200 text-slate-600 flex items-center justify-center shrink-0 mt-0.5">
            <User className="w-4 h-4" />
          </div>
        </div>
      </div>
    );
  }

  // Mensaje de Error Técnico
  if (message.error) {
    return (
      <div className="flex justify-start my-4">
        <div className="flex items-start gap-3 max-w-2xl w-full">
          <div className="w-8 h-8 rounded-full bg-rose-100 text-rose-700 flex items-center justify-center shrink-0 mt-0.5">
            <AlertTriangle className="w-4 h-4" />
          </div>
          <div className="bg-rose-50 border border-rose-200 rounded-2xl rounded-tl-xs p-4 flex-1 shadow-xs text-rose-900" role="alert">
            <div className="font-semibold text-xs uppercase tracking-wider text-rose-800 mb-1">
              {message.status === 'unavailable' ? 'Servicio temporalmente no disponible' : 'Error técnico'}
            </div>
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {message.text}
            </p>
          </div>
        </div>
      </div>
    );
  }

  // Mensaje del Asistente (Respuesta Sustentada o Abstención)
  return (
    <div className="flex justify-start my-4">
      <div className="flex items-start gap-3 max-w-3xl w-full">
        {/* Avatar Asistente */}
        <div className="w-8 h-8 rounded-full bg-uts-green-700 text-white flex items-center justify-center shrink-0 mt-0.5 shadow-xs">
          <Bot className="w-4 h-4 text-uts-gold-400" />
        </div>

        {/* Tarjeta de Contenido */}
        <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-xs p-3 sm:p-5 flex-1 min-w-0 shadow-xs space-y-4">
          {/* Barra de metadatos de la respuesta */}
          {unverified && <p className="text-sm text-amber-800">La respuesta se generó con las fuentes disponibles, pero no fue posible verificar si aborda todos los puntos de tu consulta.</p>}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5 text-xs text-slate-500">
            <div className="flex flex-wrap items-center gap-2">
              {message.document_name ? (
                <span className="inline-flex items-center gap-1 font-medium bg-slate-100 text-slate-700 px-2 py-0.5 rounded text-[11px] border border-slate-200">
                  <ShieldCheck className="w-3.5 h-3.5 text-uts-green-700" />
                  <span>{documentTitle(message.document_name)}</span>
                </span>
              ) : message.response_type === 'greeting' ? (
                <span className="inline-flex items-center gap-1 font-medium bg-uts-green-50 text-uts-green-800 px-2 py-0.5 rounded text-[11px] border border-uts-green-200">
                  <span>Asistente UTS • Orientación Inicial</span>
                </span>
              ) : message.response_type !== 'clarification' && (
                <span className="text-slate-400 text-[11px]">Respuesta general</span>
              )}

              {!unverified && (partial || message.status === 'complete') && (
                <span title={message.status === 'complete' && message.verification_status === 'disabled' ? 'Estado asignado al generar la respuesta' : undefined} className="font-semibold text-slate-700">{partial ? 'Respuesta parcial' : 'Respuesta completa'}</span>
              )}
              {unverified && (
                <span className="rounded border border-amber-200 bg-amber-50 px-2 py-1 text-amber-800">
                  Completitud no verificada
                </span>
              )}
              {message.clarification_needed && (
                <span className="inline-flex items-center gap-1 font-medium bg-blue-50 text-blue-800 px-2 py-0.5 rounded text-[11px] border border-blue-200">
                  <HelpCircle className="w-3.5 h-3.5 text-blue-600" />
                  <span>{message.response_type === 'clarification' ? 'Solicitud de aclaración' : 'Orientación con Aclaración'}</span>
                </span>
              )}
            </div>

            <div className="flex items-center gap-3 text-[11px] text-slate-400">
              {message.latency_ms !== undefined && (
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  <span>{(message.latency_ms / 1000).toFixed(2)}s</span>
                </span>
              )}
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 text-slate-500 hover:text-slate-800 transition-colors p-1 rounded hover:bg-slate-50"
                title="Copiar respuesta"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? 'Copiado' : 'Copiar'}</span>
              </button>
            </div>
          </div>

          {/* Si hubo abstención */}
          {message.abstained ? (
            <AbstentionAlert
              reason={message.abstention_reason}
              messageText={message.text}
              outOfScope={message.status === 'out_of_scope' || message.response_type === 'out_of_scope'}
            />
          ) : (
            /* Texto generado por el LLM */
            <div className="text-slate-800 text-sm sm:text-base leading-relaxed whitespace-pre-wrap font-sans">
              <AnswerMarkdown text={message.text} />
            </div>
          )}

          {partial && (pendingParts.length > 0 || showQuestion) ? (
            <div className="text-sm text-slate-600">
              <p className="font-semibold">Información pendiente</p>
              <ul className="list-disc pl-5">
                {pendingParts.map((part, index) => <li key={index}>{part}</li>)}
              </ul>
              {showQuestion && <p>{pendingQuestion}</p>}
            </div>
          ) : null}

          {/* Sección de Citas Normativas Deterministas */}
          {message.citations && message.citations.length > 0 && (
            <div className="pt-2 border-t border-slate-100 space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-600 font-semibold uppercase tracking-wider">
                <span>Fundamento Normativo ({message.citations.length} referencias oficiales):</span>
              </div>
              {message.citations.some(citation => authorizedPdf(citation.pdf_url)) && (
                <p className="text-xs text-slate-600">Los PDF se abren en otra pestaña. Si el visor no salta a la referencia, consulta la página indicada.</p>
              )}
              <div className="space-y-2">
                {message.citations.map((citation, idx) => (
                  <CitationCard key={idx} citation={citation} index={idx} />
                ))}
              </div>
            </div>
          )}

          {/* Descargo de Responsabilidad */}
          {message.disclaimer && (
            <div className="pt-2 text-[11px] text-slate-400 border-t border-slate-100 italic">
              {message.disclaimer}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
