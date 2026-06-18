const { app, BrowserWindow, Menu, Tray, nativeImage, dialog, shell } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const fs = require('fs');

let mainWindow = null;
let tray = null;
let backendProcess = null;
let backendReady = false;

// ── Backend (Python/uvicorn) launcher ─────────────────────
function startBackend() {
  const pythonCmds = ['python', 'python3', 'py'];
  const backendPath = path.join(__dirname, 'backend', 'main.py');

  if (!fs.existsSync(backendPath)) {
    console.log('No backend found — running in demo mode');
    return;
  }

  for (const cmd of pythonCmds) {
    try {
      backendProcess = spawn(cmd, [
        '-m', 'uvicorn', 'main:app', '--port', '8000', '--app-dir',
        path.join(__dirname, 'backend')
      ], { stdio: 'pipe' });

      backendProcess.stdout.on('data', (data) => {
        const msg = data.toString();
        console.log('Backend:', msg);
        if (msg.includes('Application startup complete')) {
          backendReady = true;
          if (mainWindow) mainWindow.webContents.send('backend-ready');
        }
      });

      backendProcess.on('error', () => {
        backendProcess = null;
      });

      break;
    } catch (e) {
      continue;
    }
  }
}

function stopBackend() {
  if (backendProcess) {
    backendProcess.kill();
    backendProcess = null;
  }
}

// ── Window ────────────────────────────────────────────────
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 900,
    minHeight: 600,
    title: 'AquaEquity',
    backgroundColor: '#07111e',
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
    },
    icon: path.join(__dirname, 'icon.png'),
    titleBarStyle: process.platform === 'darwin' ? 'hiddenInset' : 'default',
    show: false, // show after load
  });

  // Custom menu
  const menu = Menu.buildFromTemplate([
    {
      label: 'AquaEquity',
      submenu: [
        { label: 'About AquaEquity', click: showAbout },
        { type: 'separator' },
        { label: 'Quit', accelerator: 'CmdOrCtrl+Q', click: () => app.quit() },
      ]
    },
    {
      label: 'View',
      submenu: [
        { label: 'Reload', accelerator: 'CmdOrCtrl+R', click: () => mainWindow.reload() },
        { label: 'Toggle DevTools', accelerator: 'F12', click: () => mainWindow.webContents.toggleDevTools() },
        { type: 'separator' },
        { label: 'Zoom In',  accelerator: 'CmdOrCtrl+Equal', click: () => { const z = mainWindow.webContents.getZoomFactor(); mainWindow.webContents.setZoomFactor(Math.min(z + 0.1, 2)); }},
        { label: 'Zoom Out', accelerator: 'CmdOrCtrl+Minus', click: () => { const z = mainWindow.webContents.getZoomFactor(); mainWindow.webContents.setZoomFactor(Math.max(z - 0.1, 0.5)); }},
        { label: 'Reset Zoom', accelerator: 'CmdOrCtrl+0', click: () => mainWindow.webContents.setZoomFactor(1) },
        { type: 'separator' },
        { label: 'Fullscreen', accelerator: 'F11', click: () => mainWindow.setFullScreen(!mainWindow.isFullScreen()) },
      ]
    },
    {
      label: 'Backend',
      submenu: [
        { label: 'Backend Status', click: () => {
          dialog.showMessageBox(mainWindow, {
            title: 'Backend Status',
            message: backendReady ? '✅ Backend Running' : '⚠️ Backend Offline (Demo Mode)',
            detail: backendReady
              ? 'Python FastAPI server is running on http://127.0.0.1:8000'
              : 'Install Python + FastAPI to enable full ML analysis.\npip install fastapi uvicorn scikit-learn',
            buttons: ['OK']
          });
        }},
        { label: 'Restart Backend', click: () => { stopBackend(); setTimeout(startBackend, 500); }},
        { type: 'separator' },
        { label: 'Open API Docs', click: () => shell.openExternal('http://127.0.0.1:8000/docs') },
      ]
    }
  ]);
  Menu.setApplicationMenu(menu);

  mainWindow.loadFile(path.join(__dirname, 'aquaequity.html'));

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    mainWindow.focus();
  });

  mainWindow.on('closed', () => { mainWindow = null; });
}

// ── System tray ───────────────────────────────────────────
function createTray() {
  // Simple blue circle as tray icon (fallback if no icon.png)
  try {
    const iconPath = path.join(__dirname, 'icon.png');
    const img = fs.existsSync(iconPath)
      ? nativeImage.createFromPath(iconPath).resize({ width: 16, height: 16 })
      : nativeImage.createEmpty();

    tray = new Tray(img);
    tray.setToolTip('AquaEquity — Water Management');
    tray.setContextMenu(Menu.buildFromTemplate([
      { label: 'Open AquaEquity', click: () => { if(mainWindow) mainWindow.show(); else createWindow(); }},
      { label: 'Backend: ' + (backendReady ? '✅ Online' : '⚠️ Offline'), enabled: false },
      { type: 'separator' },
      { label: 'Quit', click: () => app.quit() },
    ]));
    tray.on('double-click', () => { if(mainWindow) mainWindow.show(); });
  } catch(e) {
    console.log('Tray not available:', e.message);
  }
}

function showAbout() {
  dialog.showMessageBox(mainWindow, {
    title: 'About AquaEquity',
    message: 'AquaEquity v2.0',
    detail: 'AI-Powered Water Distribution Management System\n\nBuilt for Indian municipal corporations to ensure equitable water access across all wards.\n\nTech: Electron + FastAPI + Isolation Forest ML\nSDG 6 · SDG 10 · SDG 3',
    buttons: ['OK']
  });
}

// ── App lifecycle ─────────────────────────────────────────
app.whenReady().then(() => {
  startBackend();
  createWindow();
  createTray();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('before-quit', () => {
  stopBackend();
});
