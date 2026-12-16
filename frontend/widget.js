/* Same-origin AMIRA widget. No model calls or staff credentials in the browser. */
'use strict';
const $ = id => document.getElementById(id);
const storageKey = 'amira.widget.session.v1';
const contactFields = ['full_name', 'email', 'phone_number', 'program_of_interest', 'city', 'province'];
let session = null;
let state = null;
let busy = false;
let reviewedThroughMessageId = 0;
const suggestionLabels = {full_name:'Full name', email:'Email', phone_number:'Phone number', program_of_interest:'Program of interest', city:'City / municipality', province:'Province'};
const suggestionPanel = document.createElement('section');
suggestionPanel.id = 'contact-suggestion-panel';
suggestionPanel.className = 'contact-suggestion-panel';
suggestionPanel.setAttribute('aria-label', 'Unconfirmed contact suggestions');
$('contact-form').insertBefore(suggestionPanel, $('contact-status'));
const suggestionStyles = document.createElement('link');
suggestionStyles.rel = 'stylesheet';
suggestionStyles.href = '/widget-assets/contact-suggestions.css';
document.head.append(suggestionStyles);

const welcome = 'Hi, I’m AMIRA. I can help with Mapúa MCL admissions and programs. What would you like to know?';
function remember(value) {
  try { value ? sessionStorage.setItem(storageKey, JSON.stringify(value)) : sessionStorage.removeItem(storageKey); } catch (_) { /* In-memory use still works. */ }
}
function setBusy(value, note = '') {
  busy = value;
  for (const id of ['send', 'new-chat', 'finish', 'contact-save', 'contact-open']) $(id).disabled = value;
  $('send').disabled = value || !state || state.status === 'finished';
  $('finish').disabled = value || !state || state.status === 'finished';
  $('contact-open').disabled = value || !state;
  $('query').disabled = value || !state || state.status === 'finished';
  document.querySelectorAll('[data-question]').forEach(el => el.disabled = value || !state || state.status === 'finished');
  $('session-status').textContent = value ? (note || 'Working…') : (!state ? 'Not connected · start a new chat' : state.status === 'finished' ? 'Conversation finished' : 'Conversation active');
  $('chat-form').setAttribute('aria-busy', String(value));
  $('contact-form').querySelectorAll('input').forEach(el => el.disabled = value);
  $('contact-close').disabled = value;
  suggestionPanel.querySelectorAll('button').forEach(el => el.disabled = value);
  updateContactButton();
}
function updateContactButton() {
  const count = Object.keys(state?.contact_suggestions?.fields || {}).length;
  $('contact-open').textContent = count ? `Review contact suggestions (${count})` : 'Counselor follow-up';
}
function fillContactForm() {
  const suggestions = state?.contact_suggestions || {};
  reviewedThroughMessageId = suggestions.latest_user_message_id ?? 0;
  suggestionPanel.replaceChildren();
  const heading = document.createElement('h3');
  heading.textContent = 'Review details from your messages';
  const intro = document.createElement('p');
  intro.textContent = 'Suggestions are not saved contact details. Empty fields may be prefilled below; saved values are kept until you choose a replacement. Check every field before saving. Consent is never extracted from chat.';
  suggestionPanel.append(heading, intro);
  for (const field of contactFields) {
    const saved = state.lead?.[field] || '';
    const proposal = suggestions.fields?.[field];
    $('contact-form').elements[field].value = saved || proposal?.value || '';
    if (!proposal) continue;
    const row = document.createElement('div'); row.className = 'contact-suggestion';
    const label = document.createElement('strong');
    label.textContent = suggestionLabels[field] + ': ' + proposal.value;
    const quote = document.createElement('p'); quote.className = 'suggestion-quote';
    quote.textContent = 'Your message: ' + proposal.quote;
    const status = document.createElement('p'); status.className = 'suggestion-status';
    const conflict = Boolean(saved && saved !== proposal.value);
    status.textContent = conflict ? 'A different saved value is kept in the form.' : saved ? 'Matches your saved value.' : 'Prefilled for review. Not saved yet.';
    row.append(label, quote, status);
    if (conflict) {
      const apply = document.createElement('button'); apply.type = 'button';
      apply.textContent = 'Use this suggestion for ' + suggestionLabels[field].toLowerCase();
      apply.addEventListener('click', () => {
        $('contact-form').elements[field].value = proposal.value;
        status.textContent = 'Suggestion applied to the form. Save details to confirm it.';
      });
      row.append(apply);
    }
    suggestionPanel.append(row);
  }
  for (const warning of suggestions.warnings || []) {
    const note = document.createElement('p'); note.className = 'suggestion-status';
    note.textContent = warning; suggestionPanel.append(note);
  }
  const hasSuggestions = Object.keys(suggestions.fields || {}).length > 0;
  suggestionPanel.hidden = !hasSuggestions && !(suggestions.warnings || []).length;
  $('contact-form').elements.follow_up_consent.checked = Boolean(state.lead?.follow_up_consent);
}
function message(role, text) {
  const wrap = document.createElement('div');
  wrap.className = 'message ' + role;
  const label = document.createElement('p'); label.className = 'label';
  label.textContent = role === 'user' ? 'YOU' : role === 'system' ? 'CONVERSATION' : 'AMIRA';
  const body = document.createElement('div'); body.className = 'body';
  // Treat model responses and user content as text, never executable HTML.
  body.textContent = text;
  wrap.append(label, body); $('messages').append(wrap);
  $('messages').scrollTop = $('messages').scrollHeight;
}
function render() {
  $('messages').replaceChildren();
  message('assistant', welcome);
  for (const entry of state?.messages || []) {
    if (entry.role === 'user' || entry.role === 'assistant') message(entry.role, entry.content);
  }
  $('suggestions').hidden = Boolean(state?.messages?.length) || state?.status === 'finished';
  if (state?.status === 'finished') {
    message('system', 'Chat finished.' + (state.summary ? '\n\nConversation summary:\n' + state.summary : '\nThere are no conversation messages to summarize.') + (state.lead?.follow_up_eligible ? '\n\nYour details and follow-up consent are saved.' : '\n\nYou can optionally save your details using Counselor follow-up.'));
  }
}
async function request(path, method = 'GET', body) {
  const headers = {};
  if (session) headers.Authorization = 'Bearer ' + session.session_token;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  let response;
  try { response = await fetch(path, {method, headers, body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store'}); }
  catch (_) { throw new Error('Connection lost. The operation may have reached the server. Reload this page to check before submitting again.'); }
  let data;
  try { data = await response.json(); } catch (_) { throw new Error('The server returned an unexpected response. Reload to check your session.'); }
  if (!response.ok) {
    if (response.status === 401) { session = null; state = null; remember(null); throw new Error('This session is unavailable. Choose New chat to continue.'); }
    if (response.status === 422 && Array.isArray(data.detail)) {
      throw new Error(data.detail.map(item => String(item.loc?.at(-1) || 'Field') + ': ' + item.msg).join('\n'));
    }
    throw new Error(typeof data.detail === 'string' ? data.detail : 'The request could not be completed. Please try again.');
  }
  return data;
}
function sessionPath(suffix = '') { return '/sessions/' + encodeURIComponent(session.session_id) + suffix; }
async function initialize(fresh = false) {
  setBusy(true, 'Connecting…'); $('notice').textContent = '';
  try {
    if (fresh) { session = null; state = null; remember(null); $('query').value = ''; }
    if (!session && !fresh) {
      try {
        const saved = JSON.parse(sessionStorage.getItem(storageKey));
        if (typeof saved?.session_id === 'string' && typeof saved?.session_token === 'string') session = saved;
      } catch (_) { remember(null); }
    }
    if (!session) { session = await request('/sessions', 'POST'); remember(session); }
    state = await request(sessionPath()); render();
  } catch (error) { $('notice').textContent = error.message; }
  finally { setBusy(false); }
}
function openWidget() { $('widget').hidden = false; $('launcher').setAttribute('aria-expanded', 'true'); }
$('hero-open').addEventListener('click', openWidget);
$('launcher').addEventListener('click', () => { const show = $('widget').hidden; $('widget').hidden = !show; $('launcher').setAttribute('aria-expanded', String(show)); });
$('minimize').addEventListener('click', () => { $('widget').hidden = true; $('launcher').setAttribute('aria-expanded', 'false'); $('launcher').focus(); });
$('new-chat').addEventListener('click', () => {
  if (busy) return;
  if (!state || confirm('Start a new conversation? Your current conversation stays saved on the server, but this tab will switch to the new one.')) initialize(true);
});
$('chat-form').addEventListener('submit', async event => {
  event.preventDefault(); const query = $('query').value.trim();
  if (!query || busy || !state || state.status === 'finished') return;
  setBusy(true, 'AMIRA is preparing an answer…'); $('notice').textContent = '';
  message('user', query); $('suggestions').hidden = true;
  try {
    const result = await request(sessionPath('/chat'), 'POST', {query});
    state.messages.push({role: 'user', content: query}, {role: 'assistant', content: result.response});
    state.lead = result.lead;
    state.contact_suggestions = result.contact_suggestions || {fields:{}};
    if (Object.keys(state.contact_suggestions.fields || {}).length) $('notice').textContent = 'Contact suggestions are ready. Open Review contact suggestions to check and save them. They have not been saved as contact details.';
    message('assistant', result.response); $('query').value = '';
  } catch (error) {
    $('notice').textContent = error.message;
    // Reload the canonical transcript; don't leave a failed send looking saved.
    if (session) { try { state = await request(sessionPath()); render(); } catch (_) {} }
  } finally { setBusy(false); if (state?.status !== 'finished') $('query').focus(); }
});
$('query').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); $('chat-form').requestSubmit(); }
});
document.querySelectorAll('[data-question]').forEach(button => button.addEventListener('click', () => {
  $('query').value = button.dataset.question; $('chat-form').requestSubmit();
}));
$('finish').addEventListener('click', async () => {
  if (busy || !state || state.status === 'finished') return;
  setBusy(true, 'Finishing conversation…'); $('notice').textContent = '';
  try {
    const result = await request(sessionPath('/finish'), 'POST');
    state.status = result.status; state.summary = result.summary; state.lead = result.lead; render();
  } catch (error) { $('notice').textContent = error.message; }
  finally { setBusy(false); }
});
$('contact-open').addEventListener('click', async () => {
  if (!state || busy) return;
  setBusy(true, 'Preparing contact form…');
  try {
    // Refresh confirmed details and drafts together before populating the editor.
    state = await request(sessionPath());
    fillContactForm(); $('contact-status').textContent = '';
    $('contact-dialog').showModal();
  } catch (error) { $('notice').textContent = error.message; }
  finally { setBusy(false); }
});
$('contact-close').addEventListener('click', () => { if (!busy) $('contact-dialog').close(); });
$('contact-dialog').addEventListener('cancel', event => { if (busy) event.preventDefault(); });
$('contact-form').addEventListener('submit', async event => {
  event.preventDefault(); if (busy || !state) return;
  const values = {};
  // PUT is a complete replacement: include every field, including explicit consent.
  for (const field of contactFields) values[field] = $('contact-form').elements[field].value.trim() || null;
  values.follow_up_consent = $('contact-form').elements.follow_up_consent.checked;
  values.reviewed_through_message_id = reviewedThroughMessageId;
  setBusy(true, 'Saving details…'); $('contact-status').textContent = 'Saving…';
  try {
    state.lead = await request(sessionPath('/contact'), 'PUT', values);
    // New messages in another tab remain eligible for later review. This save
    // acknowledges only the messages present when this form was opened.
    state.contact_suggestions = {fields:{}};
    suggestionPanel.replaceChildren(); suggestionPanel.hidden = true;
    $('notice').textContent = '';
    updateContactButton();
    $('contact-status').textContent = state.lead.follow_up_eligible ? 'Saved. Your details and follow-up consent are recorded for Admissions.' : 'Saved. Follow-up is not enabled. Complete name, email, phone, and consent are needed to enable it.';
    if (state.status === 'finished') render();
  } catch (error) { $('contact-status').textContent = error.message; }
  finally { setBusy(false); }
});
initialize();
