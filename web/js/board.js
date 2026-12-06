// 机柜视图、机柜维护及设备位置表单。
function renderBoard() {
  const visible = racks.filter(r => String(r.room_id) === $('#boardRoom').value),
    board = $('#elevations'),
    rows = $('#registerRows');
  rows.replaceChildren();
  board.replaceChildren();
  board.style.setProperty('--rows', Math.max(1, Math.ceil(visible.length / 4)));
  for (const r of visible) {
    const devices = assets.filter(a => a.rack_id === r.id),
      used = devices.reduce((n, a) => n + a.u_height, 0),
      row = document.createElement('tr');
    row.tabIndex = 0;
    row.className = r.id === selectedRack ? 'selected' : '';
    for (const t of [r.code, r.room_name, devices.length, used]) td(row, t);
    row.onclick = () => chooseRack(r.id);
    row.onkeydown = e => {
      if (e.key === 'Enter') chooseRack(r.id)
    };
    rows.append(row);
    const card = document.createElement('section');
    card.className = 'elevation' + (r.id === selectedRack ? ' selected' : '');
    const title = document.createElement('h3');
    title.textContent = r.code;
    title.tabIndex = 0;
    title.onclick = () => chooseRack(r.id);
    title.onkeydown = e => {
      if (e.key === 'Enter') chooseRack(r.id)
    };
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.textContent = `已用 ${used}U / 42U · 空闲 ${42-used}U`;
    const body = document.createElement('div');
    body.className = 'rack-body';
    const frame = document.createElement('div');
    frame.className = 'frame';
    frame.dataset.rackId = r.id;
    const scale = document.createElement('div');
    scale.className = 'u-scale';
    for (let u = 42; u >= 1; u--) {
      const cell = document.createElement('div');
      cell.className = 'u-cell';
      cell.dataset.u = u;
      frame.append(cell);
      const number = document.createElement('span');
      number.textContent = u;
      scale.append(number)
    }
    for (const a of devices) {
      const block = document.createElement('div');
      block.className = 'equipment ' + a.asset_type;
      block.dataset.assetId = a.id;
      block.style.top = ((42 - a.start_u - a.u_height + 1) / 42 * 100) + '%';
      block.style.height = (a.u_height / 42 * 100) + '%';
      block.title = `${a.asset_tag} · ${a.name} · U${a.start_u}–U${a.start_u+a.u_height-1}`;
      const ns = 'http://www.w3.org/2000/svg',
        svg = document.createElementNS(ns, 'svg'),
        text = document.createElementNS(ns, 'text');
      svg.setAttribute('viewBox', '0 0 300 24');
      svg.setAttribute('preserveAspectRatio', 'none');
      for (const [k, v] of Object.entries({
          x: 150,
          y: 16,
          'text-anchor': 'middle',
          'font-size': 13,
          textLength: 290,
          lengthAdjust: 'spacingAndGlyphs'
        })) text.setAttribute(k, v);
      text.textContent = a.asset_tag + ' ' + a.name;
      svg.append(text);
      block.append(svg);
      frame.append(block)
    }
    body.append(frame, scale);
    card.append(title, meta, body);
    board.append(card)
  }
  if (!visible.length) {
    const p = document.createElement('p');
    p.className = 'empty';
    p.textContent = '该机房暂无机柜。请通过机柜维护新增并设置归属。';
    board.append(p)
  }
  $('#exportLink').hidden = !selectedRack;
  $('#openPlacement').disabled = !selectedRack;
  $('#rackAssign').textContent = '当前机柜移入此机房' + (selectedRack ? '（' + racks.find(r => r.id === selectedRack)?.code + '）' : '')
}
$('#boardRoom').onchange = () => {
  selectedRack = racks.find(r => String(r.room_id) === $('#boardRoom').value)?.id ?? null;
  chooseRack(selectedRack)
};
$('#openRack').onclick = () => {
  $('#rackSelect').value = selectedRack || $('#rackSelect').value;
  $('#rackCode').value = racks.find(r => r.id === Number($('#rackSelect').value))?.code || '';
  showDialog('rackDialog')
};
$('#rackSelect').onchange = () => {
  $('#rackCode').value = racks.find(r => r.id === Number($('#rackSelect').value))?.code || ''
};
$('#openPlacement').onclick = () => showDialog('placementDialog');
$('#openPending').onclick = () => {
  $('#pendingItems').scrollIntoView({
    block: 'nearest'
  });
  $('#pendingItems button')?.focus()
};
async function rackAction(action) {
  try {
    const id = Number($('#rackSelect').value);
    if (action === 'delete' && !await confirmDelete('确认删除所选空机柜？')) return;
    const result = await api('/api/racks', {
      action,
      code: $('#rackCode').value,
      rack_id: id
    });
    await refresh(action === 'delete' ? null : result.id);
    $('#rackResult').textContent = '机柜操作成功。'
  } catch (e) {
    $('#rackResult').textContent = e.message
  }
}
$('#rackCreate').onclick = () => rackAction('create');
$('#rackRename').onclick = () => rackAction('rename');
$('#rackDelete').onclick = () => rackAction('delete');
$('#place').onclick = async () => {
  try {
    const start = $('#start').value;
    if (!/^\d+$/.test(start)) throw Error('请输入整数 U 位');
    await api('/api/place', placementPayload(assets.find(a => a.id === Number($('#asset').value)), selectedRack, Number(start)));
    await refresh();
    $('#placeResult').textContent = '位置已保存。'
  } catch (e) {
    $('#placeResult').textContent = e.message
  }
};
$('#unplace').onclick = async () => {
  try {
    await api('/api/unplace', unplacePayload(assets.find(a => a.id === Number($('#asset').value))));
    await refresh();
    $('#placeResult').textContent = '设备已下架，资产已保留。'
  } catch (e) {
    $('#placeResult').textContent = e.message
  }
};
