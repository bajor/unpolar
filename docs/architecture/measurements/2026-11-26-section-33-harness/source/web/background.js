browser.runtime.onMessage.addListener((message) => {
    if (message.command === "start") {
        return browser.runtime.sendNativeMessage("org.unpolar.HandlerMemoryProbe", {
            ...message, command: "idle"
        });
    }
    return browser.runtime.sendNativeMessage("org.unpolar.HandlerMemoryProbe", message);
});
