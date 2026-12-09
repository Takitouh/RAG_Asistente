import { useState, useEffect, useCallback, useRef } from 'react';
import { PublicVersion } from '../types';
import { getActiveVersion } from '../api/query';

export function useActiveVersion() {
  const [activeVersion, setActiveVersion] = useState<PublicVersion | null>(null);
  const [hasActiveVersion, setHasActiveVersion] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [versionChangedWarning, setVersionChangedWarning] = useState<string | null>(null);
  const [corpusFingerprint, setCorpusFingerprint] = useState<string | undefined>();

  const previousCorpusRef = useRef<string | null>(null);

  const fetchVersion = useCallback(async () => {
    try {
      const data = await getActiveVersion();
      const current = data.active_version;
      const corpusSignature = data.corpus_fingerprint ?? JSON.stringify(data.active_corpus ?? (current ? [current] : []));

      // Detectar cambio de versión si ya teníamos una cargada
      if (
        previousCorpusRef.current !== null &&
        previousCorpusRef.current !== corpusSignature
      ) {
        if (current) {
          setVersionChangedWarning(
            `El administrador activó una nueva normativa: "${current.nombre}". Las nuevas consultas utilizarán esta fuente.`
          );
        } else {
          setVersionChangedWarning(
            'El administrador desactivó la normativa activa. No es posible realizar nuevas consultas hasta que se active otra.'
          );
        }
      }

      previousCorpusRef.current = corpusSignature;
      setCorpusFingerprint(data.corpus_fingerprint);
      setActiveVersion(current);
      setHasActiveVersion(data.has_active_version);
      setError(null);
    } catch {
      setHasActiveVersion(false);
      setError('No se pudo comprobar el corpus disponible.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchVersion();
    // Sondeo suave cada 30 segundos para detectar cambios administrativos
    const timer = setInterval(fetchVersion, 30000);
    return () => clearInterval(timer);
  }, [fetchVersion]);

  const dismissWarning = useCallback(() => {
    setVersionChangedWarning(null);
  }, []);

  return {
    activeVersion,
    corpusFingerprint,
    hasActiveVersion,
    isLoading,
    error,
    versionChangedWarning,
    dismissWarning,
    refetchActiveVersion: fetchVersion,
  };
}
