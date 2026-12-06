/* Browser interactions only. Business rules and all tests remain in Python. */
'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const peso = value => new Intl.NumberFormat('en-PH', {style: 'currency', currency: 'PHP'}).format(value);
const token = () => $('meta[name="csrf-token"]').content;
function message(text, error = false) {
  const area = $('#global-message');
  area.textContent = text; area.hidden = false; area.classList.toggle('error', error);
  area.setAttribute('role', error ? 'alert' : 'status'); area.scrollIntoView({block: 'center', behavior: 'smooth'});
}
async function api(url, {method = 'GET', data} = {}) {
  let response;
  try {
    response = await fetch(url, {method, credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token()},
      ...(data !== undefined ? {body: JSON.stringify(data)} : {})});
  } catch {throw new Error('Connection unavailable. Please check your connection and try again.');}
  if (response.status === 204) return null;
  const result = await response.json().catch(() => ({error: 'Unexpected server response. Please refresh and try again.'}));
  if (!response.ok) { const error = new Error(result.error || 'Request could not be completed.'); error.result = result; throw error; }
  return result;
}
function busy(button, working) {
  if (!button) return;
  if (working) {button.dataset.originalText = button.innerHTML; button.textContent = 'Working…'; button.disabled = true;}
  else {button.innerHTML = button.dataset.originalText || button.innerHTML; button.disabled = false;}
}
$('#nav-toggle')?.addEventListener('click', () => {
  const open = $('#navigation').classList.toggle('open'); $('#nav-toggle').setAttribute('aria-expanded', String(open));
});
document.addEventListener('keydown', event => {if (event.key === 'Escape') {$('#navigation')?.classList.remove('open'); $('#nav-toggle')?.setAttribute('aria-expanded','false');}});
document.addEventListener('click', event => {if (!event.target.closest('#navigation, #nav-toggle')) {$('#navigation')?.classList.remove('open'); $('#nav-toggle')?.setAttribute('aria-expanded','false');}});
$$('[data-password-toggle]').forEach(button => button.addEventListener('click', () => {
  const input = document.getElementById(button.dataset.passwordToggle); input.type = input.type === 'password' ? 'text' : 'password';
  button.textContent = input.type === 'password' ? 'Show' : 'Hide'; button.setAttribute('aria-label', `${button.textContent} password`);
}));
$('#phone')?.addEventListener('input', event => {
  event.target.value = event.target.value.replace(/[^0-9]/g, '').slice(0, 11);
});
$$('form[data-api]').forEach(form => form.addEventListener('submit', async event => {
  event.preventDefault(); const button = event.submitter || $('button[type="submit"]', form); const errors = $('.form-error', form);
  errors.hidden = true; busy(button, true);
  try {
    const data = Object.fromEntries(new FormData(form).entries());
    if (button?.name) data[button.name] = button.value;
    const result = await api(form.dataset.api, {method: form.dataset.method || 'POST', data});
    window.location.assign(form.dataset.detailRedirect ? `/loan/${result.id}` : form.dataset.success);
  } catch (error) {errors.textContent = error.message; errors.hidden = false; errors.setAttribute('tabindex', '-1'); errors.focus(); busy(button, false);}
}));
$$('[data-delete]').forEach(button => button.addEventListener('click', async () => {
  if (!window.confirm(`Delete ${button.dataset.name}? Records with loan or payment history are protected.`)) return;
  busy(button, true);
  try {await api(button.dataset.delete, {method: 'DELETE'}); window.location.assign(button.dataset.return);}
  catch (error) {message(error.message, true); busy(button, false);}
}));
$('#calculate-preview')?.addEventListener('click', async () => {
  const button = $('#calculate-preview'), form = $('#loan-form');
  busy(button, true);
  try {
    const fields = Object.fromEntries(new FormData(form).entries());
    const result = await api('/api/schedule', {method:'POST', data: {...fields, months:fields.term_months}});
    $('#estimate').replaceChildren();
    const amount = document.createElement('span'); amount.className='estimate-value'; amount.textContent=peso(result.monthly_payment);
    const small = document.createElement('small'); small.textContent='Monthly installment';
    const list = document.createElement('dl');
    [['Total scheduled interest',result.interest_total],['Total repayable',result.total_repayable]].forEach(([label,value])=>{
      const line=document.createElement('div'), term=document.createElement('dt'), detail=document.createElement('dd');
      term.textContent=label;detail.textContent=peso(value);line.append(term,detail);list.append(line);
    });
    $('#estimate').append(amount,small,list);
  } catch (error) {$('#estimate').textContent = error.message;} finally {busy(button,false);}
});
$('#checkout-button')?.addEventListener('click', async () => {
  const button = $('#checkout-button'); busy(button, true);
  try {
    const result = await api(`/api/loans/${button.dataset.loan}/checkout`, {method:'POST',data:{}});
    $('#checkout-feedback').textContent='Test checkout ready. Opening the provider’s hosted page…'; window.location.assign(result.checkout_url);
  } catch (error) {$('#checkout-feedback').textContent=error.message;busy(button,false);}
});
$('#checkout-refresh')?.addEventListener('click', async () => {
  const button=$('#checkout-refresh');busy(button,true);
  try {
    const result=await api(`/api/loans/${button.dataset.loan}/checkout/refresh`,{method:'POST',data:{}});
    if(result.status==='ACTIVE'){$('#checkout-feedback').textContent='The provider still reports this test checkout as pending. Complete it or wait for expiry.';busy(button,false);}
    else window.location.reload();
  } catch(error){$('#checkout-feedback').textContent=error.message;busy(button,false);}
});
$('#holiday-check')?.addEventListener('click', async () => {
  const button = $('#holiday-check'), feedback=$('#holiday-feedback');busy(button,true);feedback.hidden=false;feedback.classList.remove('error');feedback.textContent='Checking the Philippine holiday calendar…';
  try {
    const result = await api(`/api/loans/${button.dataset.loan}/calendar`);
    result.data.forEach((row,index)=>{
      const cell=$(`[data-holiday-row="${index}"]`);cell.textContent=row.suggested_date;
      if(row.shifted){const note=document.createElement('span');note.className='shift-note';note.textContent=row.holiday || 'Weekend adjustment';cell.append(note);}
    });feedback.textContent=result.note;
  } catch (error) {feedback.textContent=error.message;feedback.classList.add('error');} finally {busy(button,false);}
});
async function loadChart() {
  if (!$('#projection-chart')) return;
  try {
    const data = await api('/api/dashboard'), chart=$('#projection-chart'); chart.replaceChildren();
    const projections=data.projections || [];
    if (!projections.some(row=>row.principal+row.interest>0)){chart.classList.add('is-empty');chart.textContent='No scheduled installments in the next six months.';$('#projected-total').textContent=peso(0);return;}
    chart.classList.remove('is-empty');
    const maximum=Math.max(...projections.map(row=>row.principal+row.interest));
    $('#projected-total').textContent=peso(projections.reduce((sum,row)=>sum+row.principal+row.interest,0));
    chart.setAttribute('aria-label', 'Scheduled collections: '+projections.map(row=>`${row.month} ${peso(row.principal+row.interest)}`).join('; '));
    projections.forEach(row=>{
      const column=document.createElement('div');column.className='chart-column';
      const tooltip=document.createElement('span');tooltip.className='chart-tooltip';tooltip.textContent=peso(row.principal+row.interest);
      const bar=document.createElement('div');bar.className='chart-bar';bar.style.height=`${(row.principal+row.interest)/maximum*88}%`;
      const principal=document.createElement('div');principal.className='bar-principal';principal.style.height=`${row.principal/(row.principal+row.interest || 1)*100}%`;
      const interest=document.createElement('div');interest.className='bar-interest';interest.style.height=`${row.interest/(row.principal+row.interest || 1)*100}%`;
      const label=document.createElement('span');label.className='chart-label';label.textContent=row.label;
      bar.append(interest,principal);column.append(tooltip,bar,label);chart.append(column);
    });
  } catch(error) {$('#projection-chart').textContent=error.message;}
}
function tableCell(value) {const cell=document.createElement('td');cell.textContent=String(value);return cell;}
function renderPipeline(result) {
  $('#pipeline-stages').replaceChildren();$('#pipeline-summary').replaceChildren();$('#pipeline-errors').replaceChildren();
  if(!result){$('#pipeline-status').textContent='No runs yet';return;}
  $('#pipeline-status').textContent=`Run #${result.id} · ${result.status}`;
  const summary=result.summary || {};
  [['Validated records',summary.valid_records ?? 0],['Principal total',peso(summary.principal_total || 0)],['Rejected rows',result.errors.length]].forEach(([label,value])=>{
    const card=document.createElement('article');card.className='metric';const name=document.createElement('small');name.textContent=label;const strong=document.createElement('strong');strong.textContent=value;card.append(name,strong);$('#pipeline-summary').append(card);
  });
  result.stages.forEach(stage=>{const row=document.createElement('tr');[stage.stage,stage.status,stage.records_in,stage.records_out,`${stage.duration_ms} ms`,stage.error || (stage.notes || []).join(' ')].forEach(value=>row.append(tableCell(value)));$('#pipeline-stages').append(row);});
  if(result.errors.length){const heading=document.createElement('h3');heading.textContent='Rejected records';heading.style.marginTop='24px';const list=document.createElement('ul');list.className='error-list';result.errors.forEach(error=>{const item=document.createElement('li');item.textContent=`${error.row ? 'CSV line '+error.row : error.stage}: ${error.error}`;list.append(item);});$('#pipeline-errors').append(heading,list);}
}
async function runPipeline(data,button) {
  busy(button,true);
  try {renderPipeline(await api('/api/pipeline-runs',{method:'POST',data}));}
  catch(error){if(error.result?.stages)renderPipeline(error.result);else message(error.message,true);}
  finally{busy(button,false);}
}
$('#run-pipeline')?.addEventListener('click',()=>runPipeline({},$('#run-pipeline')));
$('#upload-pipeline')?.addEventListener('submit',async event=>{
  event.preventDefault();const file=$('#csv-upload').files[0];
  if(!file || file.size>1000000){message('Choose a CSV file of at most 1 MB.',true);return;}
  await runPipeline({csv:await file.text()},$('button',event.currentTarget));
});
if($('#pipeline-result'))api('/api/pipeline-runs').then(result=>renderPipeline(result.data)).catch(error=>message(error.message,true));
$('#print-report')?.addEventListener('click',()=>window.print());
loadChart();
