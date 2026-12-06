// 设备关系展示和维护。
async function renderRelations() {
  const list = await api('/api/relations');
  options($('#relationSource'), assets, a => a.asset_tag + ' · ' + a.name);
  options($('#relationTarget'), assets, a => a.asset_tag + ' · ' + a.name);
  $('#relationRows').replaceChildren();
  for (const r of list) {
    const row = document.createElement('tr');
    td(row, r.source_tag);
    td(row, r.relation_type === 'connects_to' ? '连接到' : '依赖于');
    td(row, r.target_tag);
    const cell = document.createElement('td'),
      button = document.createElement('button');
    button.textContent = '删除';
    button.dataset.write = '';
    button.onclick = async () => {
      if (!await confirmDelete('确认删除这条设备关系？')) return;
      try {
        await api('/api/relations/delete', {
          id: r.id
        });
        await refresh()
      } catch (e) {
        $('#relationResult').textContent = e.message
      }
    };
    cell.append(button);
    row.append(cell);
    $('#relationRows').append(row)
  }
}
$('#relationCreate').onclick = async () => {
  try {
    await api('/api/relations', {
      source_asset_id: Number($('#relationSource').value),
      target_asset_id: Number($('#relationTarget').value),
      relation_type: $('#relationType').value
    });
    await refresh();
    $('#relationResult').textContent = '关系已新增。'
  } catch (e) {
    $('#relationResult').textContent = e.message
  }
};
