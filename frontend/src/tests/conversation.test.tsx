import { act, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { queryNormativa } from '../api/query';
import { useChat } from '../hooks/useChat';
import { ChatPage } from '../pages/ChatPage';

const initial = 'a'.repeat(64);
const renewed = 'b'.repeat(64);
const question = '¿Quién asigna el director y en qué momento?';
const followUp = '¿Y las otras modalidades?';
const answer = 'Respuesta orientativa.';
const clarification = '¿Podrías indicar a qué situación o tema te refieres?';
const fetchMock = vi.fn<typeof fetch>();

function reply(text = answer, fingerprint = initial, status = 'complete') {
  return new Response(JSON.stringify({
    answer: text, status, corpus_fingerprint: fingerprint, document_name: null,
    citations: [], abstained: false, disclaimer: '',
    clarification_needed: status === 'clarification',
    clarification_question: status === 'clarification' ? text : null,
  }), { headers: { 'Content-Type': 'application/json' } });
}

function sent(index: number) {
  return JSON.parse(fetchMock.mock.calls[index][1]?.body as string);
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

describe('contexto conversacional', () => {
  it('envía la pregunta original y hasta tres intercambios completos', async () => {
    fetchMock.mockImplementation(async () => reply());
    const { result } = renderHook(() => useChat(initial));
    for (const text of [question, followUp, '¿Y en práctica?', '¿Y en monografía?', '¿Y en seminario?']) {
      await act(async () => { await result.current.sendMessage(text); });
    }
    expect(sent(0)).toEqual({ query: question });
    expect(sent(1)).toEqual({
      query: followUp, corpus_fingerprint: initial,
      history: [{ role: 'user', content: question }, { role: 'assistant', content: answer }],
    });
    expect(sent(4).history.filter(({ role }: { role: string }) => role === 'user')).toEqual([
      { role: 'user', content: followUp }, { role: 'user', content: '¿Y en práctica?' },
      { role: 'user', content: '¿Y en monografía?' },
    ]);
  });

  it('conserva la aclaración y excluye turnos fallidos', async () => {
    fetchMock.mockResolvedValueOnce(reply(clarification, initial, 'clarification'))
      .mockResolvedValueOnce(new Response(null, { status: 503 }))
      .mockResolvedValueOnce(reply());
    const { result } = renderHook(() => useChat(initial));
    const ambiguous = '¿Y si me pasa eso qué hago?';
    for (const text of [ambiguous, 'Consulta que falla', 'Me rechazaron la propuesta']) {
      await act(async () => { await result.current.sendMessage(text); });
    }
    expect(result.current.messages[1]).toMatchObject({ status: 'clarification', clarification_needed: true });
    expect(sent(2).history).toEqual([
      { role: 'user', content: ambiguous }, { role: 'assistant', content: clarification },
    ]);
  });

  it('CT07 reinicia una conversación durante una solicitud e ignora la respuesta antigua', async () => {
    let resolveOld!: (response: Response) => void;
    fetchMock.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }))
      .mockResolvedValueOnce(reply('Respuesta nueva'));
    const { result } = renderHook(() => useChat(initial));
    let pending!: Promise<void>;
    act(() => { pending = result.current.sendMessage(question); });
    expect(result.current.isLoading).toBe(true);
    act(() => result.current.clearChat());
    expect(result.current.messages).toEqual([]);
    expect(result.current.isLoading).toBe(false);
    await act(async () => { await result.current.sendMessage(followUp); });
    await act(async () => { resolveOld(reply('Respuesta obsoleta')); await pending; });
    expect(sent(1)).toEqual({ query: followUp });
    expect(result.current.messages.map(message => message.text)).toEqual([followUp, 'Respuesta nueva']);
  });

  it('CT13 invalida los antecedentes de una versión y conserva los de la versión nueva', async () => {
    fetchMock.mockResolvedValueOnce(reply()).mockResolvedValueOnce(reply(answer, renewed))
      .mockResolvedValueOnce(reply(answer, renewed));
    const { result, rerender } = renderHook(useChat, { initialProps: initial });
    await act(async () => { await result.current.sendMessage(question); });
    rerender(renewed);
    await act(async () => { await result.current.sendMessage(followUp); });
    await act(async () => { await result.current.sendMessage('¿Y cuándo?'); });
    expect(sent(1)).toEqual({ query: followUp });
    expect(sent(2)).toMatchObject({ corpus_fingerprint: renewed, history: [{ content: followUp }, { content: answer }] });
  });

  it('CT13 no vuelve a guardar una respuesta del corpus anterior si cambia durante el envío', async () => {
    let resolveOld!: (response: Response) => void;
    fetchMock.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }))
      .mockResolvedValueOnce(reply(answer, renewed));
    const { result, rerender } = renderHook(useChat, { initialProps: initial });
    let pending!: Promise<void>;
    act(() => { pending = result.current.sendMessage(question); });
    rerender(renewed);
    await act(async () => { resolveOld(reply()); await pending; });
    await act(async () => { await result.current.sendMessage(followUp); });
    expect(sent(1)).toEqual({ query: followUp });
  });

  it('CT14 mantiene historiales independientes para chats que comparten el corpus', async () => {
    fetchMock.mockImplementation(async () => reply());
    const first = renderHook(() => useChat(initial));
    const second = renderHook(() => useChat(initial));
    await act(async () => { await first.result.current.sendMessage(question); });
    await act(async () => { await second.result.current.sendMessage('¿Cómo solicito una prórroga?'); });
    await act(async () => { await first.result.current.sendMessage(followUp); });
    expect(sent(1)).toEqual({ query: '¿Cómo solicito una prórroga?' });
    expect(sent(2).history[0].content).toBe(question);
  });

  it('respeta el tamaño HTTP en bytes y conserva los turnos más recientes', async () => {
    fetchMock.mockResolvedValueOnce(reply());
    const pair = [
      { role: 'user' as const, content: '😊'.repeat(1000) },
      { role: 'assistant' as const, content: '😊'.repeat(1600) },
    ];
    await queryNormativa(question, { history: [...pair, ...pair, ...pair], corpus_fingerprint: initial });
    expect(sent(0).history).toEqual(pair);
    expect(new TextEncoder().encode(fetchMock.mock.calls[0][1]?.body as string).length).toBeLessThanOrEqual(16384);
  });

  it('permite iniciar una conversación nueva desde la página del chat', async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({
      active_version: { nombre: 'Reglamento' }, has_active_version: true, corpus_fingerprint: initial,
    }))).mockResolvedValueOnce(reply(clarification, initial, 'clarification'));
    render(<ChatPage />);
    const input = await screen.findByRole('textbox');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, { target: { value: '¿Y si me pasa eso qué hago?' } });
    fireEvent.keyDown(input, { key: 'Enter' });
    expect(await screen.findByText(clarification)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Nueva conversación' }));
    expect(screen.queryByText(clarification)).not.toBeInTheDocument();
  });
});
