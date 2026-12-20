// Opens Stream Mode from its link on the rangefinder page or a yardage book
// (_stream.html). The page loads this apart from app.js, and neither knows of the other,
// so nothing here can stop the rangefinder; without it the link still opens Stream Mode,
// at the first hole. See docs/stream_mode.md.

import { loadSettings } from "./settings.js";

for (const link of document.querySelectorAll("a[data-stream-launch]"))
  link.addEventListener("click", (event) => {
    // the hole shown, which the page keeps in its address; a click that opens a tab or
    // window of its own follows the link to it too
    link.search = window.location.search;
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    const { width, height } = loadSettings().window;
    // one window under the link's target, which a second click brings back
    const opened = window.open(
      link.href,
      link.target,
      `popup,width=${width},height=${height}`,
    );
    if (!opened) return;
    event.preventDefault();
    opened.focus();
  });
