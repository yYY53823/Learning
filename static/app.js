const state = { page: 'home', mode: 'en-zh', pool: 'due', currentWord: null, spellingSubmitted: false };
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

const api = async (url, options = {}) => {
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(data?.error || `请求失败（HTTP ${response.status}）`);
  }
  return response.json();
};

function toast(message) {
  const element = $('#toast');
  element.textContent = message;
  element.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => element.classList.remove('show'), 2200);
}

function navigate(page) {
  state.page = page;
  $$('.page').forEach(item => item.classList.remove('active'));
  $$('.nav-item').forEach(item => item.classList.toggle('active', item.dataset.page === page));
  $(`#${page}Page`).classList.add('active');
  const titles = { home: '今天也要好好记单词', review: '专注这一词，慢慢变熟悉', words: '把想记住的词都放在这里' };
  $('#pageTitle').textContent = titles[page];
  $('.sidebar').classList.remove('open');
  if (page === 'review') loadReview();
  if (page === 'words') loadWords();
}

async function loadStats() {
  const values = { due: '#dueStat', total: '#totalStat', unfamiliar: '#unfamiliarStat', accuracy: '#accuracyStat' };
  const status = $('#statStatus');
  try {
    const stats = await api('/api/stats');
    if (!Object.keys(values).every(key => Number.isInteger(stats?.[key]))) {
      throw new Error('统计响应无效');
    }
    Object.entries(values).forEach(([key, selector]) => { $(selector).textContent = stats[key]; });
    $('#accuracyUnit').classList.remove('hidden');
    status.classList.add('hidden');
  } catch (error) {
    Object.values(values).forEach(selector => { $(selector).textContent = '—'; });
    $('#accuracyUnit').classList.add('hidden');
    status.textContent = `统计暂时无法加载：${error.message}。请刷新重试。`;
    status.classList.remove('hidden');
  }
}

async function loadWords() {
  const query = encodeURIComponent($('#searchInput').value.trim());
  const unfamiliar = $('#unfamiliarOnly').checked ? '&unfamiliar=1' : '';
  const status = $('#libraryStatus');
  let words;
  try {
    words = await api(`/api/words?q=${query}${unfamiliar}`);
    if (!Array.isArray(words)) throw new Error('词库响应无效');
  } catch (error) {
    $('#emptyLibrary').classList.add('hidden');
    status.textContent = `词库暂时无法加载：${error.message}。请重试。`;
    status.classList.remove('hidden');
    return;
  }
  status.classList.add('hidden');
  const body = $('#wordTableBody');
  body.innerHTML = words.map(word => `
    <tr>
      <td>${escapeHtml(word.english)}</td><td>${escapeHtml(word.chinese)}</td>
      <td><div class="level-bar">${[1,2,3,4,5,6].map(i => `<i class="${i <= word.level ? 'on' : ''}"></i>`).join('')}</div></td>
      <td><span class="status-tag ${word.unfamiliar ? 'hard' : ''}">${word.unfamiliar ? '需要巩固' : word.level >= 4 ? '已经熟悉' : '正在学习'}</span></td>
      <td><div class="row-actions"><button title="${word.unfamiliar ? '取消不熟标记' : '标记为不熟'}" onclick="toggleUnfamiliar(${word.id}, ${!word.unfamiliar})">!</button><button title="删除" onclick="removeWord(${word.id})">×</button></div></td>
    </tr>`).join('');
  $('#emptyLibrary').classList.toggle('hidden', words.length > 0);
  $('.word-table-wrap').classList.toggle('hidden', words.length === 0);
}

window.toggleUnfamiliar = async (id, value) => {
  await api(`/api/words/${id}`, { method: 'PATCH', body: JSON.stringify({ unfamiliar: value }) });
  toast(value ? '已加入不熟单词' : '已移出不熟单词'); await Promise.all([loadWords(), loadStats()]);
};
window.removeWord = async id => {
  if (!confirm('确定从词库中删除这个单词吗？')) return;
  await api(`/api/words/${id}`, { method: 'DELETE' }); toast('单词已删除'); await Promise.all([loadWords(), loadStats()]);
};

function escapeHtml(value) {
  return String(value).replace(/[&<>'"]/g, char => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', "'":'&#39;', '"':'&quot;' }[char]));
}

let reviewRequest = 0;
async function loadReview() {
  const request = ++reviewRequest;
  state.currentWord = null;
  state.spellingSubmitted = false;
  $('#answerBox').classList.add('hidden');
  $('#reviewActions').replaceChildren();
  $('#reviewPrompt').textContent = '正在加载题目…';
  $('#wordNote').textContent = '';
  let result;
  try {
    result = await api(`/api/review/next?mode=${state.mode}&pool=${state.pool}`);
    if (!result || !('word' in result)) throw new Error('题目响应无效');
  } catch (error) {
    if (request !== reviewRequest) return;
    $('#reviewPrompt').textContent = '暂时无法加载题目';
    $('#wordNote').textContent = error.message;
    $('#reviewActions').innerHTML = '<button class="dark-button" id="retryReview">重试</button>';
    $('#retryReview').onclick = loadReview;
    return;
  }
  if (request !== reviewRequest) return;
  state.currentWord = result.word;
  if (!result.word) {
    $('#reviewPrompt').textContent = '这里还没有单词'; $('#wordNote').textContent = '先录入几个单词再开始吧。';
    $('#reviewActions').innerHTML = '<button class="dark-button" data-open-add>录入单词</button>'; bindOpenAdd(); return;
  }
  $('.review-kicker').textContent = state.mode === 'spell' ? '根据释义拼出英文单词' : state.mode === 'en-zh' ? '请回忆它的含义' : '请回忆对应的英文';
  $('#reviewPrompt').textContent = result.word.prompt;
  $('#wordNote').textContent = result.word.note || (state.mode === 'en-zh' ? '想一想它的中文释义' : state.mode === 'spell' ? '输入完整单词，按回车提交' : '请在心里拼写这个单词');
  $('#reviewAnswer').textContent = state.mode === 'en-zh' ? result.word.chinese : result.word.english;
  if (state.mode === 'spell') {
    renderSpellingForm();
    return;
  }
  $('#reviewActions').innerHTML = '<button class="dark-button" id="showAnswerButton">显示答案</button>';
  $('#showAnswerButton').addEventListener('click', revealAnswer);
}

function renderSpellingForm() {
  $('#reviewActions').innerHTML = `
    <div class="spelling-area">
      <form class="spelling-form" id="spellingForm">
        <div class="spelling-input-wrap">
          <input class="spelling-input" id="spellingInput" aria-label="输入英文单词" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="在这里拼写英文单词" required>
          <button class="dark-button" id="spellingSubmit" type="submit">提交</button>
        </div>
      </form>
      <div class="spelling-feedback hidden" id="spellingFeedback" role="status" aria-live="polite">
        <strong id="spellingResult"></strong>
        <p><span id="spellingAnswerLabel"></span><b id="spellingAnswer"></b></p>
      </div>
    </div>`;
  $('#spellingForm').addEventListener('submit', submitSpelling);
  setTimeout(() => $('#spellingInput')?.focus(), 0);
}

function normalizeSpelling(value) {
  return value.normalize('NFKC').trim().toLocaleLowerCase('en-US');
}

async function submitSpelling(event) {
  event.preventDefault();
  if (!state.currentWord) return;
  if (state.spellingSubmitted) {
    await loadReview();
    return;
  }

  const request = reviewRequest;
  const word = state.currentWord;
  const input = $('#spellingInput');
  const entered = input.value.trim();
  if (!entered) {
    input.focus();
    return;
  }

  const correct = normalizeSpelling(entered) === normalizeSpelling(word.english);
  state.spellingSubmitted = true;
  input.readOnly = true;
  $('#spellingSubmit').disabled = true;

  try {
    await recordReview(correct);
  } catch (error) {
    if (request !== reviewRequest) return;
    state.spellingSubmitted = false;
    input.readOnly = false;
    $('#spellingSubmit').disabled = false;
    toast(error.message);
    input.focus();
    return;
  }

  if (request !== reviewRequest) return;
  input.classList.add(correct ? 'correct' : 'wrong');
  const feedback = $('#spellingFeedback');
  feedback.classList.add(correct ? 'correct' : 'wrong');
  feedback.classList.remove('hidden');
  $('#spellingResult').textContent = correct ? '拼写正确' : '再记一次，很快就会熟悉';
  $('#spellingAnswerLabel').textContent = correct ? '你的答案' : '正确拼写';
  $('#spellingAnswer').textContent = correct ? entered : word.english;
  const submitButton = $('#spellingSubmit');
  submitButton.textContent = '下一词';
  submitButton.disabled = false;
  submitButton.focus();
  toast(correct ? '拼写正确，复习间隔已延长' : '已加入不熟单，10 分钟后再练');
}

function revealAnswer() {
  if (!state.currentWord) return;
  $('#answerBox').classList.remove('hidden');
  $('#reviewActions').innerHTML = `
    <button class="wrong-button" data-result="wrong">没记住</button>
    <button class="ghost-button" data-mark>标记不熟</button>
    <button class="correct-button" data-result="correct">答对了</button>`;
  $('[data-result="wrong"]').onclick = () => rate(false);
  $('[data-result="correct"]').onclick = () => rate(true);
  $('[data-mark]').onclick = async () => {
    await api(`/api/words/${state.currentWord.id}`, { method: 'PATCH', body: JSON.stringify({ unfamiliar: true }) });
    toast('已标记为不熟单词'); loadStats();
  };
}

async function rate(correct) {
  await recordReview(correct);
  toast(correct ? '答对啦，复习间隔已延长' : '没关系，10 分钟后再见它');
  await loadReview();
}

async function recordReview(correct) {
  await api(`/api/review/${state.currentWord.id}`, { method: 'POST', body: JSON.stringify({ correct }) });
  await loadStats();
}

function openModal() { $('#wordModal').classList.remove('hidden'); setTimeout(() => $('#englishInput').focus(), 50); }
function closeModal() { $('#wordModal').classList.add('hidden'); $('#wordForm').reset(); $('#formError').textContent = ''; }
function bindOpenAdd() { $$('[data-open-add]').forEach(button => button.onclick = openModal); }

$$('.nav-item').forEach(item => item.onclick = () => navigate(item.dataset.page));
$$('.quick-card').forEach(item => item.onclick = () => { state.mode = item.dataset.mode; state.pool = item.dataset.pool; syncReviewControls(); navigate('review'); });
$('#heroStartButton').onclick = () => navigate('review'); $('#quickAddButton').onclick = openModal; bindOpenAdd();
$('#closeModalButton').onclick = closeModal; $('#wordModal').onclick = event => { if (event.target.id === 'wordModal') closeModal(); };
$('#menuButton').onclick = () => $('.sidebar').classList.toggle('open');

$('#wordForm').onsubmit = async event => {
  event.preventDefault(); $('#formError').textContent = '';
  try {
    await api('/api/words', { method: 'POST', body: JSON.stringify({ english: $('#englishInput').value, chinese: $('#chineseInput').value, note: $('#noteInput').value }) });
    closeModal(); toast('新单词已收入词库'); await loadStats();
    if (state.page === 'words') loadWords();
    if (state.page === 'review') loadReview();
  } catch (error) { $('#formError').textContent = error.message; }
};

$('#modeSwitch').onclick = event => {
  const button = event.target.closest('button'); if (!button) return; state.mode = button.dataset.mode; syncReviewControls(); loadReview();
};
$('#poolSelect').onchange = event => { state.pool = event.target.value; loadReview(); };
function syncReviewControls() {
  $$('#modeSwitch button').forEach(button => button.classList.toggle('active', button.dataset.mode === state.mode));
  $('#poolSelect').value = state.pool;
}
let searchTimer; $('#searchInput').oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(loadWords, 250); };
$('#unfamiliarOnly').onchange = loadWords;

const date = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }).format(new Date());
$('#todayLabel').textContent = date;
loadStats();
