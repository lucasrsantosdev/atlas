const $ = selector => document.querySelector(selector);
const state = {
  settings: null, projects: [], models: [], projectId: 'none', session: null,
  mode: 'chat', activeTaskId: null, eventSource: null, pendingApproval: null,
  selectedModel: localStorage.getItem('atlas.model') || '', toastTimer: null,
  attachments: [], previewUrls: [], skills: [], currentInference: null,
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
  state.eventSource?.close(); state.eventSource = null; state.activeTaskId = null;
  state.projectId = projectId;
  state.session = null; state.currentInference = null;
  $('#project-menu').classList.add('hidden');
  paintProject();
  $('#activity-panel').classList.add('hidden'); $('#resume-task').classList.add('hidden'); $('#pause-task').classList.add('hidden'); $('#stop-task').classList.add('hidden');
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
    state.eventSource?.close(); state.eventSource = null;
    state.session = data.session;
    state.activeTaskId = state.session.activeTaskId || null;
    state.selectedModel = state.session.model || state.selectedModel;
    updateModelMenu();
    state.mode = state.session.mode || 'agent';
    $('#domain-select').value = state.session.domain || 'all';
    $('#approval-select').value = state.session.approvalMode || 'selective';
    $('#cycles-input').value = state.session.maxSteps || state.settings.maxSteps || 25;
    showMode(state.mode);
    $('#session-title').textContent = state.session.title || 'Conversa';
    renderMessages(state.session.messages || []);
    updateResumeButton();
    if (state.session.status === 'running' && state.activeTaskId) {
      $('#send-button').disabled = true; $('#attach-file').disabled = true;
      connectTask(state.activeTaskId, state.session.taskEventSequence || 0);
    } else {
      $('#send-button').disabled = false; $('#attach-file').disabled = false;
    }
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

function releasePreviewUrls() {
  for (const url of state.previewUrls) URL.revokeObjectURL(url);
  state.previewUrls = [];
}

function attachmentMediaType(file) {
  if (file.type) return file.type;
  const extension = String(file.name || '').split('.').pop().toLowerCase();
  return ({ png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp' })[extension] || 'application/octet-stream';
}

function imageAttachmentChip(name, mediaType, previewUrl = '') {
  const chip = document.createElement('div'); chip.className = 'image-attachment-chip';
  if (previewUrl && String(mediaType || '').startsWith('image/')) {
    const image = document.createElement('img'); image.src = previewUrl; image.alt = name || 'Attached image'; chip.append(image);
  } else {
    const icon = document.createElement('span'); icon.className = 'attachment-file-icon';
    const extension = String(name || '').includes('.') ? String(name).split('.').pop().toUpperCase().slice(0,4) : 'FILE';
    icon.textContent = extension || 'FILE'; chip.append(icon);
  }
  const label = document.createElement('span'); label.textContent = name || 'Attached file'; chip.append(label); return chip;
}

function renderPendingAttachments() {
  const tray = $('#attachment-preview');
  releasePreviewUrls();
  tray.replaceChildren();
  tray.classList.toggle('hidden', state.attachments.length === 0);
  state.attachments.forEach((file, index) => {
    const url = URL.createObjectURL(file);
    state.previewUrls.push(url);
    const chip = imageAttachmentChip(file.name, attachmentMediaType(file), url);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'remove-attachment';
    remove.textContent = '×';
    remove.setAttribute('aria-label', `Remover ${file.name}`);
    remove.onclick = () => {
      state.attachments.splice(index, 1);
      renderPendingAttachments();
    };
    chip.append(remove);
    tray.append(chip);
  });
}

function fileToAttachment(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error(`Não foi possível ler ${file.name}.`));
    reader.onload = () => {
      const encoded = String(reader.result || '').split(',', 2)[1];
      if (!encoded) return reject(new Error('Arquivo invalido: ' + file.name));
      resolve({ name: file.name, mediaType: attachmentMediaType(file), data: encoded });
    };
    reader.readAsDataURL(file);
  });
}

function addFiles(fileList) {
  const accepted = [];
  let imageCount = state.attachments.filter(file => ['image/png','image/jpeg','image/webp'].includes(attachmentMediaType(file))).length;
  let totalBytes = state.attachments.reduce((sum, file) => sum + file.size, 0);
  for (const file of [...fileList]) {
    const isImage = ['image/png','image/jpeg','image/webp'].includes(file.type);
    const limit = isImage ? 5 * 1024 * 1024 : 10 * 1024 * 1024;
    if (file.size <= 0 || file.size > limit) { toast(file.name + ': limite de ' + (isImage ? '5 MiB' : '10 MiB') + ' por arquivo.', true); continue; }
    if (isImage && imageCount >= 3) { toast('Maximo de 3 imagens por mensagem.', true); continue; }
    if (state.attachments.length + accepted.length >= 10) { toast('Maximo de 10 arquivos por mensagem.', true); break; }
    if (totalBytes + file.size > 25 * 1024 * 1024) { toast('Limite total de anexos: 25 MiB.', true); break; }
    accepted.push(file); totalBytes += file.size; if (isImage) imageCount += 1;
  }
  state.attachments.push(...accepted); renderPendingAttachments();
}



function renderMessages(messages) {
  releasePreviewUrls();
  const list = $('#message-list'); list.replaceChildren();
  $('#welcome').classList.toggle('hidden', messages.length > 0);
  list.classList.toggle('hidden', messages.length === 0);
  const assistantIndexes = messages.map((message, index) => message.role === 'assistant' ? index : -1).filter(index => index >= 0);
  const lastAssistantIndex = assistantIndexes.length ? assistantIndexes[assistantIndexes.length - 1] : -1;
  const timeline = [];
  messages.forEach((message, index) => {
    if (message.role === 'user' && (typeof message.content === 'string' || Array.isArray(message.content))) {
      const row = document.createElement('article'); row.className = 'message user';
      const body = document.createElement('div'); body.className = 'message-body';
      const blocks = Array.isArray(message.content) ? message.content : [{ type: 'text', text: message.content }];
      const text = blocks.filter(block => block?.type === 'text').map(block => block.text || '').join('\n');
      if (text) { const paragraph = document.createElement('div'); paragraph.innerHTML = markdownHtml(text); body.append(paragraph); }
      const attachments = blocks.filter(block => ['image_attachment','file_attachment'].includes(block?.type));
      if (attachments.length) { const tray = document.createElement('div'); tray.className = 'message-attachments'; for (const attachment of attachments) tray.append(imageAttachmentChip(attachment.name, attachment.media_type)); body.append(tray); }
      row.append(body); list.append(row); return;
    }
    if (message.role === 'assistant') {
      const blocks = Array.isArray(message.content) ? message.content : [];
      const visibleText = blocks.filter(block => block.type === 'text').map(block => block.text || '').join('\n');
      const toolUses = blocks.filter(block => block.type === 'tool_use');
      if (toolUses.length || index !== lastAssistantIndex) {
        if (visibleText || toolUses.length) timeline.push({ text: visibleText, toolUses, step: timeline.length + 1 });
        return;
      }
      if (!visibleText) return;
      const row = document.createElement('article'); row.className = 'message assistant';
      const avatar = document.createElement('div'); avatar.className = 'message-avatar'; avatar.textContent = 'A';
      const body = document.createElement('div'); body.className = 'message-body';
      const textNode = document.createElement('div'); textNode.className = 'message-text'; textNode.innerHTML = markdownHtml(visibleText);
      body.append(textNode); row.append(avatar, body); list.append(row); return;
    }
    if (message.role === 'tool') {
      const row = document.createElement('article'); row.className = 'message assistant';
      const body = document.createElement('div'); body.className = 'message-body';
      const details = document.createElement('details'); details.className = 'tool-summary';
      const summary = document.createElement('summary'); summary.textContent = 'Evidência retornada pela ferramenta';
      const pre = document.createElement('pre'); pre.textContent = (message.content || []).map(item => (item.error ? 'ERRO: ' : '') + item.text).join('\n\n').slice(0, 3000);
      details.append(summary, pre); body.append(details); row.append(body); list.append(row);
    }
  });
  const persistedActivity = Array.isArray(state.session?.activity) ? state.session.activity.slice(-120) : [];
  renderWorkTimeline(persistedActivity.length ? persistedActivity : timeline);
  $('#conversation').scrollTop = $('#conversation').scrollHeight;
}

function renderWorkTimeline(items) {
  const panel = $('#activity-panel'), list = $('#activity-list'); list.replaceChildren();
  items = items.map((item, index) => ({ ...item, step: item.step || index + 1 }));
  if (!items.length) return;
  panel.classList.remove('hidden');
  for (const item of items) {
    const details = document.createElement('details'); details.className = 'work-inference';
    const summary = document.createElement('summary');
    const eventLabels = {
      inference_started: 'Inferência iniciada',
      model_response: 'Resposta recebida',
      tool_started: 'Executando ferramenta',
      tool_completed: 'Ferramenta concluída',
      tool_failed: 'Falha na ferramenta',
      phase_started: 'Fase iniciada',
      phase_attempt_finished: 'Tentativa da fase encerrada',
      phase_finished: 'Fase concluída',
      task_context_reset: 'Contexto reiniciado com checkpoint',
      response_truncated: 'Continuação salva',
      budget_stopped: 'Limite de ciclos alcançado',
      context_compacted: 'Histórico compactado',
      context_window_adjusted: 'Janela de contexto ajustada',
      verification_failed: 'Verificação pediu correção',
      verification_passed: 'Verificação concluída',
    };
    summary.textContent = item.kind
      ? (item.step || '') + ' · ' + (eventLabels[item.kind] || item.kind)
      : 'Inferência ' + item.step + (item.toolUses.length ? ' · ' + item.toolUses.length + ' ferramenta(s) solicitada(s)' : ' · etapa intermediária');
    const content = document.createElement('div'); content.className = 'work-inference-content';
    if (item.kind) {
      const detailsText = [
        item.tool ? 'Ferramenta: ' + item.tool : '',
        item.text ? item.text : '',
        item.error ? 'Erro: ' + item.error : '',
        item.reason ? 'Motivo: ' + item.reason : '',
        item.status ? 'Status: ' + item.status : '',
        item.attempt ? 'Tentativa: ' + item.attempt + '/' + (item.maxAttempts || '?') : '',
        item.previousTokenWindow ? 'Tokens antes do reinício: ' + item.previousTokenWindow : '',
        item.totalTokens ? 'Tokens acumulados: ' + item.totalTokens : '',
      ].filter(Boolean).join('\n');
      if (detailsText) { const note = document.createElement('pre'); note.textContent = detailsText.slice(0, 5000); content.append(note); }
      if (item.input) { const input = document.createElement('pre'); input.textContent = JSON.stringify(redact(item.input), null, 2); content.append(input); }
    } else {
      if (item.text) { const textNode = document.createElement('div'); textNode.className = 'message-text'; textNode.innerHTML = markdownHtml(item.text); content.append(textNode); }
      if (item.toolUses.length) { const tools = document.createElement('pre'); tools.textContent = item.toolUses.map(tool => tool.name + '\n' + JSON.stringify(redact(tool.input || {}), null, 2)).join('\n\n'); content.append(tools); }
    }
    details.append(summary, content); list.append(details);
  }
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
  task_context_reset: ['Contexto reiniciado com checkpoint', '↻'],
};

function startInferenceCard(step) {
  const details = document.createElement('details'); details.className = 'work-inference live-work-inference'; details.open = true;
  const summary = document.createElement('summary'); summary.textContent = 'Inferência ' + step + ' · gerando resposta';
  const content = document.createElement('div'); content.className = 'work-inference-content inference-live-text';
  details.append(summary, content); $('#activity-list').append(details);
  $('#activity-panel').classList.remove('hidden'); $('#welcome').classList.add('hidden');
  state.currentInference = { details, summary, content, step };
}

function finishInferenceCard(status, note = '') {
  const current = state.currentInference; if (!current) return;
  current.summary.textContent = 'Inferência ' + current.step + ' · ' + status;
  if (note && !current.content.textContent.trim()) current.content.textContent = note;
  current.details.open = true; state.currentInference = null;
}

function handleProgress(data) {
  if (data.kind === 'inference_started') { startInferenceCard(data.step); }
  else if (data.kind === 'inference_text_delta') {
    if (!state.currentInference) startInferenceCard(data.step);
    const node = state.currentInference.content; node.textContent = (node.textContent + (data.text || '')).slice(-24_000);
    const conversation = $('#conversation');
    if (conversation.scrollHeight - conversation.scrollTop - conversation.clientHeight < 220) conversation.scrollTop = conversation.scrollHeight;
    return;
  } else if (data.kind === 'model_response') {
    if (!state.currentInference) startInferenceCard(data.step);
    if (!state.currentInference.content.textContent.trim() && data.text) state.currentInference.content.textContent = data.text;
    finishInferenceCard(data.toolCalls ? 'ferramentas solicitadas' : 'resposta recebida', data.toolCalls ? 'O modelo solicitou ferramentas nesta inferência.' : '');
  } else if (data.kind === 'inference_failed') {
    finishInferenceCard('interrompida', 'A inferência falhou antes de produzir uma resposta visível.');
  } else if (data.kind === 'response_truncated') {
    finishInferenceCard('limite de saída atingido', 'O trecho foi salvo para continuação.');
  }
  const pair = progressLabels[data.kind] || [String(data.kind || 'Atlas trabalhando'), '.'];
  const base = pair[0], icon = pair[1]; let detail = '';
  if (data.kind === 'inference_started') detail = 'etapa ' + data.step + '; entrada estimada ' + data.estimatedInputTokens + '; contexto ' + data.numCtx + ' tokens';
  else if (data.kind === 'inference_stream_open') detail = 'fluxo iniciado; recebendo resposta';
  else if (data.kind === 'inference_stream_unavailable') detail = 'resposta será exibida ao final da inferência';
  else if (data.kind === 'model_response' && data.streamTimings) detail = 'resposta completa em ' + (Number(data.streamTimings.durationMs) / 1000).toFixed(1) + ' s';
  else if (['tool_completed','tool_started','tool_failed'].includes(data.kind)) detail = data.tool;
  else if (data.kind === 'phase_started') detail = 'tentativa ' + data.attempt + '/' + data.maxAttempts;
  else if (data.kind === 'inference_failed') detail = (data.error || 'erro desconhecido') + (Number(data.durationMs) > 0 ? ' - ' + (Number(data.durationMs) / 1000).toFixed(1) + ' s' : '');
  else if (data.kind === 'inference_retry_scheduled') detail = data.delayMs + ' ms';
  else if (data.kind === 'response_truncated') detail = data.continuationScheduled ? 'trecho salvo; continuando em outra inferência' : 'trecho e ponto de retomada salvos; limite alcançado';
  else if (data.kind === 'context_window_adjusted') detail = data.previousContextTokens + ' -> ' + data.activeContextTokens + ' tokens';
  else if (data.kind === 'budget_stopped') detail = data.reason;
  const error = /failed|exceeded|stopped/i.test(data.kind || '');
  appendActivity(detail ? base + ': ' + detail : base, icon, error);
}
async function sendMessage() {
  const input = $('#message-input'); const text = input.value.trim(); const selectedFiles = [...state.attachments];
  if ((!text && !selectedFiles.length) || state.activeTaskId) return;
  if (!selectedModel()) return toast('Instale ou conecte um modelo no Ollama antes de enviar.', true);
  const mode = state.mode; const domain = mode === 'chat' ? 'web' : $('#domain-select').value;
  const approvalMode = mode === 'chat' ? 'selective' : $('#approval-select').value;
  const maxSteps = Math.max(1, Math.min(200, Number($('#cycles-input').value) || state.settings.maxSteps || 25));
  input.value = ''; input.style.height = ''; $('#welcome').classList.add('hidden'); $('#message-list').classList.remove('hidden');
  const optimistic = document.createElement('article'); optimistic.className = 'message user';
  const optimisticBody = document.createElement('div'); optimisticBody.className = 'message-body'; if (text) optimisticBody.textContent = text;
  if (selectedFiles.length) {
    const tray = document.createElement('div'); tray.className = 'message-attachments';
    for (const file of selectedFiles) { const url = URL.createObjectURL(file); state.previewUrls.push(url); tray.append(imageAttachmentChip(file.name, attachmentMediaType(file), url)); }
    optimisticBody.append(tray);
  }
  optimistic.append(optimisticBody); $('#message-list').append(optimistic);
  $('#activity-list').replaceChildren(); $('#streaming-response-text').textContent = ''; $('#streaming-response').classList.add('hidden');
  state.currentInference = null; $('#activity-panel').classList.remove('hidden');
  $('#activity-title').textContent = mode === 'chat' ? 'Atlas respondendo' : 'Atlas trabalhando';
  $('#send-button').disabled = true; $('#attach-file').disabled = true; $('#pause-task').classList.add('hidden'); $('#stop-task').classList.add('hidden'); $('#resume-task').classList.add('hidden');
  try {
    const converted = await Promise.all(selectedFiles.map(fileToAttachment));
    const images = converted.filter(item => ['image/png','image/jpeg','image/webp'].includes(item.mediaType));
    const files = converted.filter(item => !['image/png','image/jpeg','image/webp'].includes(item.mediaType));
    if (!state.session) {
      const created = await api('/api/sessions', { method: 'POST', body: JSON.stringify({ projectId: state.projectId, mode, domain, approvalMode, model: selectedModel() }) });
      state.session = created.session; await loadSessions();
    }
    const response = await api('/api/sessions/' + state.session.id + '/messages', {
      method: 'POST', body: JSON.stringify({ projectId: state.projectId, text, images, files, mode, domain, approvalMode, model: selectedModel(), maxSteps }),
    });
    state.attachments = []; $('#file-input').value = ''; $('#attachment-preview').replaceChildren(); $('#attachment-preview').classList.add('hidden');
    state.activeTaskId = response.taskId; $('#pause-task').classList.remove('hidden'); $('#pause-task').disabled = false; $('#stop-task').classList.remove('hidden'); $('#stop-task').disabled = false;
    connectTask(response.taskId);
  } catch (error) {
    $('#send-button').disabled = false; $('#attach-file').disabled = false; $('#activity-title').textContent = 'Nao foi possivel iniciar';
    appendActivity(error.message, '!', true); toast(error.message, true);
  }
}

function updateResumeButton() {
  const status = state.session?.status || 'idle';
  const eligible = !!state.session && ['paused', 'error'].includes(status) && Array.isArray(state.session.messages) && state.session.messages.length > 0;
  const running = status === 'running';
  $('#resume-task').classList.toggle('hidden', !eligible);
  $('#pause-task').classList.toggle('hidden', !(running && !!state.activeTaskId));
  $('#stop-task').classList.toggle('hidden', !(running && !!state.activeTaskId));
  $('#activity-panel').classList.toggle('hidden', !(running || eligible));
  if (running) $('#activity-title').textContent = 'Atlas trabalhando';
  else if (eligible) {
    $('#activity-title').textContent = status === 'error' ? 'Tarefa interrompida por falha' : 'Tarefa pausada - checkpoint salvo';
    if (!$('#activity-list').children.length) appendActivity(state.session.pauseReason || 'Checkpoint salvo. A tarefa pode ser retomada.', '↻');
  }
}

async function refreshCurrentSession() {
  if (!state.session?.id) return;
  try { const data = await api('/api/sessions/' + state.session.id + '?projectId=' + encodeURIComponent(state.projectId)); state.session = data.session; $('#session-title').textContent = state.session.title || 'Conversa'; renderMessages(state.session.messages || []); updateResumeButton(); await loadSessions(); }
  catch (error) { toast(error.message, true); }
}

async function connectTask(taskId, after = 0) {
  state.eventSource?.close(); const source = new EventSource('/api/tasks/' + taskId + '/events?after=' + encodeURIComponent(after)); state.eventSource = source;
  source.addEventListener('progress', event => handleProgress(JSON.parse(event.data)));
  source.addEventListener('approval_required', event => showApproval(JSON.parse(event.data)));
  source.addEventListener('result', async event => { const result = JSON.parse(event.data); $('#activity-title').textContent = result.status === 'completed' ? 'Tarefa concluída' : result.status === 'paused' ? 'Tarefa pausada' : result.status === 'cancelled' ? 'Tarefa parada' : 'Tarefa encerrada'; if (result.status !== 'completed' && result.text) appendActivity(result.text, result.status === 'paused' ? '!' : '?', result.status === 'paused'); await refreshCurrentSession(); });
  source.addEventListener('error', event => { if (event.data) { const data = JSON.parse(event.data); appendActivity(data.message || 'Erro inesperado no agente.', '!', true); $('#activity-title').textContent = 'A tarefa encontrou um erro'; } });
  source.addEventListener('done', async () => { source.close(); state.eventSource = null; state.activeTaskId = null; $('#send-button').disabled = false; $('#attach-file').disabled = false; $('#pause-task').classList.add('hidden'); $('#pause-task').disabled = false; $('#stop-task').classList.add('hidden'); $('#stop-task').disabled = false; await refreshCurrentSession(); $('#message-input').focus(); });
}

async function resumeSession() {
  if (!state.session?.id || state.activeTaskId) return;
  const button = $('#resume-task'); button.disabled = true; button.setAttribute('aria-label', 'Retomando checkpoint'); button.title = 'Retomando checkpoint';
  try {
    const response = await api('/api/sessions/' + state.session.id + '/resume', { method: 'POST', body: JSON.stringify({ projectId: state.projectId }) });
    state.activeTaskId = response.taskId; state.currentInference = null; $('#activity-panel').classList.remove('hidden'); $('#resume-task').classList.add('hidden');
    $('#pause-task').classList.remove('hidden'); $('#pause-task').disabled = false; $('#stop-task').classList.remove('hidden'); $('#stop-task').disabled = false;
    $('#send-button').disabled = true; $('#attach-file').disabled = true; connectTask(response.taskId);
    toast('Checkpoint retomado. Tokens e ciclos zerados; historico e metricas preservados.');
  } catch (error) { toast(error.message, true); }
  finally { button.disabled = false; button.setAttribute('aria-label', 'Retomar checkpoint e zerar tokens'); button.title = 'Retomar checkpoint e zerar tokens'; }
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

function setSettingsPage(page) {
  const selected = page === 'skills' ? 'skills' : 'general';
  $('#settings-page-general').classList.toggle('hidden', selected !== 'general');
  $('#settings-page-skills').classList.toggle('hidden', selected !== 'skills');
  $('#settings-general-actions').classList.toggle('hidden', selected !== 'general');
  $('#settings-skills-actions').classList.toggle('hidden', selected !== 'skills');
  for (const button of document.querySelectorAll('[data-settings-page]')) {
    const active = button.dataset.settingsPage === selected;
    button.classList.toggle('active', active);
    button.setAttribute('aria-current', active ? 'page' : 'false');
  }
  if (selected === 'skills') loadSkills();
}

function renderSkills() {
  const list = $('#skills-list');
  list.replaceChildren();
  const total = state.skills.length;
  const enabled = state.skills.filter(skill => skill.enabled).length;
  $('#skills-count').textContent = enabled + ' de ' + total + ' Skills ativas';
  if (!total) {
    const empty = document.createElement('div');
    empty.className = 'skills-empty';
    empty.textContent = 'Nenhuma Skill encontrada. Adicione uma pasta de Skills ao workspace ou configure caminhos externos em .atlas/skills.json.';
    list.append(empty);
    return;
  }
  for (const skill of state.skills) {
    const card = document.createElement('article');
    card.className = 'skill-card' + (skill.enabled ? '' : ' disabled');
    const main = document.createElement('div');
    main.className = 'skill-card-main';
    const identity = document.createElement('div');
    identity.className = 'skill-identity';
    const title = document.createElement('h4');
    title.textContent = skill.name;
    const origin = document.createElement('span');
    origin.className = 'skill-origin';
    origin.textContent = skill.origin || skill.root || 'Skill local';
    identity.append(title, origin);
    const description = document.createElement('p');
    description.textContent = skill.description || 'Sem descrição.';
    const resources = Array.isArray(skill.resources) ? skill.resources : [];
    const scripts = resources.filter(item => item.kind === 'script').length;
    const resourceCount = resources.filter(item => item.kind !== 'script').length;
    const meta = document.createElement('div');
    meta.className = 'skill-meta';
    meta.textContent = resourceCount + ' recurso' + (resourceCount === 1 ? '' : 's') + ' · ' + scripts + ' script' + (scripts === 1 ? '' : 's');
    main.append(identity, description, meta);
    const control = document.createElement('label');
    control.className = 'skill-toggle';
    const toggle = document.createElement('input');
    toggle.type = 'checkbox';
    toggle.checked = !!skill.enabled;
    toggle.setAttribute('aria-label', (skill.enabled ? 'Desativar ' : 'Ativar ') + skill.name);
    toggle.addEventListener('change', () => toggleSkill(skill.name, toggle.checked, toggle));
    const visual = document.createElement('span');
    visual.className = 'skill-toggle-track';
    control.append(toggle, visual);
    card.append(main, control);
    if (resources.length) {
      const details = document.createElement('details');
      details.className = 'skill-resources';
      const summary = document.createElement('summary');
      summary.textContent = 'Ver recursos e scripts (' + resources.length + ')';
      const resourceList = document.createElement('div');
      resourceList.className = 'skill-resource-list';
      for (const item of resources) {
        const row = document.createElement('div');
        const name = document.createElement('span');
        name.textContent = item.path;
        const kind = document.createElement('small');
        kind.textContent = item.kind === 'script' ? 'SCRIPT' : item.kind === 'binary' ? 'ARQUIVO' : 'RECURSO';
        row.append(name, kind);
        resourceList.append(row);
      }
      details.append(summary, resourceList);
      card.append(details);
    }
    list.append(card);
  }
}

async function loadSkills() {
  const list = $('#skills-list');
  list.innerHTML = '<div class="skills-loading">Buscando Skills disponíveis…</div>';
  try {
    const data = await api('/api/skills?projectId=' + encodeURIComponent(state.projectId));
    state.skills = data.skills || [];
    renderSkills();
  } catch (error) {
    list.replaceChildren();
    const failed = document.createElement('div');
    failed.className = 'skills-empty error';
    failed.textContent = 'Não foi possível carregar as Skills: ' + error.message;
    list.append(failed);
  }
}

function showSkillInstall(show = true) {
  $('#skill-install-panel').classList.toggle('hidden', !show);
  $('#skill-install-error').textContent = '';
  if (show) $('#skill-install-source').focus();
}

function updateSkillInstallSource() {
  const source = $('#skill-install-source').value;
  $('#skill-git-fields').classList.toggle('hidden', source !== 'git');
  $('#skill-local-fields').classList.toggle('hidden', source !== 'local');
  $('#install-skill').textContent = source === 'git' ? 'Clonar e instalar' : 'Adicionar pasta';
}

async function installSkill() {
  const source = $('#skill-install-source').value;
  const button = $('#install-skill');
  const errorBox = $('#skill-install-error');
  const body = source === 'git'
    ? { source, url: $('#skill-git-url').value.trim(), branch: $('#skill-git-branch').value.trim(), projectId: state.projectId }
    : { source, path: $('#skill-local-path').value.trim(), projectId: state.projectId };
  if (source === 'git' && !body.url) { errorBox.textContent = 'Informe a URL HTTPS do repositório Git.'; return; }
  if (source === 'local' && !body.path) { errorBox.textContent = 'Informe o caminho absoluto da pasta.'; return; }
  button.disabled = true;
  button.textContent = source === 'git' ? 'Clonando repositório…' : 'Verificando pasta…';
  errorBox.textContent = '';
  try {
    const data = await api('/api/skills/install', { method: 'POST', body: JSON.stringify(body) });
    state.skills = data.skills || [];
    renderSkills();
    showSkillInstall(false);
    $('#skill-git-url').value = '';
    $('#skill-git-branch').value = '';
    $('#skill-local-path').value = '';
    toast(data.added.length + ' Skill(s) adicionada(s) com sucesso.');
  } catch (error) {
    errorBox.textContent = error.message;
  } finally {
    button.disabled = false;
    updateSkillInstallSource();
  }
}
async function toggleSkill(name, enabled, input) {
  input.disabled = true;
  try {
    const data = await api('/api/skills/' + encodeURIComponent(name), {
      method: 'PUT',
      body: JSON.stringify({ projectId: state.projectId, enabled }),
    });
    state.skills = data.skills || [];
    renderSkills();
    toast(enabled ? 'Skill ' + name + ' ativada.' : 'Skill ' + name + ' desativada.');
  } catch (error) {
    input.checked = !enabled;
    toast(error.message, true);
  } finally {
    input.disabled = false;
  }
}
function openSettings() {
  setSettingsPage('general');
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
  setSettingsPage('general');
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
$('#attach-file').addEventListener('click', () => $('#file-input').click());
$('#file-input').addEventListener('change', event => { addFiles(event.currentTarget.files || []); event.currentTarget.value = ''; });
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
  state.eventSource?.close(); state.eventSource = null; state.activeTaskId = null;
  state.session = null; state.currentInference = null;
  $('#activity-panel').classList.add('hidden'); $('#resume-task').classList.add('hidden'); $('#pause-task').classList.add('hidden'); $('#stop-task').classList.add('hidden');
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
$('#refresh-skills').onclick = loadSkills;
$('#show-install-skill').onclick = () => showSkillInstall(true);
$('#cancel-install-skill').onclick = () => showSkillInstall(false);
$('#skill-install-source').onchange = updateSkillInstallSource;
$('#install-skill').onclick = installSkill;
for (const button of document.querySelectorAll('[data-settings-page]')) button.onclick = () => setSettingsPage(button.dataset.settingsPage);
updateSkillInstallSource();
$('#model-select').onchange = event => { state.selectedModel = event.target.value; localStorage.setItem('atlas.model', state.selectedModel); };
$('#approve-action').onclick = () => answerApproval(true);
$('#deny-action').onclick = () => answerApproval(false);
$('#pause-task').onclick = async () => {
  if (!state.activeTaskId) return;
  $('#pause-task').disabled = true;
  try {
    await api('/api/tasks/' + state.activeTaskId + '/cancel', { method: 'POST', body: '{}' });
    toast('Pausa solicitada. O checkpoint sera salvo.');
  } catch (error) {
    $('#pause-task').disabled = false; toast(error.message, true);
  }
};
$('#stop-task').onclick = async () => {
  if (!state.activeTaskId) return;
  const button = $('#stop-task'); button.disabled = true;
  try {
    await api('/api/tasks/' + state.activeTaskId + '/stop', { method: 'POST', body: '{}' });
    toast('Encerramento solicitado. A tarefa será parada sem criar checkpoint de retomada.');
  } catch (error) { button.disabled = false; toast(error.message, true); }
};
$('#resume-task').onclick = resumeSession;
$('#toggle-work-block').onclick = () => {
  const panel = $('#activity-panel');
  const collapsed = panel.classList.toggle('work-collapsed');
  $('#toggle-work-block').classList.toggle('is-collapsed', collapsed);
  $('#toggle-work-block').setAttribute('aria-expanded', String(!collapsed));
  $('#toggle-work-block').setAttribute('aria-label', collapsed ? 'Expandir bloco de trabalho' : 'Recolher bloco de trabalho');
  $('#toggle-work-block').title = collapsed ? 'Expandir bloco de trabalho' : 'Recolher bloco de trabalho';
};$('#open-sidebar').onclick = () => $('#sidebar').classList.add('open');
$('#close-sidebar').onclick = () => $('#sidebar').classList.remove('open');
for (const button of document.querySelectorAll('[data-close]')) button.onclick = () => $('#' + button.dataset.close).classList.add('hidden');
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
