import { useEffect, useState } from "react";

const KEY = "astra.nightMode";

function read(): boolean {
  try {
    return globalThis.localStorage?.getItem(KEY) === "1";
  } catch {
    return false;
  }
}

/** Red night mode: a red multiply overlay over the whole app keeps only red light,
 * preserving dark adaptation at the eyepiece. Remembered per browser. */
export function useNightMode(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(read);
  useEffect(() => {
    try {
      globalThis.localStorage?.setItem(KEY, on ? "1" : "0");
    } catch {
      /* storage unavailable: still works for this page view */
    }
  }, [on]);
  return [on, setOn];
}
