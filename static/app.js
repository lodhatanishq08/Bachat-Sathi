const $ = (id) => document.getElementById(id);
const formatMoney = (paise) => new Intl.NumberFormat('en-IN', {style: 'currency', currency: 'INR', maximumFractionDigits: paise % 100 ? 2 : 0}).format(paise / 100);
let pendingEntry = null;

function announce(message, error = false) {
  $('status').textContent = message;
  $('status').classList.toggle('error', error);
}

async function api(path, body) {
  const response = await fetch(path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check the form and try again.');
  return data;
}

function render(state) {
  $('setup').hidden = Boolean(state.goal);
  $('progress').hidden = !state.goal;
  $('savings-fields').disabled = !state.goal;
  const tomorrow = new Date(`${state.today}T12:00:00Z`);
  tomorrow.setUTCDate(tomorrow.getUTCDate() + 1);
  $('goal-date').min = tomorrow.toISOString().slice(0, 10);
  if (state.goal) {
    $('goal-badge').textContent = state.remaining_paise === 0 ? 'Goal reached' : 'In progress';
    $('saved-goal-name').textContent = state.goal.name;
    $('deadline-label').textContent = 'Working towards ' + new Date(`${state.goal.deadline}T12:00:00+05:30`).toLocaleDateString('en-IN', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata'});
    $('saved-total').textContent = formatMoney(state.saved_paise);
    $('target-total').textContent = `of ${formatMoney(state.goal.target_paise)}`;
    $('progress-percent').textContent = `${state.progress_percent}%`;
    $('progress-bar').value = Math.min(100, state.progress_percent);
    $('remaining').textContent = formatMoney(state.remaining_paise);
    $('weekly').textContent = state.remaining_paise === 0 ? 'Goal reached!' : state.suggested_weekly_paise === null ? 'Date reached' : formatMoney(state.suggested_weekly_paise);
    $('encouragement').textContent = state.remaining_paise === 0 ? 'You reached your goal. Take a moment to celebrate!' : state.weeks_left === 0 ? 'Your target date has arrived. Your savings still count.' : 'Small steps count. Save when you can, at your own pace.';
    $('savings-hint').textContent = 'Recorded here on this device. No money is transferred.';
  }
  $('entry-count').textContent = `${state.entries.length} ${state.entries.length === 1 ? 'entry' : 'entries'}`;
  $('empty-history').hidden = state.entries.length > 0;
  $('history').replaceChildren();
  for (const entry of state.entries) {
    const li = document.createElement('li');
    const label = document.createElement('div');
    label.textContent = 'Savings recorded';
    const date = document.createElement('small');
    date.textContent = new Date(entry.created_at).toLocaleString('en-IN', {day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata'}) + ' IST';
    label.append(date);
    const amount = document.createElement('strong');
    amount.textContent = '+' + formatMoney(entry.amount_paise);
    li.append(label, amount);
    $('history').append(li);
  }
}

async function load() {
  $('retry').hidden = true;
  try { render(await api('/api/state')); announce('Ready when you are. Your progress is saved automatically.'); }
  catch { announce('Could not reach the local server. Check that it is running, then try again.', true); $('retry').hidden = false; }
}

$('goal-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  try {
    render(await api('/api/goal', {name: $('goal-name').value, target: $('goal-target').value, deadline: $('goal-date').value}));
    announce('Your goal is ready. Record your first small win!');
    $('savings-amount').focus();
  } catch (error) { announce(error.message, true); }
  finally { button.disabled = false; }
});

document.querySelectorAll('[data-amount]').forEach((button) => button.addEventListener('click', () => {
  $('savings-amount').value = button.dataset.amount;
  document.querySelectorAll('[data-amount]').forEach((item) => item.classList.toggle('selected', item === button));
}));
$('savings-amount').addEventListener('input', () => document.querySelectorAll('[data-amount]').forEach((item) => item.classList.remove('selected')));
$('savings-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const amount = $('savings-amount').value;
  if (!pendingEntry || pendingEntry.amount !== amount) pendingEntry = {amount, request_id: crypto.randomUUID()};
  $('savings-fields').disabled = true;
  try {
    render(await api('/api/savings', pendingEntry));
    pendingEntry = null;
    $('savings-form').reset();
    document.querySelectorAll('[data-amount]').forEach((item) => item.classList.remove('selected'));
    announce('Savings recorded. One more step towards your goal.');
  } catch (error) { announce(error.message + ' You can retry this amount safely.', true); }
  finally { $('savings-fields').disabled = false; }
});
$('retry').addEventListener('click', load);
load();
