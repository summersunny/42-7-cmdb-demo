// 拖动预览、U 位计算、并发版本和位置保存。
function versionsFor(a, target) {
  const out = {};
  for (const id of [a?.rack_id, target])
    if (id) {
      const r = racks.find(x => x.id === id);
      if (r) out[String(id)] = r.version
    } return out
}

function placementPayload(a, rack_id, start_u) {
  return {
    asset_id: a.id,
    rack_id,
    start_u,
    asset_version: a.version,
    rack_versions: versionsFor(a, rack_id)
  }
}

function unplacePayload(a) {
  return {
    asset_id: a.id,
    asset_version: a.version,
    rack_versions: versionsFor(a)
  }
}

function clearPreview() {
  document.querySelectorAll('.preview').forEach(x => x.remove());
  document.querySelector('.pending-panel').classList.remove('drop-unplace')
}

function clearDrag() {
  clearPreview();
  document.querySelector('.drag-ghost')?.remove()
}

function frameU(frame, e) {
  const r = frame.getBoundingClientRect(),
    top = r.top + frame.clientTop,
    height = frame.clientHeight;
  return 42 - Math.floor((e.clientY - top) / height * 42)
}

function candidate(e) {
  const target = document.elementFromPoint(e.clientX, e.clientY);
  if (target?.closest('.pending-panel')) return {
    unplace: true,
    valid: !!drag.asset.rack_id
  };
  const frame = target?.closest('.frame');
  if (!frame) return null;
  const start = frameU(frame, e) - drag.offset,
    end = start + drag.asset.u_height - 1,
    rackId = Number(frame.dataset.rackId);
  const valid = start >= 1 && end <= 42 && !assets.some(a => a.id !== drag.asset.id && a.rack_id === rackId && a.start_u <= end && a.start_u + a.u_height - 1 >= start);
  return {
    frame,
    start,
    end,
    rackId,
    valid
  }
}

function cancelDrag() {
  if (drag?.moved) suppressClickUntil = Date.now() + 400;
  drag = null;
  clearDrag()
}
document.addEventListener('pointerdown', e => {
  const el = e.target.closest('.equipment,.pending-device');
  if (!el || e.button !== 0 || saving || !ready || session?.role !== 'editor') return;
  const a = assets.find(a => a.id === Number(el.dataset.assetId));
  if (!a) return;
  const frame = el.closest('.frame');
  drag = {
    asset: a,
    offset: frame ? frameU(frame, e) - a.start_u : 0,
    pointer: e.pointerId,
    moved: false,
    x: e.clientX,
    y: e.clientY
  };
  el.setPointerCapture(e.pointerId)
});
document.addEventListener('pointermove', e => {
  if (!drag || e.pointerId !== drag.pointer) return;
  if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4) return;
  drag.moved = true;
  clearPreview();
  let ghost = document.querySelector('.drag-ghost');
  if (!ghost) {
    ghost = document.createElement('div');
    ghost.className = 'drag-ghost';
    document.body.append(ghost)
  }
  ghost.style.left = (e.clientX + 12) + 'px';
  ghost.style.top = (e.clientY + 12) + 'px';
  const c = candidate(e);
  if (c?.unplace) {
    ghost.textContent = drag.asset.asset_tag + (c.valid ? ' · 松开下架' : ' · 设备已在待上架区');
    if (c.valid) document.querySelector('.pending-panel').classList.add('drop-unplace');
    return
  }
  ghost.textContent = drag.asset.asset_tag + ' · ' + drag.asset.u_height + 'U' + (c ? ` · U${c.start}–U${c.end} ${c.valid?'可放置':'冲突或越界'}` : ' · 拖入目标机柜');
  if (!c) return;
  const p = document.createElement('div');
  p.className = 'preview' + (c.valid ? '' : ' invalid');
  p.style.top = ((42 - c.end) / 42 * 100) + '%';
  p.style.height = (drag.asset.u_height / 42 * 100) + '%';
  c.frame.append(p)
});
document.addEventListener('pointerup', async e => {
  if (!drag || e.pointerId !== drag.pointer) return;
  const moved = drag.moved,
    c = moved ? candidate(e) : null,
    a = drag.asset;
  cancelDrag();
  if (!moved) return;
  if (!c) {
    status('已取消拖动，未保存。');
    return
  }
  if (c.unplace) {
    if (!c.valid) return;
    saving = true;
    try {
      await api('/api/unplace', unplacePayload(a));
      await refresh();
      status(`${a.asset_tag} 已下架并回到左侧。`)
    } catch (error) {
      status(error.message)
    } finally {
      saving = false
    }
    return
  }
  if (!c.valid) {
    status('位置重叠或超出 42U，未保存。');
    return
  }
  saving = true;
  try {
    await api('/api/place', placementPayload(a, c.rackId, c.start));
    await refresh(c.rackId);
    status(`${a.asset_tag} 已保存到 U${c.start}–U${c.end}。`)
  } catch (error) {
    status(error.message);
    await refresh()
  } finally {
    saving = false
  }
});
document.addEventListener('pointercancel', cancelDrag);
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && drag) {
    cancelDrag();
    status('已取消拖动。')
  }
});
window.addEventListener('blur', cancelDrag);
