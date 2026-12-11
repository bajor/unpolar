// Behaviour 4: visibilitychange must fire in every tab when Safari returns.
(() => {
    const seen = [];
    const record = (entry) => {
        seen.push(entry);
        browser.runtime.sendMessage({command: "log", entry: {source: "content", ...entry}});
    };
    record({event: "content-script-ran", url: location.href, hidden: document.hidden});
    document.addEventListener("visibilitychange", () => {
        record({event: "visibilitychange", hidden: document.hidden});
    });
    const panel = document.createElement("pre");
    panel.id = "unpolar-probe-panel";
    panel.style.cssText = "position:fixed;inset:8px;z-index:2147483647;background:#fff;color:#000;font:12px monospace;padding:8px;overflow:auto";
    panel.textContent = "unpolar behaviour probe ready\n";
    const show = (value) => { panel.textContent += JSON.stringify(value) + "\n"; };
    document.documentElement.append(panel);
    window.unpolarProbe = {show, seen};
    const run = async () => {
        show(await browser.runtime.sendMessage({command: "permissions-contains",
            origins: ["https://example.com/*", "https://example.org/*"]}));
        show(await browser.runtime.sendMessage({command: "register-content-script"}));
        show(await browser.runtime.sendMessage({command: "list-registered"}));
        show({native: await browser.runtime.sendMessage({command: "idle", run: `sim-${Date.now()}`})});
        show({suite: "complete"});
    };
    if (location.hash === "#behaviours") run();
})();
