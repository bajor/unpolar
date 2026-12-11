// Records what each behaviour check observed, so the popup and the page can
// read one log, and forwards native messages.
const log = [];
const note = (entry) => {
    log.push({...entry, at: Date.now()});
    // Mirror every observation into the handler's evidence file, so the run is
    // machine readable without reading the page.
    // A swallowed failure here would leave an empty evidence file that looks
    // exactly like a suite that never started, so record it in the page log.
    browser.runtime.sendNativeMessage("org.unpolar.HandlerMemoryProbe",
        {command: "note", run: "behaviours", entry: {...entry, at: Date.now()}})
        .catch((error) => log.push({event: "mirror-failed", of: entry.event,
                                    message: String(error), at: Date.now()}));
};
note({event: "background-started"});

browser.runtime.onMessage.addListener(async (message, sender) => {
    if (message.command === "log") { note(message.entry); return {ok: true}; }
    if (message.command === "read-log") return {log};
    if (message.command === "register-content-script") {
        try {
            const existing = await browser.scripting.getRegisteredContentScripts();
            for (const script of existing) {
                if (script.id === "runtime-registered") {
                    await browser.scripting.unregisterContentScripts({ids: ["runtime-registered"]});
                }
            }
            await browser.scripting.registerContentScripts([{
                id: "runtime-registered", matches: ["https://example.com/*"],
                js: ["registered.js"], persistAcrossSessions: true, runAt: "document_idle"
            }]);
            const after = await browser.scripting.getRegisteredContentScripts();
            note({event: "registered-content-scripts", scripts: after.map((s) => s.id)});
            return {registered: after.map((s) => s.id)};
        } catch (error) { note({event: "register-failed", error: String(error)}); return {error: String(error)}; }
    }
    if (message.command === "list-registered") {
        try {
            const scripts = await browser.scripting.getRegisteredContentScripts();
            return {scripts: scripts.map((s) => s.id)};
        } catch (error) { return {error: String(error)}; }
    }
    if (message.command === "permissions-contains") {
        const result = {};
        for (const origin of message.origins) {
            try { result[origin] = await browser.permissions.contains({origins: [origin]}); }
            catch (error) { result[origin] = String(error); }
        }
        note({event: "permissions-contains", result});
        return result;
    }
    try {
        return await browser.runtime.sendNativeMessage("org.unpolar.HandlerMemoryProbe", message);
    } catch (error) { return {error: String(error)}; }
});
