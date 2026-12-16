'use strict';
const $ = id => document.getElementById(id);
let adminKey = '';
let generation = 0;
let busy = false;
let dashboard = null;
let selectedSession = null;
const pending = new Set();
const e = (tag, text, className) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = String(text); if (className) node.className = className; return node; };
function date(value) {
  if (!value) return 'Not recorded';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString('en-PH', {timeZone: 'Asia/Manila', dateStyle:'medium', timeStyle:'short'}) + ' PHT';
}
function leadName(id) { return dashboard?.leads.find(l => l.session_id === id)?.full_name || 'Session ' + String(id).slice(0,8); }
function badge(text, tone = '') { return e('span', text, 'badge ' + tone); }
function button(text, callback, className='secondary') {
  const node = e('button', text, className); node.type='button'; node.addEventListener('click', callback); node.dataset.busyControl='true'; return node;
}
function setBusy(value) {
  busy = value;
  $('login-button').disabled = value;
  $('refresh').disabled = value;
  document.querySelectorAll('[data-busy-control]').forEach(node => { node.disabled = value || node.dataset.blocked === 'true'; });
  $('workspace').setAttribute('aria-busy', String(value));
}
function lock(message='') {
  generation++;
  for (const controller of pending) controller.abort();
  pending.clear(); adminKey=''; dashboard=null; selectedSession=null;
  $('admin-key').value=''; $('workspace').hidden=true; $('login-screen').hidden=false;
  for (const id of ['notification-list','lead-rows','origin-list','session-detail']) $(id).replaceChildren();
  if ($('session-dialog').open) $('session-dialog').close();
  for (const id of ['count-total','count-general','count-valid','count-invalid']) $(id).textContent='0';
  $('detail-error').textContent=''; $('notice').textContent=''; $('login-error').textContent=message;
  $('last-updated').textContent='Not yet refreshed'; setBusy(false);
}
async function api(path, method='GET', body) {
  const version = generation;
  if (!adminKey) throw new Error('Enter the staff access key.');
  const controller = new AbortController(); pending.add(controller);
  try {
    const headers = {'X-Admin-Key':adminKey};
    if (body !== undefined) headers['Content-Type']='application/json';
    const response = await fetch(path, {method, headers, cache:'no-store', signal:controller.signal, body:body===undefined?undefined:JSON.stringify(body)});
    if (version !== generation) throw new Error('Workspace locked.');
    const data = await response.json();
    if (version !== generation) throw new Error('Workspace locked.');
    if (!response.ok) {
      const message = typeof data.detail === 'string' ? data.detail : 'The request could not be completed.';
      if (response.status === 401 || response.status === 503) lock(message);
      throw new Error(message);
    }
    return data;
  } catch (error) {
    if (version !== generation || error.name === 'AbortError') throw new Error('Workspace locked.');
    if (error instanceof TypeError) throw new Error('Connection lost. Displayed data may be outdated. Refresh before making another change.');
    throw error;
  } finally { pending.delete(controller); }
}
function renderStats() {
  const counts = dashboard.lead_counts;
  $('count-total').textContent=Object.values(counts).reduce((sum,n)=>sum+Number(n||0),0);
  for (const name of ['general','valid','invalid']) $('count-'+name).textContent=counts[name[0].toUpperCase()+name.slice(1)]||0;
}
function renderLeads() {
  const query=$('lead-search').value.trim().toLowerCase(); const category=$('lead-filter').value;
  const rows=dashboard.leads.filter(l => (category==='all'||l.category===category) && [l.full_name,l.email,l.phone_number,l.program_of_interest,l.city,l.province,l.session_id].some(v=>String(v||'').toLowerCase().includes(query)));
  $('lead-rows').replaceChildren();
  const total=Object.values(dashboard.lead_counts).reduce((s,n)=>s+Number(n||0),0);
  $('lead-scope').textContent=`Showing ${rows.length} of ${dashboard.leads.length} loaded records. The API returns up to 100 recent leads; overall counts cover ${total} stored leads. Search applies to loaded records.`;
  for(const lead of rows) {
    const row=e('tr'); const identity=e('td'); identity.append(e('strong',lead.full_name||'Unnamed lead'),e('small',lead.email||'No email'),e('small',lead.phone_number||'No phone'));
    const categoryCell=e('td');categoryCell.append(badge(lead.category,lead.category==='Valid'?'good':lead.category==='Invalid'?'warn':''));
    const eligibility=e('td');eligibility.append(badge(lead.follow_up_eligible?'Eligible':'Not eligible',lead.follow_up_eligible?'good':''));
    const action=e('td');action.append(button('Open record ↗',()=>openSession(lead.session_id),''));
    row.append(identity,e('td',lead.program_of_interest||'Not supplied'),e('td',[lead.city,lead.province].filter(Boolean).join(', ')||'Not supplied'),categoryCell,eligibility,action);
    $('lead-rows').append(row);
  }
  if(!rows.length){const row=e('tr');const cell=e('td','No matching leads.','empty');cell.colSpan=6;row.append(cell);$('lead-rows').append(row);}
}
function renderNotifications() {
  const filter=$('notification-filter').value;
  $('unread-count').textContent=dashboard.notifications.filter(n=>!n.is_read).length+' unread';
  const notes=dashboard.notifications.filter(n=>filter==='all'||(filter==='unread'&&!n.is_read)||(filter==='actionable'&&n.actionable)||(filter==='inactive'&&n.notification_type==='lead_follow_up'&&!n.follow_up_eligible)||(filter==='resolved'&&n.status==='Resolved'));
  $('notification-list').replaceChildren();
  for (const note of notes) {
    const item=e('article',undefined,'notification');const info=e('div');const title=e('h3');
    if(!note.is_read){const dot=e('span',undefined,'dot');dot.setAttribute('aria-label','Unread');title.append(dot);}
    title.append(e('span',leadName(note.session_id)),badge(note.notification_type==='lead_follow_up'?'Lead follow-up':'Escalation','wine'),badge(note.status));
    info.append(title,e('p',note.department+' · '+note.reason));
    if(note.notification_type==='lead_follow_up'&&!note.follow_up_eligible) info.append(e('p','Inactive · current consent or complete contact details are missing.','inactive'));
    else if(note.status==='Resolved') info.append(e('p','Resolved · no pending action.'));
    else info.append(e('p',note.notification_type==='lead_follow_up'?'Eligible for follow-up based on the latest loaded record.':'Department review requested. Follow-up consent is shown separately in the record.'));
    info.append(e('small',date(note.created_at)));
    const controls=e('div',undefined,'notification-actions');controls.append(button('Open record',()=>openSession(note.session_id)));
    if(!note.is_read) controls.append(button('Mark read',()=>mutate('/admin/notifications/'+encodeURIComponent(note.id)+'/read','POST',undefined,'Notification marked as read.')));
    const select=e('select');select.setAttribute('aria-label','Review status for '+leadName(note.session_id));select.dataset.busyControl='true';
    for(const status of ['Pending','In Progress','Resolved']){const option=e('option',status);option.value=status;option.disabled=note.notification_type==='lead_follow_up'&&!note.follow_up_eligible&&status!=='Resolved';select.append(option);}
    select.value=note.status;
    const save=button('Update',()=>{if(select.value!==note.status)return mutate('/admin/reviews/'+encodeURIComponent(note.review_id),'PATCH',{status:select.value},'Review status updated.');});
    controls.append(select,save);item.append(info,controls);$('notification-list').append(item);
  }
  if(!notes.length)$('notification-list').append(e('p','No notifications match this view.','empty'));
}
function renderOrigins() {
  $('origin-list').replaceChildren();
  const origins=[...dashboard.geographic_distribution].sort((a,b)=>b.total-a.total);
  const max=Math.max(1,...origins.map(o=>o.total));
  for(const origin of origins){const row=e('div',undefined,'origin');const label=[origin.city,origin.province].filter(Boolean).join(', ')||'Location not supplied';const bar=e('progress');bar.max=max;bar.value=origin.total;bar.setAttribute('aria-label',label+': '+origin.total+' leads');row.append(e('span',label),bar,e('strong',origin.total));$('origin-list').append(row);}
  if(!origins.length)$('origin-list').append(e('p','No geographic records yet.','empty'));
}
function render() {renderStats();renderLeads();renderNotifications();renderOrigins();setBusy(busy);}
async function loadDashboard() {
  const data=await api('/admin/dashboard');
  if(!data || !Array.isArray(data.leads) || !Array.isArray(data.notifications) || !Array.isArray(data.geographic_distribution) || typeof data.lead_counts!=='object')throw new Error('Unexpected dashboard response. Check your backend version.');
  dashboard=data;render();$('last-updated').textContent='Updated '+date(new Date().toISOString());
}
function detailField(label,value){const item=e('div',undefined,'detail-field');item.append(e('dt',label),e('dd',value===null||value===undefined||value===''?'Not supplied':value));return item;}
function renderSession(state) {
  $('session-detail').replaceChildren();$('session-title').textContent=state.lead?.full_name||'Session details';
  const grid=e('dl',undefined,'detail-grid');
  const lead=state.lead;
  for(const [label,value] of [['Session',state.id],['Conversation status',state.status],['Created',date(state.created_at)],['Last updated',date(state.updated_at)],['Lead category',lead?.category||'No lead record'],['Email',lead?.email],['Phone',lead?.phone_number],['Program',lead?.program_of_interest],['City',lead?.city],['Province',lead?.province],['Follow-up consent',lead?.follow_up_consent?'Granted':'Not granted'],['Consent timestamp',lead?.consent_at?date(lead.consent_at):'Not recorded'],['Follow-up eligible',lead?.follow_up_eligible?'Yes':'No'],['Lead reason',lead?.reason]])grid.append(detailField(label,value));
  $('session-detail').append(grid,e('h3','Conversation summary'),e('p',state.summary||'No user messages have been summarized yet.','summary'));
  const reviews=e('section');reviews.append(e('h3','Staff reviews'));
  for(const review of state.reviews||[])reviews.append(e('p',review.department+' · '+review.reason+' · '+review.status,'muted'));
  if(!state.reviews?.length)reviews.append(e('p','No staff reviews.','muted'));
  $('session-detail').append(reviews);
  const transcript=e('section',undefined,'transcript');transcript.append(e('h3','Conversation history'));
  for(const msg of state.messages||[]) {const item=e('article',undefined,'transcript-message');item.append(e('div',msg.role==='user'?'USER':msg.role==='assistant'?'AMIRA':msg.role,'role'),e('p',msg.content,'content'),e('small',date(msg.created_at)));transcript.append(item);}
  if(!state.messages?.length)transcript.append(e('p','No conversation messages in this session.','muted'));
  $('session-detail').append(transcript);
}
async function openSession(id) {
  if(busy||!adminKey)return;
  const version=generation;setBusy(true);selectedSession=id;$('detail-error').textContent='';$('session-detail').replaceChildren(e('p','Loading record…','muted'));
  if(!$('session-dialog').open)$('session-dialog').showModal();
  try{const data=await api('/admin/sessions/'+encodeURIComponent(id));if(selectedSession===id)renderSession(data);}
  catch(error){if(version===generation&&adminKey)$('detail-error').textContent=error.message;}
  finally{if(version===generation)setBusy(false);}
}
async function mutate(path,method,body,success) {
  if(busy||!adminKey)return;
  const version=generation;setBusy(true);$('notice').textContent='Saving…';
  try {
    await api(path,method,body);
    await loadDashboard();$('notice').textContent=success;
  }catch(error){
    if(version===generation&&adminKey){$('notice').textContent=error.message+' Refresh to check the latest state.';try{await loadDashboard();}catch(_){}}
  }finally{if(version===generation)setBusy(false);}
}
$('login-form').addEventListener('submit',async event=>{
  event.preventDefault();if(busy)return;
  const version=generation;adminKey=$('admin-key').value;$('admin-key').value='';$('login-error').textContent='';setBusy(true);
  try{await loadDashboard();$('workspace').hidden=false;$('login-screen').hidden=true;}
  catch(error){if(version===generation&&adminKey)lock(error.message);}
  finally{if(version===generation)setBusy(false);}
});
$('logout').addEventListener('click',()=>lock());
$('refresh').addEventListener('click',async()=>{if(busy||!adminKey)return;const version=generation;setBusy(true);$('notice').textContent='';try{await loadDashboard();}catch(error){if(version===generation&&adminKey)$('notice').textContent=error.message;}finally{if(version===generation)setBusy(false);}});
$('lead-search').addEventListener('input',()=>{if(dashboard){renderLeads();setBusy(busy);}});
$('lead-filter').addEventListener('change',()=>{if(dashboard){renderLeads();setBusy(busy);}});
$('notification-filter').addEventListener('change',()=>{if(dashboard){renderNotifications();setBusy(busy);}});
$('detail-close').addEventListener('click',()=>{selectedSession=null;$('session-dialog').close();$('session-detail').replaceChildren();});
$('session-dialog').addEventListener('close',()=>{selectedSession=null;$('session-detail').replaceChildren();});
window.addEventListener('pagehide',()=>lock());
