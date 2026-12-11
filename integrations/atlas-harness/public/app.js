const $ = selector => document.querySelector(selector);
const state = {
  settings: null, projects: [], models: [], projectId: 'none', session: null,
  mode: 'chat', activeTaskId: null, eventSource: null, pendingApproval: null,
  selectedModel: localStorage.getItem('atlas.model') || '', toastTimer: null,
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.body ? { 'content-type': 'application/json' } : {}), ...(options.headers || {}) },
  });
  const data = response.status === 204 ? {} : await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function toast(message, error = false) {
  const node = $('#toast');
  node.textContent = message;
  node.className = `toast show${error ? ' error' : ''}`;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => { node.className = 'toast'; }, 2700);
}

function currentProject() { return state.projects.find(project => project.id === state.projectId) || null; }
function selectedModel() { return state.selectedModel || state.models[0]?.name || ''; }

function showMode(mode) {
  state.mode = mode === 'agent' ? 'agent' : 'chat';
  $('#mode-chat').classList.toggle('active', state.mode === 'chat');
  $('#mode-agent').classList.toggle('active', state.mode === 'agent');
  $('#mode-chat').setAttribute('aria-selected', String(state.mode === 'chat'));
  $('#mode-agent').setAttribute('aria-selected', String(state.mode === 'agent'));
  for (const id of ['domain-control', 'approval-control', 'cycles-control']) $( `#${id}`).classList.toggle('hidden', state.mode !== 'agent');
  $('#message-input').placeholder = state.mode === 'chat'
    ? 'Pergunte qualquer coisa ao Atlas...'
    : 'Diga ao Atlas o que fazer neste workspace...';
}

function updateModelMenu() {
  const select = $('#model-select');
  select.replaceChildren();
  if (!state.models.length) {
    const option = new Option('Ollama desconectado', '');
    select.add(option);
    state.selectedModel = '';
    return;
  }
  for (const model of state.models) select.add(new Option(model.name, model.name));
  if (!state.models.some(model => model.name === state.selectedModel)) state.selectedModel = state.models[0].name;
  select.value = state.selectedModel;
  localStorage.setItem('atlas.model', state.selectedModel);
}

function updateConnection() {
  const online = state.models.length > 0;
  $('#ollama-status').textContent = online ? `${state.models.length} modelo${state.models.length === 1 ? '' : 's'}` : 'desconectado';
  $('#connection-pill').classList.toggle('offline', !online);
  $('#connection-pill').lastChild.textContent = online ? ' local' : ' offline';
}

async function bootstrap() {
  try {
    const data = await api('/api/bootstrap');
    state.settings = data.settings;
    state.projects = data.projects || [];
    state.models = data.models || [];
    updateModelMenu();
    updateConnection();
    if (data.ollamaError) toast(`Ollama não respondeu: ${data.ollamaError}`, true);
    paintProject();
    await loadSessions();
  } catch (error) { toast(error.message, true); }
}

function paintProject() {
  const project = currentProject();
  const name = project?.name || 'Sem projeto';
  $('#project-name').textContent = name;
  $('#header-project').textContent = name;
  $('#project-path').textContent = project?.path || 'Conversas pessoais salvas separadamente';
  const menu = $('#project-menu');
  menu.replaceChildren();
  const none = document.createElement('button');
  none.innerHTML = '<span>Sem projeto</span><small>pessoal</small>';
  none.onclick = () => selectProject('none');
  menu.append(none);
  for (const item of state.projects) {
    const button = document.createElement('button');
    const label = document.createElement('span');
    label.textContent = item.name;
    const hint = document.createElement('small');
    hint.textContent = state.projectId === item.id ? 'ativo' : '';
    button.append(label, hint);
    button.title = item.path;
    button.onclick = () => selectProject(item.id);
    menu.append(button);
  }
  const add = document.createElement('button');
  add.innerHTML = '<span>＋ Adicionar pasta de projeto</span>';
  add.onclick = openProjectModal;
  menu.append(add);
}

async function selectProject(projectId) {
  state.projectId = projectId;
  state.session = null;
  $('#project-menu').classList.add('hidden');
  paintProject();
  $('#session-title').textContent = 'Nova conversa';
  $('#message-list').replaceChildren();
  $('#message-list').classList.add('hidden');
  $('#welcome').classList.remove('hidden');
  await loadSessions();
}

async function loadSessions() {
  const data = await api(`/api/sessions?projectId=${encodeURIComponent(state.projectId)}`);
  const list = $('#session-list');
  list.replaceChildren();
  if (!data.sessions.length) {
    const empty = document.createElement('div');
    empty.className = 'empty-sessions';
    empty.textContent = state.projectId === 'none' ? 'Suas conversas pessoais aparecem aqui.' : 'Ainda não há conversas neste projeto.';
    list.append(empty);
    return;
  }
  for (const item of data.sessions) {
    const button = document.createElement('button');
    button.className = `session-button${state.session?.id === item.id ? ' active' : ''}`;
    const mark = document.createElement('span');
    mark.className = 'session-mark';
    mark.textContent = item.mode === 'chat' ? '◦' : '⌘';
    const title = document.createElement('span');
    title.className = 'session-title';
    title.textContent = item.title;
    const date = document.createElement('span');
    date.className = 'session-date';
    date.textContent = formatDate(item.updatedAt);
    button.append(mark, title, date);
    button.title = `${item.title} · ${item.status}`;
    button.onclick = () => openSession(item.id);
    list.append(button);
  }
}

function formatDate(value) {
  if (!value) return '';
  const date = new Date(value);
  const today = new Date();
  return date.toDateString() === today.toDateString() ? date.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : date.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
}

async function openSession(id) {
  try {
    const data = await api(`/api/sessions/${id}?projectId=${encodeURIComponent(state.projectId)}`);
    state.session = data.session;
    state.selectedModel = state.session.model || state.selectedModel;
    updateModelMenu();
    state.mode = state.session.mode || 'agent';
    $('#domain-select').value = state.session.domain || 'all';
    $('#approval-select').value = state.session.approvalMode || 'selective';
    $('#cycles-input').value = state.session.maxSteps || state.settings.maxSteps || 25;
    showMode(state.mode);
    $('#session-title').textContent = state.session.title || 'Conversa';
    renderMessages(state.session.messages || []);
    await loadSessions();
    $('#sidebar').classList.remove('open');
  } catch (error) { toast(error.message, true); }
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}

function inlineMarkdown(raw) {
  let text = escapeHtml(raw);
  text = text.replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/(^|\s)(https?:\/\/[^\s<]+)/g, '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>');
  return text;
}

function markdownHtml(markdown) {
  const chunks = [];
  const withoutCode = String(markdown || '').replace(/```([^\n]*)\n([\s\S]*?)```/g, (_, language, code) => {
    const index = chunks.push(`<pre><code>${escapeHtml(code.replace(/\n$/, ''))}</code></pre>`) - 1;
    return `\n@@CODE${index}@@\n`;
  });
  return withoutCode.split(/\n{2,}/).map(block => {
    const trimmed = block.trim();
    if (!trimmed) return '';
    const code = trimmed.match(/^@@CODE(\d+)@@$/);
    if (code) return chunks[Number(code[1])];
    const heading = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (heading) return `<h${heading[1].length}>${inlineMarkdown(heading[2])}</h${heading[1].length}>`;
    if (/^(?:[-*]\s|\d+\.\s)/m.test(trimmed)) {
      const lines = trimmed.split('\n').filter(Boolean);
      const ordered = /^\d+\.\s/.test(lines[0]);
      return `<${ordered ? 'ol' : 'ul'}>${lines.map(line => `<li>${inlineMarkdown(line.replace(/^(?:[-*]|\d+\.)\s+/, ''))}</li>`).join('')}</${ordered ? 'ol' : 'ul'}>`;
    }
    if (trimmed.startsWith('>')) return `<blockquote>${inlineMarkdown(trimmed.replace(/^>\s?/gm, ''))}</blockquote>`;
    return `<p>${inlineMarkdown(trimmed).replace(/\n/g, '<br>')}</p>`;
  }).join('');
}

function redact(value) {
  if (Array.isArray(value)) return value.map(redact);
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, child]) => [/password|secret|token|api.?key/i.test(key) ? key : key, /password|secret|token|api.?key/i.test(key) ? '••••••••' : redact(child)]));
  return value;
}

function renderMessages(messages) {
  const list = $('#message-list');
  list.replaceChildren();
  $('#welcome').classList.toggle('hidden', messages.length > 0);
  list.classList.toggle('hidden', messages.length === 0);
  for (const message of messages) {
    if (message.role === 'user' && typeof message.content === 'string') {
      const row = document.createElement('article');
      row.className = 'message user';
      const body = document.createElement('div');
      body.className = 'message-body';
      body.innerHTML = markdownHtml(message.content);
      row.append(body);
      list.append(row);
      continue;
    }
    if (message.role === 'assistant') {
      const blocks = Array.isArray(message.content) ? message.content : [];
      const visibleText = blocks.filter(block => block.type === 'text').map(block => block.text || '').join('\n');
      const toolUses = blocks.filter(block => block.type === 'tool_use');
      if (!visibleText && !toolUses.length) continue;
      const row = document.createElement('article');
      row.className = 'message assistant';
      const avatar = document.createElement('div');
      avatar.className = 'message-avatar';
      avatar.textContent = 'A';
      const body = document.createElement('div');
      body.className = 'message-body';
      if (visibleText) {
        const text = document.createElement('div');
        text.className = 'message-text';
        text.innerHTML = markdownHtml(visibleText);
        body.append(text);
      }
      if (toolUses.length) {
        const details = document.createElement('details');
        details.className = 'tool-summary';
        const summary = document.createElement('summary');
        summary.textContent = `${toolUses.length} ferramenta${toolUses.length === 1 ? '' : 's'} solicitada${toolUses.length === 1 ? '' : 's'}`;
        const pre = document.createElement('pre');
        pre.textContent = toolUses.map(tool => `${tool.name}\n${JSON.stringify(redact(tool.input || {}), null, 2)}`).join('\n\n');
        details.append(summary, pre);
        body.append(details);
      }
      row.append(avatar, body);
      list.append(row);
      continue;
    }
    if (message.role === 'tool') {
      const row = document.createElement('article');
      row.className = 'message assistant';
      const body = document.createElement('div');
      body.className = 'message-body';
      const details = document.createElement('details');
      details.className = 'tool-summary';
      const summary = document.createElement('summary');
      summary.textContent = 'Evidência retornada pela ferramenta';
      const pre = document.createElement('pre');
      pre.textContent = message.content.map(item => (item.error ? 'ERRO: ' : '') + item.text).join('\n\n').slice(0, 3000);
      details.append(summary, pre);
      body.append(details);
      row.append(body);
      list.append(row);
    }
  }
  $('#conversation').scrollTop = $('#conversation').scrollHeight;
}

function appendActivity(text, icon = '·', error = false, detail = '') {
  const panel = $('#activity-panel');
  const list = $('#activity-list');
  panel.classList.remove('hidden');
  const row = document.createElement('div');
  row.className = `activity-row${error ? ' error' : ''}`;
  const symbol = document.createElement('span');
  symbol.className = 'activity-icon';
  symbol.textContent = icon;
  const content = document.createElement('div');
  content.className = 'activity-content';
  content.textContent = text;
  if (detail) {
    const pre = document.createElement('pre');
    pre.textContent = JSON.stringify(redact(detail), null, 2);
    content.append(pre);
  }
  row.append(symbol, content);
  list.append(row);
  list.scrollTop = list.scrollHeight;
}

const progressLabels = {
  inference_started: ['Consultando o modelo', '◌'],
  inference_stream_open: ['Ollama iniciou o fluxo', '↘'],
  inference_stream_unavailable: ['O servidor não enviou fluxo contínuo', '·'],
  model_response: ['O modelo respondeu; avaliando o próximo passo', '✧'],
  tool_started: ['Preparando uma ferramenta', '⌘'],
  tool_completed: ['Ferramenta concluída', '✓'],
  tool_failed: ['A ferramenta encontrou um problema', '!'],
  context_compacted: ['Contexto organizado para continuar', '↻'],
  context_limit_exceeded: ['O contexto essencial excedeu o limite', '!'],
  inference_retry_scheduled: ['Reconectando ao modelo; nenhuma ferramenta será repetida', '↻'],
  inference_failed: ['A chamada ao modelo falhou', '!'],
  phase_started: ['Iniciando uma fase isolada', '◌'],
  phase_attempt_finished: ['Tentativa da fase encerrada', '✓'],
  phase_finished: ['Fase finalizada', '✓'],
  response_truncated: ['Ollama encerrou a inferência antes do fim', '!'],
  context_window_adjusted: ['Janela real do Ollama detectada', '↻'],
  verification_failed: ['A verificação pediu correção', '!'],
  verification_passed: ['Verificação aprovada', '✓'],
  budget_stopped: ['Limite configurado alcançado', '!'],
};

function handleProgress(data) {
  if (data.kind === 'inference_started') {
    $('#streaming-response-text').textContent = '';
    $('#streaming-response').classList.add('hidden');
  } else if (data.kind === 'inference_text_delta') {
    const preview = $('#streaming-response-text');
    const response = $('#streaming-response');
    response.classList.remove('hidden');
    preview.textContent = `${preview.textContent}${data.text || ''}`.slice(-16_000);
    response.scrollTop = response.scrollHeight;
    const conversation = $('#conversation');
    if (conversation.scrollHeight - conversation.scrollTop - conversation.clientHeight < 180) conversation.scrollTop = conversation.scrollHeight;
    return;
  } else if (data.kind === 'inference_failed') {
    $('#streaming-response-text').textContent = '';
    $('#streaming-response').classList.add('hidden');
  }
  const [base, icon] = progressLabels[data.kind] || [String(data.kind || 'Atlas trabalhando'), '·'];
  let detail = '';
  if (data.kind === 'inference_started') {
    const outputLimit = Number.isFinite(Number(data.maxTokens)) ? Number(data.maxTokens) : -1;
    const outputCapacity = Number.isFinite(Number(data.estimatedOutputCapacityTokens)) ? Number(data.estimatedOutputCapacityTokens) : 'indisponível';
    detail = `etapa ${data.step}; entrada estimada ${data.estimatedInputTokens}; janela enviada ao Ollama ${data.numCtx}; saída ${outputLimit === -1 ? '-1 (sem limite fixo)' : `${outputLimit} tokens`}; espaço estimado na janela ${outputCapacity} tokens`;
  }
  else if (data.kind === 'inference_stream_open') detail = `cabeçalhos em ${(Number(data.headersMs) / 1000).toFixed(2)} s; recebendo conteúdo`;
  else if (data.kind === 'inference_stream_unavailable') detail = 'o resultado será exibido quando a resposta completa chegar';
  else if (data.kind === 'model_response' && data.streamTimings) {
    const timing = data.streamTimings;
    const total = (Number(timing.durationMs) / 1000).toFixed(1);
    const first = Number(timing.firstTextMs) > 0 ? `; primeiro texto em ${(Number(timing.firstTextMs) / 1000).toFixed(1)} s` : '';
    detail = `resposta completa em ${total} s${first}`;
  }
  else if (data.kind === 'tool_completed' || data.kind === 'tool_started' || data.kind === 'tool_failed') detail = data.tool;
  else if (data.kind === 'phase_started') detail = `tentativa ${data.attempt}/${data.maxAttempts}`;
  else if (data.kind === 'inference_failed') {
    const elapsed = Number(data.durationMs) > 0 ? ` · ${(Number(data.durationMs) / 1000).toFixed(1)} s` : '';
    detail = `${data.error || 'erro desconhecido'}${elapsed}`;
  }
  else if (data.kind === 'inference_retry_scheduled') detail = `${data.delayMs} ms`;
  else if (data.kind === 'response_truncated') detail = data.continuationScheduled
    ? 'trecho salvo; continuando em outra inferência sem executar chamadas incompletas'
    : 'trecho e ponto de retomada salvos; o limite de ciclos ou tokens foi alcançado';
  else if (data.kind === 'context_window_adjusted') detail = `${data.previousContextTokens} → ${data.activeContextTokens} tokens; recalculando o orçamento`;
  else if (data.kind === 'budget_stopped') detail = data.reason;
  const error = /failed|exceeded|stopped/i.test(data.kind || '');
  appendActivity(detail ? `${base}: ${detail}` : base, icon, error);
}

async function sendMessage() {
  const input = $('#message-input');
  const text = input.value.trim();
  if (!text || state.activeTaskId) return;
  if (!selectedModel()) return toast('Instale ou conecte um modelo no Ollama antes de enviar.', true);
  const mode = state.mode;
  const domain = mode === 'chat' ? 'web' : $('#domain-select').value;
  const approvalMode = mode === 'chat' ? 'selective' : $('#approval-select').value;
  const maxSteps = Math.max(1, Math.min(200, Number($('#cycles-input').value) || state.settings.maxSteps || 25));
  input.value = '';
  input.style.height = '';
  $('#welcome').classList.add('hidden');
  $('#message-list').classList.remove('hidden');
  const optimistic = document.createElement('article');
  optimistic.className = 'message user';
  const optimisticBody = document.createElement('div');
  optimisticBody.className = 'message-body';
  optimisticBody.textContent = text;
  optimistic.append(optimisticBody);
  $('#message-list').append(optimistic);
  $('#activity-list').replaceChildren();
  $('#streaming-response-text').textContent = '';
  $('#streaming-response').classList.add('hidden');
  $('#activity-panel').classList.remove('hidden');
  $('#activity-title').textContent = mode === 'chat' ? 'Atlas está respondendo' : 'Atlas está trabalhando';
  $('#send-button').disabled = true;
  try {
    if (!state.session) {
      const created = await api('/api/sessions', { method: 'POST', body: JSON.stringify({ projectId: state.projectId, mode, domain, approvalMode, model: selectedModel() }) });
      state.session = created.session;
      await loadSessions();
    }
    const response = await api(`/api/sessions/${state.session.id}/messages`, {
      method: 'POST',
      body: JSON.stringify({ projectId: state.projectId, text, mode, domain, approvalMode, model: selectedModel(), maxSteps }),
    });
    state.activeTaskId = response.taskId;
    connectTask(response.taskId);
  } catch (error) {
    $('#send-button').disabled = false;
    $('#activity-title').textContent = 'Não foi possível iniciar';
    appendActivity(error.message, '!', true);
    toast(error.message, true);
  }
}

function connectTask(taskId) {
  state.eventSource?.close();
  const source = new EventSource(`/api/tasks/${taskId}/events`);
  state.eventSource = source;
  source.addEventListener('progress', event => {
    const data = JSON.parse(event.data);
    handleProgress(data);
  });
  source.addEventListener('approval_required', event => showApproval(JSON.parse(event.data)));
  source.addEventListener('result', async event => {
    const result = JSON.parse(event.data);
    $('#streaming-response-text').textContent = '';
    $('#streaming-response').classList.add('hidden');
    $('#activity-title').textContent = result.status === 'completed' ? 'Tarefa concluída' : result.status === 'paused' ? 'Tarefa pausada' : 'Tarefa encerrada';
    if (result.status !== 'completed' && result.text) appendActivity(result.text, result.status === 'paused' ? '!' : '·', result.status === 'paused');
    try {
      const data = await api(`/api/sessions/${state.session.id}?projectId=${encodeURIComponent(state.projectId)}`);
      state.session = data.session;
      $('#session-title').textContent = state.session.title || 'Conversa';
      renderMessages(state.session.messages || []);
      await loadSessions();
    } catch (error) { toast(error.message, true); }
  });
  source.addEventListener('error', event => {
    if (event.data) {
      const data = JSON.parse(event.data);
      appendActivity(data.message || 'Erro inesperado no agente.', '!', true);
      $('#activity-title').textContent = 'A tarefa encontrou um erro';
    }
  });
  source.addEventListener('done', () => {
    source.close();
    state.eventSource = null;
    state.activeTaskId = null;
    $('#send-button').disabled = false;
    $('#message-input').focus();
  });
}

function showApproval(data) {
  state.pendingApproval = data;
  $('#approval-title').textContent = `Aprovar ${data.name}?`;
  $('#approval-description').textContent = `O agente pediu autorização antes de executar esta ação no workspace selecionado.`;
  $('#approval-details').textContent = JSON.stringify(redact(data.input), null, 2);
  $('#approval-backdrop').classList.remove('hidden');
}

async function answerApproval(approved) {
  const request = state.pendingApproval;
  if (!request || !state.activeTaskId) return;
  try {
    await api(`/api/tasks/${state.activeTaskId}/approval`, { method: 'POST', body: JSON.stringify({ approvalId: request.approvalId, approved }) });
    $('#approval-backdrop').classList.add('hidden');
    state.pendingApproval = null;
    appendActivity(approved ? `${request.name} aprovada` : `${request.name} negada`, approved ? '✓' : '×', !approved);
  } catch (error) { toast(error.message, true); }
}

function openProjectModal() {
  $('#project-menu').classList.add('hidden');
  $('#project-error').textContent = '';
  $('#project-modal-backdrop').classList.remove('hidden');
  $('#project-path-input').focus();
}

async function saveProject() {
  const path = $('#project-path-input').value.trim();
  const name = $('#project-name-input').value.trim();
  try {
    const data = await api('/api/projects', { method: 'POST', body: JSON.stringify({ name, path }) });
    state.projects = [...state.projects.filter(project => project.id !== data.project.id), data.project];
    state.projectId = data.project.id;
    state.session = null;
    $('#project-modal-backdrop').classList.add('hidden');
    paintProject();
    $('#session-title').textContent = 'Nova conversa';
    $('#welcome').classList.remove('hidden');
    $('#message-list').classList.add('hidden');
    await loadSessions();
    toast('Workspace do projeto conectado.');
  } catch (error) { $('#project-error').textContent = error.message; }
}

function openSettings() {
  const s = state.settings;
  $('#setting-ollama-url').value = s.ollamaBaseUrl;
  $('#setting-num-ctx').value = s.numCtx;
  $('#setting-compact').value = s.compactAtTokens;
  $('#setting-cycles').value = s.maxSteps;
  $('#setting-temperature').value = s.temperature;
  $('#setting-internet').checked = s.internetAccess !== false;
  $('#setting-resend-thinking').checked = s.resendThinking !== false;
  $('#settings-error').textContent = '';
  $('#settings-modal-backdrop').classList.remove('hidden');
}

async function saveSettings() {
  const body = {
    ollamaBaseUrl: $('#setting-ollama-url').value.trim(),
    numCtx: $('#setting-num-ctx').value,
    compactAtTokens: $('#setting-compact').value,
    maxSteps: $('#setting-cycles').value,
    temperature: $('#setting-temperature').value,
    internetAccess: $('#setting-internet').checked,
    resendThinking: $('#setting-resend-thinking').checked,
  };
  try {
    const data = await api('/api/settings', { method: 'PUT', body: JSON.stringify(body) });
    state.settings = data.settings;
    $('#settings-modal-backdrop').classList.add('hidden');
    await bootstrap();
    toast('Configurações salvas.');
  } catch (error) { $('#settings-error').textContent = error.message; }
}

$('#send-button').addEventListener('click', sendMessage);
$('#message-input').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); sendMessage(); }
  if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') sendMessage();
});
$('#message-input').addEventListener('input', event => {
  const target = event.currentTarget;
  target.style.height = 'auto';
  target.style.height = `${Math.min(target.scrollHeight, 190)}px`;
});
$('#mode-chat').onclick = () => showMode('chat');
$('#mode-agent').onclick = () => showMode('agent');
$('#new-chat').onclick = () => {
  state.session = null;
  $('#domain-select').value = 'all';
  $('#session-title').textContent = 'Nova conversa';
  $('#message-list').replaceChildren();
  $('#message-list').classList.add('hidden');
  $('#activity-panel').classList.add('hidden');
  $('#welcome').classList.remove('hidden');
  showMode('chat');
  $('#message-input').focus();
  loadSessions();
};
$('#project-select').onclick = () => $('#project-menu').classList.toggle('hidden');
$('#add-project').onclick = openProjectModal;
$('#save-project').onclick = saveProject;
$('#refresh-sessions').onclick = loadSessions;
$('#open-settings').onclick = openSettings;
$('#open-settings-top').onclick = openSettings;
$('#save-settings').onclick = saveSettings;
$('#model-select').onchange = event => { state.selectedModel = event.target.value; localStorage.setItem('atlas.model', state.selectedModel); };
$('#approve-action').onclick = () => answerApproval(true);
$('#deny-action').onclick = () => answerApproval(false);
$('#cancel-task').onclick = async () => {
  if (!state.activeTaskId) return;
  try { await api(`/api/tasks/${state.activeTaskId}/cancel`, { method: 'POST', body: '{}' }); toast('Solicitação de parada enviada.'); }
  catch (error) { toast(error.message, true); }
};
$('#open-sidebar').onclick = () => $('#sidebar').classList.add('open');
$('#close-sidebar').onclick = () => $('#sidebar').classList.remove('open');
for (const button of document.querySelectorAll('[data-close]')) button.onclick = () => $(`#${button.dataset.close}`).classList.add('hidden');
for (const button of document.querySelectorAll('.suggestions button')) button.onclick = () => {
  if (button.dataset.mode) showMode(button.dataset.mode);
  $('#message-input').value = button.dataset.prompt || '';
  $('#message-input').focus();
};
document.addEventListener('click', event => {
  if (!$('#project-menu').contains(event.target) && !$('#project-select').contains(event.target)) $('#project-menu').classList.add('hidden');
});
window.addEventListener('beforeunload', () => state.eventSource?.close());

showMode('chat');
bootstrap();
