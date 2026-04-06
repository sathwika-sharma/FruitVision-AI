const el = (id) => document.getElementById(id);

const authSection = el('auth');
const appSection = el('app');

const whoami = el('whoami');
const logoutBtn = el('logoutBtn');

const authMsg = el('authMsg');
const detectMsg = el('detectMsg');

const tabDetect = el('tabDetect');
const tabHistory = el('tabHistory');
const detectView = el('detectView');
const historyView = el('historyView');

const loginForm = el('loginForm');
const registerForm = el('registerForm');
const loginUser = el('loginUser');
const loginPass = el('loginPass');
const regUser = el('regUser');
const regPass = el('regPass');

const imageInput = el('imageInput');
const previewWrap = el('previewWrap');
const previewImg = el('preview');
const analyzeBtn = el('analyzeBtn');
const results = el('results');

const historyBox = el('history');
const refreshHistoryBtn = el('refreshHistory');

async function api(path, opts = {}) {
  const res = await fetch(path, {
    credentials: 'include',
    ...opts,
  });
  const isJson = res.headers.get('content-type')?.includes('application/json');
  const body = isJson ? await res.json() : await res.text();
  if (!res.ok) {
    const msg = (body && body.error) ? body.error : `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return body;
}

function showMsg(node, text, kind = 'info') {
  node.textContent = text;
  node.classList.remove('hidden');
  node.classList.remove('msg--error', 'msg--ok');
  if (kind === 'error') node.classList.add('msg--error');
  if (kind === 'ok') node.classList.add('msg--ok');
}

function hideMsg(node) {
  node.classList.add('hidden');
  node.textContent = '';
}

function setAuthed(username) {
  authSection.classList.toggle('hidden', !!username);
  appSection.classList.toggle('hidden', !username);

  whoami.classList.toggle('hidden', !username);
  logoutBtn.classList.toggle('hidden', !username);

  if (username) {
    whoami.textContent = `Logged in as: ${username}`;
  } else {
    whoami.textContent = '';
  }
}

function setTab(which) {
  const isDetect = which === 'detect';
  tabDetect.classList.toggle('tab--active', isDetect);
  tabHistory.classList.toggle('tab--active', !isDetect);
  detectView.classList.toggle('hidden', !isDetect);
  historyView.classList.toggle('hidden', isDetect);
}

function renderResults(r) {
  if (!r) {
    results.className = 'results muted';
    results.textContent = 'No image analyzed yet.';
    return;
  }

  results.className = 'results';
  const defects = (r.defects && r.defects.length)
    ? `<ul>${r.defects.map(d => `<li>${escapeHtml(d)}</li>`).join('')}</ul>`
    : '<span class="muted">None</span>';

  results.innerHTML = `
    <div class="pillRow">
      <span class="pill pill--fruit">
        <span class="fruitText">${escapeHtml(r.fruitName)} / ${escapeHtml(r.fruitNameKannada)}</span>
        <button id="speakFruit" class="iconBtn" type="button"
          title="Speak fruit name" aria-label="Speak fruit name">🔊</button>
      </span>
      <span class="pill pill--blue">${Math.round(r.confidence)}% confident</span>
    </div>
    <div class="kv"><span>Freshness</span><b>${escapeHtml(r.freshness)} (${Math.round(r.freshnessScore)}%)</b></div>
    <div class="kv"><span>Ripeness</span><b>${escapeHtml(r.ripeness)}</b></div>
    <div class="kv"><span>Color</span><b>${escapeHtml(r.color)}</b></div>
    <div class="kv"><span>Size</span><b>${escapeHtml(r.size)}</b></div>
    <div class="kv"><span>Defects</span><b>${defects}</b></div>
    <div class="rec">
      <div class="recTitle">Recommendation</div>
      <div>${escapeHtml(r.recommendation || '')}</div>
    </div>
  `;

  const speakBtn = results.querySelector('#speakFruit');
  if (speakBtn) {
    speakBtn.addEventListener('click', () => {
      speakText(String(r.fruitName || '').trim());
    });
  }
}

function speakText(text) {
  if (!text) return;

  if (!('speechSynthesis' in window) || typeof SpeechSynthesisUtterance === 'undefined') {
    alert('Voice output is not supported in this browser. Try Chrome/Edge.');
    return;
  }

  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-US';
    window.speechSynthesis.speak(u);
  } catch (e) {
    console.error(e);
    alert('Unable to play voice output on this device/browser.');
  }
}


function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

async function loadMe() {
  const me = await api('/api/me');
  setAuthed(me.user);
  return me.user;
}

async function loadHistory() {
  historyBox.classList.remove('muted');
  historyBox.textContent = 'Loading...';

  const items = await api('/api/history');
  if (!items.length) {
    historyBox.className = 'history muted';
    historyBox.textContent = 'No detections yet.';
    return;
  }

  historyBox.className = 'history';
  historyBox.innerHTML = items
    .slice()
    .reverse()
    .map((d) => {
      const defects = (d.defects && d.defects.length) ? d.defects.map(escapeHtml).join(', ') : 'None';
      return `
        <div class="historyItem">
          <div class="historyTop">
            <div>
              <b>${escapeHtml(d.fruitName)}</b>
              <span class="muted"> • ${escapeHtml(d.created_at)}</span>
            </div>
            <button class="btn btn--danger btn--sm" data-del="${escapeHtml(d.id)}">Delete</button>
          </div>
          <div class="muted">Freshness: ${escapeHtml(d.freshness)} (${Math.round(d.freshnessScore)}%) • Confidence: ${Math.round(d.confidence)}%</div>
          <div class="muted">Defects: ${defects}</div>
        </div>
      `;
    })
    .join('');

  // wire delete buttons
  historyBox.querySelectorAll('[data-del]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const id = btn.getAttribute('data-del');
      if (!id) return;
      try {
        await api(`/api/history/${encodeURIComponent(id)}`, { method: 'DELETE' });
        await loadHistory();
      } catch (e) {
        alert(e.message || 'Delete failed');
      }
    });
  });
}

loginForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  hideMsg(authMsg);
  try {
    const body = JSON.stringify({ username: loginUser.value.trim(), password: loginPass.value });
    const r = await api('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    showMsg(authMsg, `Welcome back, ${r.user}!`, 'ok');
    setAuthed(r.user);
    setTab('detect');
  } catch (err) {
    showMsg(authMsg, err.message || 'Login failed', 'error');
  }
});

registerForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  hideMsg(authMsg);
  try {
    const body = JSON.stringify({ username: regUser.value.trim(), password: regPass.value });
    const r = await api('/api/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    showMsg(authMsg, `Account created. Logged in as ${r.user}.`, 'ok');
    setAuthed(r.user);
    setTab('detect');
  } catch (err) {
    showMsg(authMsg, err.message || 'Registration failed', 'error');
  }
});

logoutBtn.addEventListener('click', async () => {
  try {
    await api('/api/logout', { method: 'POST' });
  } finally {
    setAuthed(null);
    renderResults(null);
    imageInput.value = '';
    analyzeBtn.disabled = true;
    previewWrap.classList.add('hidden');
  }
});

// Tabs

tabDetect.addEventListener('click', () => setTab('detect'));
tabHistory.addEventListener('click', async () => {
  setTab('history');
  try {
    await loadHistory();
  } catch (e) {
    historyBox.className = 'history muted';
    historyBox.textContent = e.message || 'Failed to load history.';
  }
});

refreshHistoryBtn.addEventListener('click', async () => {
  try {
    await loadHistory();
  } catch (e) {
    alert(e.message || 'Failed to refresh');
  }
});

// Image handling

let selectedFile = null;

imageInput.addEventListener('change', () => {
  hideMsg(detectMsg);
  selectedFile = imageInput.files?.[0] || null;
  if (!selectedFile) {
    previewWrap.classList.add('hidden');
    analyzeBtn.disabled = true;
    return;
  }

  const url = URL.createObjectURL(selectedFile);
  previewImg.src = url;
  previewWrap.classList.remove('hidden');
  analyzeBtn.disabled = false;
});

analyzeBtn.addEventListener('click', async () => {
  hideMsg(detectMsg);
  if (!selectedFile) return;

  analyzeBtn.disabled = true;
  analyzeBtn.textContent = 'Analyzing...';

  try {
    const fd = new FormData();
    fd.append('image', selectedFile);
    const r = await api('/api/detect', { method: 'POST', body: fd });
    renderResults(r);
    showMsg(detectMsg, 'Detection saved to history ✅', 'ok');
  } catch (err) {
    showMsg(detectMsg, err.message || 'Detection failed', 'error');
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = 'Analyze';
  }
});

// Boot
(async function init() {
  setTab('detect');
  try {
    await loadMe();
  } catch {
    setAuthed(null);
  }
})();
