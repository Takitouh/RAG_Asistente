import { useState, useCallback, useRef } from 'react';
import { ChatMessageItem } from '../types';
import { ApiError } from '../api/client';
import { queryNormativa } from '../api/query';

export function useChat() {
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const inFlight = useRef(false);
  const [currentError, setCurrentError] = useState<string | null>(null);

  const sendMessage = useCallback(async (queryText: string) => {
    const clean = queryText.trim();
    if (clean.length < 3 || clean.length > 1000 || inFlight.current) return;
    inFlight.current = true;

    const userMessageId = `user_${Date.now()}`;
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
      const response = await queryNormativa(clean);

      const assistantMessage: ChatMessageItem = {
        id: `asst_${Date.now()}`,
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
        unanswered_parts: response.unanswered_parts,
        clarification_needed: response.clarification_needed,
        clarification_question: response.clarification_question,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      const unavailable = err instanceof ApiError &&
        (err.status === 0 || [502, 503, 504].includes(err.status) && err.data?.status !== 'technical_error');
      const errorMessages: Record<string, string> = {
        invalid_response: 'El asistente no pudo validar la respuesta generada.',
        provider_unavailable: 'El proveedor de generación está temporalmente indisponible.',
        quota: 'El proveedor alcanzó su límite de uso o cuota.',
        timeout: 'El proveedor agotó el tiempo de espera.',
      };
      const errorKind = err instanceof ApiError ? err.data?.error_kind : undefined;
      const errorMessageText = errorMessages[errorKind] ?? (unavailable
        ? 'El asistente está temporalmente fuera de servicio. Puedes volver a enviar tu pregunta en unos segundos.'
        : 'No pudimos completar la consulta.');
      setCurrentError(errorMessageText);

      const errorMessage: ChatMessageItem = {
        id: `err_${Date.now()}`,
        sender: 'assistant',
        text: errorMessageText,
        timestamp: new Date().toISOString(),
        error: true,
        status: unavailable || errorKind === 'provider_unavailable' ? 'unavailable' : 'technical_error',
      };

      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      inFlight.current = false;
      setIsLoading(false);
    }
  }, []);

  const clearChat = useCallback(() => {
    setMessages([]);
    setCurrentError(null);
  }, []);

  return {
    messages,
    isLoading,
    currentError,
    sendMessage,
    clearChat,
  };
}
