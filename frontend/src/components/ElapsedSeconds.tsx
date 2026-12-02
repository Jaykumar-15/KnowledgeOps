// Live response-time counter for the loading line (T-054, DESIGN §10.1). It starts
// at 0.0 s for each question and uses the same format as the final response time.
import { useEffect, useState } from "react";

import { formatDuration, META_CLASS } from "./timeFormat";

/**
 * Time since `since`, updated every 0.1 s while shown. Hidden from screen
 * readers: the message list is a live region and would announce every tick.
 */
export default function ElapsedSeconds({ since }: { since: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => {
      setNow(Date.now());
    }, 100);
    return () => {
      clearInterval(timer);
    };
  }, []);
  return (
    <span aria-hidden="true" className={`ml-2 not-italic ${META_CLASS}`}>
      {formatDuration(now - since)}
    </span>
  );
}
