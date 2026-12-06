// 刷新资产、机柜、机房并渲染资产列表和统计。
async function refresh(preferred) {
  [assets, racks, rooms] = await Promise.all([api('/api/assets'), api('/api/racks'), api('/api/rooms')]);
  await renderRelations();
  options($('#boardRoom'), rooms, r => r.code + ' · ' + r.name);
  options($('#roomSelect'), rooms, r => r.code + ' · ' + r.name);
  options($('#rackSelect'), racks, r => r.code + ' · ' + r.room_name);
  if (preferred) selectedRack = preferred;
  if (!racks.some(r => r.id === selectedRack && String(r.room_id) === $('#boardRoom').value)) selectedRack = racks.find(r => String(r.room_id) === $('#boardRoom').value)?.id ?? null;
  options($('#asset'), assets, a => `${a.asset_tag} · ${a.name} · ${a.u_height}U`);
  options($('#assetPicker'), assets, a => `${a.asset_tag} · ${a.name}`);
  $('#assetRows').replaceChildren();
  for (const a of filteredAssets()) {
    const tr = document.createElement('tr');
    for (const t of [a.asset_tag, a.name, a.u_height + 'U', a.rack_code ? `${a.rack_code} U${a.start_u}–U${a.start_u+a.u_height-1}` : '未上架']) td(tr, t);
    tr.onclick = () => {
      $('#assetPicker').value = a.id;
      loadAsset()
    };
    $('#assetRows').append(tr)
  }
  $('#pendingItems').replaceChildren();
  const pending = assets.filter(a => !a.rack_id && a.status !== 'retired' && (!$('#pendingType').value || a.asset_type === $('#pendingType').value) && (!$('#pendingHeight').value || ($('#pendingHeight').value === 'other' ? ![1, 2, 4].includes(a.u_height) : a.u_height === Number($('#pendingHeight').value))));
  $('#pendingCount').textContent = `（${pending.length}）`;
  for (const a of pending) {
    const b = document.createElement('button');
    b.className = 'pending-device';
    b.dataset.assetId = a.id;
    const info = document.createElement('span');
    info.textContent = a.asset_tag;
    const name = document.createElement('small');
    name.textContent = a.name;
    info.append(name);
    const height = document.createElement('span');
    height.textContent = a.u_height + 'U';
    b.append(info, height);
    b.onclick = () => {
      if (Date.now() < suppressClickUntil) return;
      $('#asset').value = a.id;
      showDialog('placementDialog')
    };
    $('#pendingItems').append(b)
  }
  if (!$('#pendingItems').children.length) $('#pendingItems').textContent = '暂无待上架设备。';
  chooseRack(selectedRack);
  renderStats();
  applyPermissions()
}

function filteredAssets() {
  const q = $('#assetSearch').value.trim().toLowerCase(),
    t = $('#assetTypeFilter').value,
    s = $('#assetStatusFilter').value,
    p = $('#assetPositionFilter').value;
  return assets.filter(a => (!q || [a.asset_tag, a.name, a.management_ip].some(v => (v || '').toLowerCase().includes(q))) && (!t || a.asset_type === t) && (!s || a.status === s) && (!p || (p === 'placed' ? !!a.rack_id : !a.rack_id)))
}

function renderStats() {
  const placed = assets.filter(a => a.rack_id),
    used = placed.reduce((s, a) => s + a.u_height, 0),
    capacity = racks.length * 42;
  $('#statsSummary').textContent = `资产 ${assets.length} 台（库存 ${assets.filter(a=>a.status==='in_stock').length}，在用 ${assets.filter(a=>a.status==='in_service').length}，维修 ${assets.filter(a=>a.status==='maintenance').length}，退役 ${assets.filter(a=>a.status==='retired').length}），已上架 ${placed.length} 台；机柜 ${racks.length} 个，已用 ${used}U / ${capacity}U${capacity?'（'+(used/capacity*100).toFixed(2)+'%）':''}`;
  const rows = $('#statsRows');
  rows.replaceChildren();
  for (const r of racks) {
    const n = assets.filter(a => a.rack_id === r.id).reduce((s, a) => s + a.u_height, 0),
      tr = document.createElement('tr');
    for (const x of [r.room_name, r.code, n, 42 - n, (n / 42 * 100).toFixed(2) + '%']) td(tr, x);
    rows.append(tr)
  }
}
