import { useCallback, useEffect, useState } from "react";

/** Load data when the component appears. Gives { data, error, reload, setData }. */
export function useLoad(load, deps) {
  const [state, setState] = useState({ data: null, error: null });
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the caller lists what `load` depends on
  const fetcher = useCallback(load, deps);

  const reload = useCallback(() => {
    let current = true;
    setState((s) => ({ ...s, error: null }));
    fetcher().then(
      (data) => current && setState({ data, error: null }),
      (error) => current && setState((s) => ({ ...s, error })),
    );
    return () => {
      current = false;
    };
  }, [fetcher]);

  useEffect(() => reload(), [reload]);
  const setData = useCallback((change) => setState((s) => ({ ...s, data: change(s.data) })), []);
  return { ...state, reload, setData };
}
