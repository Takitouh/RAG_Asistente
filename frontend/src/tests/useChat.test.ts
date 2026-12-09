import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../api/client';
import { queryNormativa } from '../api/query';
import { QueryResponse } from '../types';
import { useChat } from '../hooks/useChat';

vi.mock('../api/query', () => ({ queryNormativa: vi.fn() }));

const question = 'Consulta de prueba';
const response: QueryResponse = {
  status: 'complete', answer: 'Respuesta validada.', document_name: null, citations: [],
  abstained: false, abstention_reason: null, disclaimer: '', latency_ms: 12, response_type: 'normative',
  corpus_fingerprint: 'a'.repeat(64),
};
const invalid = new ApiError('Excepción privada', 503, {
  status: 'technical_error', error_kind: 'invalid_response',
  answer: 'No pude generar una respuesta confiable en este momento. Intenta nuevamente o reformula tu pregunta.',
});

describe('errores técnicos de generación', () => {
  it.each([
    [503, 'invalid_response', 'technical_error'],
    [503, 'provider_unavailable', 'unavailable'],
    [429, 'quota', 'unavailable'],
    [504, 'timeout', 'unavailable'],
  ])('muestra el mensaje público de la API para %s %s', async (status, errorKind, designStatus) => {
    const message = 'Mensaje comprensible de la API.';
    vi.mocked(queryNormativa).mockRejectedValueOnce(new ApiError('Contenido privado', status, {
      status: 'technical_error', error_kind: errorKind, answer: message,
    }));
    const { result } = renderHook(useChat);
    await act(async () => { await result.current.sendMessage(question); });
    expect(result.current.messages[1]).toMatchObject({ text: message, error: true, status: designStatus });
    expect(result.current.messages[1].abstained).toBeUndefined();
  });

  it('usa el mensaje de respaldo ante una falla de red o un error sin respuesta pública', async () => {
    vi.mocked(queryNormativa).mockRejectedValueOnce(new ApiError('Dirección interna del servicio', 0));
    const { result } = renderHook(useChat);
    await act(async () => { await result.current.sendMessage(question); });
    expect(result.current.messages[1]).toMatchObject({
      text: 'El asistente no está disponible en este momento. Vuelve a enviar tu pregunta en unos instantes.',
      error: true,
    });
  });

  it('ET16 permite seguir consultando y excluye el turno fallido del historial', async () => {
    const query = vi.mocked(queryNormativa);
    query.mockClear().mockResolvedValueOnce(response).mockRejectedValueOnce(invalid).mockResolvedValueOnce(response);
    const { result } = renderHook(useChat);
    for (const text of ['Consulta anterior', question, 'Siguiente consulta']) {
      await act(async () => { await result.current.sendMessage(text); });
    }
    expect(result.current.messages.map((message) => message.text)).toEqual([
      'Consulta anterior', response.answer, question, invalid.data.answer, 'Siguiente consulta', response.answer,
    ]);
    expect(query.mock.calls[2][1]?.history).toEqual([
      { role: 'user', content: 'Consulta anterior' }, { role: 'assistant', content: response.answer },
    ]);
    expect(result.current.currentError).toBeNull();
    expect(result.current.isLoading).toBe(false);
  });

  it.each(['resolve', 'reject'])('ET17 ignora un turno pendiente tras reiniciar (%s)', async (outcome) => {
    let resolve!: (value: QueryResponse) => void;
    let reject!: (reason: Error) => void;
    vi.mocked(queryNormativa).mockImplementationOnce(() => new Promise((yes, no) => {
      resolve = yes;
      reject = no;
    })).mockResolvedValueOnce(response);
    const { result } = renderHook(useChat);
    let first!: Promise<void>;
    act(() => { first = result.current.sendMessage(question); });
    act(() => { result.current.clearChat(); });
    await act(async () => { await result.current.sendMessage('Nueva conversación'); });
    await act(async () => {
      if (outcome === 'resolve') resolve({ ...response, answer: 'Respuesta anterior' });
      else reject(invalid);
      await first;
    });
    expect(result.current.messages.map((message) => message.text)).toEqual(['Nueva conversación', response.answer]);
    expect(result.current.currentError).toBeNull();
    expect(result.current.isLoading).toBe(false);
  });
});

it('VF15 excluye el aviso técnico del historial tras una respuesta conservada', async () => {
  const query = vi.mocked(queryNormativa);
  query.mockReset().mockResolvedValueOnce({ ...response, verification_status: 'unavailable' }).mockResolvedValueOnce(response);
  const { result } = renderHook(useChat);
  await act(async () => { await result.current.sendMessage('Primera pregunta'); });
  await act(async () => { await result.current.sendMessage('Segunda pregunta'); });
  expect(JSON.stringify(query.mock.calls[1])).not.toContain('Completitud no verificada');
  expect(JSON.stringify(query.mock.calls[1])).not.toContain('verification_status');
});
