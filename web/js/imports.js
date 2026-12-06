// CSV 预检、确认和错误报告。
$('#file').onchange = () => {
  currentFile = null;
  importToken = null;
  $('#commit').disabled = true;
  $('#importResult').textContent = '请先预检文件。'
};
async function importCall(path, raw) {
  const r = await fetch(path, {
    method: 'POST',
    headers: {
      'Content-Type': 'text/csv',
      'X-CSRF-Token': session?.csrf_token || ''
    },
    body: raw
  });
  const d = await r.json();
  if (!r.ok) throw Error(d.error || '导入失败');
  return d
}

function importReport(d) {
  return `共 ${d.total} 条，错误 ${d.errors.length} 条。\n` + d.errors.map(x => `记录 ${x.record}：${x.errors.join('；')}`).join('\n')
}
$('#preview').onclick = async () => {
  try {
    const file = $('#file').files[0];
    if (!file) throw Error('请选择 CSV 文件');
    currentFile = await file.arrayBuffer();
    const d = await importCall('/api/import/preview', currentFile);
    importToken = d.token || null;
    $('#importResult').textContent = importReport(d);
    $('#commit').disabled = !!d.errors.length || !importToken
  } catch (e) {
    $('#importResult').textContent = e.message;
    $('#commit').disabled = true
  }
};
$('#commit').onclick = async () => {
  try {
    $('#commit').disabled = true;
    const d = await api('/api/import/commit', {
      token: importToken
    });
    $('#importResult').textContent = d.committed ? '导入成功。' : importReport(d);
    await refresh()
  } catch (e) {
    $('#importResult').textContent = e.message
  }
};
for (const id of ['assetSearch', 'assetTypeFilter', 'assetStatusFilter', 'assetPositionFilter', 'pendingType', 'pendingHeight']) $('#' + id).addEventListener(id === 'assetSearch' ? 'input' : 'change', () => refresh().catch(e => status(e.message)));
