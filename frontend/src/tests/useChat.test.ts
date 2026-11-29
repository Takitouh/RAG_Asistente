import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../api/client';
import { queryNormativa } from '../api/query';
import { useChat } from '../hooks/useChat';

vi.mock('../api/query', () => ({ queryNormativa: vi.fn() }));

describe('errores técnicos de generación', () => {
  it.each([
    [503, 'invalid_response', 'El asistente no pudo validar la respuesta generada.'],
    [503, 'provider_unavailable', 'El proveedor de generación está temporalmente indisponible.'],
    [429, 'quota', 'El proveedor alcanzó su límite de uso o cuota.'],
    [504, 'timeout', 'El proveedor agotó el tiempo de espera.'],
  ])('muestra el mensaje del código %s %s', async (status, errorKind, message) => {
    vi.mocked(queryNormativa).mockRejectedValueOnce(new ApiError('', status, {
      status: 'technical_error',
      error_kind: errorKind,
    }));
    const { result } = renderHook(useChat);
    await act(async () => { await result.current.sendMessage('Consulta de prueba'); });
    expect(result.current.messages[1]).toMatchObject({ text: message, error: true });
    expect(result.current.messages[1].abstained).toBeUndefined();
    expect(result.current.isLoading).toBe(false);
  });
});
