// 机房维护和机柜归属变更。
async function roomAction(action) {
  try {
    if (action === 'delete' && !await confirmDelete('确认删除所选空机房？')) return;
    await api('/api/rooms', {
      action,
      id: Number($('#roomSelect').value),
      code: $('#roomCode').value,
      name: $('#roomName').value
    });
    await refresh();
    $('#roomResult').textContent = '机房操作成功。'
  } catch (e) {
    $('#roomResult').textContent = e.message
  }
}
$('#roomCreate').onclick = () => roomAction('create');
$('#roomEdit').onclick = () => roomAction('edit');
$('#roomDelete').onclick = () => roomAction('delete');
$('#rackAssign').onclick = async () => {
  try {
    await api('/api/rack-room', {
      rack_id: selectedRack,
      room_id: Number($('#roomSelect').value)
    });
    await refresh();
    $('#roomResult').textContent = '机柜归属已更新。'
  } catch (e) {
    $('#roomResult').textContent = e.message
  }
};
