
const area = document.getElementById("chatArea");

const form = document.getElementById("chatForm");

const promptBox = document.getElementById("prompt");

const messages = document.getElementById("messages");

let chatId = area?.dataset.chatId || null;


// ADD MESSAGE TO CHAT

function addMessage(role, text) {

    const wrap = document.createElement("div");

    wrap.className = "message " + role;

    const av = document.createElement("div");

    av.className = "message-avatar";

    av.textContent = role === "user" ? "Y" : "✦";

    const content = document.createElement("div");

    content.className = "message-content";

    const name = document.createElement("div");

    name.className = "message-name";

    name.textContent = role === "user" ? "You" : "Sumit AI";

    const body = document.createElement("div");

    body.className = "message-text";

    body.textContent = text;

    content.append(name, body);

    wrap.append(av, content);

    document.getElementById("messages").append(wrap);

    area.scrollTop = area.scrollHeight;

}


// CREATE NEW CHAT

async function ensureChat() {

    if (chatId) return chatId;

    const r = await fetch("/new-chat", {
        method: "POST"
    });

    const d = await r.json();

    chatId = d.chat_id;

    area.dataset.chatId = chatId;

    const w = document.getElementById("welcome");

    if (w) w.remove();

    if (!document.getElementById("messages")) {

        const m = document.createElement("div");

        m.className = "messages";

        m.id = "messages";

        area.append(m);

    }

    history.replaceState({}, "", "/chat/" + chatId);

    return chatId;

}


// SEND MESSAGE TO AI

async function sendMessage(text) {

    if (!text.trim()) return;

    await ensureChat();

    addMessage("user", text);

    const btn = form.querySelector("button");

    btn.disabled = true;

    btn.textContent = "…";

    const typing = document.createElement("div");

    typing.className = "typing";

    typing.id = "typing";

    typing.textContent = "Sumit AI is thinking…";

    document.getElementById("messages").append(typing);

    try {

        const r = await fetch("/api/chat", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                chat_id: chatId,

                message: text

            })

        });

        const d = await r.json();

        typing.remove();

        if (!r.ok) {
            throw new Error(d.error || "Something went wrong");
        }

        addMessage("assistant", d.reply);

    } catch (e) {

        typing.remove();

        addMessage("assistant", "Sorry — " + e.message);

    }

    btn.disabled = false;

    btn.textContent = "↑";

    promptBox.focus();

}


// CHAT FORM SUBMIT

form?.addEventListener("submit", e => {

    e.preventDefault();

    const t = promptBox.value;

    promptBox.value = "";

    sendMessage(t);

});


// ENTER KEY TO SEND MESSAGE

promptBox?.addEventListener("keydown", e => {

    if (e.key === "Enter" && !e.shiftKey) {

        e.preventDefault();

        form.requestSubmit();

    }

});


// NEW CHAT BUTTON

document.getElementById("newChat")?.addEventListener("click", () => {

    chatId = null;

    area.dataset.chatId = "";

    area.innerHTML = `

        <div class="welcome" id="welcome">

            <div class="welcome-icon">✦</div>

            <p class="eyebrow">
                A LITTLE HELP, A LOT OF IDEAS
            </p>

            <h1>
                What can I help you
                <br>
                <span>create today?</span>
            </h1>

            <p class="muted">
                Ask a question, learn something new,
                or build your next idea.
            </p>

            <div class="suggestions">

                <button class="suggestion"
                data-prompt="Explain Python loops with simple examples">

                    ⌘

                    <span>
                        <b>Learn Python</b>
                        <small>Understand concepts step by step</small>
                    </span>

                    ↗

                </button>

                <button class="suggestion"
                data-prompt="Help me plan a student management system in Python">

                    ▧

                    <span>
                        <b>Build a project</b>
                        <small>Plan and write useful code</small>
                    </span>

                    ↗

                </button>

                <button class="suggestion"
                data-prompt="Explain data structures in simple language">

                    ◈

                    <span>
                        <b>Study smarter</b>
                        <small>Notes and exam preparation</small>
                    </span>

                    ↗

                </button>

            </div>

        </div>

    `;

});


// SUGGESTED PROMPTS

document.addEventListener("click", e => {

    const b = e.target.closest("[data-prompt]");

    if (b) {

        promptBox.value = b.dataset.prompt;

        form.requestSubmit();

    }

});


// DARK AND LIGHT MODE

document.getElementById("themeToggle")?.addEventListener("click", () => {

    document.body.classList.toggle("light");

    localStorage.setItem(

        "sumitai-theme",

        document.body.classList.contains("light")
            ? "light"
            : "dark"

    );

});


// SAVE THEME

if (localStorage.getItem("sumitai-theme") === "light") {

    document.body.classList.add("light");

}


// SCROLL TO LATEST MESSAGE

if (messages) {

    area.scrollTop = area.scrollHeight;

}
