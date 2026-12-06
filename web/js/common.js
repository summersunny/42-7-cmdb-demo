// HTTP 请求、通用 DOM 操作和导航。
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': session?.csrf_token || ''
    },
    body: JSON.stringify(body)
  });
  const d = await r.json();
  if (!r.ok) {
    if (r.status === 401) requireLogin();
    throw Error(d.error || '操作失败')
  }
  return d
}

function status(message) {
  $('#operationStatus').textContent = message;
  clearTimeout(status.timer);
  status.timer = setTimeout(() => $('#operationStatus').textContent = '', 6000)
}

function option(select, value, text) {
  const o = document.createElement('option');
  o.value = value;
  o.textContent = text;
  select.append(o)
}

function options(select, list, text, value = 'id') {
  const old = select.value;
  select.replaceChildren();
  for (const x of list) option(select, x[value], text(x));
  if (list.some(x => String(x[value]) === old)) select.value = old
}

function td(row, text) {
  const c = document.createElement('td');
  c.textContent = text;
  row.append(c)
}

function chooseRack(id) {
  selectedRack = id;
  $('#rackSelect').value = id;
  $('#exportLink').href = `/api/racks/${id}/export.svg`;
  $('#placementTitle').textContent = '设备位置 · ' + (racks.find(x => x.id === id)?.code || '');
  renderBoard()
}

function showDialog(id) {
  if (!ready) return;
  $('#' + id).showModal()
}
for (const b of document.querySelectorAll('[data-close]')) b.onclick = () => b.closest('dialog').close();

function confirmDelete(text) {
  return new Promise(resolve => {
    const d = $('#confirmDialog');
    $('#confirmText').textContent = text;
    $('#confirmYes').onclick = () => {
      d.returnValue = 'yes';
      d.close()
    };
    d.onclose = () => {
      resolve(d.returnValue === 'yes');
      d.returnValue = ''
    };
    d.showModal()
  })
}
for (const b of document.querySelectorAll('[data-page]')) b.onclick = () => {
  for (const p of document.querySelectorAll('.page')) p.hidden = p.id !== b.dataset.page;
  for (const n of document.querySelectorAll('[data-page]')) {
    if (n === b) n.setAttribute('aria-current', 'page');
    else n.removeAttribute('aria-current')
  }
  document.body.classList.toggle('board-mode', b.dataset.page === 'boardPage')
};
