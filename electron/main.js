import { app, BrowserWindow, shell } from 'electron';
import path from 'node:path';

app.whenReady().then(() => {
  const window = new BrowserWindow({ width: 1000, height: 800, autoHideMenuBar: true });
  // The app is the local page; web links open in the real browser.
  const external = url => { if (url.startsWith('https:')) shell.openExternal(url); };
  window.webContents.setWindowOpenHandler(({ url }) => { external(url); return { action: 'deny' }; });
  window.webContents.on('will-navigate', (event, url) => { event.preventDefault(); external(url); });
  window.loadFile(path.join(import.meta.dirname, '../docs/index.html'));
});

app.on('window-all-closed', () => app.quit());
