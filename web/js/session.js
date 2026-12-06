// 登录、退出、权限展示及页面启动。
function requireLogin() {
  ready = false;
  session = null;
  if (!$('#loginDialog').open) $('#loginDialog').showModal()
}
const writeIds = ['openRack', 'openPlacement', 'place', 'unplace', 'rackCreate', 'rackRename', 'rackDelete', 'assetCreate', 'assetEdit', 'assetDelete', 'roomCreate', 'roomEdit', 'roomDelete', 'rackAssign', 'preview', 'relationCreate'];

function applyPermissions() {
  const editable = session?.role === 'editor';
  for (const id of writeIds) $('#' + id).disabled = !editable;
  for (const b of document.querySelectorAll('[data-write]')) b.disabled = !editable;
  if (!editable) $('#commit').disabled = true;
  $('#accountName').textContent = session ? session.username + ' · ' + (editable ? '编辑者' : '查看者') : ''
}
$('#loginDialog').addEventListener('cancel', e => e.preventDefault());
$('#loginForm').onsubmit = async e => {
  e.preventDefault();
  try {
    session = await api('/api/session/login', {
      username: $('#username').value,
      password: $('#password').value
    });
    $('#password').value = '';
    $('#loginDialog').close();
    await refresh();
    ready = true;
    $('#errorBanner').textContent = '';
    applyPermissions()
  } catch (error) {
    $('#loginResult').textContent = error.message
  }
};
$('#logoutButton').onclick = async () => {
  try {
    await api('/api/session/logout', {});
    requireLogin()
  } catch (error) {
    status(error.message)
  }
};
async function start() {
  try {
    const h = await api('/api/health');
    if (h.api_version !== 'racks-6') throw Error('页面与服务版本不一致，请重启本项目服务并刷新。');
    session = await api('/api/session');
    await refresh();
    ready = true
  } catch (e) {
    if (!$('#loginDialog').open) $('#errorBanner').textContent = e.message
  }
}
start();
