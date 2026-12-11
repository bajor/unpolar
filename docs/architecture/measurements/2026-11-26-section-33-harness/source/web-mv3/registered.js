// Proof that a run-time registered content script ran (behaviour 5).
browser.runtime.sendMessage({command: "log",
    entry: {source: "registered-script", event: "ran", url: location.href}});
const mark = document.createElement("div");
mark.id = "unpolar-registered-script-ran";
mark.textContent = "runtime-registered content script ran";
mark.style.cssText = "position:fixed;bottom:8px;left:8px;z-index:2147483647;background:#0a0;color:#fff;font:12px monospace;padding:4px";
document.documentElement.append(mark);
