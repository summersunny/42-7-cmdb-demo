// 资产表单载入和新增、编辑、删除。
function loadAsset() {
  const a = assets.find(x => x.id === Number($('#assetPicker').value));
  if (!a) return;
  loadedAssetVersion = a.version;
  for (const [id, key] of [
      ['editTag', 'asset_tag'],
      ['editName', 'name'],
      ['editType', 'asset_type'],
      ['editHeight', 'u_height'],
      ['editIP', 'management_ip'],
      ['editStatus', 'status'],
      ['editOwner', 'owner'],
      ['editNotes', 'notes']
    ]) $('#' + id).value = a[key] ?? '';
  $('#assetResult').textContent = '已载入 ' + a.asset_tag
}
$('#assetLoad').onclick = loadAsset;
$('#assetPicker').onchange = loadAsset;
async function assetAction(action) {
  try {
    if (action === 'delete' && !await confirmDelete('确认删除所选未上架资产？')) return;
    await api('/api/assets/manage', {
      action,
      id: Number($('#assetPicker').value),
      version: loadedAssetVersion,
      asset_tag: $('#editTag').value,
      name: $('#editName').value,
      asset_type: $('#editType').value,
      u_height: Number($('#editHeight').value),
      management_ip: $('#editIP').value,
      status: $('#editStatus').value,
      owner: $('#editOwner').value,
      notes: $('#editNotes').value
    });
    await refresh();
    $('#assetResult').textContent = '资产操作成功。'
  } catch (e) {
    $('#assetResult').textContent = e.message
  }
}
$('#assetCreate').onclick = () => assetAction('create');
$('#assetEdit').onclick = () => assetAction('edit');
$('#assetDelete').onclick = () => assetAction('delete');
