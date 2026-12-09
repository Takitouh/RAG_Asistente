import { apiClient } from './client';
import { ActiveVersionResponse, HistoryMessage, QueryResponse } from '../types';

const MAX_BODY_BYTES = 16_384;

export async function getActiveVersion(): Promise<ActiveVersionResponse> {
  return apiClient<ActiveVersionResponse>('/api/versions/active');
}

export async function queryNormativa(
  query: string,
  context?: { history: HistoryMessage[]; corpus_fingerprint: string },
): Promise<QueryResponse> {
  let body = JSON.stringify({ query });
  if (context) {
    for (let offset = 0; offset < context.history.length; offset += 2) {
      const candidate = JSON.stringify({
        query, corpus_fingerprint: context.corpus_fingerprint, history: context.history.slice(offset),
      });
      if (new TextEncoder().encode(candidate).byteLength <= MAX_BODY_BYTES) {
        body = candidate;
        break;
      }
    }
  }
  return apiClient<QueryResponse>('/api/query', {
    method: 'POST',
    body,
  });
}

export function getVersionPdfUrl(versionId: string, page?: number): string {
  const base = `/api/admin/versions/${encodeURIComponent(versionId)}/pdf`;
  return page ? `${base}#page=${page}` : base;
}
