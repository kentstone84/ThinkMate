#!/usr/bin/env python3
"""
ThinkMate Web Interface

A clean, minimal web interface for ThinkMate.
Run with: python web_app.py
Then open: http://localhost:5000
"""

from flask import Flask, render_template_string, request, jsonify, session
import secrets
from thinkmate import ThinkMate

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

# Store ThinkMate instances per session
sessions = {}

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ThinkMate - A Cognitive Companion for Hard Decisions</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        :root {
            --bg: #0a0a0f;
            --surface: #12121a;
            --surface-light: #1a1a25;
            --border: #2a2a3a;
            --text: #e0e0e8;
            --text-dim: #8888a0;
            --accent: #6366f1;
            --accent-dim: #4f46e5;
            --success: #10b981;
            --warning: #f59e0b;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg);
            color: var(--text);
            min-height: 100vh;
            line-height: 1.6;
        }
        
        .container {
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            min-height: 100vh;
            display: flex;
            flex-direction: column;
        }
        
        header {
            text-align: center;
            padding: 40px 0 30px;
            border-bottom: 1px solid var(--border);
            margin-bottom: 30px;
        }
        
        h1 {
            font-size: 2.5rem;
            font-weight: 300;
            letter-spacing: -0.02em;
            margin-bottom: 10px;
        }
        
        h1 span {
            color: var(--accent);
        }
        
        .tagline {
            color: var(--text-dim);
            font-size: 1.1rem;
        }
        
        /* Start Screen */
        .start-screen {
            flex: 1;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            text-align: center;
            padding: 40px;
        }
        
        .start-screen p {
            color: var(--text-dim);
            max-width: 500px;
            margin-bottom: 30px;
            font-size: 1.1rem;
        }
        
        .topic-input {
            width: 100%;
            max-width: 500px;
        }
        
        .topic-input input {
            width: 100%;
            padding: 16px 20px;
            font-size: 1.1rem;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            color: var(--text);
            outline: none;
            transition: border-color 0.2s;
        }
        
        .topic-input input:focus {
            border-color: var(--accent);
        }
        
        .topic-input input::placeholder {
            color: var(--text-dim);
        }
        
        .start-btn {
            margin-top: 20px;
            padding: 14px 40px;
            font-size: 1rem;
            background: var(--accent);
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            transition: background 0.2s;
        }
        
        .start-btn:hover {
            background: var(--accent-dim);
        }
        
        /* Chat Interface */
        .chat-container {
            display: none;
            flex: 1;
            flex-direction: column;
        }
        
        .chat-container.active {
            display: flex;
        }
        
        .topic-banner {
            background: var(--surface);
            padding: 15px 20px;
            border-radius: 12px;
            margin-bottom: 20px;
            border: 1px solid var(--border);
        }
        
        .topic-banner .label {
            font-size: 0.8rem;
            color: var(--text-dim);
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        
        .topic-banner .topic {
            font-size: 1.1rem;
            margin-top: 5px;
        }
        
        .messages {
            flex: 1;
            overflow-y: auto;
            padding: 20px 0;
            display: flex;
            flex-direction: column;
            gap: 20px;
        }
        
        .message {
            display: flex;
            gap: 12px;
            animation: fadeIn 0.3s ease;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .message.user {
            flex-direction: row-reverse;
        }
        
        .avatar {
            width: 36px;
            height: 36px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1rem;
            flex-shrink: 0;
        }
        
        .message.thinkmate .avatar {
            background: var(--accent);
        }
        
        .message.user .avatar {
            background: var(--surface-light);
        }
        
        .message-content {
            background: var(--surface);
            padding: 14px 18px;
            border-radius: 16px;
            max-width: 70%;
            border: 1px solid var(--border);
        }
        
        .message.user .message-content {
            background: var(--surface-light);
        }
        
        .input-area {
            padding: 20px 0;
            border-top: 1px solid var(--border);
        }
        
        .input-wrapper {
            display: flex;
            gap: 12px;
        }
        
        .input-wrapper textarea {
            flex: 1;
            padding: 14px 18px;
            font-size: 1rem;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            color: var(--text);
            outline: none;
            resize: none;
            font-family: inherit;
            line-height: 1.5;
            min-height: 50px;
            max-height: 150px;
        }
        
        .input-wrapper textarea:focus {
            border-color: var(--accent);
        }
        
        .send-btn {
            padding: 14px 24px;
            background: var(--accent);
            color: white;
            border: none;
            border-radius: 12px;
            cursor: pointer;
            font-size: 1rem;
            transition: background 0.2s;
        }
        
        .send-btn:hover {
            background: var(--accent-dim);
        }
        
        .send-btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }
        
        /* Sidebar */
        .sidebar {
            position: fixed;
            right: 20px;
            top: 50%;
            transform: translateY(-50%);
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        
        .sidebar-btn {
            width: 44px;
            height: 44px;
            border-radius: 50%;
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-dim);
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.2rem;
            transition: all 0.2s;
        }
        
        .sidebar-btn:hover {
            border-color: var(--accent);
            color: var(--accent);
        }
        
        /* Modal */
        .modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0,0,0,0.8);
            align-items: center;
            justify-content: center;
            z-index: 100;
        }
        
        .modal.active {
            display: flex;
        }
        
        .modal-content {
            background: var(--surface);
            padding: 30px;
            border-radius: 16px;
            max-width: 500px;
            width: 90%;
            max-height: 80vh;
            overflow-y: auto;
            border: 1px solid var(--border);
        }
        
        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        
        .modal-header h2 {
            font-size: 1.3rem;
            font-weight: 500;
        }
        
        .close-btn {
            background: none;
            border: none;
            color: var(--text-dim);
            font-size: 1.5rem;
            cursor: pointer;
        }
        
        .insight-item {
            padding: 12px 0;
            border-bottom: 1px solid var(--border);
            color: var(--text);
        }
        
        .insight-item:last-child {
            border-bottom: none;
        }
        
        .status-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
        }
        
        .status-item {
            background: var(--surface-light);
            padding: 15px;
            border-radius: 8px;
        }
        
        .status-item .label {
            font-size: 0.8rem;
            color: var(--text-dim);
            text-transform: uppercase;
            margin-bottom: 5px;
        }
        
        .status-item .value {
            font-size: 1.1rem;
        }
        
        /* Thinking indicator */
        .thinking {
            display: none;
            padding: 20px;
            color: var(--text-dim);
        }
        
        .thinking.active {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .thinking-dots {
            display: flex;
            gap: 4px;
        }
        
        .thinking-dots span {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--accent);
            animation: pulse 1.4s infinite;
        }
        
        .thinking-dots span:nth-child(2) { animation-delay: 0.2s; }
        .thinking-dots span:nth-child(3) { animation-delay: 0.4s; }
        
        @keyframes pulse {
            0%, 80%, 100% { opacity: 0.3; transform: scale(0.8); }
            40% { opacity: 1; transform: scale(1); }
        }
        
        @media (max-width: 768px) {
            .sidebar {
                position: fixed;
                bottom: 100px;
                right: 10px;
                top: auto;
                transform: none;
            }
            
            .message-content {
                max-width: 85%;
            }
            
            h1 {
                font-size: 1.8rem;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🧠 Think<span>Mate</span></h1>
            <p class="tagline">A Cognitive Companion for Hard Decisions</p>
        </header>
        
        <!-- Start Screen -->
        <div class="start-screen" id="startScreen">
            <p>
                I'm here to help you think through a difficult decision. 
                I won't tell you what to do — I'll help you find your own clarity.
            </p>
            <div class="topic-input">
                <input type="text" id="topicInput" placeholder="What decision are you wrestling with?" 
                       onkeypress="if(event.key==='Enter')startSession()">
            </div>
            <button class="start-btn" onclick="startSession()">Let's Think Together</button>
        </div>
        
        <!-- Chat Interface -->
        <div class="chat-container" id="chatContainer">
            <div class="topic-banner">
                <div class="label">Thinking through</div>
                <div class="topic" id="topicDisplay"></div>
            </div>
            
            <div class="messages" id="messages"></div>
            
            <div class="thinking" id="thinking">
                <div class="thinking-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                </div>
                <span>ThinkMate is reflecting...</span>
            </div>
            
            <div class="input-area">
                <div class="input-wrapper">
                    <textarea id="messageInput" placeholder="Share what's on your mind..." 
                              rows="1" onkeypress="handleKeyPress(event)"></textarea>
                    <button class="send-btn" onclick="sendMessage()">Send</button>
                </div>
            </div>
        </div>
    </div>
    
    <!-- Sidebar -->
    <div class="sidebar" id="sidebar" style="display:none;">
        <button class="sidebar-btn" onclick="showInsights()" title="View Insights">💡</button>
        <button class="sidebar-btn" onclick="showStatus()" title="Session Status">📊</button>
        <button class="sidebar-btn" onclick="endSession()" title="End Session">✓</button>
    </div>
    
    <!-- Insights Modal -->
    <div class="modal" id="insightsModal">
        <div class="modal-content">
            <div class="modal-header">
                <h2>💡 Patterns I'm Noticing</h2>
                <button class="close-btn" onclick="closeModal('insightsModal')">&times;</button>
            </div>
            <div id="insightsList"></div>
        </div>
    </div>
    
    <!-- Status Modal -->
    <div class="modal" id="statusModal">
        <div class="modal-content">
            <div class="modal-header">
                <h2>📊 Session Status</h2>
                <button class="close-btn" onclick="closeModal('statusModal')">&times;</button>
            </div>
            <div class="status-grid" id="statusGrid"></div>
        </div>
    </div>
    
    <!-- Summary Modal -->
    <div class="modal" id="summaryModal">
        <div class="modal-content">
            <div class="modal-header">
                <h2>✓ Session Complete</h2>
                <button class="close-btn" onclick="location.reload()">&times;</button>
            </div>
            <div id="summaryContent"></div>
        </div>
    </div>
    
    <script>
        let sessionActive = false;
        
        async function startSession() {
            const topic = document.getElementById('topicInput').value.trim();
            if (!topic) return;
            
            const response = await fetch('/start', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({topic})
            });
            
            const data = await response.json();
            
            document.getElementById('startScreen').style.display = 'none';
            document.getElementById('chatContainer').classList.add('active');
            document.getElementById('sidebar').style.display = 'flex';
            document.getElementById('topicDisplay').textContent = topic;
            
            addMessage(data.response, 'thinkmate');
            sessionActive = true;
            
            document.getElementById('messageInput').focus();
        }
        
        async function sendMessage() {
            const input = document.getElementById('messageInput');
            const message = input.value.trim();
            if (!message || !sessionActive) return;
            
            input.value = '';
            addMessage(message, 'user');
            
            document.getElementById('thinking').classList.add('active');
            
            const response = await fetch('/think', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({thought: message})
            });
            
            const data = await response.json();
            
            document.getElementById('thinking').classList.remove('active');
            addMessage(data.response, 'thinkmate');
        }
        
        function addMessage(text, type) {
            const messages = document.getElementById('messages');
            const div = document.createElement('div');
            div.className = `message ${type}`;
            div.innerHTML = `
                <div class="avatar">${type === 'thinkmate' ? '🧠' : '👤'}</div>
                <div class="message-content">${text}</div>
            `;
            messages.appendChild(div);
            messages.scrollTop = messages.scrollHeight;
        }
        
        function handleKeyPress(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        }
        
        async function showInsights() {
            const response = await fetch('/insights');
            const data = await response.json();
            
            const list = document.getElementById('insightsList');
            if (data.insights.length === 0) {
                list.innerHTML = '<p style="color: var(--text-dim)">Keep sharing your thoughts. Patterns will emerge.</p>';
            } else {
                list.innerHTML = data.insights.map(i => 
                    `<div class="insight-item">• ${i}</div>`
                ).join('');
            }
            
            document.getElementById('insightsModal').classList.add('active');
        }
        
        async function showStatus() {
            const response = await fetch('/status');
            const data = await response.json();
            
            const grid = document.getElementById('statusGrid');
            grid.innerHTML = `
                <div class="status-item">
                    <div class="label">State</div>
                    <div class="value">${data.state || 'exploring'}</div>
                </div>
                <div class="status-item">
                    <div class="label">Thoughts</div>
                    <div class="value">${data.thoughts_processed || 0}</div>
                </div>
                <div class="status-item">
                    <div class="label">Values</div>
                    <div class="value">${data.values_identified?.join(', ') || 'listening...'}</div>
                </div>
                <div class="status-item">
                    <div class="label">Emotional Trend</div>
                    <div class="value">${data.emotional_trend || 'gathering data'}</div>
                </div>
            `;
            
            document.getElementById('statusModal').classList.add('active');
        }
        
        async function endSession() {
            const response = await fetch('/end', {method: 'POST'});
            const data = await response.json();
            
            sessionActive = false;
            
            const content = document.getElementById('summaryContent');
            content.innerHTML = `
                <div class="status-item" style="margin-bottom: 15px;">
                    <div class="label">Duration</div>
                    <div class="value">${data.duration_minutes?.toFixed(1) || 0} minutes</div>
                </div>
                <div class="status-item" style="margin-bottom: 15px;">
                    <div class="label">Values Discovered</div>
                    <div class="value">${data.values_discovered?.join(', ') || 'none detected'}</div>
                </div>
                <div class="status-item" style="margin-bottom: 15px;">
                    <div class="label">Final State</div>
                    <div class="value">${data.final_state || 'exploring'}</div>
                </div>
                <h3 style="margin: 20px 0 10px; font-weight: 500;">Insights</h3>
                ${data.insights?.map(i => `<div class="insight-item">• ${i}</div>`).join('') || '<p>Keep thinking. Clarity takes time.</p>'}
                <p style="margin-top: 20px; color: var(--text-dim); text-align: center;">
                    Trust yourself. You have what you need.
                </p>
            `;
            
            document.getElementById('summaryModal').classList.add('active');
        }
        
        function closeModal(id) {
            document.getElementById(id).classList.remove('active');
        }
        
        // Close modal on outside click
        document.querySelectorAll('.modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    modal.classList.remove('active');
                }
            });
        });
        
        // Auto-resize textarea
        document.getElementById('messageInput').addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = Math.min(this.scrollHeight, 150) + 'px';
        });
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/start', methods=['POST'])
def start():
    data = request.json
    topic = data.get('topic', '')
    
    # Create session ID
    session_id = secrets.token_hex(8)
    session['id'] = session_id
    
    # Create ThinkMate instance
    mate = ThinkMate()
    sessions[session_id] = mate
    
    response = mate.start_session(topic)
    return jsonify({'response': response})

@app.route('/think', methods=['POST'])
def think():
    session_id = session.get('id')
    if not session_id or session_id not in sessions:
        return jsonify({'error': 'No active session'}), 400
    
    mate = sessions[session_id]
    data = request.json
    thought = data.get('thought', '')
    
    mate.think(thought)
    response = mate.respond()
    
    return jsonify({'response': response})

@app.route('/insights')
def insights():
    session_id = session.get('id')
    if not session_id or session_id not in sessions:
        return jsonify({'insights': []})
    
    mate = sessions[session_id]
    return jsonify({'insights': mate.get_insights()})

@app.route('/status')
def status():
    session_id = session.get('id')
    if not session_id or session_id not in sessions:
        return jsonify({})
    
    mate = sessions[session_id]
    return jsonify(mate.get_status())

@app.route('/end', methods=['POST'])
def end():
    session_id = session.get('id')
    if not session_id or session_id not in sessions:
        return jsonify({})
    
    mate = sessions[session_id]
    summary = mate.end_session()
    
    # Cleanup
    del sessions[session_id]
    
    return jsonify(summary)

if __name__ == '__main__':
    print("""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                              THINKMATE                                         ║
║                   A Cognitive Companion for Hard Decisions                     ║
╚═══════════════════════════════════════════════════════════════════════════════╝

Starting web server...
Open http://localhost:5000 in your browser

Press Ctrl+C to stop
""")
    app.run(host='0.0.0.0', port=5000, debug=False)
