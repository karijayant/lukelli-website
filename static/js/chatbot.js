// Ask Lukelli Chatbot (chatbot.js)

document.addEventListener("DOMContentLoaded", function () {

    // ---------- Saved data names (localStorage keeps the chat while the customer moves between pages) ----------
    const CHAT_HISTORY_KEY = "lukelli_chat_history";  // the conversation
    const CHAT_OPEN_KEY = "lukelli_chat_open";  // whether the panel was open ("1") or closed ("0")

    // ---------- Page elements (from the chat panel in customer-side_base.html) ----------
    const chatWidget = document.getElementById("lukelliChat");  // the Offcanvas panel
    const chatMessages = document.getElementById("chatLog");  // where the messages are shown
    const chatForm = document.getElementById("chatForm");
    const chatInput = document.getElementById("chatInput");
    const chatSend = document.getElementById("chatSend");

    // Stop here on any page without the chat panel
    if (!chatWidget || !chatForm) {
        return;
    }

    const chatPanel = bootstrap.Offcanvas.getOrCreateInstance(chatWidget);  // Bootstrap's controls for opening and closing
    const apiUrl = chatForm.dataset.apiUrl;  // /api/chatbot, from url_for in the data-api-url attribute


    // ---------- Saving the conversation ----------
    // Each message is saved as {role: "user" or "assistant", text: "..."}
    // try/catch: some browsers (e.g., private windows) block localStorage, and the chat should still work there

    function getHistory() {
        try {
            return JSON.parse(localStorage.getItem(CHAT_HISTORY_KEY)) || [];
        } catch {
            return [];
        }
    }

    function setHistory(history) {
        try {
            localStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(history.slice(-20)));  // keeps only the 20 newest messages
        } catch {
            // Nothing to do: the chat keeps working, it just won't be remembered on the next page
        }
    }


    // ---------- Showing messages ----------

    // Customer's text: shown exactly as typed (same as Terpy), so typing <b> shows "<b>" instead of bold text
    function escapeHtml(text) {
        const div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

    // Assistant's text: escaped like the customer's, then only links to our own pages (addresses starting with "/") are turned
    // back into real links, so an answer can never add a script or a link to another website
    function formatBotText(text) {
        let safe = escapeHtml(text).replace(/"/g, "&quot;");
        safe = safe.replace(/&lt;a href=&quot;(\/[^&\s]*)&quot;&gt;(.*?)&lt;\/a&gt;/g, '<a href="$1">$2</a>');
        safe = safe.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");  // **bold** from Gemini becomes bold text
        return safe.replace(/\n/g, "<br>");  // keeps the answer's line breaks
    }

    // Shows the whole conversation (or the welcome message for a new chat), then scrolls to the newest message
    // Message boxes are styled in chatbot.css (.chat-bubble, .chat-user, .chat-bot, .chat-label)
    function renderHistory() {
        const history = getHistory();

        if (history.length === 0) {
            chatMessages.innerHTML = `
        <div class="chat-bubble chat-bot">
          <div class="chat-label">Lukelli Assistant</div>
          <div>Hi! I'm the Lukelli Assistant. Ask me about our accent walls, pricing, or products in our store.</div>
        </div>
      `;
            return;
        }

        chatMessages.innerHTML = history.map(m => {
            if (m.role === "user") {
                return `
          <div class="chat-bubble chat-user">
            <div class="chat-label">You</div>
            <div>${escapeHtml(m.text)}</div>
          </div>
        `;
            }

            return `
        <div class="chat-bubble chat-bot">
          <div class="chat-label">Lukelli Assistant</div>
          <div>${formatBotText(m.text)}</div>
        </div>
      `;
        }).join("");

        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // "Typing..." box while the assistant is answering (removed by the next renderHistory)
    function showTyping() {
        chatMessages.insertAdjacentHTML("beforeend", `
      <div class="chat-bubble chat-bot chat-typing">
        <div class="chat-label">Lukelli Assistant</div>
        <div>Typing...</div>
      </div>
    `);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }


    // ---------- Opening and closing the panel ----------

    // Remembers whether the panel is open, so the chat stays open on the next page
    function saveOpenState(isOpen) {
        try {
            localStorage.setItem(CHAT_OPEN_KEY, isOpen ? "1" : "0");
        } catch {
            // Nothing to do: the panel just won't reopen on the next page
        }
    }

    // Opens or closes the Offcanvas panel (Bootstrap then runs the shown/hidden listeners below, which save the state)
    function setChatOpen(isOpen) {
        if (isOpen) {
            chatPanel.show();
        } else {
            chatPanel.hide();
        }
    }


    // ---------- Sending a question ----------

    // Adds one message to the saved conversation and shows it
    function addMessage(role, text) {
        const history = getHistory();
        history.push({role, text});
        setHistory(history);
        renderHistory();
    }

    async function sendChatMessage() {
        const message = chatInput.value.trim();
        if (!message) return;

        // The last 8 messages on screen: app.py uses these only to tell whether this is a new chat (empty after Clear chat or
        // End chat); the conversation the chatbot actually reads comes from Chatbot Records on the server
        const priorHistory = getHistory().slice(-8);
        addMessage("user", message);
        chatInput.value = "";
        chatSend.disabled = true;  // stops a second question from being sent before this one is answered
        showTyping();

        try {
            // Send the question, the earlier messages, and the current page to /api/chatbot in app.py as JSON
            const response = await fetch(apiUrl, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    message: message,
                    history: priorHistory,
                    page_context: {path: window.location.pathname, page_title: document.title}
                })
            });

            const data = await response.json();
            addMessage("assistant", data.reply || "Sorry, I'm unavailable right now.");
        } catch {
            // No internet connection or the server did not answer
            addMessage("assistant", "Sorry, I'm unavailable right now.");
        }

        chatSend.disabled = false;
        chatInput.focus();
    }


    // ---------- Clear chat and End chat ----------

    // Clear chat: forgets the conversation and starts over with the welcome message
    function clearChat() {
        setHistory([]);
        renderHistory();
    }

    // End chat: clears the conversation and closes the panel
    function endChat() {
        clearChat();
        setChatOpen(false);
    }


    // ---------- Buttons ----------

    // Send button and the Enter key both submit the form, so one listener handles both (Terpy uses a click listener plus an
    // Enter-key listener; a form submit does the same job and can't send the same question twice)
    chatForm.addEventListener("submit", function (e) {
        e.preventDefault();  // stops the form from reloading the page
        sendChatMessage();
    });
    document.getElementById("chatClear").addEventListener("click", clearChat);
    document.getElementById("chatEnd").addEventListener("click", endChat);

    // The "Ask Lukelli" button and the X close button are handled by Bootstrap; these save the open or closed state either way
    chatWidget.addEventListener("shown.bs.offcanvas", function () {
        saveOpenState(true);
        chatInput.focus();
    });
    chatWidget.addEventListener("hidden.bs.offcanvas", function () {
        saveOpenState(false);
    });


    // ---------- When the page loads ----------
    // Show the saved conversation, and reopen the panel if it was open on the last page (closed by default, same as Terpy)
    renderHistory();
    try {
        if (localStorage.getItem(CHAT_OPEN_KEY) === "1") {
            setChatOpen(true);
        }
    } catch {
        // Storage blocked: the panel starts closed
    }
});