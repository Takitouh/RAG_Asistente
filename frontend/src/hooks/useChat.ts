import { useState, useCallback, useEffect, useRef } from 'react';
import { ChatMessageItem, HistoryMessage } from '../types';
import { ApiError } from '../api/client';
import { queryNormativa } from '../api/query';

const MAX_HISTORY_MESSAGES = 6;

export function useChat(corpusFingerprint?: string) {
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const inFlight = useRef<number | null>(null);
  const sequence = useRef(0);
  const observedFingerprint = useRef(corpusFingerprint);
  const context = useRef<{ history: HistoryMessage[]; corpus_fingerprint: string }>();
  const [currentError, setCurrentError] = useState<string | null>(null);

  useEffect(() => {
    observedFingerprint.current = corpusFingerprint;
    if (corpusFingerprint && context.current?.corpus_fingerprint !== corpusFingerprint) {
      context.current = undefined;
    }
  }, [corpusFingerprint]);

  const sendMessage = useCallback(async (queryText: string) => {
    const clean = queryText.trim();
    if (clean.length < 3 || clean.length > 1000 || inFlight.current) return;
    const fingerprintAtStart = observedFingerprint.current;
    const turnId = ++sequence.current;
    inFlight.current = turnId;

    const userMessageId = `user_${turnId}`;
    const userMessage: ChatMessageItem = {
      id: userMessageId,
      sender: 'user',
      text: clean,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);
    setCurrentError(null);

    try {
      const response = await (context.current ? queryNormativa(clean, context.current) : queryNormativa(clean));
      if (inFlight.current !== turnId) return;

      const fingerprint = response.corpus_fingerprint;
      const corpusChanged = observedFingerprint.current !== fingerprintAtStart;
      if (fingerprint && (!corpusChanged || fingerprint === observedFingerprint.current)) {
        const history = context.current?.corpus_fingerprint === fingerprint ? context.current.history : [];
        const answer = response.answer.trim();
        if (answer && response.status !== 'social' && response.status !== 'technical_error') {
          context.current = {
            corpus_fingerprint: fingerprint,
            history: [...history.slice(2 - MAX_HISTORY_MESSAGES),
              { role: 'user', content: clean },
              { role: 'assistant', content: Array.from(answer).slice(0, 1600).join('') },
            ],
          };
        } else if (context.current?.corpus_fingerprint !== fingerprint) {
          context.current = undefined;
        }
      }

      const assistantMessage: ChatMessageItem = {
        id: `asst_${turnId}`,
        sender: 'assistant',
        text: response.answer,
        timestamp: new Date().toISOString(),
        status: response.status,
        document_name: response.document_name,
        citations: response.citations,
        abstained: response.abstained,
        abstention_reason: response.abstention_reason,
        disclaimer: response.disclaimer,
        latency_ms: response.latency_ms,
        response_type: response.response_type,
        verification_status: response.verification_status,
        unanswered_parts: response.unanswered_parts,
        clarification_needed: response.clarification_needed,
        clarification_question: response.clarification_question,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      if (inFlight.current !== turnId) return;
      const data = err instanceof ApiError ? err.data : undefined;
      const unavailable = err instanceof ApiError && (
        err.status === 0 || data?.status === 'unavailable' ||
        ['provider_unavailable', 'quota', 'timeout'].includes(data?.error_kind) ||
        ([502, 503, 504].includes(err.status) && data?.status !== 'technical_error')
      );
      const publicAnswer = data?.status === 'technical_error' && typeof data.answer === 'string'
        ? data.answer.trim() : '';
      const errorMessageText = publicAnswer || (unavailable
        ? 'El asistente no está disponible en este momento. Vuelve a enviar tu pregunta en unos instantes.'
        : 'No pude completar la consulta en este momento. Intenta nuevamente.');
      setCurrentError(errorMessageText);

      const errorMessage: ChatMessageItem = {
        id: `err_${turnId}`,
        sender: 'assistant',
        text: errorMessageText,
        timestamp: new Date().toISOString(),
        error: true,
        status: unavailable ? 'unavailable' : 'technical_error',
      };

      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      if (inFlight.current === turnId) {
        inFlight.current = null;
        setIsLoading(false);
      }
    }
  }, []);

  const clearChat = useCallback(() => {
    inFlight.current = null;
    context.current = undefined;
    setMessages([]);
    setCurrentError(null);
    setIsLoading(false);
  }, []);

  return {
    messages,
    isLoading,
    currentError,
    sendMessage,
    clearChat,
  };
}
