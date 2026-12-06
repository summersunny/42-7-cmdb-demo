// 页面共享状态。其他脚本按 index.html 的顺序加载。
const $ = s => document.querySelector(s);
let assets = [],
  racks = [],
  rooms = [],
  selectedRack = null,
  currentFile = null,
  importToken = null,
  loadedAssetVersion = null,
  drag = null,
  ready = false,
  session = null,
  saving = false,
  suppressClickUntil = 0;
