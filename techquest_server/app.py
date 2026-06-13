import os
import json
from flask import Flask, request, jsonify, render_template_string, redirect, url_for, session, send_from_directory
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import secrets

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('data', exist_ok=True)
os.makedirs('data/listening', exist_ok=True)

ADMIN_PASSWORD = "teacher123"

# Файлы данных
ANSWERS_FILE = "data/answers.json"
DEADLINES_FILE = "data/deadlines.json"
FEEDBACK_FILE = "data/feedback.json"
POINTS_FILE = "data/points.json"
BADGES_FILE = "data/badges.json"
LAST_VIEWED_FILE = "data/last_viewed.json"

# Файлы структур заданий
VOCAB_FILE = "data/vocab.json"
GRAMMAR_FILE = "data/grammar.json"
READING_FILE = "data/reading.json"
LISTENING_FILE = "data/listening.json"
SPEAKING_FILE = "data/speaking.json"
PRONUNCIATION_FILE = "data/pronunciation.json"
WRITING_FILE = "data/writing.json"

def init_json(path, default):
    if not os.path.exists(path):
        with open(path, 'w') as f:
            json.dump(default, f, indent=2)

# Инициализация структур с примерами (пустые вопросы, но структура правильная)
init_json(VOCAB_FILE, {"type": "write_word", "data": [{"word": "tech savvy", "definition": "Skilled in digital technology"}]})
init_json(GRAMMAR_FILE, {"type": "transform", "data": [{"prompt": "Rewrite: 'They built a house.' (passive)", "expected": "A house was built by them."}]})
init_json(READING_FILE, {"type": "comprehension_questions", "data": {"text": "Sample text.", "questions": []}})
init_json(LISTENING_FILE, {"type": "listen_and_choose", "data": {"youtube_url": "", "questions": []}})
init_json(SPEAKING_FILE, {"type": "describe_object", "data": {"objects": ["book", "phone"], "prompt": "Describe the object in 30 seconds."}})
init_json(PRONUNCIATION_FILE, {"type": "repeat_word", "data": {"items": ["thought", "though"]}})
init_json(WRITING_FILE, {"type": "essay", "data": {"topic": "Write about your favorite English word", "instructions": "At least 100 words."}})
init_json(ANSWERS_FILE, [])
init_json(DEADLINES_FILE, {})
init_json(FEEDBACK_FILE, [])
init_json(POINTS_FILE, {})
init_json(BADGES_FILE, {})
init_json(LAST_VIEWED_FILE, {})

def load_json(path):
    with open(path, 'r') as f:
        return json.load(f)

def save_json(path, data):
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)

def award_points(name, amount):
    points = load_json(POINTS_FILE)
    points[name] = points.get(name, 0) + amount
    save_json(POINTS_FILE, points)

def award_badge(name, badge):
    badges = load_json(BADGES_FILE)
    if name not in badges:
        badges[name] = []
    if badge not in badges[name]:
        badges[name].append(badge)
        save_json(BADGES_FILE, badges)
        return True
    return False

def check_badges(name):
    answers = load_json(ANSWERS_FILE)
    user_answers = [a for a in answers if a['student_name'] == name]
    if len(user_answers) == 1:
        award_badge(name, "First Submission")
    if len([a for a in user_answers if a['segment'] == 'vocabulary']) >= 5:
        award_badge(name, "Vocabulary Master")
    if len([a for a in user_answers if a['segment'] == 'grammar']) >= 3:
        award_badge(name, "Grammar Guru")
    if len([a for a in user_answers if a['segment'] == 'speaking']) >= 3:
        award_badge(name, "Speaking Star")
    deadlines = load_json(DEADLINES_FILE)
    on_time = True
    for a in user_answers:
        seg = a['segment']
        if seg in deadlines and deadlines[seg].get('end'):
            if datetime.fromisoformat(a['timestamp']) > datetime.fromisoformat(deadlines[seg]['end']):
                on_time = False
                break
    if on_time and len(user_answers) >= 3:
        award_badge(name, "Diligent Learner")
    dates = sorted(set(datetime.fromisoformat(a['timestamp']).date() for a in user_answers))
    max_consecutive = 1
    conseq = 1
    for i in range(1, len(dates)):
        if (dates[i] - dates[i-1]).days == 1:
            conseq += 1
            max_consecutive = max(max_consecutive, conseq)
        else:
            conseq = 1
    if max_consecutive >= 7:
        award_badge(name, "Perfect Week")

def get_leaderboard():
    points = load_json(POINTS_FILE)
    sorted_users = sorted(points.items(), key=lambda x: x[1], reverse=True)[:5]
    return [{"name": name, "points": pts} for name, pts in sorted_users]

def get_activity_chart_data():
    answers = load_json(ANSWERS_FILE)
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=29)
    date_list = [start_date + timedelta(days=i) for i in range(30)]
    date_strs = [d.isoformat() for d in date_list]
    counts = [0] * 30
    for ans in answers:
        ts = ans.get('timestamp')
        if ts:
            try:
                ans_date = datetime.fromisoformat(ts).date()
                if start_date <= ans_date <= end_date:
                    idx = (ans_date - start_date).days
                    counts[idx] += 1
            except:
                pass
    return date_strs, counts

# ------------------- HTML ШАБЛОН УЧЕНИКА (улучшенные сообщения) -------------------
STUDENT_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>engnest · платформа для домашних заданий по английскому</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        @keyframes gradientBG { 0% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } 100% { background-position: 0% 50%; } }
        body {
            background: linear-gradient(125deg, #0f172a, #0b1120, #111827);
            background-size: 200% 200%;
            animation: gradientBG 15s ease infinite;
            font-family: 'Inter', sans-serif;
            color: #f1f5f9;
            padding: 2rem 1.5rem;
            min-height: 100vh;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .logo-area { text-align: center; margin-bottom: 2rem; }
        .logo-text { font-family: 'Outfit', sans-serif; font-size: 3rem; font-weight: 800; color: #eab308; letter-spacing: -0.5px; text-shadow: 0 2px 5px rgba(0,0,0,0.2); }
        .logo-sub { font-size: 0.75rem; color: #94a3b8; margin-top: 0.2rem; }
        .name-card {
            background: rgba(15,23,42,0.5);
            backdrop-filter: blur(16px);
            border-radius: 2rem;
            padding: 0.8rem 1.5rem;
            margin: 1rem 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }
        .name-card input { background: #0f172a; border: 1px solid #3b82f6; border-radius: 2rem; padding: 0.5rem 1rem; width: 250px; color: white; }
        .points { background: #eab308; color: #0f172a; padding: 0.3rem 1rem; border-radius: 2rem; font-weight: bold; }
        .segments { display: flex; flex-wrap: wrap; gap: 1rem; justify-content: center; margin: 1.5rem 0; }
        .segment-card {
            background: rgba(15,23,42,0.5);
            backdrop-filter: blur(12px);
            border-radius: 1.5rem;
            padding: 0.8rem;
            width: 110px;
            text-align: center;
            border: 1px solid rgba(59,130,246,0.4);
            position: relative;
            cursor: pointer;
            transition: 0.2s;
        }
        .segment-card i { font-size: 1.8rem; margin-bottom: 0.3rem; background: linear-gradient(135deg, #c084fc, #3b82f6); -webkit-background-clip: text; background-clip: text; color: transparent; }
        .segment-card h2 { font-size: 0.9rem; }
        .segment-card.active { border-color: #eab308; background: rgba(234,179,8,0.12); }
        .segment-card.disabled { opacity: 0.4; filter: grayscale(0.3); cursor: not-allowed; pointer-events: none; }
        .deadline-indicator { position: absolute; top: 5px; right: 5px; width: 10px; height: 10px; border-radius: 50%; }
        .status-green { background-color: #22c55e; }
        .status-red { background-color: #ef4444; }
        .status-gray { background-color: #6b7280; }
        .unread-dot { position: absolute; top: -4px; right: -4px; width: 12px; height: 12px; background-color: #22c55e; border-radius: 50%; border: 2px solid #0f172a; }
        .content-panel {
            background: rgba(15,25,45,0.6);
            backdrop-filter: blur(20px);
            border-radius: 2rem;
            padding: 1.5rem;
            margin-top: 1.5rem;
            border: 1px solid rgba(59,130,246,0.3);
            display: none;
        }
        .content-panel.active-panel { display: block; animation: fadeSlideUp 0.4s ease; }
        @keyframes fadeSlideUp { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
        .section-title { font-size: 1.4rem; font-weight: 700; border-left: 5px solid #eab308; padding-left: 1rem; margin-bottom: 1.5rem; }
        .task-card { background: #0f172a; border-radius: 1rem; padding: 1rem; margin-bottom: 1rem; border: 1px solid #2d3e5e; }
        input, textarea, select { background: #0f172a; border: 1px solid #3b82f6; border-radius: 0.8rem; padding: 0.5rem; color: white; width: 100%; margin: 0.5rem 0; }
        button, .submit-btn { background: linear-gradient(95deg, #3b82f6, #6366f1); border: none; border-radius: 2rem; padding: 0.5rem 1rem; font-weight: 600; color: white; cursor: pointer; }
        .submit-btn { background: linear-gradient(95deg, #10b981, #059669); width: 100%; margin-top: 1rem; }
        .record-controls { display: flex; gap: 1rem; justify-content: center; margin: 1rem 0; }
        iframe { width: 100%; border-radius: 1rem; margin-bottom: 1rem; }
        .leaderboard-card, .badges-card { background: rgba(15,23,42,0.6); backdrop-filter: blur(20px); border-radius: 2rem; padding: 1rem; margin-bottom: 1rem; border: 1px solid rgba(59,130,246,0.3); }
        .badge-list { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem; }
        .badge-item { background: #2d3748; border-radius: 2rem; padding: 0.2rem 0.8rem; font-size: 0.8rem; color: #eab308; }
        .teacher-comment { background: #1e2a44; border-radius: 1rem; padding: 0.8rem; margin-bottom: 0.8rem; border-left: 4px solid #eab308; }
        table { width: 100%; border-collapse: collapse; margin-top: 0.5rem; }
        th, td { border: 1px solid #334155; padding: 0.4rem; text-align: left; }
        .info-message { background: #1e293b; padding: 1rem; border-radius: 1rem; text-align: center; color: #94a3b8; }
        @media (max-width: 700px) { body { padding: 1rem; } .segment-card { width: 90px; } }
    </style>
</head>
<body>
<div class="container">
    <div class="logo-area">
        <div class="logo-text">engnest</div>
        <div class="logo-sub">homework for English learners</div>
    </div>
    <div class="name-card">
        <i class="fas fa-user-astronaut"></i>
        <input type="text" id="studentName" placeholder="Your full name">
        <div class="points" id="pointsDisplay">Points: 0</div>
    </div>
    <div class="segments" id="segmentsContainer"></div>
    <div id="dynamicPanels"></div>
</div>

<script>
    let periods = {}, vocab = null, grammar = null, reading = null, listening = null, speaking = null, pronunciation = null, writing = null;
    let allFeedback = [], points = 0, badges = [], leaderboard = [], lastViewed = 0, newFeedback = false;
    let audioBlob = null, currentSpeakingObject = "", currentPronunciationWord = "";

    function escapeHtml(str) {
        if (!str) return '';
        return str.replace(/[&<>]/g, function(m) {
            if (m === '&') return '&amp;';
            if (m === '<') return '&lt;';
            if (m === '>') return '&gt;';
            return m;
        });
    }

    function getStatus(key) {
        if (!periods[key]) return "active";
        const p = periods[key];
        const now = new Date();
        if (p.start && new Date(p.start) > now) return "not_started";
        if (p.end && new Date(p.end) < now) return "expired";
        return "active";
    }

    async function fetchData() {
        const name = document.getElementById("studentName").value.trim();
        const res = await fetch(`/api/student-data?name=${encodeURIComponent(name)}`);
        const data = await res.json();
        periods = data.periods;
        vocab = data.vocab; grammar = data.grammar; reading = data.reading; listening = data.listening;
        speaking = data.speaking; pronunciation = data.pronunciation; writing = data.writing;
        allFeedback = data.feedback; points = data.points; badges = data.badges; leaderboard = data.leaderboard; lastViewed = data.lastViewed;
        newFeedback = allFeedback.some(fb => fb.student === name && new Date(fb.timestamp) > new Date(lastViewed));
        renderSegments();
        renderPanels();
        renderLeaderboard();
        renderBadges();
        updatePoints();
    }

    function updatePoints() { document.getElementById("pointsDisplay").innerText = `Points: ${points}`; }

    function renderLeaderboard() {
        let html = '<div class="leaderboard-card"><h3>🏆 Class Top 5</h3><table><thead><tr><th>Rank</th><th>Student</th><th>Points</th><tr></thead><tbody>';
        leaderboard.forEach((item, idx) => {
            html += `<tr><td>${idx+1}</td><td>${escapeHtml(item.name)}</td><td>${item.points}</td></tr>`;
        });
        html += '</tbody></table></div>';
        const old = document.querySelector('.leaderboard-card');
        if (old) old.remove();
        const container = document.getElementById("segmentsContainer");
        if (container) container.insertAdjacentHTML('afterend', html);
    }

    function renderBadges() {
        let html = '<div class="badges-card"><h3>Your Badges</h3><div class="badge-list">';
        badges.forEach(b => { html += `<span class="badge-item">🏅 ${escapeHtml(b)}</span>`; });
        html += '</div></div>';
        const old = document.querySelector('.badges-card');
        if (old) old.remove();
        const container = document.getElementById("segmentsContainer");
        if (container) container.insertAdjacentHTML('afterend', html);
    }

    function renderSegments() {
        const list = ["Vocabulary","Grammar","Speaking","Reading","Listening","Pronunciation","Writing","Feedback"];
        const container = document.getElementById("segmentsContainer");
        container.innerHTML = "";
        list.forEach(seg => {
            const key = seg.toLowerCase();
            const status = getStatus(key);
            const card = document.createElement("div");
            card.className = "segment-card";
            if (status !== "active") card.classList.add("disabled");
            card.setAttribute("data-panel", key);
            let icon = "fa-book-open";
            if (seg === "Grammar") icon = "fa-code";
            else if (seg === "Speaking") icon = "fa-microphone-alt";
            else if (seg === "Reading") icon = "fa-book-open";
            else if (seg === "Listening") icon = "fa-headphones";
            else if (seg === "Pronunciation") icon = "fa-microphone";
            else if (seg === "Writing") icon = "fa-pen-fancy";
            else if (seg === "Feedback") icon = "fa-comment-dots";
            card.innerHTML = `<i class="fas ${icon}"></i><h2>${seg}</h2>`;
            let color = "";
            if (status === "active") color = "green";
            else if (status === "expired") color = "red";
            else if (status === "not_started") color = "gray";
            if (color) {
                const ind = document.createElement("div");
                ind.className = `deadline-indicator status-${color}`;
                card.appendChild(ind);
            }
            if (seg === "Feedback" && newFeedback) {
                const dot = document.createElement("div");
                dot.className = "unread-dot";
                card.appendChild(dot);
            }
            container.appendChild(card);
        });
        attachClick();
        const first = document.querySelector(".segment-card:not(.disabled)");
        if (first) first.click();
    }

    function attachClick() {
        document.querySelectorAll(".segment-card").forEach(card => {
            card.onclick = () => {
                if (card.classList.contains("disabled")) { alert("Not available"); return; }
                const panelId = card.dataset.panel;
                document.querySelectorAll(".content-panel").forEach(p => p.classList.remove("active-panel"));
                const panel = document.getElementById(`panel-${panelId}`);
                if (panel) panel.classList.add("active-panel");
                document.querySelectorAll(".segment-card").forEach(c => c.classList.remove("active"));
                card.classList.add("active");
                if (panelId === "reading") renderReading();
                if (panelId === "listening") renderListening();
                if (panelId === "pronunciation") renderPronunciation();
                if (panelId === "speaking") renderSpeaking();
                if (panelId === "writing") renderWriting();
                if (panelId === "feedback") { renderFeedback(); markFeedbackRead(); }
                if (panelId === "vocabulary") renderVocabulary();
                if (panelId === "grammar") renderGrammar();
            };
        });
    }

    async function markFeedbackRead() {
        const name = document.getElementById("studentName").value.trim();
        if (!name) return;
        await fetch("/api/mark-feedback-read", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
        newFeedback = false;
        const dot = document.querySelector('.segment-card[data-panel="feedback"] .unread-dot');
        if (dot) dot.remove();
    }

    function renderVocabulary() {
        const container = document.getElementById("vocabContainer");
        if (!vocab || !vocab.data || vocab.data.length === 0) { container.innerHTML = '<div class="info-message">No vocabulary tasks. Please ask teacher to add some.</div>'; return; }
        const type = vocab.type;
        const data = vocab.data;
        let html = "";
        if (type === "write_word") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>${escapeHtml(item.definition)}</div><input type="text" class="vocab-answer" data-idx="${i}" placeholder="Your answer..."></div>`; });
        } else if (type === "match") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>Word: <strong>${escapeHtml(item.word)}</strong></div><select class="vocab-answer" data-idx="${i}"><option value="">-- Choose --${data.map((opt, j) => `<option value="${j}">${escapeHtml(opt.definition)}</option>`).join('')}</select></div>`; });
        } else if (type === "multiple_choice") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>${escapeHtml(item.question)}</div><select class="vocab-answer" data-idx="${i}"><option value="">-- Choose --${item.options.map(opt => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`).join('')}</select></div>`; });
        } else if (type === "fill_blank") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>${escapeHtml(item.sentence)}</div><input type="text" class="vocab-answer" data-idx="${i}" placeholder="Your answer..."></div>`; });
        }
        container.innerHTML = html;
    }
    function renderGrammar() {
        const container = document.getElementById("grammarContainer");
        if (!grammar || !grammar.data || grammar.data.length === 0) { container.innerHTML = '<div class="info-message">No grammar tasks. Please ask teacher to add some.</div>'; return; }
        const type = grammar.type;
        const items = grammar.data;
        let html = "";
        items.forEach((item, i) => {
            if (type === "transform") html += `<div class="task-card"><div>${escapeHtml(item.prompt)}</div><textarea class="grammar-answer" data-idx="${i}" rows="2"></textarea></div>`;
            else if (type === "multiple_choice") html += `<div class="task-card"><div>${escapeHtml(item.prompt)}</div><select class="grammar-answer" data-idx="${i}"><option value="">-- Choose --${item.options.split('|').map(opt => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`).join('')}</select></div>`;
            else if (type === "fill_blank") html += `<div class="task-card"><div>${escapeHtml(item.prompt)}</div><input type="text" class="grammar-answer" data-idx="${i}" placeholder="Your answer..."></div>`;
            else if (type === "error_correction") html += `<div class="task-card"><div>${escapeHtml(item.prompt)}</div><textarea class="grammar-answer" data-idx="${i}" rows="2"></textarea></div>`;
        });
        container.innerHTML = html;
    }
    function renderReading() {
        const container = document.getElementById("readingContainer");
        if (!reading || !reading.data) { container.innerHTML = '<div class="info-message">No reading task.</div>'; return; }
        const type = reading.type;
        const data = reading.data;
        let html = "";
        if (type === "comprehension_questions") {
            if (!data.questions || data.questions.length === 0) {
                container.innerHTML = '<div class="info-message">No questions yet. Teacher needs to add them in admin panel.</div>';
                return;
            }
            html = `<div class="reading-text">${escapeHtml(data.text)}</div>`;
            data.questions.forEach((q, i) => {
                html += `<div class="task-card"><div>${escapeHtml(q.text)}</div>`;
                if (q.options && q.options.length) {
                    html += `<select class="reading-answer" data-idx="${i}"><option value="">-- Choose --${q.options.map(opt => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`).join('')}</select>`;
                } else {
                    html += `<input type="text" class="reading-answer" data-idx="${i}" placeholder="Your answer...">`;
                }
                html += `</div>`;
            });
        } else if (type === "true_false_not_given") {
            if (!data.statements || data.statements.length === 0) {
                container.innerHTML = '<div class="info-message">No statements yet. Teacher needs to add them in admin panel.</div>';
                return;
            }
            html = `<div class="reading-text">${escapeHtml(data.text)}</div>`;
            data.statements.forEach((s, i) => { html += `<div class="task-card"><div>${escapeHtml(s.statement)}</div><select class="reading-answer" data-idx="${i}"><option value="">-- Choose --<option value="true">True</option><option value="false">False</option><option value="not_given">Not Given</option></select></div>`; });
        } else if (type === "matching_headings") {
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<div class="info-message">No items for matching headings. Teacher needs to add them.</div>';
                return;
            }
            data.items.forEach((item, i) => { html += `<div class="task-card"><div>Paragraph ${i+1}: ${escapeHtml(item.paragraph)}</div><input type="text" class="reading-answer" data-idx="${i}" placeholder="Enter heading..."></div>`; });
        } else if (type === "gap_fill") {
            if (!data.gaps || data.gaps.length === 0) {
                container.innerHTML = '<div class="info-message">No gaps defined. Teacher needs to add them.</div>';
                return;
            }
            html = `<div class="reading-text">${escapeHtml(data.text)}</div>`;
            data.gaps.forEach((gap, i) => { html += `<div class="task-card"><div>${escapeHtml(gap.sentence)}</div><input type="text" class="reading-answer" data-idx="${i}" placeholder="Your answer..."></div>`; });
        } else {
            container.innerHTML = '<div class="info-message">Unknown reading type.</div>';
            return;
        }
        container.innerHTML = html;
    }
    function renderListening() {
        const container = document.getElementById("listeningContainer");
        if (!listening || !listening.data) { container.innerHTML = '<div class="info-message">No listening task.</div>'; return; }
        const type = listening.type;
        const data = listening.data;
        let html = "";
        if (data.youtube_url) {
            const video_id = data.youtube_url.match(/(?:youtube\\.com\\/watch\\?v=|youtu\\.be\\/)([^&]+)/);
            if (video_id) html += `<iframe src="https://www.youtube.com/embed/${video_id[1]}" frameborder="0" allowfullscreen></iframe>`;
        } else if (data.audio_file) {
            html += `<audio controls src="/uploads/listening/${data.audio_file}" style="width:100%; margin-bottom:1rem;"></audio>`;
        }
        if (type === "listen_and_choose") {
            if (!data.questions || data.questions.length === 0) {
                container.innerHTML = html + '<div class="info-message">No questions yet. Teacher needs to add them in admin panel.</div>';
                return;
            }
            data.questions.forEach((q, i) => { html += `<div class="task-card"><div>${escapeHtml(q.question)}</div><select class="listening-answer" data-idx="${i}"><option value="">-- Choose --${q.options.map(opt => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`).join('')}</select></div>`; });
        } else if (type === "listen_and_fill") {
            if (!data.fill_text) {
                container.innerHTML = html + '<div class="info-message">No fill text provided. Teacher needs to add it.</div>';
                return;
            }
            html += `<textarea class="listening-answer" rows="5" placeholder="Fill in the blanks..."></textarea>`;
        } else {
            container.innerHTML = html + '<div class="info-message">Unknown listening type.</div>';
            return;
        }
        container.innerHTML = html;
    }
    function renderSpeaking() {
        const container = document.getElementById("speakingContainer");
        if (!speaking || !speaking.data) { container.innerHTML = '<div class="info-message">No speaking task.</div>'; return; }
        const type = speaking.type;
        const data = speaking.data;
        if (type === "describe_object") {
            const objects = data.objects || ["book"];
            currentSpeakingObject = objects[Math.floor(Math.random() * objects.length)];
            container.innerHTML = `<div class="task-card"><p><strong>Your random object:</strong> ${escapeHtml(currentSpeakingObject)}</p><p>${escapeHtml(data.prompt)}</p><div class="record-controls"><button id="speakingStart">Start</button><button id="speakingStop" disabled>Stop</button><button id="speakingPlay" disabled>Play</button></div><audio id="speakingAudio" controls style="display:none;"></audio><div id="speakingFeedback"></div></div>`;
            setupSpeakingRecord();
        } else {
            container.innerHTML = `<div class="task-card"><p>Answer the question:</p><textarea id="speakingAnswer" rows="4"></textarea></div>`;
        }
    }
    function renderPronunciation() {
        const container = document.getElementById("pronunciationContainer");
        if (!pronunciation || !pronunciation.data) { container.innerHTML = '<div class="info-message">No pronunciation task.</div>'; return; }
        const type = pronunciation.type;
        const data = pronunciation.data;
        if (type === "repeat_word") {
            const words = data.items || ["example"];
            currentPronunciationWord = words[Math.floor(Math.random() * words.length)];
            container.innerHTML = `<div class="task-card"><p><strong>Say the word:</strong> ${escapeHtml(currentPronunciationWord)}</p><div class="record-controls"><button id="pronStart">Start</button><button id="pronStop" disabled>Stop</button><button id="pronPlay" disabled>Play</button></div><audio id="pronAudio" controls style="display:none;"></audio><div id="pronFeedback"></div></div>`;
            setupPronunciationRecord();
        } else if (type === "read_sentence") {
            container.innerHTML = `<div class="task-card"><p><strong>Read the sentence:</strong> ${escapeHtml(data.sentence)}</p><div class="record-controls"><button id="pronStart">Start</button><button id="pronStop" disabled>Stop</button><button id="pronPlay" disabled>Play</button></div><audio id="pronAudio" controls style="display:none;"></audio><div id="pronFeedback"></div></div>`;
            setupPronunciationRecord();
        } else if (type === "minimal_pairs") {
            const pair = data.items[Math.floor(Math.random() * data.items.length)];
            container.innerHTML = `<div class="task-card"><p><strong>Pronounce both words:</strong> ${escapeHtml(pair)}</p><div class="record-controls"><button id="pronStart">Start</button><button id="pronStop" disabled>Stop</button><button id="pronPlay" disabled>Play</button></div><audio id="pronAudio" controls style="display:none;"></audio><div id="pronFeedback"></div></div>`;
            setupPronunciationRecord();
        }
    }
    function renderWriting() {
        const container = document.getElementById("writingContainer");
        if (!writing || !writing.data) { container.innerHTML = '<div class="info-message">No writing task.</div>'; return; }
        const data = writing.data;
        container.innerHTML = `<div class="task-card"><p><strong>Topic:</strong> ${escapeHtml(data.topic)}</p><p>${escapeHtml(data.instructions)}</p><textarea id="writingAnswer" rows="8"></textarea></div>`;
    }
    function renderFeedback() {
        const container = document.getElementById("feedbackContainer");
        if (!allFeedback.length) { container.innerHTML = '<div class="info-message">No feedback yet.</div>'; return; }
        let html = "";
        allFeedback.forEach(fb => { html += `<div class="teacher-comment"><div><strong>${escapeHtml(fb.segment)}</strong> · ${fb.timestamp.slice(0,16)}</div><div>${escapeHtml(fb.comment)}</div>${fb.score ? `<span>Score: ${fb.score}/10</span>` : ''}</div>`; });
        container.innerHTML = html;
    }

    let mediaRecorder, audioChunks;
    function setupSpeakingRecord() {
        const start = document.getElementById("speakingStart"), stop = document.getElementById("speakingStop"), play = document.getElementById("speakingPlay"), audio = document.getElementById("speakingAudio"), feed = document.getElementById("speakingFeedback");
        if (!start) return;
        start.onclick = async () => {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];
            mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
            mediaRecorder.onstop = () => {
                audioBlob = new Blob(audioChunks, { type: "audio/webm" });
                const url = URL.createObjectURL(audioBlob);
                audio.src = url; audio.style.display = "block"; play.disabled = false; feed.innerHTML = "Ready.";
                stream.getTracks().forEach(t=>t.stop());
            };
            mediaRecorder.start(); start.disabled = true; stop.disabled = false; play.disabled = true; feed.innerHTML = "Recording...";
        };
        stop.onclick = () => { if(mediaRecorder && mediaRecorder.state !== "inactive") { mediaRecorder.stop(); start.disabled = false; stop.disabled = true; } };
        play.onclick = () => { if(audio.src) audio.play(); };
        window.speakingBlob = () => audioBlob;
    }
    function setupPronunciationRecord() {
        const start = document.getElementById("pronStart"), stop = document.getElementById("pronStop"), play = document.getElementById("pronPlay"), audio = document.getElementById("pronAudio"), feed = document.getElementById("pronFeedback");
        if (!start) return;
        start.onclick = async () => {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];
            mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
            mediaRecorder.onstop = () => {
                audioBlob = new Blob(audioChunks, { type: "audio/webm" });
                const url = URL.createObjectURL(audioBlob);
                audio.src = url; audio.style.display = "block"; play.disabled = false; feed.innerHTML = "Ready.";
                stream.getTracks().forEach(t=>t.stop());
            };
            mediaRecorder.start(); start.disabled = true; stop.disabled = false; play.disabled = true; feed.innerHTML = "Recording...";
        };
        stop.onclick = () => { if(mediaRecorder && mediaRecorder.state !== "inactive") { mediaRecorder.stop(); start.disabled = false; stop.disabled = true; } };
        play.onclick = () => { if(audio.src) audio.play(); };
        window.pronBlob = () => audioBlob;
    }

    function checkDeadline(seg) {
        if (periods[seg] && periods[seg].end && new Date(periods[seg].end) < new Date()) {
            alert(`Deadline for ${seg} has passed.`);
            return false;
        }
        return true;
    }

    async function submitSegment(segment, payload) {
        const name = document.getElementById("studentName").value.trim();
        if (!name) { alert("Enter your name"); return; }
        const res = await fetch("/api/submit", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ student_name: name, segment, payload })
        });
        if (res.ok) { alert(`${segment} submitted!`); fetchData(); }
        else alert("Error");
    }
    async function submitVocab() { if (!checkDeadline("vocabulary")) return; let answers = [...document.querySelectorAll(".vocab-answer")].map(el => el.value); await submitSegment("vocabulary", { type: vocab.type, answers }); }
    async function submitGrammar() { if (!checkDeadline("grammar")) return; let answers = [...document.querySelectorAll(".grammar-answer")].map(el => el.value); await submitSegment("grammar", { type: grammar.type, answers }); }
    async function submitReading() { if (!checkDeadline("reading")) return; let answers = [...document.querySelectorAll(".reading-answer")].map(el => el.value); await submitSegment("reading", { type: reading.type, answers }); }
    async function submitListening() { if (!checkDeadline("listening")) return; let answers = [...document.querySelectorAll(".listening-answer")].map(el => el.value); await submitSegment("listening", { type: listening.type, answers }); }
    async function submitSpeaking() { if (!checkDeadline("speaking")) return; const blob = window.speakingBlob?.(); if (!blob) { alert("Record first."); return; } const name = document.getElementById("studentName").value.trim(); const formData = new FormData(); formData.append("segment", "speaking"); formData.append("student_name", name); formData.append("speaking_app", currentSpeakingObject); formData.append("speaking_type", speaking.type); formData.append("audio", blob, "speaking.webm"); const res = await fetch("/api/submit-audio", { method: "POST", body: formData }); if (res.ok) alert("Speaking submitted"); else alert("Error"); await fetchData(); }
    async function submitPronunciation() { if (!checkDeadline("pronunciation")) return; const blob = window.pronBlob?.(); if (!blob) { alert("Record first."); return; } const name = document.getElementById("studentName").value.trim(); const formData = new FormData(); formData.append("segment", "pronunciation"); formData.append("student_name", name); formData.append("pronunciation_word", currentPronunciationWord); formData.append("pronunciation_type", pronunciation.type); formData.append("audio", blob, "pronunciation.webm"); const res = await fetch("/api/submit-audio", { method: "POST", body: formData }); if (res.ok) alert("Pronunciation submitted"); else alert("Error"); await fetchData(); }
    async function submitWriting() { if (!checkDeadline("writing")) return; const text = document.getElementById("writingAnswer")?.value.trim() || ""; await submitSegment("writing", { type: writing.type, text }); }

    function renderPanels() {
        const container = document.getElementById("dynamicPanels");
        container.innerHTML = `
            <div id="panel-vocabulary" class="content-panel"><div class="section-title">Vocabulary</div><div id="vocabContainer"></div><button id="submitVocab" class="submit-btn">Submit Vocabulary</button></div>
            <div id="panel-grammar" class="content-panel"><div class="section-title">Grammar</div><div id="grammarContainer"></div><button id="submitGrammar" class="submit-btn">Submit Grammar</button></div>
            <div id="panel-speaking" class="content-panel"><div class="section-title">Speaking</div><div id="speakingContainer"></div><button id="submitSpeaking" class="submit-btn">Submit Speaking</button></div>
            <div id="panel-reading" class="content-panel"><div class="section-title">Reading</div><div id="readingContainer"></div><button id="submitReading" class="submit-btn">Submit Reading</button></div>
            <div id="panel-listening" class="content-panel"><div class="section-title">Listening</div><div id="listeningContainer"></div><button id="submitListening" class="submit-btn">Submit Listening</button></div>
            <div id="panel-pronunciation" class="content-panel"><div class="section-title">Pronunciation</div><div id="pronunciationContainer"></div><button id="submitPronunciation" class="submit-btn">Submit Pronunciation</button></div>
            <div id="panel-writing" class="content-panel"><div class="section-title">Writing</div><div id="writingContainer"></div><button id="submitWriting" class="submit-btn">Submit Writing</button></div>
            <div id="panel-feedback" class="content-panel"><div class="section-title">Feedback</div><div id="feedbackContainer"></div></div>
        `;
        document.getElementById("submitVocab").onclick = submitVocab;
        document.getElementById("submitGrammar").onclick = submitGrammar;
        document.getElementById("submitSpeaking").onclick = submitSpeaking;
        document.getElementById("submitReading").onclick = submitReading;
        document.getElementById("submitListening").onclick = submitListening;
        document.getElementById("submitPronunciation").onclick = submitPronunciation;
        document.getElementById("submitWriting").onclick = submitWriting;
    }

    document.getElementById("studentName").addEventListener("input", () => { fetchData(); });
    fetchData();
</script>
</body>
</html>
"""

# ------------------- АДМИН-ПАНЕЛЬ (рабочая, без ошибок) -------------------
ADMIN_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>engnest admin</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.min.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { background: linear-gradient(145deg, #0f172a, #0b1120); font-family: 'Inter', system-ui; color: #e2e8f0; padding: 2rem; }
        h1, h2 { color: #eab308; margin-bottom: 1rem; }
        .card { background: rgba(15,23,42,0.6); backdrop-filter: blur(12px); border-radius: 1.8rem; padding: 1.5rem; margin-bottom: 2rem; border: 1px solid rgba(59,130,246,0.3); }
        input, textarea, select { background: #0f172a; border: 1px solid #3b82f6; border-radius: 1rem; padding: 0.5rem; color: white; width: 100%; margin-bottom: 0.8rem; }
        button { background: linear-gradient(95deg, #3b82f6, #6366f1); border: none; border-radius: 2rem; padding: 0.5rem 1.2rem; font-weight: 500; color: white; cursor: pointer; }
        button:hover { filter: brightness(1.05); }
        table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
        th, td { border: 1px solid #334155; padding: 0.5rem; text-align: left; vertical-align: top; }
        .period-group { display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; margin-bottom: 0.8rem; }
        .period-group label { width: 120px; font-weight: 500; }
        .export-btn { background: #10b981; margin-bottom: 1rem; }
        canvas { max-height: 280px; margin-top: 1rem; }
        .remove-btn { background: #ef4444; margin-left: 0.5rem; }
    </style>
</head>
<body>
    <h1>engnest admin dashboard</h1>
    <p><a href="/admin/logout" style="color:#eab308;">Logout</a></p>

    <div class="card">
        <h2>📊 Activity Chart (last 30 days)</h2>
        <canvas id="activityChart"></canvas>
    </div>

    <div class="card">
        <h2>Set Activity Periods for Each Segment</h2>
        <form method="post" action="/admin/set-periods">
            {% for seg in segments %}
            <div class="period-group">
                <label>{{ seg|capitalize }}:</label>
                <input type="datetime-local" name="start_{{ seg }}" value="{{ periods.get(seg, {}).get('start', '') }}">
                <input type="datetime-local" name="end_{{ seg }}" value="{{ periods.get(seg, {}).get('end', '') }}">
            </div>
            {% endfor %}
            <button type="submit">Save Periods</button>
        </form>
    </div>

    <!-- Vocabulary -->
    <div class="card">
        <h2>Vocabulary</h2>
        <form method="post" action="/admin/save-vocab">
            <select name="vocab_type">
                <option value="write_word" {% if vocab.type == 'write_word' %}selected{% endif %}>Write word</option>
                <option value="match" {% if vocab.type == 'match' %}selected{% endif %}>Match</option>
                <option value="multiple_choice" {% if vocab.type == 'multiple_choice' %}selected{% endif %}>Multiple choice</option>
                <option value="fill_blank" {% if vocab.type == 'fill_blank' %}selected{% endif %}>Fill blank</option>
            </select>
            <div id="vocabItems">
                {% if vocab.type == 'write_word' or vocab.type == 'match' %}
                    {% for item in vocab.data %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="vocab_word[]" value="{{ item.word }}" placeholder="Word">
                        <input type="text" name="vocab_definition[]" value="{{ item.definition }}" placeholder="Definition">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif vocab.type == 'multiple_choice' %}
                    {% for item in vocab.data %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="mc_question[]" value="{{ item.question }}" placeholder="Question">
                        <input type="text" name="mc_options[]" value="{{ item.options|join(',') }}" placeholder="Options (comma separated)">
                        <input type="text" name="mc_correct[]" value="{{ item.correct }}" placeholder="Correct answer">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif vocab.type == 'fill_blank' %}
                    {% for item in vocab.data %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <textarea name="fb_sentence[]" rows="2" placeholder="Sentence with ___">{{ item.sentence }}</textarea>
                        <input type="text" name="fb_word[]" value="{{ item.word }}" placeholder="Correct word">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% endif %}
            </div>
            <button type="button" onclick="addVocabItem()">Add item</button>
            <button type="submit">Save Vocabulary</button>
        </form>
    </div>

    <!-- Grammar -->
    <div class="card">
        <h2>Grammar</h2>
        <form method="post" action="/admin/save-grammar">
            <select name="grammar_type">
                <option value="transform" {% if grammar.type == 'transform' %}selected{% endif %}>Transform sentence</option>
                <option value="multiple_choice" {% if grammar.type == 'multiple_choice' %}selected{% endif %}>Multiple choice</option>
                <option value="fill_blank" {% if grammar.type == 'fill_blank' %}selected{% endif %}>Fill blank</option>
                <option value="error_correction" {% if grammar.type == 'error_correction' %}selected{% endif %}>Error correction</option>
            </select>
            <div id="grammarItems">
                {% for item in grammar.data %}
                <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                    <textarea name="grammar_prompt[]" rows="2" placeholder="Prompt">{{ item.prompt }}</textarea>
                    <input type="text" name="grammar_expected[]" value="{{ item.expected }}" placeholder="Expected answer (optional)">
                    <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                </div>
                {% endfor %}
            </div>
            <button type="button" onclick="addGrammarItem()">Add item</button>
            <button type="submit">Save Grammar</button>
        </form>
    </div>

    <!-- Reading -->
    <div class="card">
        <h2>Reading</h2>
        <form method="post" action="/admin/save-reading">
            <select name="reading_type">
                <option value="comprehension_questions" {% if reading.type == 'comprehension_questions' %}selected{% endif %}>Comprehension questions</option>
                <option value="true_false_not_given" {% if reading.type == 'true_false_not_given' %}selected{% endif %}>True/False/Not Given</option>
                <option value="matching_headings" {% if reading.type == 'matching_headings' %}selected{% endif %}>Matching headings</option>
                <option value="gap_fill" {% if reading.type == 'gap_fill' %}selected{% endif %}>Gap fill</option>
            </select>
            <textarea name="reading_text" rows="5" placeholder="Reading text">{{ reading.data.text }}</textarea>
            <div id="readingItems">
                {% if reading.type == 'comprehension_questions' %}
                    {% for q in reading.data.questions %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="q_text[]" value="{{ q.text }}" placeholder="Question">
                        <input type="text" name="q_options[]" value="{{ q.options|join(',') }}" placeholder="Options (comma separated)">
                        <input type="text" name="q_correct[]" value="{{ q.correct }}" placeholder="Correct answer">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif reading.type == 'true_false_not_given' %}
                    {% for s in reading.data.statements %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="tf_statement[]" value="{{ s.statement }}" placeholder="Statement">
                        <select name="tf_answer[]"><option value="true" {% if s.answer == 'true' %}selected{% endif %}>True</option><option value="false" {% if s.answer == 'false' %}selected{% endif %}>False</option><option value="not_given" {% if s.answer == 'not_given' %}selected{% endif %}>Not Given</option></select>
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif reading.type == 'matching_headings' %}
                    {% for item in reading.data.items %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="heading[]" value="{{ item.heading }}" placeholder="Heading">
                        <textarea name="paragraph[]" rows="2" placeholder="Paragraph">{{ item.paragraph }}</textarea>
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif reading.type == 'gap_fill' %}
                    {% for gap in reading.data.gaps %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <textarea name="gap_sentence[]" rows="2" placeholder="Sentence with ___">{{ gap.sentence }}</textarea>
                        <input type="text" name="gap_answer[]" value="{{ gap.answer }}" placeholder="Correct word">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% endif %}
            </div>
            <button type="button" onclick="addReadingItem()">Add item</button>
            <button type="submit">Save Reading</button>
        </form>
    </div>

    <!-- Listening -->
    <div class="card">
        <h2>Listening</h2>
        <form method="post" action="/admin/save-listening" enctype="multipart/form-data">
            <select name="listening_type">
                <option value="listen_and_choose" {% if listening.type == 'listen_and_choose' %}selected{% endif %}>Listen and choose</option>
                <option value="listen_and_fill" {% if listening.type == 'listen_and_fill' %}selected{% endif %}>Listen and fill</option>
            </select>
            <input type="text" name="youtube_url" placeholder="YouTube URL (optional)" value="{{ listening.data.youtube_url }}">
            <p>Or upload audio file:</p>
            <input type="file" name="audio_file" accept="audio/*">
            <div id="listeningItems">
                {% if listening.type == 'listen_and_choose' %}
                    {% for q in listening.data.questions %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="lq_text[]" value="{{ q.question }}" placeholder="Question">
                        <input type="text" name="lq_options[]" value="{{ q.options|join(',') }}" placeholder="Options (comma separated)">
                        <input type="text" name="lq_correct[]" value="{{ q.correct }}" placeholder="Correct answer">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif listening.type == 'listen_and_fill' %}
                    <textarea name="fill_text" rows="4" placeholder="Text with blanks (use ___)">{{ listening.data.fill_text }}</textarea>
                {% endif %}
            </div>
            <button type="button" onclick="addListeningItem()">Add question</button>
            <button type="submit">Save Listening</button>
        </form>
    </div>

    <!-- Speaking -->
    <div class="card">
        <h2>Speaking</h2>
        <form method="post" action="/admin/save-speaking">
            <select name="speaking_type">
                <option value="describe_object" {% if speaking.type == 'describe_object' %}selected{% endif %}>Describe random object</option>
                <option value="answer_questions" {% if speaking.type == 'answer_questions' %}selected{% endif %}>Answer questions</option>
            </select>
            <input type="text" name="speaking_prompt" value="{{ speaking.data.prompt }}" placeholder="Prompt">
            <div id="speakingItems">
                {% if speaking.type == 'describe_object' %}
                    {% for obj in speaking.data.objects %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="speaking_object[]" value="{{ obj }}" placeholder="Object">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% else %}
                    {% for q in speaking.data.questions %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <textarea name="speaking_question[]" rows="2" placeholder="Question">{{ q }}</textarea>
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% endif %}
            </div>
            <button type="button" onclick="addSpeakingItem()">Add item</button>
            <button type="submit">Save Speaking</button>
        </form>
    </div>

    <!-- Pronunciation -->
    <div class="card">
        <h2>Pronunciation</h2>
        <form method="post" action="/admin/save-pronunciation">
            <select name="pronunciation_type">
                <option value="repeat_word" {% if pronunciation.type == 'repeat_word' %}selected{% endif %}>Repeat word</option>
                <option value="read_sentence" {% if pronunciation.type == 'read_sentence' %}selected{% endif %}>Read sentence</option>
                <option value="minimal_pairs" {% if pronunciation.type == 'minimal_pairs' %}selected{% endif %}>Minimal pairs</option>
            </select>
            <div id="pronunciationItems">
                {% if pronunciation.type == 'repeat_word' %}
                    {% for w in pronunciation.data.items %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="pron_word[]" value="{{ w }}" placeholder="Word">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% elif pronunciation.type == 'read_sentence' %}
                    <textarea name="pron_sentence" rows="2" placeholder="Sentence">{{ pronunciation.data.sentence }}</textarea>
                {% elif pronunciation.type == 'minimal_pairs' %}
                    {% for pair in pronunciation.data.items %}
                    <div style="border-bottom:1px solid #334155; margin-bottom:0.5rem; padding-bottom:0.5rem;">
                        <input type="text" name="pron_pair[]" value="{{ pair }}" placeholder="Pair (e.g., ship/sheep)">
                        <button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                {% endif %}
            </div>
            <button type="button" onclick="addPronunciationItem()">Add item</button>
            <button type="submit">Save Pronunciation</button>
        </form>
    </div>

    <!-- Writing -->
    <div class="card">
        <h2>Writing</h2>
        <form method="post" action="/admin/save-writing">
            <select name="writing_type">
                <option value="essay" {% if writing.type == 'essay' %}selected{% endif %}>Essay</option>
                <option value="letter" {% if writing.type == 'letter' %}selected{% endif %}>Letter</option>
            </select>
            <input type="text" name="writing_topic" value="{{ writing.data.topic }}" placeholder="Topic">
            <textarea name="writing_instructions" rows="3" placeholder="Instructions">{{ writing.data.instructions }}</textarea>
            <button type="submit">Save Writing</button>
        </form>
    </div>

    <div class="card">
        <h2>Student Answers & Feedback</h2>
        <button id="exportCsvBtn" class="export-btn">📎 Export all as CSV</button>
        <div style="overflow-x:auto;">
            <table id="answersTable">
                <thead><tr><th>Time</th><th>Student</th><th>Segment</th><th>Details</th><th>Audio</th><th>Score</th><th>Comment</th></tr></thead>
                <tbody>
                {% for a in answers %}
                <tr>
                    <td>{{ a.timestamp[:16] }}</td>
                    <td>{{ a.student_name }}</td>
                    <td>{{ a.segment }}</td>
                    <td>
                        {% if a.segment == 'vocabulary' %}{{ a.answers }}
                        {% elif a.segment == 'grammar' %}{{ a.answers }}
                        {% elif a.segment == 'speaking' %}{{ a.speaking_app }}
                        {% elif a.segment == 'reading' %}{{ a.answers }}
                        {% elif a.segment == 'listening' %}{{ a.answers }}
                        {% elif a.segment == 'pronunciation' %}{{ a.word }}
                        {% elif a.segment == 'writing' %}{{ a.text }}
                        {% endif %}
                    </td>
                    <td>{% if a.audio_file %}<a href="/uploads/{{ a.audio_file }}">Play</a>{% endif %}</td>
                    <td>
                        <form method="post" action="/admin/add-feedback" style="display:flex; gap:0.5rem; align-items:center; flex-wrap:wrap;">
                            <input type="hidden" name="answer_id" value="{{ loop.index0 }}">
                            <input type="number" name="score" min="1" max="10" value="{{ a.score|default('') }}" style="width:70px;">
                            <input type="text" name="comment" value="{{ a.comment|default('') }}" style="flex:1;">
                            <button type="submit">Save</button>
                        </form>
                    </td>
                </tr>
                {% endfor %}
                </tbody>
            </table>
        </div>
    </div>

    <script>
        const chartData = {{ chart_data | tojson }};
        const ctx = document.getElementById('activityChart').getContext('2d');
        new Chart(ctx, {
            type: 'line', data: { labels: chartData.dates, datasets: [{ label: 'Submissions', data: chartData.counts, borderColor: '#eab308', fill: true }] },
            options: { responsive: true, maintainAspectRatio: true }
        });
        document.getElementById('exportCsvBtn').addEventListener('click', () => {
            let csv = "Time,Student,Segment,Details,Audio,Score,Comment\\n";
            document.querySelectorAll('#answersTable tbody tr').forEach(row => {
                let cells = row.querySelectorAll('td');
                let rowData = [];
                cells.forEach((cell, idx) => { if (idx !== 5) rowData.push(`"${cell.innerText.trim().replace(/,/g, ';')}"`); });
                csv += rowData.join(',') + '\\n';
            });
            const blob = new Blob([csv], {type: 'text/csv'});
            const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'engnest_answers.csv'; a.click(); URL.revokeObjectURL(blob);
        });
        function addVocabItem() {
            const div = document.createElement('div'); div.style.borderBottom = "1px solid #334155"; div.style.marginBottom = "0.5rem";
            div.innerHTML = `<input type="text" name="vocab_word[]" placeholder="Word"><input type="text" name="vocab_definition[]" placeholder="Definition"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            document.getElementById('vocabItems').appendChild(div);
        }
        function addGrammarItem() {
            const div = document.createElement('div'); div.style.borderBottom = "1px solid #334155"; div.style.marginBottom = "0.5rem";
            div.innerHTML = `<textarea name="grammar_prompt[]" rows="2" placeholder="Prompt"></textarea><input type="text" name="grammar_expected[]" placeholder="Expected answer"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            document.getElementById('grammarItems').appendChild(div);
        }
        function addReadingItem() {
            const type = document.querySelector('[name="reading_type"]').value;
            const div = document.createElement('div'); div.style.borderBottom = "1px solid #334155"; div.style.marginBottom = "0.5rem";
            if (type === 'comprehension_questions') {
                div.innerHTML = `<input type="text" name="q_text[]" placeholder="Question"><input type="text" name="q_options[]" placeholder="Options (comma)"><input type="text" name="q_correct[]" placeholder="Correct answer"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            } else if (type === 'true_false_not_given') {
                div.innerHTML = `<input type="text" name="tf_statement[]" placeholder="Statement"><select name="tf_answer[]"><option value="true">True</option><option value="false">False</option><option value="not_given">Not Given</option></select><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            } else if (type === 'matching_headings') {
                div.innerHTML = `<input type="text" name="heading[]" placeholder="Heading"><textarea name="paragraph[]" rows="2" placeholder="Paragraph"></textarea><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            } else if (type === 'gap_fill') {
                div.innerHTML = `<textarea name="gap_sentence[]" rows="2" placeholder="Sentence with ___"></textarea><input type="text" name="gap_answer[]" placeholder="Correct word"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            }
            document.getElementById('readingItems').appendChild(div);
        }
        function addListeningItem() {
            const type = document.querySelector('[name="listening_type"]').value;
            const div = document.createElement('div'); div.style.borderBottom = "1px solid #334155"; div.style.marginBottom = "0.5rem";
            if (type === 'listen_and_choose') {
                div.innerHTML = `<input type="text" name="lq_text[]" placeholder="Question"><input type="text" name="lq_options[]" placeholder="Options (comma)"><input type="text" name="lq_correct[]" placeholder="Correct answer"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            }
            document.getElementById('listeningItems').appendChild(div);
        }
        function addSpeakingItem() {
            const type = document.querySelector('[name="speaking_type"]').value;
            const div = document.createElement('div'); div.style.borderBottom = "1px solid #334155"; div.style.marginBottom = "0.5rem";
            if (type === 'describe_object') {
                div.innerHTML = `<input type="text" name="speaking_object[]" placeholder="Object"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            } else {
                div.innerHTML = `<textarea name="speaking_question[]" rows="2" placeholder="Question"></textarea><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            }
            document.getElementById('speakingItems').appendChild(div);
        }
        function addPronunciationItem() {
            const type = document.querySelector('[name="pronunciation_type"]').value;
            const div = document.createElement('div'); div.style.borderBottom = "1px solid #334155"; div.style.marginBottom = "0.5rem";
            if (type === 'repeat_word') {
                div.innerHTML = `<input type="text" name="pron_word[]" placeholder="Word"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            } else if (type === 'minimal_pairs') {
                div.innerHTML = `<input type="text" name="pron_pair[]" placeholder="Pair (e.g., ship/sheep)"><button type="button" class="remove-btn" onclick="this.parentElement.remove()">Remove</button>`;
            }
            document.getElementById('pronunciationItems').appendChild(div);
        }
    </script>
</body>
</html>
"""

# ------------------- МАРШРУТЫ FLASK -------------------
@app.route("/")
def student():
    return render_template_string(STUDENT_PAGE)

@app.route("/api/student-data")
def student_data():
    name = request.args.get('name', '')
    periods = load_json(DEADLINES_FILE)
    vocab = load_json(VOCAB_FILE)
    grammar = load_json(GRAMMAR_FILE)
    reading = load_json(READING_FILE)
    listening = load_json(LISTENING_FILE)
    speaking = load_json(SPEAKING_FILE)
    pronunciation = load_json(PRONUNCIATION_FILE)
    writing = load_json(WRITING_FILE)
    feedback = [fb for fb in load_json(FEEDBACK_FILE) if fb.get('student') == name]
    points = load_json(POINTS_FILE).get(name, 0)
    badges = load_json(BADGES_FILE).get(name, [])
    last_viewed = load_json(LAST_VIEWED_FILE).get(name, '')
    leaderboard = get_leaderboard()
    return jsonify({
        "periods": periods, "vocab": vocab, "grammar": grammar, "reading": reading, "listening": listening,
        "speaking": speaking, "pronunciation": pronunciation, "writing": writing, "feedback": feedback,
        "points": points, "badges": badges, "leaderboard": leaderboard, "lastViewed": last_viewed
    })

@app.route("/api/submit", methods=["POST"])
def api_submit():
    data = request.json
    name = data['student_name']
    seg = data['segment']
    payload = data['payload']
    answers = load_json(ANSWERS_FILE)
    new_entry = {"timestamp": datetime.now().isoformat(), "student_name": name, "segment": seg, "score": None, "comment": "", "answers": None, "audio_file": None}
    if seg == "vocabulary":
        new_entry["answers"] = payload.get("answers")
    elif seg == "grammar":
        new_entry["answers"] = payload.get("answers")
    elif seg == "reading":
        new_entry["answers"] = payload.get("answers")
    elif seg == "listening":
        new_entry["answers"] = payload.get("answers")
    elif seg == "speaking":
        new_entry["speaking_app"] = payload.get("app")
        new_entry["answers"] = payload.get("answer")
    elif seg == "pronunciation":
        new_entry["word"] = payload.get("word")
        new_entry["answers"] = payload.get("answer")
    elif seg == "writing":
        new_entry["text"] = payload.get("text")
    answers.append(new_entry)
    save_json(ANSWERS_FILE, answers)
    award_points(name, 10)
    check_badges(name)
    return jsonify({"status": "ok"})

@app.route("/api/submit-audio", methods=["POST"])
def submit_audio():
    if "audio" not in request.files:
        return "No audio", 400
    file = request.files["audio"]
    name = request.form["student_name"]
    seg = request.form["segment"]
    filename = secure_filename(f"{name}_{seg}_{datetime.now().timestamp()}.webm")
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    answers = load_json(ANSWERS_FILE)
    new_entry = {"timestamp": datetime.now().isoformat(), "student_name": name, "segment": seg, "audio_file": filename, "score": None, "comment": ""}
    if seg == "speaking":
        new_entry["speaking_app"] = request.form.get("speaking_app")
    elif seg == "pronunciation":
        new_entry["word"] = request.form.get("pronunciation_word")
    answers.append(new_entry)
    save_json(ANSWERS_FILE, answers)
    award_points(name, 10)
    check_badges(name)
    return jsonify({"status": "ok"})

@app.route("/api/mark-feedback-read", methods=["POST"])
def mark_feedback_read():
    data = request.json
    name = data.get("name")
    if name:
        last = load_json(LAST_VIEWED_FILE)
        last[name] = datetime.now().isoformat()
        save_json(LAST_VIEWED_FILE, last)
    return jsonify({"status": "ok"})

# Админские маршруты
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        else:
            return "Wrong password", 403
    if session.get("admin"):
        return redirect(url_for("admin_dashboard"))
    return '''
        <form method="post">
            <input type="password" name="password" placeholder="Password" required>
            <button type="submit">Login</button>
        </form>
    '''

@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"): return redirect(url_for("admin"))
    periods = load_json(DEADLINES_FILE)
    dates, counts = get_activity_chart_data()
    return render_template_string(ADMIN_TEMPLATE,
        periods=periods,
        segments=["vocabulary","grammar","speaking","reading","listening","pronunciation","writing"],
        chart_data={"dates": dates, "counts": counts},
        answers=load_json(ANSWERS_FILE),
        vocab=load_json(VOCAB_FILE),
        grammar=load_json(GRAMMAR_FILE),
        reading=load_json(READING_FILE),
        listening=load_json(LISTENING_FILE),
        speaking=load_json(SPEAKING_FILE),
        pronunciation=load_json(PRONUNCIATION_FILE),
        writing=load_json(WRITING_FILE)
    )

@app.route("/admin/save-vocab", methods=["POST"])
def save_vocab():
    if not session.get("admin"): return redirect(url_for("admin"))
    vocab_type = request.form.get("vocab_type")
    if vocab_type in ('write_word', 'match'):
        words = request.form.getlist("vocab_word[]")
        defs = request.form.getlist("vocab_definition[]")
        data = [{"word": w, "definition": d} for w, d in zip(words, defs) if w and d]
    elif vocab_type == 'multiple_choice':
        questions = request.form.getlist("mc_question[]")
        options_list = request.form.getlist("mc_options[]")
        corrects = request.form.getlist("mc_correct[]")
        data = []
        for q, opts, cor in zip(questions, options_list, corrects):
            if q:
                data.append({"question": q, "options": [o.strip() for o in opts.split(",")], "correct": cor})
    elif vocab_type == 'fill_blank':
        sentences = request.form.getlist("fb_sentence[]")
        words = request.form.getlist("fb_word[]")
        data = [{"sentence": s, "word": w} for s, w in zip(sentences, words) if s and w]
    else:
        data = []
    save_json(VOCAB_FILE, {"type": vocab_type, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-grammar", methods=["POST"])
def save_grammar():
    if not session.get("admin"): return redirect(url_for("admin"))
    gtype = request.form.get("grammar_type")
    prompts = request.form.getlist("grammar_prompt[]")
    expected = request.form.getlist("grammar_expected[]")
    data = [{"prompt": p, "expected": e} for p, e in zip(prompts, expected) if p]
    save_json(GRAMMAR_FILE, {"type": gtype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-reading", methods=["POST"])
def save_reading():
    if not session.get("admin"): return redirect(url_for("admin"))
    rtype = request.form.get("reading_type")
    text = request.form.get("reading_text", "")
    if rtype == 'comprehension_questions':
        q_texts = request.form.getlist("q_text[]")
        q_opts = request.form.getlist("q_options[]")
        q_correct = request.form.getlist("q_correct[]")
        questions = [{"text": qt, "options": [o.strip() for o in opts.split(",")], "correct": cor} for qt, opts, cor in zip(q_texts, q_opts, q_correct) if qt]
        data = {"text": text, "questions": questions}
    elif rtype == 'true_false_not_given':
        statements = request.form.getlist("tf_statement[]")
        answers = request.form.getlist("tf_answer[]")
        data = {"text": text, "statements": [{"statement": s, "answer": a} for s, a in zip(statements, answers) if s]}
    elif rtype == 'matching_headings':
        headings = request.form.getlist("heading[]")
        paragraphs = request.form.getlist("paragraph[]")
        data = {"items": [{"heading": h, "paragraph": p} for h, p in zip(headings, paragraphs) if h]}
    elif rtype == 'gap_fill':
        sentences = request.form.getlist("gap_sentence[]")
        answers = request.form.getlist("gap_answer[]")
        data = {"text": text, "gaps": [{"sentence": s, "answer": a} for s, a in zip(sentences, answers) if s]}
    else:
        data = {}
    save_json(READING_FILE, {"type": rtype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-listening", methods=["POST"])
def save_listening():
    if not session.get("admin"): return redirect(url_for("admin"))
    ltype = request.form.get("listening_type")
    youtube_url = request.form.get("youtube_url", "")
    audio_file = request.files.get("audio_file")
    if audio_file and audio_file.filename:
        filename = secure_filename(audio_file.filename)
        audio_file.save(os.path.join("data/listening", filename))
    else:
        filename = load_json(LISTENING_FILE).get("data", {}).get("audio_file", "")
    if ltype == 'listen_and_choose':
        q_texts = request.form.getlist("lq_text[]")
        q_opts = request.form.getlist("lq_options[]")
        q_correct = request.form.getlist("lq_correct[]")
        questions = [{"question": qt, "options": [o.strip() for o in opts.split(",")], "correct": cor} for qt, opts, cor in zip(q_texts, q_opts, q_correct) if qt]
        data = {"youtube_url": youtube_url, "audio_file": filename, "questions": questions}
    else:
        fill_text = request.form.get("fill_text", "")
        data = {"youtube_url": youtube_url, "audio_file": filename, "fill_text": fill_text}
    save_json(LISTENING_FILE, {"type": ltype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-speaking", methods=["POST"])
def save_speaking():
    if not session.get("admin"): return redirect(url_for("admin"))
    stype = request.form.get("speaking_type")
    prompt = request.form.get("speaking_prompt", "")
    if stype == 'describe_object':
        objects = request.form.getlist("speaking_object[]")
        data = {"prompt": prompt, "objects": [o for o in objects if o]}
    else:
        questions = request.form.getlist("speaking_question[]")
        data = {"questions": [q for q in questions if q]}
    save_json(SPEAKING_FILE, {"type": stype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-pronunciation", methods=["POST"])
def save_pronunciation():
    if not session.get("admin"): return redirect(url_for("admin"))
    ptype = request.form.get("pronunciation_type")
    if ptype == 'repeat_word':
        words = request.form.getlist("pron_word[]")
        data = {"items": [w for w in words if w]}
    elif ptype == 'read_sentence':
        sentence = request.form.get("pron_sentence", "")
        data = {"sentence": sentence}
    elif ptype == 'minimal_pairs':
        pairs = request.form.getlist("pron_pair[]")
        data = {"items": [p for p in pairs if p]}
    else:
        data = {}
    save_json(PRONUNCIATION_FILE, {"type": ptype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-writing", methods=["POST"])
def save_writing():
    if not session.get("admin"): return redirect(url_for("admin"))
    wtype = request.form.get("writing_type")
    topic = request.form.get("writing_topic", "")
    instructions = request.form.get("writing_instructions", "")
    data = {"topic": topic, "instructions": instructions}
    save_json(WRITING_FILE, {"type": wtype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/set-periods", methods=["POST"])
def set_periods():
    if not session.get("admin"): return redirect(url_for("admin"))
    periods = {}
    for seg in ["vocabulary","grammar","speaking","reading","listening","pronunciation","writing"]:
        start = request.form.get(f"start_{seg}", "")
        end = request.form.get(f"end_{seg}", "")
        if start or end:
            periods[seg] = {"start": start, "end": end}
    save_json(DEADLINES_FILE, periods)
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/add-feedback", methods=["POST"])
def add_feedback():
    if not session.get("admin"): return redirect(url_for("admin"))
    answer_id = int(request.form.get("answer_id"))
    score = request.form.get("score", "")
    comment = request.form.get("comment", "")
    answers = load_json(ANSWERS_FILE)
    if 0 <= answer_id < len(answers):
        answers[answer_id]["score"] = int(score) if score else None
        answers[answer_id]["comment"] = comment
        save_json(ANSWERS_FILE, answers)
        feedback = load_json(FEEDBACK_FILE)
        feedback.append({
            "timestamp": datetime.now().isoformat(),
            "student": answers[answer_id]["student_name"],
            "segment": answers[answer_id]["segment"],
            "comment": comment,
            "score": int(score) if score else None
        })
        save_json(FEEDBACK_FILE, feedback)
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin"))

@app.route("/uploads/listening/<filename>")
def listening_file(filename):
    return send_from_directory("data/listening", filename)

@app.route("/uploads/<filename>")
def uploaded_file(filename):
    if not session.get("admin"):
        return "Unauthorized", 401
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)