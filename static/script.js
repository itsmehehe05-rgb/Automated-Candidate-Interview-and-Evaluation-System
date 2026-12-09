```javascript
let ws;

// --- Setup Function ---
function startInterview() {
    const role = document.getElementById('jobRole').value.trim();
    if (!role) return alert("Please enter a job role");

    document.getElementById('setup-screen').style.display = 'none';
    document.getElementById('chat-screen').style.display = 'flex';
    document.getElementById('role-display').innerText = role + " Interview";

    const status = document.getElementById('status');
    status.style.color = 'orange';
    status.innerText = '● Connecting...';

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";

    const wsUrl = `${protocol}//${window.location.host}/ws/interview?pos=${encodeURIComponent(role)}`;

    console.log("Connecting to:", wsUrl);

    ws = new WebSocket(wsUrl);

    ws.onopen = function () {
        console.log("Connected to Interview Server");

        status.style.color = 'green';
        status.innerText = '● Connected';
    };

    ws.onmessage = function (event) {
        const data = event.data;

        if (data.startsWith("SYSTEM_TURN:USER")) {
            enableInput(true);
            return;
        }

        if (data.startsWith("SYSTEM_INFO:")) {
            addSystemMessage(data.substring("SYSTEM_INFO:".length));
            return;
        }

        if (data.startsWith("SYSTEM_END:")) {
            addSystemMessage("Interview Finished.");
            enableInput(false);

            status.style.color = 'red';
            status.innerText = '● Finished';

            ws.close();
            return;
        }

        const firstColon = data.indexOf(':');

        if (firstColon > -1) {
            const source = data.substring(0, firstColon);
            const content = data.substring(firstColon + 1);
            addMessage(source, content);
        }
    };

    ws.onerror = function (error) {
        console.error("WebSocket error:", error);

        status.style.color = 'red';
        status.innerText = '● Connection Error';
    };

    ws.onclose = function (event) {
        console.log(
            "WebSocket closed:",
            event.code,
            event.reason,
            "Clean:",
            event.wasClean
        );

        enableInput(false);

        if (status.innerText !== '● Finished') {
            status.style.color = 'red';
            status.innerText = '● Disconnected';
        }
    };
}

// --- Chat Functions ---

function addMessage(source, content) {
    if (source === 'Candidate') return;

    const messagesDiv = document.getElementById('messages');
    const bubble = document.createElement('div');

    let type = 'interviewer';
    if (source === 'Evaluator') type = 'evaluator';

    bubble.className = `message ${type}`;

    const nameSpan = document.createElement('div');
    nameSpan.className = 'sender-name';
    nameSpan.innerText = source;

    const textSpan = document.createElement('div');
    textSpan.innerText = content;

    bubble.appendChild(nameSpan);
    bubble.appendChild(textSpan);

    messagesDiv.appendChild(bubble);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

function addSystemMessage(text) {
    const messagesDiv = document.getElementById('messages');
    const div = document.createElement('div');

    div.style.textAlign = 'center';
    div.style.color = '#9ca3af';
    div.style.fontSize = '0.8rem';
    div.style.margin = '10px 0';
    div.innerText = text;

    messagesDiv.appendChild(div);
}

function sendMsg() {
    const input = document.getElementById('msgInput');
    const text = input.value.trim();

    if (!text) return;

    if (!ws || ws.readyState !== WebSocket.OPEN) {
        alert("Connection is not ready. Please wait or restart the interview.");
        return;
    }

    const messagesDiv = document.getElementById('messages');
    const bubble = document.createElement('div');

    bubble.className = 'message user';
    bubble.innerText = text;

    messagesDiv.appendChild(bubble);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;

    ws.send(text);

    input.value = '';
    enableInput(false);
}

function enableInput(enabled) {
    const input = document.getElementById('msgInput');
    input.disabled = !enabled;

    if (enabled) input.focus();
}

// --- Enter Key Handler ---

document.getElementById('msgInput').addEventListener("keypress", function (event) {
    if (event.key === "Enter") {
        sendMsg();
    }
});
