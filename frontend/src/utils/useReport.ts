import { useEffect, useState } from 'react';
import { api } from './api';

export function useReport<T>(url: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api.get<T>(url, { signal: controller.signal })
      .then(response => { if (!controller.signal.aborted) setData(response.data); })
      .catch(error => { if (!controller.signal.aborted) setError(error); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [url, revision]);

  function refresh() {
    setLoading(true);
    setError(undefined);
    setRevision(value => value + 1);
  }

  return { data, loading, error, refresh };
}
